# avaliacao_llm.py
# Avaliacao do Qwen2.5-Coder 7B (via Ollama) em zero-shot e few-shot.
# Construido em processo human-in-the-loop LLM-assisted (DeepSeek);
# aluno como curador e validador.
# Fluxo: CSV -> prompt -> Ollama -> extrai SQL -> executa (read-only) -> hash -> CSV (13 colunas unificadas).
# Aceita --entrada/--saida para CSVs customizados. Suporta modo float (AVG, etc.).

import csv, re, os, time, sys, json, urllib.request, hashlib, getpass
import psycopg2

BASE = os.path.dirname(os.path.abspath(__file__))
ARQ_ENTRADA_PADRAO = os.path.join(BASE, "..", "TESTES", "conjunto_teste_ssp_rs.csv")

OLLAMA_URL = "http://localhost:11434/api/generate"
MODELO     = "qwen2.5-coder:latest"
TIMEOUT_S  = 120

CAMPOS_CSV = ["id", "lote", "categoria", "pergunta", "cenario",
              "sql_esperado", "sql_gerado", "resultado", "gabarito",
              "acertou", "status", "mensagem/erro", "tempo_s"]

CAMPOS_ENTRADA_OBRIGATORIOS = {"id", "lote", "categoria", "pergunta",
                               "sql_referencia", "resultado_esperado"}

PALAVRAS_PROIBIDAS = [
    "DROP", "DELETE", "INSERT", "UPDATE", "TRUNCATE", "ALTER",
    "CREATE", "GRANT", "REVOKE", "VACUUM", "REINDEX", "CLUSTER",
    "LOCK", "CALL", "EXECUTE", "PREPARE", "DEALLOCATE", "COPY",
    "SET", "RESET", "DISCARD", "LOAD",
]

def detectar_encoding(caminho):
    for enc in ["utf-8-sig", "utf-8", "cp1252", "latin-1"]:
        try:
            with open(caminho, encoding=enc) as f: f.read(4096)
            return enc
        except UnicodeDecodeError: continue
    return "latin-1"

def detectar_separador(caminho, encoding):
    with open(caminho, encoding=encoding) as f:
        primeira = f.readline()
    return ";" if primeira.count(";") > primeira.count(",") else ","

# ---- Conexao ao PostgreSQL (com tratamento de senha) ----
def _conectar(senha):
    try:
        return psycopg2.connect(
            host="localhost", port=5432,
            dbname="ocorrencias_ssp_rs_pln",
            user="postgres", password=senha,
            options="-c lc_messages=C",
        )
    except UnicodeDecodeError:
        print("ERRO: senha incorreta ou falha de autenticacao.")
        sys.exit(1)
    except psycopg2.OperationalError as e:
        print(f"ERRO ao conectar no PostgreSQL: {e}")
        sys.exit(1)

# ---- Schema anotado (literal, nao alterar) ----
SCHEMA_ANOTADO = """-- Tabela ocorrencia (uma linha por ocorrencia policial)
CREATE TABLE ocorrencia (
  ano_ocorrencia smallint NOT NULL,
  sequencia integer NOT NULL,
  data_fato date NOT NULL,
  hora_fato time,
  grupo_fato text,
  tipo_enquadramento text NOT NULL,
  tipo_fato text,
  municipio_fato text NOT NULL,
  local_fato text,
  bairro text,
  qtd_vitimas smallint NOT NULL,
  PRIMARY KEY (ano_ocorrencia, sequencia)
);

-- Tabela vitima (uma linha por vitima)
CREATE TABLE vitima (
  ano_ocorrencia smallint NOT NULL,
  sequencia_ocorrencia integer NOT NULL,
  slot smallint NOT NULL,
  idade smallint,
  sexo text,
  cor text,
  PRIMARY KEY (ano_ocorrencia, sequencia_ocorrencia, slot),
  FOREIGN KEY (ano_ocorrencia, sequencia_ocorrencia) REFERENCES ocorrencia (ano_ocorrencia, sequencia)
);

Convencoes do banco:
- Comparacoes de texto: unaccent(coluna) ILIKE unaccent('valor')
- Ano: EXTRACT(YEAR FROM data_fato)
- Mes: EXTRACT(MONTH FROM data_fato)
- Dia da semana: EXTRACT(DOW FROM data_fato): 0=domingo, 1=segunda, ..., 6=sabado
- Desempate em ORDER BY: ORDER BY total DESC, <coluna> ASC"""

# ---- Exemplos few-shot (literais, nao alterar) ----
EXEMPLOS_FEW_SHOT = [
    ("Quantos casos de roubo de celular foram registrados?",
     "SELECT COUNT(*) FROM ocorrencia WHERE unaccent(tipo_enquadramento) ILIKE unaccent('ROUBO DE CELULAR');"),
    ("Quantas ocorrencias foram registradas no quarto trimestre de 2025?",
     "SELECT COUNT(*) FROM ocorrencia WHERE data_fato BETWEEN '2025-10-01' AND '2025-12-31';"),
    ("Quantas ocorrencias existem em cada tipo de ocorrencia?",
     "SELECT tipo_enquadramento, COUNT(*) FROM ocorrencia GROUP BY tipo_enquadramento;"),
    ("Quais os 10 municipios com mais vitimas com idade entre 40 e 50 anos?",
     "SELECT o.municipio_fato, COUNT(*) AS total FROM vitima v JOIN ocorrencia o ON v.ano_ocorrencia = o.ano_ocorrencia AND v.sequencia_ocorrencia = o.sequencia WHERE v.idade BETWEEN 40 AND 50 GROUP BY o.municipio_fato ORDER BY total DESC, o.municipio_fato ASC LIMIT 10;"),
    ("Quantas ocorrencias foram registradas no bairro Cidade Baixa em Porto Alegre?",
     "SELECT COUNT(*) FROM ocorrencia WHERE unaccent(bairro) ILIKE unaccent('Cidade Baixa') AND unaccent(municipio_fato) ILIKE unaccent('PORTO ALEGRE');"),
]

def montar_prompt_zero(pergunta):
    return (
        "Voce e um assistente especializado em traduzir perguntas em portugues para SQL PostgreSQL.\n"
        "Responda APENAS com a consulta SQL, sem explicacao, sem markdown, sem comentario.\n"
        "\n"
        "Schema do banco:\n"
        f"{SCHEMA_ANOTADO}\n"
        "\n"
        f"Pergunta: {pergunta}\n"
        "SQL:"
    )

def montar_prompt_few(pergunta):
    partes = [
        "Voce e um assistente especializado em traduzir perguntas em portugues para SQL PostgreSQL.",
        "Responda APENAS com a consulta SQL, sem explicacao, sem markdown, sem comentario.",
        "",
        "Schema do banco:",
        SCHEMA_ANOTADO,
        "",
        "Exemplos:",
    ]
    for p, s in EXEMPLOS_FEW_SHOT:
        partes.append("")
        partes.append(f"Pergunta: {p}")
        partes.append(f"SQL: {s}")
    partes.append("")
    partes.append(f"Pergunta: {pergunta}")
    partes.append("SQL:")
    return "\n".join(partes)

def chamar_ollama(prompt, timeout=TIMEOUT_S):
    dados = json.dumps({
        "model": MODELO,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0, "num_predict": 512},
    }).encode("utf-8")
    req = urllib.request.Request(
        OLLAMA_URL, data=dados, headers={"Content-Type": "application/json"}
    )
    inicio = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return body.get("response", ""), time.time() - inicio, None
    except Exception as e:
        return None, time.time() - inicio, str(e)

def extrair_sql(resposta):
    m = re.search(r"```sql\s*(.*?)```", resposta, re.DOTALL | re.IGNORECASE)
    if m: return m.group(1).strip()
    m = re.search(r"```\s*\n?(.*?)```", resposta, re.DOTALL)
    if m: return m.group(1).strip()
    linhas = resposta.splitlines()
    inicio = None
    for i, linha in enumerate(linhas):
        if re.match(r"^(SELECT|WITH)\b", linha.strip(), re.IGNORECASE):
            inicio = i
            break
    if inicio is not None:
        return "\n".join(linhas[inicio:]).strip()
    return None

def validar_sql(sql):
    if not sql or not sql.strip():
        return False, "SQL vazio"
    s = sql.strip().rstrip(";").rstrip()
    if not re.match(r"^(SELECT|WITH)\b", s, re.IGNORECASE):
        return False, "SQL nao comeca com SELECT nem WITH"
    if ";" in s:
        return False, "SQL contem multiplos comandos"
    s_upper = s.upper()
    for p in PALAVRAS_PROIBIDAS:
        if re.search(r"\b" + p + r"\b", s_upper):
            return False, f"Palavra proibida: {p}"
    return True, ""

def serializar(rows, ordenada):
    linhas = []
    for row in rows:
        vals = ["@@NULL@@" if v is None else str(v) for v in row]
        linhas.append("|".join(vals))
    if not ordenada: linhas.sort()
    return hashlib.sha256("\n".join(linhas).encode("utf-8")).hexdigest()

def detectar_modo(res_e):
    if "multiset_sha256=" in res_e: return "multiset"
    if "ordenada_sha256=" in res_e: return "ordenada"
    if "float=" in res_e: return "float"
    return "int"

def carregar_progresso(arq_saida):
    if not os.path.exists(arq_saida):
        return set(), [], 0, 0.0
    ids = set()
    linhas_ok = []
    acertos = 0
    soma_tempos = 0.0
    try:
        with open(arq_saida, encoding="utf-8") as f:
            leitor = csv.DictReader(f)
            for linha in leitor:
                if not linha.get("id"): continue
                ids.add(str(linha["id"]).strip())
                linhas_ok.append(linha)
                if str(linha.get("acertou","")).strip().lower() == "true":
                    acertos += 1
                try:
                    soma_tempos += float(linha.get("tempo_s","0") or 0)
                except ValueError:
                    pass
    except Exception as e:
        print(f"AVISO: erro ao ler CSV parcial ({e}). Continuando com o que foi possivel ler.")
    return ids, linhas_ok, acertos, soma_tempos

def gravar_linha(f, campos, linha):
    w = csv.DictWriter(f, fieldnames=campos)
    w.writerow(linha)
    f.flush()
    os.fsync(f.fileno())

def barra_progresso(processados, total, acertos, tempo_medio_s, largura=30):
    pct = processados / total if total else 0.0
    preenchido = int(round(largura * pct))
    vazio = largura - preenchido
    barra = "#" * preenchido + "-" * vazio
    restantes = total - processados
    eta_s = restantes * tempo_medio_s
    eta_min = int(eta_s // 60)
    eta_seg = int(eta_s % 60)
    acc = (acertos / processados * 100) if processados else 0.0
    return (
        f"\r[{barra}] {processados}/{total} ({pct*100:5.1f}%) "
        f"acc={acc:5.1f}% "
        f"t_medio={tempo_medio_s:4.1f}s "
        f"ETA={eta_min:02d}:{eta_seg:02d}"
    )

def validar_entrada(arq_entrada, encoding):
    with open(arq_entrada, encoding=encoding) as f:
        header = next(csv.reader(f))
    sep = ";" if header[0].count(";") > 0 or any(";" in h for h in header) else ","
    with open(arq_entrada, encoding=encoding) as f:
        leitor = csv.DictReader(f, delimiter=sep)
        campos = set(leitor.fieldnames or [])
    faltando = CAMPOS_ENTRADA_OBRIGATORIOS - campos
    if faltando:
        print(f"ERRO: CSV de entrada nao tem os campos obrigatorios: {sorted(faltando)}")
        print(f"  Encontrados: {sorted(campos)}")
        return False, sep
    return True, sep

def executar_cenario(cenario, senha=None, fresh=False, entrada=None, saida=None):
    ARQ_ENTRADA = entrada if entrada else ARQ_ENTRADA_PADRAO
    if not os.path.exists(ARQ_ENTRADA):
        print(f"ERRO: arquivo de entrada nao encontrado: {ARQ_ENTRADA}")
        sys.exit(1)

    if saida:
        ARQ_SAIDA = saida
        ARQ_LOG = os.path.splitext(ARQ_SAIDA)[0] + ".log"
    else:
        ARQ_SAIDA = os.path.join(BASE, "..", "RESULTADOS", f"{cenario}.csv")
        ARQ_LOG   = os.path.join(BASE, "..", "RESULTADOS", f"{cenario}.log")

    os.makedirs(os.path.dirname(os.path.abspath(ARQ_SAIDA)), exist_ok=True)

    ENCODING = detectar_encoding(ARQ_ENTRADA)
    ok, SEPARADOR = validar_entrada(ARQ_ENTRADA, ENCODING)
    if not ok:
        sys.exit(1)

    print(f"Cenario:  {cenario}")
    print(f"Entrada:  {ARQ_ENTRADA}")
    print(f"Saida:    {ARQ_SAIDA}")
    print(f"Log:      {ARQ_LOG}")
    print(f"Detectado: encoding={ENCODING}, separador='{SEPARADOR}'\n")

    if fresh and os.path.exists(ARQ_SAIDA):
        os.remove(ARQ_SAIDA)
        print(f"--fresh: CSV anterior removido.\n")

    ids_ja, linhas_ok, acertos, soma_tempos = carregar_progresso(ARQ_SAIDA)
    if ids_ja:
        print(f"Checkpoint: {len(ids_ja)} pares ja processados (retomando).\n")

    if senha is None:
        senha = getpass.getpass("Senha do postgres: ")
    con = _conectar(senha)
    con.set_session(readonly=True, autocommit=False)
    cur = con.cursor()

    with open(ARQ_ENTRADA, encoding=ENCODING) as f:
        leitor = csv.DictReader(f, delimiter=SEPARADOR)
        pares = [linha for linha in leitor]

    pares_pendentes = [p for p in pares if str(p["id"]).strip() not in ids_ja]
    total = len(pares)
    print(f"Pares a processar: {len(pares_pendentes)} de {total}.\n")
    print(f"Sessao PostgreSQL: read-only.\n")

    modo = "a" if ids_ja else "w"
    with open(ARQ_SAIDA, modo, encoding="utf-8", newline="") as f_saida:
        if modo == "w":
            w = csv.DictWriter(f_saida, fieldnames=CAMPOS_CSV)
            w.writeheader()
            f_saida.flush()
            os.fsync(f_saida.fileno())

        inicio_total = time.time()
        processados_nesta_rodada = 0

        with open(ARQ_LOG, "a", encoding="utf-8") as log:
            log.write(f"\n=== Inicio/retomada. Cenario {cenario} ===\n")
            log.write(f"Data: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            log.write(f"Entrada: {ARQ_ENTRADA}\n")
            log.write(f"Saida:   {ARQ_SAIDA}\n")
            log.write(f"Ja processados: {len(ids_ja)}. A processar: {len(pares_pendentes)}.\n\n")

            for linha in pares_pendentes:
                pid   = str(linha.get("id", "")).strip()
                lote  = str(linha.get("lote", "")).strip()
                cat   = str(linha.get("categoria", "")).strip()
                perg  = str(linha.get("pergunta", "")).strip()
                sql_e = str(linha.get("sql_referencia", "")).strip()
                res_e = str(linha.get("resultado_esperado", "")).strip()

                prompt = montar_prompt_zero(perg) if cenario == "zero_shot" else montar_prompt_few(perg)
                resposta, duracao, erro_ollama = chamar_ollama(prompt)

                sql_llm   = None
                resultado = ""
                erro_msg  = ""
                acertou   = False
                status    = ""

                if erro_ollama is not None:
                    status   = "ERRO_LLM"
                    erro_msg = erro_ollama
                elif not resposta or not resposta.strip():
                    status   = "ERRO_LLM"
                    erro_msg = "Resposta vazia"
                else:
                    sql_llm = extrair_sql(resposta)
                    if sql_llm is None:
                        status   = "ERRO_LLM"
                        erro_msg = "Extracao SQL falhou"
                    else:
                        ok, motivo = validar_sql(sql_llm)
                        if not ok:
                            status   = "ERRO_SQL"
                            erro_msg = f"Rejeitado: {motivo}"
                        else:
                            try:
                                cur.execute(sql_llm)
                                rows_l = cur.fetchall()
                                con.rollback()
                            except psycopg2.Error as e:
                                con.rollback()
                                pgcode = getattr(e, "pgcode", None)
                                status   = "ERRO_SQL"
                                erro_msg = f"PG {pgcode}: {e}" if pgcode else str(e)
                            else:
                                try:
                                    cur.execute(sql_e)
                                    rows_g = cur.fetchall()
                                    con.rollback()
                                except Exception as e:
                                    con.rollback()
                                    status   = "ERRO"
                                    erro_msg = f"Gabarito falhou: {e}"
                                else:
                                    try:
                                        modo_cmp = detectar_modo(res_e)
                                        if modo_cmp == "int":
                                            vl = int(rows_l[0][0]); vg = int(rows_g[0][0])
                                            acertou = (vl == vg); resultado = str(vl)
                                        elif modo_cmp == "float":
                                            vl = round(float(rows_l[0][0]), 2)
                                            vg = round(float(rows_g[0][0]), 2)
                                            acertou = (vl == vg)
                                            resultado = f"{vl}"
                                        else:
                                            hl = serializar(rows_l, ordenada=(modo_cmp == "ordenada"))
                                            hg = serializar(rows_g, ordenada=(modo_cmp == "ordenada"))
                                            acertou = (hl == hg)
                                            resultado = f"linhas={len(rows_l)}; hash={hl[:16]}..."
                                        status = "ACERTO" if acertou else "ERRO"
                                    except Exception as e:
                                        status = "ERRO"; erro_msg = f"Comparacao falhou: {e}"

                linha_csv = {
                    "id": pid,
                    "lote": lote,
                    "categoria": cat,
                    "pergunta": perg,
                    "cenario": cenario,
                    "sql_esperado": sql_e,
                    "sql_gerado": (sql_llm if sql_llm else ""),
                    "resultado": resultado,
                    "gabarito": res_e,
                    "acertou": acertou,
                    "status": status,
                    "mensagem/erro": erro_msg,
                    "tempo_s": f"{duracao:.1f}",
                }
                gravar_linha(f_saida, CAMPOS_CSV, linha_csv)
                linhas_ok.append(linha_csv)
                soma_tempos += duracao
                if acertou: acertos += 1
                processados_nesta_rodada += 1

                if status != "ACERTO":
                    log.write(f"--- ID {pid} (status={status}) ---\n")
                    log.write(f"Pergunta: {perg}\n")
                    log.write(f"Resposta: {resposta if resposta else '(vazia)'}\n")
                    log.write(f"SQL extraido: {sql_llm if sql_llm else '(nenhum)'}\n")
                    log.write(f"Esperado: {res_e}\n")
                    log.write(f"Erro: {erro_msg if erro_msg else '(nenhum)'}\n\n")
                    log.flush()
                    os.fsync(log.fileno())

                total_proc = len(ids_ja) + processados_nesta_rodada
                tempo_medio = soma_tempos / total_proc if total_proc else 0
                sys.stdout.write(barra_progresso(total_proc, total, acertos, tempo_medio))
                sys.stdout.flush()

    con.rollback()
    print()

    duracao_total = time.time() - inicio_total
    acc_final = acertos / len(linhas_ok) * 100 if linhas_ok else 0
    print(f"Total no CSV: {len(linhas_ok)}/{total}")
    print(f"Acertos:      {acertos}")
    print(f"Erros:        {len(linhas_ok) - acertos}")
    print(f"Accuracy:     {acc_final:.1f}%")
    print(f"Tempo nesta rodada: {duracao_total:.1f} s")
    print(f"\nCSV: {ARQ_SAIDA}")
    print(f"Log: {ARQ_LOG}")

    con.close()

def main():
    args = sys.argv[1:]
    if "--cenario" not in args:
        print("Uso: python avaliacao_llm.py --cenario {zero_shot|few_shot} [--senha \"...\"] [--fresh] [--entrada X] [--saida Y]")
        return
    i = args.index("--cenario")
    cenario = args[i+1] if i+1 < len(args) else None
    if cenario not in ("zero_shot", "few_shot"):
        print(f"Erro: cenario '{cenario}' invalido.")
        return
    senha = None
    if "--senha" in args:
        j = args.index("--senha")
        if j+1 < len(args):
            senha = args[j+1]
    entrada = None
    if "--entrada" in args:
        k = args.index("--entrada")
        if k+1 < len(args):
            entrada = args[k+1]
        else:
            print("Erro: --entrada requer um caminho.")
            return
    saida = None
    if "--saida" in args:
        m = args.index("--saida")
        if m+1 < len(args):
            saida = args[m+1]
        else:
            print("Erro: --saida requer um caminho.")
            return
    fresh = "--fresh" in args
    executar_cenario(cenario, senha=senha, fresh=fresh, entrada=entrada, saida=saida)

if __name__ == "__main__":
    main()
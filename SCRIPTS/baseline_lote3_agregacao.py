# baseline_lote3_agregacao.py
# Lote 3 (IDs 121-180) do baseline determinístico: categoria agregacao.
# Construido em processo human-in-the-loop LLM-assisted (DeepSeek);
# aluno como curador e validador.
# Fluxo: CSV -> extrai -> monta SQL -> executa -> hash -> CSV (13 colunas unificadas).

import csv, re, os, sys, time, unicodedata, hashlib, getpass
import psycopg2

BASE = os.path.dirname(os.path.abspath(__file__))
ARQ_ENTRADA = os.path.join(BASE, "..", "TESTES", "conjunto_teste_ssp_rs.csv")
ARQ_SAIDA   = os.path.join(BASE, "..", "RESULTADOS", "baseline_lote3.csv")
os.makedirs(os.path.dirname(ARQ_SAIDA), exist_ok=True)
LOTE = "3"
CATEGORIA = "agregacao"
CENARIO = "baseline"

CAMPOS_CSV = ["id", "lote", "categoria", "pergunta", "cenario",
              "sql_esperado", "sql_gerado", "resultado", "gabarito",
              "acertou", "status", "mensagem/erro", "tempo_s"]

def detectar_encoding(caminho):
    for enc in ["utf-8-sig", "utf-8", "cp1252", "latin-1"]:
        try:
            with open(caminho, encoding=enc) as f: f.read(4096)
            return enc
        except UnicodeDecodeError: continue
    return "latin-1"

def detectar_separador(caminho, encoding):
    with open(caminho, encoding=encoding) as f: primeira = f.readline()
    return ";" if primeira.count(";") > primeira.count(",") else ","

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

TIPOS_ESPECIAIS = {
    "ameaca":"AMEACA","ameacas":"AMEACA",
    "estelionato":"ESTELIONATO","estelionatos":"ESTELIONATO",
    "furto":"FURTO","furtos":"FURTO",
    "lesao":"LESAO","lesoes":"LESAO","lesao corporal":"LESAO","lesoes corporais":"LESAO",
    "homicidio":"HOMICIDIO","homicidios":"HOMICIDIO",
}
CHAVES_TIPOS_ESPECIAIS = sorted(TIPOS_ESPECIAIS.keys(), key=len, reverse=True)
TIPOS_EXATOS = {"AMEACA", "ESTELIONATO"}

MUNICIPIOS_ESPECIAIS = {
    "porto alegre":"PORTO ALEGRE","caxias do sul":"CAXIAS DO SUL",
    "canoas":"CANOAS","pelotas":"PELOTAS","santa maria":"SANTA MARIA",
}

CASE_PERIODO = ("CASE WHEN hora_fato >= '00:00:00' AND hora_fato <= '05:59:59' THEN 'madrugada' "
                "WHEN hora_fato >= '06:00:00' AND hora_fato <= '11:59:59' THEN 'manha' "
                "WHEN hora_fato >= '12:00:00' AND hora_fato <= '17:59:59' THEN 'tarde' "
                "ELSE 'noite' END")

EXPRESSOES_CONTAGEM = ["quantas","quantos","qual o numero","qual a contagem",
                       "qual o total","qual a quantidade","me informe o total",
                       "informe a contagem","me diga quantas","preciso da contagem",
                       "distribuicao","como se distribuem","agrupamento","agrupe",
                       "contagem","numero de"]

def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))

def extrair(pergunta, municipios_do_banco, tipos_do_banco):
    p = sem_acento(pergunta.lower())
    r = {"familia":None,"subtipo":None,"filtros":[],"projecao":None,
         "grupo":None,"grupo_alias":None,"N":None}

    m_n = re.search(r"\b(?:os|as|dos|das|top|ranking\s+dos?|liste\s+os?|enumere\s+os?)\s+(\d+)\b", p)
    if not m_n:
        m_n = re.search(r"\b(\d+)\s+(?:mais|primeiros?|meses|municipios?|dias?|periodos?|tipos?)\b", p)
    if m_n:
        r["N"] = int(m_n.group(1))
        r["familia"] = "B"
    else:
        r["familia"] = "A"

    if "ano e mes" in p or ("por ano" in p and "por mes" in p):
        r["grupo"] = "EXTRACT(YEAR FROM data_fato) AS ano, EXTRACT(MONTH FROM data_fato) AS mes"
        r["grupo_alias"] = "ano, mes"
        r["subtipo"] = "A4"
    elif "por mes" in p or ("mes" in p and "meses" in p):
        r["grupo"] = "EXTRACT(MONTH FROM data_fato) AS mes"
        r["grupo_alias"] = "mes"
        r["subtipo"] = "B1" if r["familia"]=="B" else "A1"
    elif "dia da semana" in p or "dias da semana" in p:
        r["grupo"] = "EXTRACT(DOW FROM data_fato) AS dow"
        r["grupo_alias"] = "dow"
        r["subtipo"] = "B3" if r["familia"]=="B" else "A2"
    elif "periodo do dia" in p or "periodo" in p or "periodos" in p:
        r["grupo"] = f"{CASE_PERIODO} AS periodo"
        r["grupo_alias"] = "periodo"
        r["subtipo"] = "B2" if r["familia"]=="B" else "A3"
    elif "tipo" in p or "enquadramento" in p or "tipos" in p:
        r["grupo"] = "tipo_enquadramento"
        r["grupo_alias"] = "tipo_enquadramento"
        r["subtipo"] = "B4" if r["familia"]=="B" else "A5"
    elif "municipio" in p or "municipios" in p:
        r["grupo"] = "municipio_fato"
        r["grupo_alias"] = "municipio_fato"
        r["subtipo"] = "B5" if r["familia"]=="B" else "A6"
    else:
        tipo_implicito = None
        for chave in CHAVES_TIPOS_ESPECIAIS:
            if chave in p:
                tipo_implicito = TIPOS_ESPECIAIS[chave]
                break
        if tipo_implicito:
            r["grupo"] = "tipo_enquadramento"
            r["grupo_alias"] = "tipo_enquadramento"
            r["subtipo"] = "B4" if r["familia"]=="B" else "A5"
        else:
            return r

    if "crime" in p or "crimes" in p:
        r["filtros"].append(("grupo_fato", "CRIMES", "exato"))
    if "contravencao" in p or "contravencoes" in p:
        r["filtros"].append(("grupo_fato", "CONTRAVENCOES", "exato"))

    p_work = p
    tipo_adicionado = False
    for chave in CHAVES_TIPOS_ESPECIAIS:
        if chave in p_work:
            tipo = TIPOS_ESPECIAIS[chave]
            modo = "exato" if tipo in TIPOS_EXATOS else "parcial"
            r["filtros"].append(("tipo_enquadramento", tipo, modo))
            p_work = p_work.replace(chave, "", 1)
            tipo_adicionado = True
            break

    if not tipo_adicionado:
        for chave in sorted(tipos_do_banco.keys(), key=len, reverse=True):
            if re.search(r"\b" + re.escape(chave) + r"\b", p_work):
                r["filtros"].append(("tipo_enquadramento", tipos_do_banco[chave], "parcial"))
                break

    municipio_adicionado = False
    for termo, muni in MUNICIPIOS_ESPECIAIS.items():
        if termo in p:
            r["filtros"].append(("municipio_fato", muni, "exato"))
            municipio_adicionado = True
            break

    if not municipio_adicionado:
        for chave in sorted(municipios_do_banco.keys(), key=len, reverse=True):
            if re.search(r"\b" + re.escape(chave) + r"\b", p):
                r["filtros"].append(("municipio_fato", municipios_do_banco[chave], "exato"))
                break

    m_ano = re.search(r"\b(20\d{2})\b", p)
    if m_ano:
        r["filtros"].append(("ano", int(m_ano.group(1)), "exato"))

    if r["familia"]=="B" and r["N"] is None:
        r["N"] = 10

    return r

def montar_sql(r):
    if r["grupo"] is None:
        return None

    partes = []
    for f in r["filtros"]:
        tag = f[0]
        if   tag=="grupo_fato":  partes.append(f"unaccent(grupo_fato) ILIKE unaccent('{f[1]}')")
        elif tag=="tipo_enquadramento":
            if f[2]=="exato":
                partes.append(f"unaccent(tipo_enquadramento) ILIKE unaccent('{f[1]}')")
            else:
                partes.append(f"unaccent(tipo_enquadramento) ILIKE unaccent('%{f[1]}%')")
        elif tag=="municipio_fato":
            partes.append(f"unaccent(municipio_fato) ILIKE unaccent('{f[1]}')")
        elif tag=="ano":
            partes.append(f"EXTRACT(YEAR FROM data_fato) = {f[1]}")
    where = " AND ".join(partes) if partes else "1=1"

    sub = r["subtipo"]

    if sub=="A1": return f"SELECT {r['grupo']}, COUNT(*) FROM ocorrencia WHERE {where} GROUP BY 1"
    if sub=="A2": return f"SELECT {r['grupo']}, COUNT(*) FROM ocorrencia WHERE {where} GROUP BY 1"
    if sub=="A3": return f"SELECT {r['grupo']}, COUNT(*) FROM ocorrencia WHERE {where} GROUP BY 1"
    if sub=="A4": return f"SELECT {r['grupo']}, COUNT(*) FROM ocorrencia WHERE {where} GROUP BY 1, 2"
    if sub=="A5": return f"SELECT {r['grupo']}, COUNT(*) FROM ocorrencia WHERE {where} GROUP BY tipo_enquadramento"
    if sub=="A6": return f"SELECT {r['grupo']}, COUNT(*) FROM ocorrencia WHERE {where} GROUP BY municipio_fato"

    n = r["N"] or 10
    if sub=="B1": return f"SELECT {r['grupo']}, COUNT(*) AS total FROM ocorrencia WHERE {where} GROUP BY 1 ORDER BY total DESC, mes ASC LIMIT {n}"
    if sub=="B2": return f"SELECT {r['grupo']}, COUNT(*) AS total FROM ocorrencia WHERE {where} GROUP BY 1 ORDER BY total DESC, periodo ASC LIMIT {n}"
    if sub=="B3": return f"SELECT {r['grupo']}, COUNT(*) AS total FROM ocorrencia WHERE {where} GROUP BY 1 ORDER BY total DESC, dow ASC LIMIT {n}"
    if sub=="B4": return f"SELECT {r['grupo']}, COUNT(*) AS total FROM ocorrencia WHERE {where} GROUP BY tipo_enquadramento ORDER BY total DESC, tipo_enquadramento ASC LIMIT {n}"
    if sub=="B5": return f"SELECT {r['grupo']}, COUNT(*) AS total FROM ocorrencia WHERE {where} GROUP BY municipio_fato ORDER BY total DESC, municipio_fato ASC LIMIT {n}"
    return None

def serializar(rows, ordenada):
    linhas = []
    for row in rows:
        vals = ["@@NULL@@" if v is None else str(v) for v in row]
        linhas.append("|".join(vals))
    if not ordenada: linhas.sort()
    return hashlib.sha256("\n".join(linhas).encode("utf-8")).hexdigest()

def carregar_catalogos(cur):
    cur.execute("SELECT DISTINCT municipio_fato FROM ocorrencia")
    municipios = {sem_acento(m[0].lower()): m[0] for m in cur.fetchall()}
    cur.execute("SELECT DISTINCT tipo_enquadramento FROM ocorrencia")
    tipos = {sem_acento(t[0].lower()): t[0] for t in cur.fetchall()}
    cur.execute("SELECT DISTINCT bairro FROM ocorrencia WHERE bairro IS NOT NULL")
    bairros = {sem_acento(b[0].lower()): b[0] for b in cur.fetchall()}
    cur.execute("SELECT DISTINCT local_fato FROM ocorrencia WHERE local_fato IS NOT NULL")
    locais = {sem_acento(l[0].lower()): l[0] for l in cur.fetchall()}
    return municipios, tipos, bairros, locais

def executar_lote(senha=None):
    ENCODING = detectar_encoding(ARQ_ENTRADA)
    SEPARADOR = detectar_separador(ARQ_ENTRADA, ENCODING)
    print(f"Detectado: encoding={ENCODING}, separador='{SEPARADOR}'\n")

    if senha is None:
        senha = getpass.getpass("Senha do postgres: ")
    con = _conectar(senha)
    con.autocommit = True
    cur = con.cursor()

    municipios_do_banco, tipos_do_banco, bairros_do_banco, locais_do_banco = carregar_catalogos(cur)
    print(f"Catalogos carregados: {len(municipios_do_banco)} municipios, "
          f"{len(tipos_do_banco)} tipos, {len(bairros_do_banco)} bairros, "
          f"{len(locais_do_banco)} locais\n")

    with open(ARQ_ENTRADA, encoding=ENCODING) as f:
        leitor = csv.DictReader(f, delimiter=SEPARADOR)
        pares = [linha for linha in leitor if linha["lote"].strip()==LOTE]

    print(f"Lote {LOTE}: {len(pares)} pares carregados.\n")
    inicio = time.time()
    acertos = 0

    with open(ARQ_SAIDA, "w", encoding="utf-8", newline="") as f_saida:
        w = csv.DictWriter(f_saida, fieldnames=CAMPOS_CSV)
        w.writeheader()

        for linha in pares:
            pid   = linha["id"].strip()
            perg  = linha["pergunta"].strip()
            sql_e = linha["sql_referencia"].strip()
            res_e = linha["resultado_esperado"].strip()

            t0 = time.time()
            sql_gerado = ""
            resultado = ""
            acertou = False
            status = ""
            erro_msg = ""

            try:
                params = extrair(perg, municipios_do_banco, tipos_do_banco)
                sql_base = montar_sql(params)
                if sql_base is None:
                    raise ValueError("SQL nao gerado")
                sql_gerado = sql_base

                cur.execute(sql_base); rows_b = cur.fetchall()
                cur.execute(sql_e);    rows_g = cur.fetchall()

                modo = "multiset" if "multiset_sha256=" in res_e else ("ordenada" if "ordenada_sha256=" in res_e else "int")
                if modo == "int":
                    vb = int(rows_b[0][0]); vg = int(rows_g[0][0])
                    acertou = (vb == vg); resultado = str(vb)
                else:
                    hb = serializar(rows_b, ordenada=(modo == "ordenada"))
                    hg = serializar(rows_g, ordenada=(modo == "ordenada"))
                    acertou = (hb == hg); resultado = f"linhas={len(rows_b)}; hash={hb[:16]}..."
                status = "ACERTO" if acertou else "ERRO"
            except Exception as e:
                status = "ERRO_EXTRACAO"
                erro_msg = str(e)

            duracao = time.time() - t0

            linha_csv = {
                "id": pid,
                "lote": LOTE,
                "categoria": CATEGORIA,
                "pergunta": perg,
                "cenario": CENARIO,
                "sql_esperado": sql_e,
                "sql_gerado": sql_gerado,
                "resultado": resultado,
                "gabarito": res_e,
                "acertou": acertou,
                "status": status,
                "mensagem/erro": erro_msg,
                "tempo_s": f"{duracao:.1f}",
            }
            w.writerow(linha_csv)
            if acertou: acertos += 1

    duracao_total = time.time() - inicio
    print(f"Total:    {len(pares)}")
    print(f"Acertos:  {acertos}")
    print(f"Erros:    {len(pares) - acertos}")
    print(f"Accuracy: {acertos/len(pares)*100:.1f}%")
    print(f"Tempo:    {duracao_total:.1f} segundos")
    print(f"\nCSV gerado: {ARQ_SAIDA}")

    con.close()

def main():
    senha = None
    if "--senha" in sys.argv:
        i = sys.argv.index("--senha")
        if i + 1 < len(sys.argv):
            senha = sys.argv[i + 1]
        else:
            print("Erro: --senha requer um valor.")
            return
    executar_lote(senha=senha)

if __name__ == "__main__":
    main()
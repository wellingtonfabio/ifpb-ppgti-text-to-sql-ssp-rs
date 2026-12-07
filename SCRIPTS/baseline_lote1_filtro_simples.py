# baseline_lote1_filtro_simples.py
# Lote 1 (IDs 1-60) do baseline determinístico: categoria filtro_simples.
# Construido em processo human-in-the-loop LLM-assisted (DeepSeek);
# aluno como curador e validador.
# Fluxo: CSV -> extrai -> monta SQL -> executa -> hash -> CSV (13 colunas unificadas).

import csv, re, os, sys, time, unicodedata, hashlib, getpass
import psycopg2

BASE = os.path.dirname(os.path.abspath(__file__))
ARQ_ENTRADA = os.path.join(BASE, "..", "TESTES", "conjunto_teste_ssp_rs.csv")
ARQ_SAIDA   = os.path.join(BASE, "..", "RESULTADOS", "baseline_lote1.csv")
os.makedirs(os.path.dirname(ARQ_SAIDA), exist_ok=True)
LOTE = "1"
CATEGORIA = "filtro_simples"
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

MUNICIPIOS_HARDCODED = {
    "boa vista do burica": "BOA VISTA DO BURICA",
    "caxias do sul":       "CAXIAS DO SUL",
    "porto alegre":        "PORTO ALEGRE",
    "santa maria":         "SANTA MARIA",
    "canoas":              "CANOAS",
    "pelotas":             "PELOTAS",
}

TIPOS_ESPECIAIS = {
    "outros crimes":       ("tipo_enquadramento", "OUTROS CRIMES", "exato"),
    "lesoes corporais":    ("tipo_enquadramento", "LESAO", "parcial"),
    "lesao corporal":      ("tipo_enquadramento", "LESAO CORPORAL", "exato"),
    "estelionatos":        ("tipo_enquadramento", "ESTELIONATO", "exato"),
    "estelionato":         ("tipo_enquadramento", "ESTELIONATO", "exato"),
    "homicidios":          ("tipo_enquadramento", "HOMICIDIO", "parcial"),
    "homicidio":           ("tipo_enquadramento", "HOMICIDIO", "parcial"),
    "ameacas":             ("tipo_enquadramento", "AMEACA", "exato"),
    "ameaca":              ("tipo_enquadramento", "AMEACA", "exato"),
    "furtos":              ("tipo_enquadramento", "FURTO", "parcial"),
    "furto":               ("tipo_enquadramento", "FURTO", "parcial"),
    "roubos":              ("tipo_enquadramento", "ROUBO", "parcial"),
    "roubo":               ("tipo_enquadramento", "ROUBO", "parcial"),
    "lesoes":              ("tipo_enquadramento", "LESAO", "parcial"),
    "lesao":               ("tipo_enquadramento", "LESAO", "parcial"),
    "injuria":             ("tipo_enquadramento", "INJURIA", "parcial"),
    "trafico":             ("tipo_enquadramento", "TRAFICO", "parcial"),
}

GRUPOS_DICT = {
    "contravencoes":  ("grupo_fato", "CONTRAVENCOES", "exato"),
    "contravencao":   ("grupo_fato", "CONTRAVENCOES", "exato"),
    "crimes":         ("grupo_fato", "CRIMES", "exato"),
    "crime":          ("grupo_fato", "CRIMES", "exato"),
}

EXPRESSOES_CONTAGEM = ["quantas", "quantos", "qual o numero", "qual a contagem",
                       "qual o total", "qual a quantidade", "qual o volume",
                       "me informe o total", "informe a contagem",
                       "relate a quantidade", "detalhe quantas", "me diga quantas",
                       "preciso da contagem", "preciso do numero",
                       "saber o numero", "saber quantos"]

def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))

def extrair(pergunta, municipios_do_banco, tipos_do_banco):
    p = sem_acento(pergunta.lower())
    r = {"familia": None, "subtipo": None, "filtros": [], "projecao": None,
         "projecao_override": None}

    if "mais recente" in p:
        r["subtipo"] = "C1"
    elif "mais antiga" in p:
        r["subtipo"] = "C2"
    elif "em ordem alfabetica" in p and "municipios" in p:
        r["subtipo"] = "C4"
    elif "mais vitimas" in p:
        r["subtipo"] = "C3"
    elif "primeiras" in p or "primeiros" in p:
        r["subtipo"] = "C2"

    if r["subtipo"]:
        r["familia"] = "C"
    elif any(c in p for c in EXPRESSOES_CONTAGEM):
        r["familia"] = "A"
    else:
        r["familia"] = "B"

    if r["familia"] == "B":
        if "todas as ocorrencias" in p:
            r["subtipo"] = "B2"; r["projecao"] = "todas"
        elif "quais bairros" in p or "liste os bairros" in p:
            r["subtipo"] = "B1"; r["projecao"] = "bairro"
        elif "quais municipios" in p or "em quais municipios" in p:
            r["subtipo"] = "B1"; r["projecao"] = "municipio_fato"
        else:
            r["subtipo"] = "B1"; r["projecao"] = "tipo_enquadramento"

    if "furtos simples" in p and "qualificados" in p:
        r["filtros"] = [("tipo_enquadramento", ["FURTO SIMPLES","FURTO QUALIFICADO"], "any")]
    elif "lesoes corporais simples" in p and "graves" in p:
        r["filtros"] = [("tipo_enquadramento", ["LESAO CORPORAL","LESAO CORPORAL GRAVE"], "any")]
    elif "porto alegre ou caxias do sul" in p:
        r["filtros"] = [("municipio_fato", ["PORTO ALEGRE","CAXIAS DO SUL"], "any")]
    elif "canoas ou pelotas" in p:
        r["filtros"] = [("municipio_fato", ["CANOAS","PELOTAS"], "any")]
    else:
        m = re.search(r'com\s+"?([^"\s][^"]*?)"?\s+no\s+nome', p)
        if m:
            r["filtros"].append(("municipio_fato", m.group(1).upper().strip(), "parcial"))
            r["projecao_override"] = "municipio_fato"

        p_work = p

        dict_especiais = {}
        for k, v in MUNICIPIOS_HARDCODED.items():
            dict_especiais[k] = ("municipio_fato", v, "exato")
        for k, v in TIPOS_ESPECIAIS.items():
            dict_especiais[k] = v
        for k, v in GRUPOS_DICT.items():
            dict_especiais[k] = v
        chaves_especiais = sorted(dict_especiais.keys(), key=len, reverse=True)

        for chave in chaves_especiais:
            if chave in p_work:
                col, val, modo = dict_especiais[chave]
                if val == "ESTELIONATO" and "tipos de" in p:
                    modo = "parcial"
                if val == "LESAO CORPORAL" and r["familia"] == "B":
                    val = "LESAO"; modo = "parcial"
                r["filtros"].append((col, val, modo))
                p_work = p_work.replace(chave, "", 1)

        dict_banco = {}
        for k, v in municipios_do_banco.items():
            dict_banco[k] = ("municipio_fato", v, "exato")
        for k, v in tipos_do_banco.items():
            dict_banco[k] = ("tipo_enquadramento", v, "exato")
        chaves_banco = sorted(dict_banco.keys(), key=len, reverse=True)

        for chave in chaves_banco:
            if re.search(r"\b" + re.escape(chave) + r"\b", p_work):
                col, val, modo = dict_banco[chave]
                r["filtros"].append((col, val, modo))
                p_work = p_work.replace(chave, "", 1)

    if r["familia"] == "C":
        cols_f = [c for c, _, _ in r["filtros"]]
        if r["projecao_override"]:
            r["projecao"] = f"sequencia, data_fato, {r['projecao_override']}"
        elif "mais vitimas" in p:
            r["projecao"] = "sequencia, data_fato, tipo_enquadramento, qtd_vitimas"
        elif "grupo_fato" in cols_f or "municipio_fato" in cols_f:
            r["projecao"] = "sequencia, data_fato, tipo_enquadramento"
        else:
            r["projecao"] = "sequencia, data_fato, municipio_fato"

    if "com vitimas" in p and "mais vitimas" not in p:
        r["filtros"].append(("qtd_vitimas", None, "positivo"))

    return r

def montar_sql(r):
    sub = r["subtipo"]
    if sub == "C4":
        return "SELECT municipio_fato FROM (SELECT DISTINCT municipio_fato FROM ocorrencia) sub ORDER BY unaccent(municipio_fato) ASC LIMIT 10"

    partes = []
    for col, val, modo in r["filtros"]:
        if modo == "any":
            arr = ", ".join(f"unaccent('{v}')" for v in val)
            partes.append(f"unaccent({col}) ILIKE ANY (ARRAY[{arr}])")
        elif modo == "parcial":
            partes.append(f"unaccent({col}) ILIKE unaccent('%{val}%')")
        elif modo == "positivo":
            partes.append(f"{col} > 0")
        else:
            partes.append(f"unaccent({col}) ILIKE unaccent('{val}')")

    if not partes:
        return None
    where = " AND ".join(partes)

    if r["familia"] == "A":
        return f"SELECT COUNT(*) FROM ocorrencia WHERE {where}"
    if sub == "B1":
        return f"SELECT DISTINCT {r['projecao']} FROM ocorrencia WHERE {where} ORDER BY 1"
    if sub == "B2":
        cols = "sequencia, data_fato, hora_fato, grupo_fato, tipo_enquadramento, tipo_fato, municipio_fato, local_fato, bairro, qtd_vitimas"
        return f"SELECT {cols} FROM ocorrencia WHERE {where}"
    if sub == "C1":
        return f"SELECT {r['projecao']} FROM ocorrencia WHERE {where} ORDER BY data_fato DESC, sequencia DESC LIMIT 10"
    if sub == "C2":
        return f"SELECT {r['projecao']} FROM ocorrencia WHERE {where} ORDER BY data_fato ASC, sequencia ASC LIMIT 10"
    if sub == "C3":
        return f"SELECT {r['projecao']} FROM ocorrencia WHERE {where} ORDER BY qtd_vitimas DESC, sequencia ASC LIMIT 10"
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
        pares = [linha for linha in leitor if linha["lote"].strip() == LOTE]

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
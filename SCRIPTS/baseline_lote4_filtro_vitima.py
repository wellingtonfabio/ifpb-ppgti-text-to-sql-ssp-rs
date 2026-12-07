# baseline_lote4_filtro_vitima.py
# Lote 4 (IDs 181-240) do baseline determinístico: categoria filtro_vitima.
# Construido em processo human-in-the-loop LLM-assisted (DeepSeek);
# aluno como curador e validador.
# Fluxo: CSV -> extrai -> monta SQL -> executa -> hash -> CSV (13 colunas unificadas).

import csv, re, os, sys, time, unicodedata, hashlib, getpass
import psycopg2

BASE = os.path.dirname(os.path.abspath(__file__))
ARQ_ENTRADA = os.path.join(BASE, "..", "TESTES", "conjunto_teste_ssp_rs.csv")
ARQ_SAIDA   = os.path.join(BASE, "..", "RESULTADOS", "baseline_lote4.csv")
os.makedirs(os.path.dirname(ARQ_SAIDA), exist_ok=True)
LOTE = "4"
CATEGORIA = "filtro_vitima"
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

# ---- Conexao ao PostgreSQL (com tratamento de erro de senha) ----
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

MUNICIPIOS_ESPECIAIS = {
    "boa vista do burica":"BOA VISTA DO BURICA",
    "caxias do sul":"CAXIAS DO SUL",
    "porto alegre":"PORTO ALEGRE",
    "santa maria":"SANTA MARIA",
    "canoas":"CANOAS",
    "pelotas":"PELOTAS",
    "gravatai":"GRAVATAI",
    "viamao":"VIAMAO",
    "novo hamburgo":"NOVO HAMBURGO",
    "sao leopoldo":"SAO LEOPOLDO",
    "rio grande":"RIO GRANDE",
}

SEXO_DICT = {
    "feminino":"Feminino","feminina":"Feminino",
    "mulher":"Feminino","mulheres":"Feminino",
    "femininos":"Feminino","femininas":"Feminino",
    "masculino":"Masculino","masculina":"Masculino",
    "homem":"Masculino","homens":"Masculino",
    "masculinos":"Masculino","masculinas":"Masculino",
}
COR_DICT = {
    "branca":"Branca","branco":"Branca","brancas":"Branca","brancos":"Branca",
    "preta":"Preta","preto":"Preta","pretas":"Preta","pretos":"Preta",
    "parda":"Parda","pardo":"Parda","pardas":"Parda","pardos":"Parda",
    "amarela":"Amarela","amarelo":"Amarela","amarelas":"Amarela","amarelos":"Amarela",
    "indigena":"Indígena","indigenas":"Indígena",
    "sem informacao":"Sem informação",
}

CASE_FAIXA = ("CASE WHEN v.idade IS NULL THEN 'sem_idade' "
              "WHEN v.idade <= 17 THEN '0-17' "
              "WHEN v.idade BETWEEN 18 AND 29 THEN '18-29' "
              "WHEN v.idade BETWEEN 30 AND 59 THEN '30-59' "
              "ELSE '60+' END")

JOIN_FIXO = ("FROM vitima v JOIN ocorrencia o "
             "ON v.ano_ocorrencia = o.ano_ocorrencia "
             "AND v.sequencia_ocorrencia = o.sequencia")

PROJ_A = "v.ano_ocorrencia, v.sequencia_ocorrencia, v.slot, v.idade, v.sexo, v.cor, o.municipio_fato"

EXPRESSOES_AGREGACAO = ["quantas","quantos","qual o numero","qual a contagem",
                        "qual o quantitativo","qual a quantidade","qual o total",
                        "como se distribuem","enumere a quantidade","relacione a contagem",
                        "detalhe a contagem","informe a quantidade","mostre a distribuicao",
                        "distribuicao","quantidade"]

def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))

def extrair(pergunta, municipios_do_banco):
    p = sem_acento(pergunta.lower())
    r = {"familia":None,"subtipo":None,"filtros":[],"grupo":None,"N":None}

    m_n = re.search(r"\b(?:os|as|dos|das|top|ranking\s+dos?|liste\s+os?)\s+(\d+)\b", p)
    if not m_n:
        m_n = re.search(r"\b(\d+)\s+(?:mais|primeiros?|bairros?|municipios?|tipos?)\b", p)
    if m_n:
        r["N"] = int(m_n.group(1))
        r["familia"] = "C"
    elif any(c in p for c in EXPRESSOES_AGREGACAO):
        r["familia"] = "B"
    else:
        r["familia"] = "A"

    if r["familia"] in ("B","C"):
        if "por municipio" in p or "por cidade" in p or "municipio" in p:
            r["grupo"] = "o.municipio_fato";  r["subtipo"] = "B1" if r["familia"]=="B" else "C1"
        elif "tipo de crime" in p or "tipo de ocorrencia" in p or "por enquadramento" in p or "tipo" in p:
            r["grupo"] = "o.tipo_enquadramento"; r["subtipo"] = "B2" if r["familia"]=="B" else "C2"
        elif "por ano" in p:
            r["grupo"] = "o.ano_ocorrencia"; r["subtipo"] = "B3"
        elif "faixa etaria" in p:
            r["grupo"] = f"{CASE_FAIXA} AS faixa"; r["subtipo"] = "B4"
        elif "por bairro" in p or "bairro" in p:
            r["grupo"] = "o.bairro"; r["subtipo"] = "C3"
        else:
            return r

    for termo, val in SEXO_DICT.items():
        if re.search(r"\b"+termo+r"\b", p):
            r["filtros"].append(("v.sexo", "exato", val)); break
    for termo, val in sorted(COR_DICT.items(), key=lambda kv: -len(kv[0])):
        if termo in p:
            r["filtros"].append(("v.cor", "exato", val)); break
    if not any(f[0]=="v.idade" for f in r["filtros"]):
        m = re.search(r"idade\s+entre\s+(\d+)\s+e\s+(\d+)", p)
        if m:
            x, y = int(m.group(1)), int(m.group(2))
            if x == 0:
                r["filtros"].append(("v.idade","<=",str(y)))
            else:
                r["filtros"].append(("v.idade","between",f"{x} AND {y}"))
        else:
            m = re.search(r"(\d+)\s+anos?\s+ou\s+mais", p) or \
                re.search(r"maiores\s+de\s+(\d+)", p) or \
                re.search(r"a\s+partir\s+de\s+(\d+)\s+anos?", p)
            if m:
                r["filtros"].append(("v.idade",">=",m.group(1)))
            else:
                m = re.search(r"menores\s+de\s+(\d+)", p) or \
                    re.search(r"ate\s+(\d+)\s+anos?", p) or \
                    re.search(r"(\d+)\s+anos?\s+ou\s+menos", p)
                if m:
                    r["filtros"].append(("v.idade","<=",m.group(1)))
                else:
                    m = re.search(r"com\s+(\d+)\s+anos", p) or re.search(r"idade\s+(\d+)\b", p)
                    if m:
                        r["filtros"].append(("v.idade","=",m.group(1)))
        if "menores de idade" in p and not any(f[0]=="v.idade" for f in r["filtros"]):
            r["filtros"].append(("v.idade","<=","17"))
        if ("idosos" in p or "idosas" in p) and not any(f[0]=="v.idade" for f in r["filtros"]):
            r["filtros"].append(("v.idade",">=","60"))

    municipio_adicionado = False
    for termo, muni in MUNICIPIOS_ESPECIAIS.items():
        if termo in p:
            r["filtros"].append(("o.municipio_fato", "exato", muni))
            municipio_adicionado = True
            break
    if not municipio_adicionado:
        for chave in sorted(municipios_do_banco.keys(), key=len, reverse=True):
            if re.search(r"\b" + re.escape(chave) + r"\b", p):
                r["filtros"].append(("o.municipio_fato", "exato", municipios_do_banco[chave]))
                break

    meses_num = {"janeiro":1,"fevereiro":2,"marco":3,"abril":4,"maio":5,"junho":6,
                 "julho":7,"agosto":8,"setembro":9,"outubro":10,"novembro":11,"dezembro":12}
    m_mes_ano = re.search(r"em\s+(\w+)\s+de\s+(\d{4})", p)
    if m_mes_ano and m_mes_ano.group(1) in meses_num:
        r["filtros"].append(("o.ano_ocorrencia","=",m_mes_ano.group(2)))
        r["filtros"].append(("mes_num","=",str(meses_num[m_mes_ano.group(1)])))
    else:
        m_ano = re.search(r"\b(20\d{2})\b", p)
        if m_ano:
            r["filtros"].append(("o.ano_ocorrencia","=",m_ano.group(1)))
    if "crime" in p or "crimes" in p:
        r["filtros"].append(("o.grupo_fato","exato","CRIMES"))

    if r["familia"]=="C" and r["N"] is None:
        r["N"] = 10

    return r

def montar_sql(r):
    partes = []
    for f in r["filtros"]:
        col, modo, val = f
        if col == "mes_num":
            partes.append(f"EXTRACT(MONTH FROM o.data_fato) = {val}")
        elif modo == "between":
            partes.append(f"{col} BETWEEN {val}")
        elif modo in (">=", "<=", "=", ">", "<"):
            partes.append(f"{col} {modo} {val}")
        elif modo == "exato":
            partes.append(f"unaccent({col}) ILIKE unaccent('{val}')")
    where = " AND ".join(partes) if partes else "1=1"

    if r["familia"] == "A":
        return f"SELECT {PROJ_A} {JOIN_FIXO} WHERE {where}"
    if r["grupo"] is None:
        return None

    sub = r["subtipo"]
    if sub == "B1": return f"SELECT {r['grupo']}, COUNT(*) {JOIN_FIXO} WHERE {where} GROUP BY o.municipio_fato"
    if sub == "B2": return f"SELECT {r['grupo']}, COUNT(*) {JOIN_FIXO} WHERE {where} GROUP BY o.tipo_enquadramento"
    if sub == "B3": return f"SELECT {r['grupo']}, COUNT(*) {JOIN_FIXO} WHERE {where} GROUP BY o.ano_ocorrencia"
    if sub == "B4": return f"SELECT {r['grupo']}, COUNT(*) {JOIN_FIXO} WHERE {where} GROUP BY faixa"

    n = r["N"] or 10
    if sub == "C1": return f"SELECT {r['grupo']}, COUNT(*) AS total {JOIN_FIXO} WHERE {where} GROUP BY o.municipio_fato ORDER BY total DESC, o.municipio_fato ASC LIMIT {n}"
    if sub == "C2": return f"SELECT {r['grupo']}, COUNT(*) AS total {JOIN_FIXO} WHERE {where} GROUP BY o.tipo_enquadramento ORDER BY total DESC, o.tipo_enquadramento ASC LIMIT {n}"
    if sub == "C3": return f"SELECT {r['grupo']}, COUNT(*) AS total {JOIN_FIXO} WHERE {where} AND o.bairro IS NOT NULL GROUP BY o.bairro ORDER BY total DESC, o.bairro ASC LIMIT {n}"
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
                params = extrair(perg, municipios_do_banco)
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
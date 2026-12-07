# baseline_lote5_filtro_bairro.py
# Lote 5 (IDs 241-300) do baseline determinístico: categoria filtro_bairro.
# Construido em processo human-in-the-loop LLM-assisted (DeepSeek);
# aluno como curador e validador.
# Fluxo: CSV -> extrai -> monta SQL -> executa -> hash -> CSV (13 colunas unificadas).

import csv, re, os, sys, time, unicodedata, hashlib, getpass
import psycopg2

BASE = os.path.dirname(os.path.abspath(__file__))
ARQ_ENTRADA = os.path.join(BASE, "..", "TESTES", "conjunto_teste_ssp_rs.csv")
ARQ_SAIDA   = os.path.join(BASE, "..", "RESULTADOS", "baseline_lote5.csv")
os.makedirs(os.path.dirname(ARQ_SAIDA), exist_ok=True)
LOTE = "5"
CATEGORIA = "filtro_bairro"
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

# ---- Municipios especiais (12 entradas) ----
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
    "passo fundo":"PASSO FUNDO",
}

# ---- Bairros especiais (19 entradas) ----
BAIRROS_ESPECIAIS = {
    "centro historico":"Centro Histórico",
    "petropolis":"Petrópolis",
    "menino deus":"Menino Deus",
    "restinga":"Restinga",
    "sarandi":"Sarandi",
    "partenon":"Partenon",
    "niteroi":"Niterói",
    "aguas claras":"Águas Claras",
    "cristal":"Cristal",
    "cavalhada":"Cavalhada",
    "bom jesus":"Bom Jesus",
    "gloria":"Glória",
    "hipica":"Hípica",
    "teresopolis":"Teresópolis",
    "camaqua":"Camaquã",
    "humaita":"Humaitá",
    "santo antonio":"Santo Antônio",
    "belem novo":"Belém Novo",
    "moinhos de vento":"Moinhos de Vento",
}
CHAVES_BAIRRO_ESPECIAIS = sorted(BAIRROS_ESPECIAIS.keys(), key=len, reverse=True)

# ---- Tipos especiais (para C4) ----
TIPOS_ESPECIAIS = {
    "furto":"%FURTO%","furtos":"%FURTO%",
    "ameaca":"AMEACA","ameacas":"AMEACA",
    "homicidio":"%HOMICIDIO%","homicidios":"%HOMICIDIO%",
    "lesao":"%LESAO%","lesoes":"%LESAO%","lesao corporal":"%LESAO%","lesoes corporais":"%LESAO%",
}
CHAVES_TIPOS_ESPECIAIS = sorted(TIPOS_ESPECIAIS.keys(), key=len, reverse=True)
TIPOS_EXATOS = {"AMEACA"}

EXPRESSOES_CONTAGEM = ["quantas","quantos","qual o numero","qual a contagem",
                       "qual o quantitativo","qual a quantidade","qual o total",
                       "me informe o total","informe a contagem","me diga o total",
                       "preciso da contagem","quero saber quantas","relate a quantidade",
                       "detalhe quantas","volume","contagem","total",
                       "apresente o numero","apresente o total","numero de ocorrencias"]

def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))

# ---- Deteccao de padrao LIKE em B3 ----
def detectar_like(p):
    m = re.search(r"come[cç]and[oa]?\s+com\s+([\w\s]+?)(?:\s+de|\s+em|\s+no|\s+na|\s*$|\?)", p)
    if not m:
        m = re.search(r"come[cç]am?\s+com\s+([\w\s]+?)(?:\s+de|\s+em|\s+no|\s+na|\s*$|\?)", p)
    if m:
        return ("{}%", m.group(1).strip())
    m = re.search(r"terminam?\s+com\s+([\w\s]+?)(?:\s+de|\s+em|\s+no|\s+na|\s*$|\?)", p)
    if m:
        return ("%{}", m.group(1).strip())
    m = re.search(r"(?:com|t[eê]m|cont[eê]m|apresentam)\s+([\w\s]+?)\s+no\s+(?:nome|bairro)", p)
    if m:
        return ("%{}%", m.group(1).strip())
    m = re.search(r"aparece\s+([\w\s]+?)(?:\s*$|\?)", p)
    if m:
        return ("%{}%", m.group(1).strip())
    m = re.search(r"que\s+(?:t[eê]m|cont[eê]m)\s+([\w\s]+?)(?:\s+no\s+nome|\s*$|\?)", p)
    if m:
        return ("%{}%", m.group(1).strip())
    return (None, None)

# ---- Traducao: extracao de parametros a partir da pergunta ----
def extrair(pergunta, municipios_do_banco, bairros_do_banco, tipos_do_banco):
    p = sem_acento(pergunta.lower())
    r = {"familia":None,"subtipo":None,"filtros":[],"grupo":None,"N":None,
         "padrao_like":None}

    # ---- Bloco I: roteamento por familia ----
    m_n = re.search(r"\b(?:os|as|dos|das|top|ranking\s+dos?|liste\s+os?)\s+(\d+)\b", p)
    if not m_n:
        m_n = re.search(r"\b(\d+)\s+(?:mais|primeiros?|bairros?|municipios?|tipos?|crimes?)\b", p)
    if m_n:
        r["N"] = int(m_n.group(1))
        r["familia"] = "C"
    elif any(c in p for c in EXPRESSOES_CONTAGEM):
        r["familia"] = "A"
    else:
        r["familia"] = "B"

    # ---- Bloco II: reconhecimento do GROUP BY ----
    if r["familia"] in ("B","C"):
        tem_tipo_explicito = ("tipo" in p or "tipos de crime" in p
                              or "tipos de ocorrencia" in p)
        tem_crimes_em_C = (r["familia"] == "C"
                           and ("crimes" in p or "ocorrencias" in p)
                           and "bairros" not in p)
        if tem_tipo_explicito or tem_crimes_em_C:
            r["grupo"] = "tipo_enquadramento"
        else:
            r["grupo"] = "bairro"

    # ---- Bloco III: subpadrao dentro de B ----
    if r["familia"] == "B":
        if r["grupo"] == "tipo_enquadramento":
            if "crime" in p or "crimes" in p:
                r["subtipo"] = "B1"
            else:
                r["subtipo"] = "B2"
        else:
            r["subtipo"] = "B3"

    # ---- Bloco VI: subpadrao dentro de C ----
    if r["familia"] == "C":
        if r["grupo"] == "bairro":
            tem_tipo = False
            for chave in CHAVES_TIPOS_ESPECIAIS:
                if chave in p:
                    tem_tipo = True
                    break
            r["subtipo"] = "C4" if tem_tipo else "C1"
        else:
            if "crime" in p or "crimes" in p:
                r["subtipo"] = "C2"
            else:
                r["subtipo"] = "C3"

    # ---- Bloco IV: deteccao do padrao LIKE em B3 ----
    p_trabalho = p
    if r["subtipo"] == "B3":
        padrao_tpl, termo = detectar_like(p)
        if termo is not None:
            termo_canonico = BAIRROS_ESPECIAIS.get(termo, termo)
            r["padrao_like"] = padrao_tpl.format(termo_canonico)
            p_trabalho = p.replace(termo, "", 1)

    # ---- Bloco V: filtros ----
    if r["familia"] == "A" or r["subtipo"] in ("B1","B2","C2","C3"):
        bairro_adicionado = False
        for chave in CHAVES_BAIRRO_ESPECIAIS:
            if chave in p_trabalho:
                r["filtros"].append(("bairro", "exato", BAIRROS_ESPECIAIS[chave]))
                p_trabalho = p_trabalho.replace(chave, "", 1)
                bairro_adicionado = True
                break
        if not bairro_adicionado:
            for chave in sorted(bairros_do_banco.keys(), key=len, reverse=True):
                if re.search(r"\b" + re.escape(chave) + r"\b", p_trabalho):
                    r["filtros"].append(("bairro", "exato", bairros_do_banco[chave]))
                    break

    municipio_adicionado = False
    for termo, muni in MUNICIPIOS_ESPECIAIS.items():
        if termo in p_trabalho:
            r["filtros"].append(("municipio_fato", "exato", muni))
            municipio_adicionado = True
            break
    if not municipio_adicionado:
        for chave in sorted(municipios_do_banco.keys(), key=len, reverse=True):
            if re.search(r"\b" + re.escape(chave) + r"\b", p_trabalho):
                r["filtros"].append(("municipio_fato", "exato", municipios_do_banco[chave]))
                break

    if "crime" in p or "crimes" in p:
        r["filtros"].append(("grupo_fato", "exato", "CRIMES"))

    if r["subtipo"] == "C4":
        tipo_adicionado = False
        for chave in CHAVES_TIPOS_ESPECIAIS:
            if chave in p_trabalho:
                valor = TIPOS_ESPECIAIS[chave]
                modo = "exato" if valor in TIPOS_EXATOS else "parcial"
                r["filtros"].append(("tipo_enquadramento", modo, valor))
                tipo_adicionado = True
                break
        if not tipo_adicionado:
            for chave in sorted(tipos_do_banco.keys(), key=len, reverse=True):
                if re.search(r"\b" + re.escape(chave) + r"\b", p_trabalho):
                    r["filtros"].append(("tipo_enquadramento", "parcial", tipos_do_banco[chave]))
                    break

    if r["familia"] == "C" and r["N"] is None:
        r["N"] = 10

    return r

# ---- Montagem do SQL ----
def montar_sql(r):
    partes = []
    for col, modo, val in r["filtros"]:
        if modo == "exato" or modo == "parcial":
            partes.append(f"unaccent({col}) ILIKE unaccent('{val}')")
    if r["padrao_like"]:
        partes.append(f"unaccent(bairro) ILIKE unaccent('{r['padrao_like']}')")

    sub = r["subtipo"]

    if sub is None and r["familia"] == "A":
        where = " AND ".join(partes) if partes else "1=1"
        return f"SELECT COUNT(*) FROM ocorrencia WHERE {where}"

    if sub == "B1":
        where = " AND ".join(partes)
        return (f"SELECT DISTINCT tipo_enquadramento FROM ocorrencia "
                f"WHERE {where} AND tipo_enquadramento IS NOT NULL ORDER BY 1")
    if sub == "B2":
        where = " AND ".join(partes)
        return (f"SELECT DISTINCT tipo_enquadramento FROM ocorrencia "
                f"WHERE {where} AND tipo_enquadramento IS NOT NULL ORDER BY 1")
    if sub == "B3":
        if r["padrao_like"] is None:
            return None
        where = " AND ".join(partes) if partes else "1=1"
        return (f"SELECT DISTINCT bairro FROM ocorrencia "
                f"WHERE {where} AND bairro IS NOT NULL ORDER BY 1")

    n = r["N"] or 10
    if sub == "C1":
        where = " AND ".join(partes) if partes else "1=1"
        return (f"SELECT bairro, COUNT(*) AS total FROM ocorrencia "
                f"WHERE {where} AND bairro IS NOT NULL "
                f"GROUP BY bairro ORDER BY total DESC, bairro ASC LIMIT {n}")
    if sub == "C2":
        where = " AND ".join(partes)
        return (f"SELECT tipo_enquadramento, COUNT(*) AS total FROM ocorrencia "
                f"WHERE {where} AND tipo_enquadramento IS NOT NULL "
                f"GROUP BY tipo_enquadramento "
                f"ORDER BY total DESC, tipo_enquadramento ASC LIMIT {n}")
    if sub == "C3":
        where = " AND ".join(partes)
        return (f"SELECT tipo_enquadramento, COUNT(*) AS total FROM ocorrencia "
                f"WHERE {where} AND tipo_enquadramento IS NOT NULL "
                f"GROUP BY tipo_enquadramento "
                f"ORDER BY total DESC, tipo_enquadramento ASC LIMIT {n}")
    if sub == "C4":
        where = " AND ".join(partes)
        return (f"SELECT bairro, COUNT(*) AS total FROM ocorrencia "
                f"WHERE {where} AND bairro IS NOT NULL "
                f"GROUP BY bairro ORDER BY total DESC, bairro ASC LIMIT {n}")

    return None

# ---- Serializacao canonica para comparacao ----
def serializar(rows, ordenada):
    linhas = []
    for row in rows:
        vals = ["@@NULL@@" if v is None else str(v) for v in row]
        linhas.append("|".join(vals))
    if not ordenada: linhas.sort()
    return hashlib.sha256("\n".join(linhas).encode("utf-8")).hexdigest()

# ---- Carregamento de catalogos via banco ----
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

# ---- Execucao do lote ----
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
                params = extrair(perg, municipios_do_banco, bairros_do_banco, tipos_do_banco)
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
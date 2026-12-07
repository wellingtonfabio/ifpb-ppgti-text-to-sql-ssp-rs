# baseline_lote2_filtro_temporal.py
# Lote 2 (IDs 61-120) do baseline determinístico: categoria filtro_temporal.
# Construido em processo human-in-the-loop LLM-assisted (DeepSeek);
# aluno como curador e validador.
# Fluxo: CSV -> extrai -> monta SQL -> executa -> hash -> CSV (13 colunas unificadas).

import csv, re, os, sys, time, unicodedata, hashlib, getpass
import psycopg2

BASE = os.path.dirname(os.path.abspath(__file__))
ARQ_ENTRADA = os.path.join(BASE, "..", "TESTES", "conjunto_teste_ssp_rs.csv")
ARQ_SAIDA   = os.path.join(BASE, "..", "RESULTADOS", "baseline_lote2.csv")
os.makedirs(os.path.dirname(ARQ_SAIDA), exist_ok=True)
LOTE = "2"
CATEGORIA = "filtro_temporal"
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

PARTES_DIA = {
    "madrugada": ("00:00:00", "05:59:59"),
    "manha":     ("06:00:00", "11:59:59"),
    "tarde":     ("12:00:00", "17:59:59"),
    "noite":     ("18:00:00", "23:59:59"),
}
DIAS_SEMANA = {
    "domingo":0,"segunda-feira":1,"terca-feira":2,"quarta-feira":3,
    "quinta-feira":4,"sexta-feira":5,"sabado":6,
    "segunda feira":1,"terca feira":2,"quarta feira":3,
    "quinta feira":4,"sexta feira":5,
    "domingos":0,"segundas":1,"tercas":2,"quartas":3,"quintas":4,
    "sextas":5,"sabados":6,
    "segundas-feiras":1,"tercas-feiras":2,"quartas-feiras":3,
    "quintas-feiras":4,"sextas-feiras":5,
}
MESES = {
    "janeiro":(1,31),"fevereiro":(2,28),"marco":(3,31),"abril":(4,30),
    "maio":(5,31),"junho":(6,30),"julho":(7,31),"agosto":(8,31),
    "setembro":(9,30),"outubro":(10,31),"novembro":(11,30),"dezembro":(12,31),
}
TRIMESTRES = {
    "primeiro":(1,3),"segundo":(4,6),"terceiro":(7,9),"quarto":(10,12),
    "1":(1,3),"2":(4,6),"3":(7,9),"4":(10,12),
}

TIPOS_ESPECIAIS = {
    "homicidio":"HOMICIDIO","homicidios":"HOMICIDIO",
    "furto":"FURTO","furtos":"FURTO",
    "roubo":"ROUBO","roubos":"ROUBO",
    "ameaca":"AMEACA","ameacas":"AMEACA",
}

MUNICIPIOS_ESPECIAIS = {
    "porto alegre":"PORTO ALEGRE","caxias do sul":"CAXIAS DO SUL",
    "canoas":"CANOAS","pelotas":"PELOTAS","santa maria":"SANTA MARIA",
}

EXPRESSOES_CONTAGEM = ["quantas","quantos","qual o numero","qual a contagem",
                       "qual o total","qual a quantidade","me informe o total",
                       "informe a contagem","me diga quantas","preciso da contagem"]

def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))

def extrair_temporal(p, r):
    ja_data = any(f[0] in ("data_between","data_op","data_eq") for f in r["filtros"])
    ja_hora = any(f[0]=="hora_faixa" for f in r["filtros"])
    ja_ano  = any(f[0]=="ano" for f in r["filtros"])
    ja_dow  = any(f[0] in ("dow","dow_in") for f in r["filtros"])

    if not ja_hora:
        for termo, faixa in PARTES_DIA.items():
            if re.search(r"\b"+termo+r"\b", p):
                r["filtros"].append(("hora_faixa", faixa[0], faixa[1]))
                ja_hora = True
                m_ano = re.search(r"\b(20\d{2})\b", p)
                if m_ano and not ja_ano:
                    r["filtros"].append(("ano", int(m_ano.group(1)))); ja_ano = True
                break

    if not ja_dow:
        if "fins de semana" in p or "fim de semana" in p:
            r["filtros"].append(("dow_in", [0,6])); ja_dow = True
            m_ano = re.search(r"\b(20\d{2})\b", p)
            if m_ano and not ja_ano:
                r["filtros"].append(("ano", int(m_ano.group(1)))); ja_ano = True
        else:
            for termo, dow in DIAS_SEMANA.items():
                if termo in p:
                    r["filtros"].append(("dow", dow)); ja_dow = True; break

    if not ja_data:
        m = re.search(r"a\s+partir\s+de\s+(\d{1,2})\s*[o]?\s*(?:de\s+)?(\w+)\s+de\s+(\d{4})", p)
        if m and m.group(2) in MESES:
            dia=int(m.group(1)); mes=MESES[m.group(2)][0]; ano=int(m.group(3))
            r["filtros"].append(("data_op",">=",f"{ano}-{mes:02d}-{dia:02d}")); ja_data=True
        else:
            m = re.search(r"a\s+partir\s+de\s+(\w+)\s+de\s+(\d{4})", p)
            if m and m.group(1) in MESES:
                mes=MESES[m.group(1)][0]; ano=int(m.group(2))
                r["filtros"].append(("data_op",">=",f"{ano}-{mes:02d}-01")); ja_data=True

    if not ja_data:
        m = re.search(r"ate\s+(\d{1,2})\s*[o]?\s*(?:de\s+)?(\w+)\s+de\s+(\d{4})", p)
        if m and m.group(2) in MESES:
            dia=int(m.group(1)); mes=MESES[m.group(2)][0]; ano=int(m.group(3))
            r["filtros"].append(("data_op","<=",f"{ano}-{mes:02d}-{dia:02d}")); ja_data=True
        else:
            m = re.search(r"ate\s+(\w+)\s+de\s+(\d{4})", p)
            if m and m.group(1) in MESES:
                mes,ult=MESES[m.group(1)]; ano=int(m.group(2))
                r["filtros"].append(("data_op","<=",f"{ano}-{mes:02d}-{ult:02d}")); ja_data=True

    if not ja_data:
        m = re.search(r"antes\s+de\s+(\w+)\s+de\s+(\d{4})", p)
        if m and m.group(1) in MESES:
            mes=MESES[m.group(1)][0]; ano=int(m.group(2))
            r["filtros"].append(("data_op","<",f"{ano}-{mes:02d}-01")); ja_data=True

    if not ja_data:
        m = re.search(r"depois\s+de\s+(\w+)\s+de\s+(\d{4})", p)
        if m and m.group(1) in MESES:
            mes,ult=MESES[m.group(1)]; ano=int(m.group(2))
            r["filtros"].append(("data_op",">",f"{ano}-{mes:02d}-{ult:02d}")); ja_data=True

    if not ja_data:
        m = re.search(r"(\d{1,2})\s*[o]?\s*(?:de\s+)?(\w+)\s+de\s+(\d{4})", p)
        if m and m.group(2) in MESES:
            dia=int(m.group(1)); mes=MESES[m.group(2)][0]; ano=int(m.group(3))
            r["filtros"].append(("data_eq", f"{ano}-{mes:02d}-{dia:02d}"))
            r["tem_data_exata"]=True; ja_data=True

    if not ja_data:
        m = re.search(r"entre\s+(\w+)\s+e\s+(\w+)\s+de\s+(\d{4})", p)
        if m and m.group(1) in MESES and m.group(2) in MESES:
            m1,_ = MESES[m.group(1)]; m2,d2 = MESES[m.group(2)]; ano=int(m.group(3))
            r["filtros"].append(("data_between",
                                 f"{ano}-{m1:02d}-01", f"{ano}-{m2:02d}-{d2:02d}"))
            ja_data=True

    if not ja_data:
        m = re.search(r"\b(?:em|de|no)\s+(\w+)\s+de\s+(\d{4})", p)
        if m and m.group(1) in MESES:
            mes,ult = MESES[m.group(1)]; ano=int(m.group(2))
            r["filtros"].append(("data_between",
                                 f"{ano}-{mes:02d}-01", f"{ano}-{mes:02d}-{ult:02d}"))
            ja_data=True

    if not ja_data:
        m = re.search(r"(primeiro|segundo|terceiro|quarto|[1-4])\s+trimestre\s+de\s+(\d{4})", p)
        if m:
            mi,mf = TRIMESTRES[m.group(1)]; ano=int(m.group(2))
            ult = [v[1] for k,v in MESES.items() if v[0]==mf][0]
            r["filtros"].append(("data_between",
                                 f"{ano}-{mi:02d}-01", f"{ano}-{mf:02d}-{ult:02d}"))
            ja_data=True

    if not ja_data and not ja_ano:
        m = re.search(r"\b(20\d{2})\b", p)
        if m:
            ano=int(m.group(1))
            r["filtros"].append(("data_between", f"{ano}-01-01", f"{ano}-12-31"))
            ja_data=True

def extrair(pergunta, municipios_do_banco, tipos_do_banco):
    p = sem_acento(pergunta.lower())
    r = {"familia":None,"subtipo":None,"filtros":[],"projecao":None,
         "tem_data_exata":False,"b5_campo":None,"projecao_override":None}

    tem_mais_recente = "mais recente" in p
    tem_mais_antiga  = ("mais antiga" in p) or ("primeiras" in p) or ("primeiros" in p)
    tem_num_ocor = bool(re.search(r"\b(?:as|os)\s+\d+\b", p)
                        or re.search(r"\b\d+\s+ocorrencias?\b", p))
    tem_verbo_list = any(v in p for v in
                         ["liste","mostre","apresente","enumere",
                          "quais sao as","quais as"])

    if tem_mais_recente or tem_mais_antiga or (tem_num_ocor and tem_verbo_list):
        r["familia"]="C"
    elif "todas as ocorrencias" in p:
        r["familia"]="B"
    elif any(c in p for c in EXPRESSOES_CONTAGEM):
        r["familia"]="A"
    else:
        r["familia"]="B"

    extrair_temporal(p, r)

    tipo_adicionado = False
    for termo, tipo in TIPOS_ESPECIAIS.items():
        if re.search(r"\b"+termo+r"\b", p):
            r["filtros"].append(("tipo", tipo, "parcial"))
            tipo_adicionado = True
            break

    municipio_adicionado = False
    for termo, muni in MUNICIPIOS_ESPECIAIS.items():
        if termo in p:
            r["filtros"].append(("municipio", muni, "exato"))
            municipio_adicionado = True
            break

    m = re.search(r'com\s+"?([^"\s][^"]*?)"?\s+no\s+nome', p)
    if m:
        r["filtros"].append(("municipio", m.group(1).upper().strip(), "parcial"))
        r["projecao_override"]="municipio_fato"
        municipio_adicionado = True

    if not tipo_adicionado:
        for termo, tipo in tipos_do_banco.items():
            if re.search(r"\b"+re.escape(termo)+r"\b", p):
                r["filtros"].append(("tipo", tipo, "parcial"))
                break

    if not municipio_adicionado:
        for termo, muni in municipios_do_banco.items():
            if re.search(r"\b"+re.escape(termo)+r"\b", p):
                r["filtros"].append(("municipio", muni, "exato"))
                break

    if r["familia"]=="C":
        tem_tipo = any(f[0]=="tipo"      for f in r["filtros"])
        tem_muni = any(f[0]=="municipio" for f in r["filtros"])
        if r["tem_data_exata"] and tem_mais_recente:
            r["subtipo"]="C3"
            r["projecao"]="sequencia, hora_fato, tipo_enquadramento"
        elif tem_tipo:
            r["subtipo"]="C4"
            r["projecao"]="sequencia, data_fato, municipio_fato"
        elif tem_muni:
            r["subtipo"]="C5"
            r["projecao"]="sequencia, data_fato, tipo_enquadramento"
        elif tem_mais_antiga:
            r["subtipo"]="C2"
            r["projecao"]="sequencia, data_fato, tipo_enquadramento"
        else:
            r["subtipo"]="C1"
            r["projecao"]="sequencia, data_fato, tipo_enquadramento"

    if r["familia"]=="B":
        if "todas as ocorrencias" in p: r["subtipo"]="B6"
        elif "meses" in p:              r["subtipo"]="B5"; r["b5_campo"]="MONTH"
        elif "dias da semana" in p:     r["subtipo"]="B5"; r["b5_campo"]="DOW"
        elif "horas do dia" in p:       r["subtipo"]="B5"; r["b5_campo"]="HOUR"
        elif "bairros" in p:            r["subtipo"]="B4"
        elif "municipios" in p:         r["subtipo"]="B3"
        elif "tipos de crime" in p:     r["subtipo"]="B2"
        elif "tipos de ocorrencia" in p:r["subtipo"]="B1"

    return r

def montar_sql(r):
    partes = []
    for f in r["filtros"]:
        tag = f[0]
        if   tag=="data_between": partes.append(f"data_fato BETWEEN '{f[1]}' AND '{f[2]}'")
        elif tag=="data_op":      partes.append(f"data_fato {f[1]} '{f[2]}'")
        elif tag=="data_eq":      partes.append(f"data_fato = '{f[1]}'")
        elif tag=="dow":          partes.append(f"EXTRACT(DOW FROM data_fato) = {f[1]}")
        elif tag=="dow_in":       partes.append(f"EXTRACT(DOW FROM data_fato) IN ({', '.join(str(x) for x in f[1])})")
        elif tag=="hora_faixa":   partes.append(f"hora_fato >= '{f[1]}' AND hora_fato <= '{f[2]}'")
        elif tag=="ano":          partes.append(f"EXTRACT(YEAR FROM data_fato) = {f[1]}")
        elif tag=="tipo":         partes.append(f"unaccent(tipo_enquadramento) ILIKE unaccent('%{f[1]}%')")
        elif tag=="municipio":    partes.append(f"unaccent(municipio_fato) ILIKE unaccent('{f[1]}')")
    where = " AND ".join(partes) if partes else "1=1"

    if r["familia"]=="A":
        return f"SELECT COUNT(*) FROM ocorrencia WHERE {where}"

    sub = r["subtipo"]
    if sub=="B1": return f"SELECT DISTINCT tipo_enquadramento FROM ocorrencia WHERE {where} ORDER BY 1"
    if sub=="B2": return f"SELECT DISTINCT tipo_enquadramento FROM ocorrencia WHERE {where} AND unaccent(grupo_fato) ILIKE unaccent('CRIMES') ORDER BY 1"
    if sub=="B3": return f"SELECT DISTINCT municipio_fato FROM ocorrencia WHERE {where} ORDER BY 1"
    if sub=="B4": return f"SELECT DISTINCT bairro FROM ocorrencia WHERE {where} ORDER BY 1"
    if sub=="B5":
        campo  = r["b5_campo"] or "MONTH"
        coluna = "hora_fato" if campo=="HOUR" else "data_fato"
        alias  = campo.lower()
        return f"SELECT DISTINCT EXTRACT({campo} FROM {coluna})::int AS {alias} FROM ocorrencia WHERE {where} ORDER BY 1"
    if sub=="B6":
        cols = "sequencia, data_fato, hora_fato, grupo_fato, tipo_enquadramento, tipo_fato, municipio_fato, local_fato, bairro, qtd_vitimas"
        return f"SELECT {cols} FROM ocorrencia WHERE {where}"
    if sub=="C1": return f"SELECT {r['projecao']} FROM ocorrencia WHERE {where} ORDER BY data_fato DESC, sequencia DESC LIMIT 10"
    if sub=="C2": return f"SELECT {r['projecao']} FROM ocorrencia WHERE {where} ORDER BY data_fato ASC, sequencia ASC LIMIT 10"
    if sub=="C3": return f"SELECT {r['projecao']} FROM ocorrencia WHERE {where} ORDER BY hora_fato DESC, sequencia DESC LIMIT 10"
    if sub=="C4": return f"SELECT {r['projecao']} FROM ocorrencia WHERE {where} ORDER BY data_fato DESC, sequencia DESC LIMIT 10"
    if sub=="C5": return f"SELECT {r['projecao']} FROM ocorrencia WHERE {where} ORDER BY data_fato DESC, sequencia DESC LIMIT 10"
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
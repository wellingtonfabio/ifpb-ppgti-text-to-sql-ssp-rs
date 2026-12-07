# baseline.py
# Orquestrador do baseline determinístico.
# Modos: --pergunta "<texto>" | --lote N [--lote M ...] | --entrada X [--saida Y] | (sem parâmetro = todos os 5)
# Sem consolidacao: cada lote grava seu proprio baseline_lote{N}.csv.
# O modo --entrada/--saida processa um CSV customizado e grava um CSV unico
# com as 13 colunas (usado no estudo de caso com perguntas ineditas).

import sys, os, csv, time, importlib, getpass, unicodedata
import psycopg2

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

LOTES = {
    "1": "baseline_lote1_filtro_simples",
    "2": "baseline_lote2_filtro_temporal",
    "3": "baseline_lote3_agregacao",
    "4": "baseline_lote4_filtro_vitima",
    "5": "baseline_lote5_filtro_bairro",
}

# Colunas do CSV de saida (mesmo schema unificado dos 5 lotes)
CAMPOS_SAIDA = ["id", "lote", "categoria", "pergunta", "cenario",
                "sql_esperado", "sql_gerado", "resultado", "gabarito",
                "acertou", "status", "mensagem/erro", "tempo_s"]

# Colunas obrigatorias no CSV de entrada
CAMPOS_ENTRADA = {"id", "lote", "categoria", "pergunta",
                  "sql_referencia", "resultado_esperado"}

def _sa(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))

def _detectar_encoding(caminho):
    for enc in ["utf-8-sig", "utf-8", "cp1252", "latin-1"]:
        try:
            with open(caminho, encoding=enc) as f: f.read(4096)
            return enc
        except UnicodeDecodeError: continue
    return "latin-1"

def _detectar_separador(caminho, encoding):
    with open(caminho, encoding=encoding) as f:
        primeira = f.readline()
    return ";" if primeira.count(";") > primeira.count(",") else ","

def classificar_pergunta(pergunta):
    """Retorna o lote (1 a 5) mais provável para a pergunta.
    Classificação aproximada por regras simples. Perguntas híbridas ou
    atípicas podem ser classificadas no lote errado; isso é limitação
    declarada do modo --pergunta (a demo aceita, a métrica não usa)."""
    p = _sa(pergunta.lower())

    # 1) L4 — vítima
    termos_vitima = ["vitima", "sexo", "feminino", "feminina", "masculino", "masculina",
                     "mulher", "homem", "parda", "pardo", "branca", "branco",
                     "preta", "preto", "amarela", "amarelo", "indigena", "idade"]
    if any(t in p for t in termos_vitima):
        return "4"

    # 2) L5 — bairro
    if "bairro" in p or "bairros" in p:
        return "5"

    # 3) L3 — agregação com grupo explícito
    termos_agg = ["distribuicao", "como se distribuem", "agrupamento", "agrupe",
                  "por mes", "por ano", "por tipo", "por municipio",
                  "por periodo", "por faixa", "por dia da semana",
                  "ranking", "os 3 mais", "os 5 mais", "os 10 mais",
                  "top 3", "top 5", "top 10", "mais frequentes", "mais comuns"]
    if any(t in p for t in termos_agg):
        return "3"
    if __import__("re").search(r"\bpor\s+(mes|ano|tipo|municipio|periodo|faixa|dia)\b", p):
        return "3"

    # 4) L2 — temporal
    meses = ["janeiro","fevereiro","marco","abril","maio","junho",
             "julho","agosto","setembro","outubro","novembro","dezembro"]
    if any(t in p for t in meses):
        return "2"
    if __import__("re").search(r"\b(20\d{2})\b", p):
        return "2"
    dias_sem = ["segunda-feira","terca-feira","quarta-feira","quinta-feira",
                "sexta-feira","sabado","domingo","fim de semana","fins de semana"]
    partes_dia = ["manha","tarde","noite","madrugada"]
    op_temporal = ["a partir de","antes de","depois de","ate "]
    if any(t in p for t in dias_sem + partes_dia + op_temporal):
        return "2"
    if "trimestre" in p:
        return "2"

    # 5) L1 — fallback
    return "1"

def carregar_modulo_lote(n):
    return importlib.import_module(LOTES[n])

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

def modo_pergunta(pergunta, senha=None):
    lote = classificar_pergunta(pergunta)
    print(f"Lote classificado: {lote}")
    print(f"Pergunta: {pergunta}\n")

    if senha is None:
        senha = getpass.getpass("Senha do postgres: ")

    mod = carregar_modulo_lote(lote)
    con = _conectar(senha)
    cur = con.cursor()

    municipios, tipos, bairros, locais = mod.carregar_catalogos(cur)

    try:
        if lote == "4":
            params = mod.extrair(pergunta, municipios)
        elif lote == "5":
            params = mod.extrair(pergunta, municipios, bairros, tipos)
        else:
            params = mod.extrair(pergunta, municipios, tipos)

        sql = mod.montar_sql(params)
    except Exception as e:
        print(f"Erro na extração: {e}")
        con.close()
        return

    if sql is None:
        print("SQL não gerado (extração falhou).")
        con.close()
        return

    print(f"SQL gerado:\n{sql}\n")

    try:
        cur.execute(sql)
        rows = cur.fetchall()
    except Exception as e:
        print(f"Erro na execução: {e}")
        con.close()
        return

    print(f"Resultado ({len(rows)} linha(s)):")
    for r in rows[:20]:
        print(f"  {r}")
    if len(rows) > 20:
        print(f"  ... (+{len(rows)-20} linhas)")
    con.close()

def modo_lote(n, senha=None):
    mod = carregar_modulo_lote(n)
    mod.executar_lote(senha=senha)

def modo_estudo_caso(entrada, saida, senha=None):
    """Processa um CSV de perguntas customizado e grava um CSV unico de 13 colunas.
    Le cada linha, despacha para o modulo de lote correto (pelo campo 'lote'),
    executa o SQL gerado e o SQL de referencia, compara e grava o resultado.
    Usado no estudo de caso com perguntas ineditas (item 18)."""
    if not os.path.exists(entrada):
        print(f"Erro: arquivo de entrada nao encontrado: {entrada}")
        return

    enc = _detectar_encoding(entrada)
    sep = _detectar_separador(entrada, enc)
    print(f"Entrada: {entrada}")
    print(f"Detectado: encoding={enc}, separador='{sep}'")
    print(f"Saida:   {saida}\n")

    with open(entrada, encoding=enc) as f:
        pares = list(csv.DictReader(f, delimiter=sep))

    if not pares:
        print("Erro: CSV de entrada vazio.")
        return

    faltando = CAMPOS_ENTRADA - set(pares[0].keys())
    if faltando:
        print(f"Erro: CSV de entrada nao tem os campos: {sorted(faltando)}")
        return

    print(f"Pares a processar: {len(pares)}\n")

    if senha is None:
        senha = getpass.getpass("Senha do postgres: ")

    con = _conectar(senha)
    con.autocommit = True
    cur = con.cursor()

    # Catalogos (iguais em todos os lotes; carrega uma vez pelo modulo do lote 1)
    mod0 = carregar_modulo_lote("1")
    municipios, tipos, bairros, locais = mod0.carregar_catalogos(cur)
    print(f"Catalogos: {len(municipios)} municipios, {len(tipos)} tipos, "
          f"{len(bairros)} bairros, {len(locais)} locais\n")

    dir_saida = os.path.dirname(os.path.abspath(saida))
    os.makedirs(dir_saida, exist_ok=True)

    inicio = time.time()
    acertos = 0

    with open(saida, "w", encoding="utf-8", newline="") as f_out:
        w = csv.DictWriter(f_out, fieldnames=CAMPOS_SAIDA)
        w.writeheader()

        for linha in pares:
            pid = (linha.get("id") or "").strip()
            lote = (linha.get("lote") or "").strip()
            cat = (linha.get("categoria") or "").strip()
            perg = (linha.get("pergunta") or "").strip()
            sql_e = (linha.get("sql_referencia") or "").strip()
            res_e = (linha.get("resultado_esperado") or "").strip()

            t0 = time.time()
            sql_gerado = ""
            resultado = ""
            acertou = False
            status = ""
            erro_msg = ""

            if lote not in LOTES:
                status = "ERRO_EXTRACAO"
                erro_msg = f"lote invalido: '{lote}'"
            else:
                try:
                    mod = carregar_modulo_lote(lote)
                    if lote == "4":
                        params = mod.extrair(perg, municipios)
                    elif lote == "5":
                        params = mod.extrair(perg, municipios, bairros, tipos)
                    else:
                        params = mod.extrair(perg, municipios, tipos)

                    sql_base = mod.montar_sql(params)
                    if sql_base is None:
                        raise ValueError("SQL nao gerado")
                    sql_gerado = sql_base

                    cur.execute(sql_base); rows_b = cur.fetchall()
                    cur.execute(sql_e);    rows_g = cur.fetchall()

                    modo_cmp = ("multiset" if "multiset_sha256=" in res_e
                                else ("ordenada" if "ordenada_sha256=" in res_e
                                else "int"))
                    if modo_cmp == "int":
                        vb = int(rows_b[0][0]); vg = int(rows_g[0][0])
                        acertou = (vb == vg); resultado = str(vb)
                    else:
                        hb = mod.serializar(rows_b, ordenada=(modo_cmp == "ordenada"))
                        hg = mod.serializar(rows_g, ordenada=(modo_cmp == "ordenada"))
                        acertou = (hb == hg)
                        resultado = f"linhas={len(rows_b)}; hash={hb[:16]}..."
                    status = "ACERTO" if acertou else "ERRO"
                except Exception as e:
                    status = "ERRO_EXTRACAO"
                    erro_msg = str(e)

            duracao = time.time() - t0

            w.writerow({
                "id": pid, "lote": lote, "categoria": cat,
                "pergunta": perg, "cenario": "baseline",
                "sql_esperado": sql_e, "sql_gerado": sql_gerado,
                "resultado": resultado, "gabarito": res_e,
                "acertou": acertou, "status": status,
                "mensagem/erro": erro_msg, "tempo_s": f"{duracao:.1f}",
            })
            if acertou: acertos += 1

    con.close()
    duracao_total = time.time() - inicio
    print(f"\nTotal:    {len(pares)}")
    print(f"Acertos:  {acertos}")
    print(f"Erros:    {len(pares) - acertos}")
    print(f"Accuracy: {acertos/len(pares)*100:.1f}%")
    print(f"Tempo:    {duracao_total:.1f} segundos")
    print(f"\nCSV gerado: {saida}")

def modo_default(senha=None):
    if senha is None:
        senha = getpass.getpass("Senha do postgres (usada nos 5 lotes): ")
    for n in ["1", "2", "3", "4", "5"]:
        print("=" * 70)
        print(f"Executando Lote {n}")
        print("=" * 70)
        modo_lote(n, senha=senha)
        print()

def main():
    args = sys.argv[1:]

    # ---- Extrai --senha de qualquer posicao ----
    senha = None
    if "--senha" in args:
        i = args.index("--senha")
        if i + 1 < len(args):
            senha = args[i+1]
            args = args[:i] + args[i+2:]
        else:
            print("Erro: --senha requer um valor.")
            return

    # ---- Detecta conflito entre modos ----
    tem_entrada_saida = "--entrada" in args or "--saida" in args
    tem_lote = "--lote" in args
    tem_pergunta = "--pergunta" in args

    if tem_entrada_saida and (tem_lote or tem_pergunta):
        print("Erro: --entrada/--saida nao podem ser combinados com --lote nem com --pergunta.")
        return

    # ---- Modo --pergunta (prioritario) ----
    if tem_pergunta:
        i = args.index("--pergunta")
        if i + 1 < len(args):
            modo_pergunta(args[i+1], senha=senha)
        else:
            print("Erro: --pergunta requer um texto.")
        return

    # ---- Modo --entrada / --saida (estudo de caso) ----
    if tem_entrada_saida:
        entrada = None
        saida = None
        if "--entrada" in args:
            i = args.index("--entrada")
            if i + 1 < len(args):
                entrada = args[i+1]
            else:
                print("Erro: --entrada requer um caminho.")
                return
        if "--saida" in args:
            i = args.index("--saida")
            if i + 1 < len(args):
                saida = args[i+1]
            else:
                print("Erro: --saida requer um caminho.")
                return

        # Defaults se so um dos dois foi fornecido
        if entrada is None:
            entrada = os.path.join(BASE, "..", "TESTES", "conjunto_teste_ssp_rs.csv")
        if saida is None:
            saida = os.path.join(BASE, "..", "RESULTADOS", "estudo_caso_baseline.csv")

        modo_estudo_caso(entrada, saida, senha=senha)
        return

    # ---- Modo --lote N (multiplos) ----
    lotes = []
    i = 0
    while i < len(args):
        if args[i] == "--lote":
            if i + 1 < len(args):
                lotes.append(args[i+1])
                i += 2
            else:
                print("Erro: --lote requer um número.")
                return
        else:
            i += 1

    if lotes:
        for n in lotes:
            if n not in LOTES:
                print(f"Erro: lote '{n}' não existe (use 1 a 5).")
                return
        for n in lotes:
            print("=" * 70)
            print(f"Executando Lote {n}")
            print("=" * 70)
            modo_lote(n, senha=senha)
            print()
        return

    # ---- Default: todos os 5 lotes ----
    modo_default(senha=senha)

if __name__ == "__main__":
    main()
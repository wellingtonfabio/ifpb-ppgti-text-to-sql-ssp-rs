# analise.py
# Analise consolidada dos resultados do projeto PLN 2026.2.
# Construido em processo human-in-the-loop LLM-assisted (DeepSeek);
# aluno como curador e validador.
# Fluxo: le os CSVs de resultado (300 pares) e, se o conjunto de perguntas
# ineditas estiver completo, os do estudo de caso. Gera analise_resumo.csv,
# analise_comparativo.csv, analise.md, ERROS_CLASSIFICADOS_GERADO.csv,
# ERROS_CLASSIFICADOS_REVISADO.csv, analise_estudo_caso.csv,
# ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv e ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv.
# Auto-valida a consistencia. Nao toca o banco.

import csv, os, re, sys
from collections import Counter, defaultdict

# ---- Caminhos ----
BASE = os.path.dirname(os.path.abspath(__file__))
DIR_RESULTADOS = os.path.join(BASE, "..", "RESULTADOS")
ARQ_TESTE = os.path.join(BASE, "..", "TESTES", "conjunto_teste_ssp_rs.csv")

# Estudo de caso
ARQ_ESTUDO_PERGUNTAS = os.path.join(BASE, "..", "TESTES", "perguntas_ineditas.csv")
DIR_ESTUDO = os.path.join(DIR_RESULTADOS, "PERGUNTAS_INEDITAS")
ARQ_ESTUDO_BASELINE = os.path.join(DIR_ESTUDO, "baseline.csv")
ARQ_ESTUDO_ZERO = os.path.join(DIR_ESTUDO, "zero_shot.csv")
ARQ_ESTUDO_FEW = os.path.join(DIR_ESTUDO, "few_shot.csv")
ARQ_ESTUDO_ANALISE = os.path.join(DIR_ESTUDO, "analise_estudo_caso.csv")
ARQ_ERROS_INEDITAS_GERADO = os.path.join(DIR_ESTUDO, "ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv")
ARQ_ERROS_INEDITAS_REVISADO = os.path.join(DIR_ESTUDO, "ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv")

# 300 pares
ARQUIVOS_ENTRADA = [
    ("baseline_lote1.csv", "baseline"),
    ("baseline_lote2.csv", "baseline"),
    ("baseline_lote3.csv", "baseline"),
    ("baseline_lote4.csv", "baseline"),
    ("baseline_lote5.csv", "baseline"),
    ("zero_shot.csv",      "zero_shot"),
    ("few_shot.csv",       "few_shot"),
]

# ---- Constantes de schema ----
CAMPOS_RESULTADO = [
    "id", "lote", "categoria", "pergunta", "cenario",
    "sql_esperado", "sql_gerado", "resultado", "gabarito",
    "acertou", "status", "mensagem/erro", "tempo_s",
]
CAMPOS_RESUMO = ["cenario", "lote", "categoria", "total", "acertos", "accuracy_pct"]
CAMPOS_COMPARATIVO = [
    "id", "lote", "categoria", "pergunta", "padrao",
    "acertou_baseline", "acertou_zero_shot", "acertou_few_shot",
    "sql_referencia",
    "sql_gerado_baseline", "sql_gerado_zero_shot", "sql_gerado_few_shot",
]
CAMPOS_ERROS = ["id", "classificacao", "relato", "confianca"]
CAMPOS_ESTUDO_CASO = ["id", "lote", "categoria", "pergunta",
                      "acertou_baseline", "acertou_zero_shot", "acertou_few_shot"]
CAMPOS_ERROS_INEDITAS = ["id", "cenario", "classificacao", "relato", "confianca"]

CLASSIFICACOES_VALIDAS = {
    # ---- Categoria 1: Bug de implementação (não ocorreu) ----
    "1":  "[NÃO OBSERVADA] bug de implementação",
    "1a": "[NÃO OBSERVADA] erro de sintaxe Python",
    "1b": "[NÃO OBSERVADA] regra implementada diferente da Tradução",
    "1c": "[NÃO OBSERVADA] extração retorna None",

    # ---- Categoria 2: Regra de extração insuficiente (não ocorreu) ----
    "2":  "[NÃO OBSERVADA] regra de extração insuficiente",
    "2a": "[NÃO OBSERVADA] construção nova não catalogada",
    "2b": "[NÃO OBSERVADA] ambiguidade entre parâmetros",
    "2c": "[NÃO OBSERVADA] valor fora dos catálogos",

    # ---- Categoria 3: Resultado diferente do esperado ----
    "3":  "Gabarito inconsistente (L4 projeção reduzida)",

    # ---- Categoria 4: Composição SQL errada ----
    "4a": "crime sem grupo_fato='CRIMES'",
    "4b": "[NÃO OBSERVADA] ocorrência com filtro de grupo_fato",
    "4c": "[NÃO OBSERVADA] tipo específico tratado como genérico",
    "4d": "coluna errada, inventada ou invertida (manual)",
    "4e": "literal truncado",
    "4f": "SELECT * ou projeção excessiva",
    "4g": "COUNT em pergunta de listagem",
    "4h": "LIKE em vez de ILIKE",
    "4i": "sem unaccent ou match exato em vez de parcial",
    "4j": "ORDER BY sem tiebreaker",
    "4k": "JOIN desnecessário com vitima",
    "4l": "EXTRACT em vez de CASE WHEN",
    "4m": "bairro/município invertido ou concatenado",
    "4n": "falta bairro IS NOT NULL",
    "4o": "[NÃO OBSERVADA] GROUP BY errado",
    "4p": "[NÃO OBSERVADA] HAVING em vez de WHERE",
    "4q": "literal corrompido pelo few-shot",
    "4r": "[NÃO OBSERVADA] DISTINCT faltando ou sobrando",

    # ---- Categoria 5: Resolução de referência ----
    "5a": "apelido não resolvido (manual)",
    "5b": "alucinação de município",
    "5c": "[NÃO OBSERVADA] sigla/abreviação não resolvida",

    # ---- Fallback ----
    "indeterminado": "heurística não classificou",
}

CENARIOS_ORDEM = ["baseline", "zero_shot", "few_shot"]
CENARIOS_LABEL = {"baseline": "Baseline", "zero_shot": "Zero-shot", "few_shot": "Few-shot"}

PADROES_ORDEM = ["acertos_ambos", "acertos_zero_shot", "acertos_few_shot", "erros_ambos"]
PADROES_LABEL = {
    "acertos_ambos": "Ambos acertaram",
    "acertos_zero_shot": "Só zero-shot acertou",
    "acertos_few_shot": "Só few-shot acertou",
    "erros_ambos": "Ambos erraram",
}

SECOES_MD_BASE = ["## 1.", "## 2.", "## 3.", "## 4.", "## 5.", "### 4.1"]
SECAO_MD_ESTUDO = "## 6."

CONFIANCAS = ["alta", "media", "baixa", "indeterminado"]

# ---- Utils ----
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

def carregar_csv(caminho):
    encoding = detectar_encoding(caminho)
    sep = detectar_separador(caminho, encoding)
    with open(caminho, encoding=encoding) as f:
        return list(csv.DictReader(f, delimiter=sep))

# ---- Validacao da lista de entrada (300 pares) ----
def validar_entrada():
    ok = True
    for nome, cen in ARQUIVOS_ENTRADA:
        caminho = os.path.join(DIR_RESULTADOS, nome)
        if not os.path.exists(caminho):
            print(f"  [FALHA] arquivo nao encontrado: {caminho}")
            ok = False
            continue
        if cen not in CENARIOS_ORDEM:
            print(f"  [FALHA] cenario invalido em ARQUIVOS_ENTRADA: '{cen}'")
            ok = False
        try:
            enc = detectar_encoding(caminho)
            with open(caminho, encoding=enc) as f:
                header = next(csv.reader(f))
            if header != CAMPOS_RESULTADO:
                print(f"  [FALHA] header invalido em {nome}")
                ok = False
        except Exception as e:
            print(f"  [FALHA] erro ao ler header de {nome}: {e}")
            ok = False
    if not os.path.exists(ARQ_TESTE):
        print(f"  [FALHA] CSV de teste nao encontrado: {ARQ_TESTE}")
        ok = False
    return ok

def carregar_teste():
    return {int(r["id"]): {
        "id": int(r["id"]),
        "lote": r["lote"].strip(),
        "categoria": r["categoria"].strip(),
        "pergunta": r["pergunta"].strip(),
        "sql_referencia": r.get("sql_referencia", "").strip(),
    } for r in carregar_csv(ARQ_TESTE)}

def carregar_cenarios():
    cenarios = defaultdict(dict)
    for nome, cen in ARQUIVOS_ENTRADA:
        caminho = os.path.join(DIR_RESULTADOS, nome)
        for r in carregar_csv(caminho):
            cenarios[cen][int(r["id"])] = r
    return dict(cenarios)

# ---- Resumo (300 pares) ----
def calcular_resumo(cenarios):
    linhas = []
    for cen in CENARIOS_ORDEM:
        if cen not in cenarios: continue
        por_lote = defaultdict(list)
        for row in cenarios[cen].values():
            por_lote[row["lote"].strip()].append(row)
        total_acertos = 0
        total_reg = 0
        for lote in sorted(por_lote.keys(), key=lambda x: int(x)):
            rows = por_lote[lote]
            n = len(rows)
            a = sum(1 for r in rows if r["acertou"] == "True")
            total_acertos += a
            total_reg += n
            linhas.append({
                "cenario": cen, "lote": lote,
                "categoria": rows[0]["categoria"].strip() if rows else "",
                "total": n, "acertos": a,
                "accuracy_pct": f"{a/n*100:.1f}" if n else "0.0",
            })
        linhas.append({
            "cenario": cen, "lote": "TOTAL", "categoria": "",
            "total": total_reg, "acertos": total_acertos,
            "accuracy_pct": f"{total_acertos/total_reg*100:.1f}" if total_reg else "0.0",
        })
    return linhas

# ---- Comparativo (300 pares) ----
def classificar_padrao(a_zero, a_few):
    if a_zero and a_few: return "acertos_ambos"
    if a_zero: return "acertos_zero_shot"
    if a_few: return "acertos_few_shot"
    return "erros_ambos"

def calcular_comparativo(cenarios, teste):
    linhas = []
    for pid in sorted(teste.keys()):
        ref = teste[pid]
        b = cenarios.get("baseline", {}).get(pid, {})
        z = cenarios.get("zero_shot", {}).get(pid, {})
        f = cenarios.get("few_shot", {}).get(pid, {})
        a_base = b.get("acertou") == "True"
        a_zero = z.get("acertou") == "True"
        a_few  = f.get("acertou") == "True"
        linhas.append({
            "id": pid, "lote": ref["lote"], "categoria": ref["categoria"],
            "pergunta": ref["pergunta"],
            "padrao": classificar_padrao(a_zero, a_few),
            "acertou_baseline":  "True" if a_base else "False",
            "acertou_zero_shot": "True" if a_zero else "False",
            "acertou_few_shot":  "True" if a_few  else "False",
            "sql_referencia": ref["sql_referencia"],
            "sql_gerado_baseline":  b.get("sql_gerado", ""),
            "sql_gerado_zero_shot": z.get("sql_gerado", ""),
            "sql_gerado_few_shot":  f.get("sql_gerado", ""),
        })
    return linhas

# ---- Classificacao de erros (heuristica) ----
def _sql_norm(s):
    return (s or "").replace("\n", " ").strip()

def _contar_colunas_select(sql):
    m = re.search(r"SELECT\s+(.*?)\s+FROM", sql, re.IGNORECASE | re.DOTALL)
    if not m: return 0
    return m.group(1).count(",") + 1

def _classificar_um_sql(p, r, s, lote):
    if not s.strip():
        return None
    for cidade in ["sao paulo", "são paulo", "rio de janeiro", "curitiba", "belo horizonte"]:
        if cidade in s and cidade not in r:
            return ("5b", f"alucinou municipio '{cidade}'")
    if re.search(r"[a-z]%+[a-z]", s) and not re.search(r"[a-z]%+[a-z]", r):
        return ("4q", "literal corrompido pelo modelo")
    if "crime" in p and "grupo_fato" in r and "grupo_fato" not in s:
        return ("4a", "filtro 'crime' sem grupo_fato='CRIMES'")
    if re.search(r"(?<!I)\bLIKE\b", s.upper()) and "ILIKE" in r.upper():
        return ("4h", "LIKE em vez de ILIKE")
    if "unaccent" in r and "unaccent" not in s:
        if re.search(r"\b\w+\s*=\s*'", s):
            return ("4i", "sem unaccent e com = em vez de ILIKE")
        if "ilike" in s:
            return ("4i", "ILIKE sem unaccent")
    if re.search(r"bairro\s+IS\s+NOT\s+NULL", r, re.IGNORECASE) and \
       not re.search(r"bairro\s+IS\s+NOT\s+NULL", s, re.IGNORECASE):
        return ("4n", "falta bairro IS NOT NULL")
    if "bairro" in p and "bairro" in r and "bairro" not in s:
        return ("4m", "filtro de bairro ausente ou trocado")
    if "case when" in r and "extract" in s and "case" not in s:
        return ("4l", "EXTRACT em vez de CASE WHEN")
    if "vitima" in s and "vitima" not in r:
        return ("4k", "JOIN com vitima sem necessidade")
    if re.search(r"select\s+\*", s) and not re.search(r"select\s+\*", r):
        return ("4f", "SELECT * em vez de colunas especificas")
    if "count(" in s and "count(" not in r and "quantas" not in p and "quantos" not in p:
        return ("4g", "COUNT em pergunta de listagem")
    if lote == "4":
        cr = _contar_colunas_select(r)
        cs = _contar_colunas_select(s)
        if cr >= 6 and cs <= 3:
            return ("3", f"gabarito inconsistente: ref projeta {cr}, gerado projeta {cs}")
    lits_s = re.findall(r"'([^']+)'", s)
    lits_r = re.findall(r"'([^']+)'", r)
    for ls in lits_s:
        for lr in lits_r:
            if 0 < len(ls) < len(lr) and lr.lower().startswith(ls.lower()):
                return ("4e", f"literal truncado '{ls}' de '{lr}'")
    m_r = re.search(r"order\s+by\s+([^;]+)", r)
    m_s = re.search(r"order\s+by\s+([^;]+)", s)
    if m_r and m_s:
        if "," in m_r.group(1) and "," not in m_s.group(1):
            return ("4j", "ORDER BY sem tiebreaker")
    if m_r and not m_s:
        return ("4j", "faltou ORDER BY")
    return None

def classificar_par(perg, ref, zero, few, lote):
    p = perg.lower()
    r = _sql_norm(ref).lower()
    z = _sql_norm(zero).lower()
    f = _sql_norm(few).lower()
    cz = _classificar_um_sql(p, r, z, lote)
    cf = _classificar_um_sql(p, r, f, lote)
    if cz and cf:
        if cz[0] == cf[0]:
            return (cz[0], cz[1], "alta")
        return (cz[0], f"zero: {cz[1]}; few: {cf[1]}", "baixa")
    if cz: return (cz[0], cz[1], "media")
    if cf: return (cf[0], cf[1], "media")
    return ("indeterminado", "heuristica nao classificou", "indeterminado")

def gerar_erros_classificados(comparativo):
    pares = [r for r in comparativo if r["padrao"] == "erros_ambos"]
    linhas = []
    cont = Counter()
    cont_conf = Counter()
    detalhes_revisao = {"indeterminado": [], "baixa": []}
    for r in pares:
        cls, rel, conf = classificar_par(
            r["pergunta"], r["sql_referencia"],
            r["sql_gerado_zero_shot"], r["sql_gerado_few_shot"], r["lote"]
        )
        linhas.append({"id": r["id"], "classificacao": cls, "relato": rel, "confianca": conf})
        cont[cls] += 1
        cont_conf[conf] += 1
        if conf == "indeterminado":
            detalhes_revisao["indeterminado"].append({
                "id": r["id"], "lote": r["lote"], "categoria": r["categoria"],
                "pergunta": r["pergunta"], "sql_referencia": r["sql_referencia"],
                "sql_zero": r["sql_gerado_zero_shot"], "sql_few": r["sql_gerado_few_shot"],
            })
        elif conf == "baixa":
            detalhes_revisao["baixa"].append({"id": r["id"], "classificacao": cls, "relato": rel})
    caminho_gerado = os.path.join(DIR_RESULTADOS, "ERROS_CLASSIFICADOS_GERADO.csv")
    escrever_csv(caminho_gerado, CAMPOS_ERROS, linhas)
    caminho_revisado = os.path.join(DIR_RESULTADOS, "ERROS_CLASSIFICADOS_REVISADO.csv")
    if not os.path.exists(caminho_revisado):
        with open(caminho_revisado, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=CAMPOS_ERROS)
            w.writeheader()
            w.writerows(linhas)
        print(f"  Gerado: {caminho_revisado} (copia inicial; edite para finalizar)")
    else:
        print(f"  Preservado: {caminho_revisado} (ja existe; nao sobrescrito)")
    return cont, cont_conf, detalhes_revisao, len(pares)

# ---- Escrita ----
def escrever_csv(caminho, campos, linhas):
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    with open(caminho, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(linhas)
    print(f"  Gerado: {caminho} ({len(linhas)} linhas)")

def escrever_markdown(caminho, texto):
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)
    print(f"  Gerado: {caminho}")

# ---- Estudo de caso (5 perguntas) ----
def estudo_de_caso_existe():
    return (os.path.exists(ARQ_ESTUDO_PERGUNTAS) and
            os.path.exists(ARQ_ESTUDO_BASELINE) and
            os.path.exists(ARQ_ESTUDO_ZERO) and
            os.path.exists(ARQ_ESTUDO_FEW))

def calcular_estudo_caso():
    perguntas = {int(r["id"]): r for r in carregar_csv(ARQ_ESTUDO_PERGUNTAS)}
    resultados = {}
    for cen, arq in [("baseline", ARQ_ESTUDO_BASELINE),
                     ("zero_shot", ARQ_ESTUDO_ZERO),
                     ("few_shot", ARQ_ESTUDO_FEW)]:
        resultados[cen] = {int(r["id"]): r for r in carregar_csv(arq)}
    linhas = []
    metricas = {cen: {"acertos": 0, "total": 0} for cen in CENARIOS_ORDEM}
    for pid in sorted(perguntas.keys()):
        ref = perguntas[pid]
        row = {
            "id": pid, "lote": ref["lote"].strip(),
            "categoria": ref["categoria"].strip(), "pergunta": ref["pergunta"].strip(),
        }
        for cen in CENARIOS_ORDEM:
            acertou = resultados.get(cen, {}).get(pid, {}).get("acertou") == "True"
            row[f"acertou_{cen}"] = "True" if acertou else "False"
            metricas[cen]["total"] += 1
            if acertou: metricas[cen]["acertos"] += 1
        linhas.append(row)
    return linhas, metricas

def gerar_erros_classificados_estudo():
    """Classifica os erros do estudo de caso por cenario. Cada par pode ter
    erro em 1, 2 ou 3 cenarios. Gera uma linha por (par, cenario que errou)."""
    perguntas = {int(r["id"]): r for r in carregar_csv(ARQ_ESTUDO_PERGUNTAS)}
    linhas = []
    cont = Counter()
    cont_conf = Counter()
    for cen, arq in [("baseline", ARQ_ESTUDO_BASELINE),
                     ("zero_shot", ARQ_ESTUDO_ZERO),
                     ("few_shot", ARQ_ESTUDO_FEW)]:
        for r in carregar_csv(arq):
            if r["acertou"].strip() == "True":
                continue
            pid = int(r["id"])
            ref = perguntas[pid]
            res = _classificar_um_sql(
                ref["pergunta"].lower(),
                _sql_norm(ref["sql_referencia"]).lower(),
                _sql_norm(r["sql_gerado"]).lower(),
                r["lote"].strip()
            )
            if res:
                cls, rel = res
                conf = "alta"
            else:
                cls, rel = "indeterminado", "heuristica nao classificou"
                conf = "indeterminado"
            linhas.append({
                "id": pid, "cenario": cen,
                "classificacao": cls, "relato": rel, "confianca": conf,
            })
            cont[cls] += 1
            cont_conf[conf] += 1
    escrever_csv(ARQ_ERROS_INEDITAS_GERADO, CAMPOS_ERROS_INEDITAS, linhas)
    if not os.path.exists(ARQ_ERROS_INEDITAS_REVISADO):
        with open(ARQ_ERROS_INEDITAS_REVISADO, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=CAMPOS_ERROS_INEDITAS)
            w.writeheader()
            w.writerows(linhas)
        print(f"  Gerado: {ARQ_ERROS_INEDITAS_REVISADO} (copia inicial; edite para finalizar)")
    else:
        print(f"  Preservado: {ARQ_ERROS_INEDITAS_REVISADO} (ja existe; nao sobrescrito)")
    return cont, cont_conf, len(linhas)

# ---- Markdown dos 300 pares ----
def gerar_markdown(resumo, comparativo, cenarios, erros_stats=None):
    L = []
    def add(*linhas):
        for l in linhas: L.append(l)
    def pct(s): return s.replace(".", ",")

    add("# Análise Consolidada — Projeto PLN 2026.2", "")
    add("**Data:** 16/11/2026", "")
    add("**Nota LLM-assisted:** este relatório foi gerado pelo `analise.py` "
        "em processo human-in-the-loop LLM-assisted (DeepSeek), "
        "com o aluno como curador e validador.", "")
    add("---", "")

    add("## 1. Números oficiais", "")
    add("### 1.1 Accuracy geral", "")
    add("| Cenário | Acertos | Total | Accuracy |")
    add("|---|---|---|---|")
    for r in resumo:
        if r["lote"] == "TOTAL":
            add(f"| {CENARIOS_LABEL.get(r['cenario'], r['cenario'])} | "
                f"{r['acertos']} | {r['total']} | {pct(r['accuracy_pct'])}% |")
    add("")

    add("### 1.2 Accuracy por lote", "")
    lotes = sorted({r["lote"] for r in resumo if r["lote"] != "TOTAL"}, key=lambda x: int(x))
    add("| Cenário | " + " | ".join(f"L{l}" for l in lotes) + " |")
    add("|" + "---|" * (len(lotes) + 1))
    for cen in CENARIOS_ORDEM:
        if cen not in cenarios: continue
        cells = [CENARIOS_LABEL.get(cen, cen)]
        for l in lotes:
            m = [r for r in resumo if r["cenario"] == cen and r["lote"] == l]
            cells.append(f"{m[0]['acertos']}/{m[0]['total']} = {pct(m[0]['accuracy_pct'])}%" if m else "-")
        add("| " + " | ".join(cells) + " |")
    add("")

    add("### 1.3 Distribuição de status", "")
    add("| Cenário | ACERTO | ERRO | ERRO_SQL | ERRO_LLM |")
    add("|---|---|---|---|---|")
    for cen in CENARIOS_ORDEM:
        if cen not in cenarios: continue
        st = Counter(r["status"] for r in cenarios[cen].values())
        add(f"| {CENARIOS_LABEL[cen]} | {st.get('ACERTO', 0)} | {st.get('ERRO', 0)} "
            f"| {st.get('ERRO_SQL', 0)} | {st.get('ERRO_LLM', 0)} |")
    add("")

    add("## 2. Comparação zero-shot × few-shot", "")
    cont_p = Counter(r["padrao"] for r in comparativo)
    total = len(comparativo)
    add("| Padrão | Casos | % |")
    add("|---|---|---|")
    for p in PADROES_ORDEM:
        n = cont_p.get(p, 0)
        add(f"| {PADROES_LABEL[p]} (`{p}`) | {n} | {pct(f'{n/total*100:.1f}')}% |")
    add(f"| **Total** | **{total}** | **100,0%** |")
    add("")

    add("## 3. Observações", "")
    acc = {cen: next((r for r in resumo if r["cenario"] == cen and r["lote"] == "TOTAL"), None)
           for cen in CENARIOS_ORDEM}
    if acc["zero_shot"] and acc["few_shot"]:
        d = float(acc["few_shot"]["accuracy_pct"]) - float(acc["zero_shot"]["accuracy_pct"])
        add(f"**Saldo de zero-shot para few-shot:** {pct(f'{d:+.1f}')} pp "
            f"({acc['zero_shot']['acertos']} para {acc['few_shot']['acertos']} acertos).", "")
    ganhos = {}
    for l in lotes:
        z = next((r for r in resumo if r["cenario"] == "zero_shot" and r["lote"] == l), None)
        f = next((r for r in resumo if r["cenario"] == "few_shot" and r["lote"] == l), None)
        if z and f: ganhos[l] = f["acertos"] - z["acertos"]
    total_ganho = sum(v for v in ganhos.values() if v > 0)
    top2 = sorted([(l, v) for l, v in ganhos.items() if v > 0], key=lambda x: -x[1])[:2]
    if total_ganho > 0 and top2:
        soma = sum(v for _, v in top2)
        if len(top2) == 1:
            add(f"**Concentração do ganho:** L{top2[0][0]} ({top2[0][1]:+d}) responde por "
                f"{soma/total_ganho*100:.0f}% do ganho total do few-shot.", "")
        else:
            add(f"**Concentração do ganho:** L{top2[0][0]} ({top2[0][1]:+d}) e "
                f"L{top2[1][0]} ({top2[1][1]:+d}) somam {soma/total_ganho*100:.0f}% "
                f"do ganho total do few-shot.", "")
    regs = [(l, v) for l, v in ganhos.items() if v < 0]
    if regs:
        add("**Regressões (few-shot pior que zero-shot):**")
        for l, v in regs:
            add(f"- L{l}: {v:+d} acertos")
        add("")
    if acc["baseline"] and acc["few_shot"]:
        gap = float(acc["baseline"]["accuracy_pct"]) - float(acc["few_shot"]["accuracy_pct"])
        add(f"**Gap baseline × few-shot:** {pct(f'{gap:.1f}')} pp "
            f"(baseline {pct(acc['baseline']['accuracy_pct'])}%, "
            f"few-shot {pct(acc['few_shot']['accuracy_pct'])}%). "
            f"O baseline é teto otimista; o few-shot é piso honesto.", "")

    add("## 4. Erros classificados", "")
    if erros_stats:
        cont_e, cont_conf, detalhes, n_pares = erros_stats
        add(f"Total de pares com erro em ambas as vias: **{n_pares}**", "")
        add("Rascunho automático. **Precisa de revisão humana.**", "")
        add("Arquivos:")
        add("- `ERROS_CLASSIFICADOS_GERADO.csv` — não editar (sobrescrito)")
        add("- `ERROS_CLASSIFICADOS_REVISADO.csv` — editar este")
        add("")
        add("### 4.0 Distribuição gerada", "")
        add("| Classificação | Casos |")
        add("|---|---|")
        for cls, n in sorted(cont_e.items(), key=lambda x: -x[1]):
            add(f"| `{cls}` | {n} |")
        add("")
        add("**Confiança:**")
        for c in CONFIANCAS:
            add(f"- `{c}`: {cont_conf.get(c, 0)}")
        add("")
        add("### 4.1 Casos que precisam de revisão humana", "")
        n_ind = len(detalhes["indeterminado"])
        n_bai = len(detalhes["baixa"])
        add(f"**{n_ind + n_bai} casos** no total: {n_ind} indeterminado + {n_bai} baixa.", "")
        if n_ind == 0 and n_bai == 0:
            add("Nenhum caso precisa de revisão.", "")
        else:
            if detalhes["indeterminado"]:
                add(f"#### Indeterminado ({n_ind})", "")
                for d in detalhes["indeterminado"]:
                    add(f"**ID {d['id']}** (L{d['lote']}, `{d['categoria']}`)", "")
                    add(f"- Pergunta: {d['pergunta']}")
                    add(f"- SQL referência: `{_sql_norm(d['sql_referencia'])}`")
                    add(f"- SQL zero-shot: `{_sql_norm(d['sql_zero'])}`")
                    add(f"- SQL few-shot: `{_sql_norm(d['sql_few'])}`")
                    add("")
            if detalhes["baixa"]:
                add(f"#### Baixa confiança ({n_bai})", "")
                add("| ID | Classificação | Relato |")
                add("|---|---|---|")
                for d in detalhes["baixa"]:
                    add(f"| {d['id']} | `{d['classificacao']}` | {d['relato']} |")
                add("")
        add("**Ação:** editar `ERROS_CLASSIFICADOS_REVISADO.csv`.", "")
    else:
        add("Não gerado nesta execução.", "")

    add("## 5. Referências cruzadas", "")
    add("- `analise_resumo.csv` — accuracy por cenário × lote")
    add("- `analise_comparativo.csv` — par a par com SQL de referência")
    add("- `ERROS_CLASSIFICADOS_GERADO.csv` / `ERROS_CLASSIFICADOS_REVISADO.csv`")
    add("- `PERGUNTAS_INEDITAS/analise_estudo_caso.csv` — estudo de caso")
    add("- `PERGUNTAS_INEDITAS/ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv` — erros do estudo")
    add("- `RELATORIO_EXECUCAO.md` — análise completa da Tarefa 8")
    add("")

    return L

def gerar_secao_estudo_caso_md(linhas_estudo, metricas_estudo, metricas_300,
                               cont_est, cont_conf_est, n_erros_est):
    L = []
    def add(*linhas):
        for l in linhas: L.append(l)
    def pct(s): return s.replace(".", ",")
    def marca(v): return "✅" if v == "True" else "❌"

    add("## 6. Estudo de caso: 5 perguntas inéditas", "")
    add("Seção gerada apenas se a pasta `RESULTADOS/PERGUNTAS_INEDITAS/` existir. "
        "Objetivo: demonstrar empiricamente a assimetria baseline × LLM.", "")
    add("### 6.1 Resultado por pergunta", "")
    add("| ID | Lote | Categoria | Pergunta | Baseline | Zero-shot | Few-shot |")
    add("|---|---|---|---|---|---|---|")
    for r in linhas_estudo:
        add(f"| {r['id']} | L{r['lote']} | {r['categoria']} | {r['pergunta']} | "
            f"{marca(r['acertou_baseline'])} | {marca(r['acertou_zero_shot'])} | "
            f"{marca(r['acertou_few_shot'])} |")
    add("")
    add("### 6.2 Comparativo 300 pares × 5 inéditas", "")
    add("| Cenário | 300 pares | 5 inéditas | Retenção |")
    add("|---|---|---|---|")
    for cen in CENARIOS_ORDEM:
        m = metricas_estudo[cen]
        m300 = metricas_300.get(cen)
        if m300 is None or m300["total"] == 0: continue
        acc300 = m300["acertos"] / m300["total"] * 100
        acc5 = m["acertos"] / m["total"] * 100 if m["total"] else 0
        retencao = (acc5 / acc300 * 100) if acc300 else 0
        add(f"| {CENARIOS_LABEL[cen]} | {pct(f'{acc300:.1f}')}% ({m300['acertos']}/{m300['total']}) "
            f"| {pct(f'{acc5:.1f}')}% ({m['acertos']}/{m['total']}) "
            f"| {retencao:.0f}% |")
    add("")
    add("### 6.3 Leitura", "")
    base300 = metricas_300.get("baseline", {})
    base5 = metricas_estudo.get("baseline", {})
    few300 = metricas_300.get("few_shot", {})
    few5 = metricas_estudo.get("few_shot", {})
    if base300.get("total") and base5.get("total"):
        q300 = base300["acertos"] / base300["total"] * 100
        q5 = base5["acertos"] / base5["total"] * 100
        add(f"**Baseline:** caiu de {pct(f'{q300:.1f}')}% (300 pares) para "
            f"{pct(f'{q5:.1f}')}% (5 inéditas), variação de "
            f"{pct(f'{q5 - q300:+.1f}')} pp.", "")
    if few300.get("total") and few5.get("total"):
        q300 = few300["acertos"] / few300["total"] * 100
        q5 = few5["acertos"] / few5["total"] * 100
        add(f"**Few-shot:** caiu de {pct(f'{q300:.1f}')}% (300 pares) para "
            f"{pct(f'{q5:.1f}')}% (5 inéditas), variação de "
            f"{pct(f'{q5 - q300:+.1f}')} pp.", "")
    add("")
    add("### 6.4 Classificação dos erros do estudo de caso", "")
    add(f"**{n_erros_est}** erros (um por par que errou em cada cenário).", "")
    add("Arquivos:")
    add("- `ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv` — não editar (sobrescrito)")
    add("- `ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv` — editar este")
    add("")
    add("| Classificação | Casos |")
    add("|---|---|")
    for cls, n in sorted(cont_est.items(), key=lambda x: -x[1]):
        add(f"| `{cls}` | {n} |")
    add("")
    add("**Confiança:**")
    for c in ["alta", "indeterminado"]:
        add(f"- `{c}`: {cont_conf_est.get(c, 0)}")
    add("")
    add("### 6.5 Limitação", "")
    add("Amostra de 5 perguntas. Um acerto de diferença equivale a 20 pp. "
        "O resultado é **indicativo**, não estatisticamente significativo. "
        "Não é métrica principal; as 3 métricas oficiais permanecem como referência.", "")
    return "\n".join(L)

# ---- Auto-validacao ----
def validar_saida(gerados, resumo, comparativo, cenarios, estudo_rodou):
    ok = True
    for cen in CENARIOS_ORDEM:
        if cen not in cenarios: continue
        total_esperado = sum(1 for r in cenarios[cen].values() if r["acertou"] == "True")
        linha_total = next((r for r in resumo if r["cenario"] == cen and r["lote"] == "TOTAL"), None)
        if linha_total and int(linha_total["acertos"]) != total_esperado:
            print(f"  [FALHA] {cen}: resumo={linha_total['acertos']} vs contagem={total_esperado}")
            ok = False
    if "--comparativo" in gerados:
        n_pares = len(cenarios["zero_shot"])
        if len(comparativo) != n_pares:
            print(f"  [FALHA] comparativo: {len(comparativo)} vs {n_pares}")
            ok = False
        ids = [r["id"] for r in comparativo]
        if sorted(ids) != list(range(1, n_pares + 1)):
            print(f"  [FALHA] comparativo: IDs nao sao 1..{n_pares}")
            ok = False
        for r in comparativo:
            a_zero = r["acertou_zero_shot"] == "True"
            a_few = r["acertou_few_shot"] == "True"
            if r["padrao"] != classificar_padrao(a_zero, a_few):
                print(f"  [FALHA] id={r['id']}: padrao inconsistente")
                ok = False
                break
    if "--markdown" in gerados:
        caminho_md = os.path.join(DIR_RESULTADOS, "analise.md")
        if os.path.exists(caminho_md):
            with open(caminho_md, encoding="utf-8") as f:
                texto = f.read()
            for secao in SECOES_MD_BASE:
                if secao not in texto:
                    print(f"  [FALHA] analise.md: secao '{secao}' ausente")
                    ok = False
            if estudo_rodou and SECAO_MD_ESTUDO not in texto:
                print(f"  [FALHA] analise.md: secao '{SECAO_MD_ESTUDO}' ausente")
                ok = False
        else:
            print(f"  [FALHA] analise.md nao encontrado")
            ok = False
    if "--erros-classificados" in gerados:
        caminho = os.path.join(DIR_RESULTADOS, "ERROS_CLASSIFICADOS_GERADO.csv")
        if not os.path.exists(caminho):
            print(f"  [FALHA] ERROS_CLASSIFICADOS_GERADO.csv nao gerado")
            ok = False
        else:
            rows = list(csv.DictReader(open(caminho, encoding="utf-8")))
            n_esp = len([r for r in comparativo if r["padrao"] == "erros_ambos"])
            if len(rows) != n_esp:
                print(f"  [FALHA] erros: {len(rows)} vs {n_esp}")
                ok = False
    if estudo_rodou:
        if not os.path.exists(ARQ_ESTUDO_ANALISE):
            print(f"  [FALHA] analise_estudo_caso.csv nao gerado")
            ok = False
        if not os.path.exists(ARQ_ERROS_INEDITAS_GERADO):
            print(f"  [FALHA] ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv nao gerado")
            ok = False
    return ok

# ---- Main ----
def main():
    args = sys.argv[1:]
    FLAGS = {"--resumo", "--comparativo", "--markdown", "--erros-classificados", "--estudo-caso"}
    invalidas = [a for a in args if a.startswith("--") and a not in FLAGS]
    if invalidas:
        print(f"AVISO: flags invalidas ignoradas: {invalidas}")
    passed = set(args) & FLAGS
    if not passed:
        passed = set(FLAGS)
        modo = "todos (default)"
    else:
        modo = ", ".join(sorted(passed))

    print("=== ANALISE CONSOLIDADA ===")
    print(f"Resultados:  {os.path.abspath(DIR_RESULTADOS)}")
    print(f"CSV de teste:{os.path.abspath(ARQ_TESTE)}")
    print(f"Modo: {modo}")
    print()

    print("Validando arquivos de entrada...")
    if not validar_entrada():
        print("ERRO: validacao dos arquivos de entrada falhou.")
        sys.exit(1)
    print(f"  [OK] {len(ARQUIVOS_ENTRADA)} arquivos de entrada e 1 CSV de teste")
    print()

    print("Arquivos por cenario (declarados em ARQUIVOS_ENTRADA):")
    agrupado = defaultdict(list)
    for nome, cen in ARQUIVOS_ENTRADA:
        agrupado[cen].append(nome)
    for cen in CENARIOS_ORDEM:
        if cen in agrupado:
            print(f"  {cen}: {agrupado[cen]}")
    print()

    teste = carregar_teste()
    cenarios = carregar_cenarios()
    print(f"Calculando dados ({len(teste)} pares)...")
    resumo = calcular_resumo(cenarios)
    comparativo = calcular_comparativo(cenarios, teste)
    print()

    if "--resumo" in passed:
        print("Gerando analise_resumo.csv...")
        escrever_csv(os.path.join(DIR_RESULTADOS, "analise_resumo.csv"),
                     CAMPOS_RESUMO, resumo)
        print()

    if "--comparativo" in passed:
        print("Gerando analise_comparativo.csv...")
        escrever_csv(os.path.join(DIR_RESULTADOS, "analise_comparativo.csv"),
                     CAMPOS_COMPARATIVO, comparativo)
        print()

    erros_stats = None
    if "--erros-classificados" in passed:
        print("Gerando classificacao automatica de erros (300 pares)...")
        cont, cont_conf, detalhes, n = gerar_erros_classificados(comparativo)
        erros_stats = (cont, cont_conf, detalhes, n)
        print(f"  {n} pares com erro em ambas as vias")
        print()

    # Estudo de caso
    linhas_estudo, metricas_estudo = None, None
    cont_est, cont_conf_est, n_erros_est = None, None, 0
    estudo_rodou = False

    perguntas_existe = os.path.exists(ARQ_ESTUDO_PERGUNTAS)
    estudo_completo = estudo_de_caso_existe()

    if estudo_completo:
        print("Processando estudo de caso (5 perguntas ineditas)...")
        linhas_estudo, metricas_estudo = calcular_estudo_caso()
        escrever_csv(ARQ_ESTUDO_ANALISE, CAMPOS_ESTUDO_CASO, linhas_estudo)
        print()
        print("Gerando classificacao de erros do estudo de caso...")
        cont_est, cont_conf_est, n_erros_est = gerar_erros_classificados_estudo()
        print(f"  {n_erros_est} erros classificados")
        print()
        estudo_rodou = True
    elif perguntas_existe:
        print("AVISO: perguntas_ineditas.csv existe, mas os 3 CSVs de resultado")
        print("  (baseline.csv, zero_shot.csv, few_shot.csv) nao estao em PERGUNTAS_INEDITAS/.")
        print("  Rode os 3 scripts da Fase 4 antes de rodar o analise.py.")
        print("  Pulando estudo de caso.")
        print()
        if "--estudo-caso" in passed:
            sys.exit(1)
    # Se perguntas nao existe: silenciosamente pula (estudo nao configurado)

    if "--markdown" in passed:
        print("Gerando analise.md...")
        linhas_md = gerar_markdown(resumo, comparativo, cenarios, erros_stats)
        if estudo_rodou:
            metricas_300 = {}
            for cen in CENARIOS_ORDEM:
                if cen in cenarios:
                    total = len(cenarios[cen])
                    acertos = sum(1 for r in cenarios[cen].values() if r["acertou"] == "True")
                    metricas_300[cen] = {"acertos": acertos, "total": total}
            linhas_md.append("")
            secao6 = gerar_secao_estudo_caso_md(
                linhas_estudo, metricas_estudo, metricas_300,
                cont_est, cont_conf_est, n_erros_est
            )
            linhas_md.extend(secao6.split("\n"))
        escrever_markdown(os.path.join(DIR_RESULTADOS, "analise.md"), "\n".join(linhas_md))
        print()

    print("Verificando consistencia das saidas...")
    if validar_saida(passed, resumo, comparativo, cenarios, estudo_rodou):
        print("  [OK] Saidas consistentes")
    else:
        print("  [FALHA] Saidas inconsistentes")
        sys.exit(1)

    print("Concluido.")

if __name__ == "__main__":
    main()
# validacao_resultados_cenarios.py
# Valida a integridade dos CSVs de resultado do projeto, de forma generica.
# Construido em processo human-in-the-loop LLM-assisted (DeepSeek);
# aluno como curador e validador.
# Fluxo: descobre os conjuntos, valida cada um com o mesmo motor, imprime
# PASS/FAIL, exporta validacao_resultados.csv POR CONJUNTO. Nao toca o banco.
#
# Gate: se o CSV de referencia de um conjunto opcional nao existe, o conjunto e
# pulado silenciosamente (assume "nao configurado"). Se existe mas algum arquivo
# de resultado falta, e FALHA (estado inconsistente).

import csv, os, sys
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__))
DIR_RESULTADOS = os.path.join(BASE, "..", "RESULTADOS")
DIR_TESTES = os.path.join(BASE, "..", "TESTES")
DIR_ESTUDO = os.path.join(DIR_RESULTADOS, "PERGUNTAS_INEDITAS")

CONJUNTOS = [
    {
        "nome": "Conjunto principal (300 pares)",
        "referencia": os.path.join(DIR_TESTES, "conjunto_teste_ssp_rs.csv"),
        "arquivos": [
            (os.path.join(DIR_RESULTADOS, "baseline_lote1.csv"), "baseline"),
            (os.path.join(DIR_RESULTADOS, "baseline_lote2.csv"), "baseline"),
            (os.path.join(DIR_RESULTADOS, "baseline_lote3.csv"), "baseline"),
            (os.path.join(DIR_RESULTADOS, "baseline_lote4.csv"), "baseline"),
            (os.path.join(DIR_RESULTADOS, "baseline_lote5.csv"), "baseline"),
            (os.path.join(DIR_RESULTADOS, "zero_shot.csv"),      "zero_shot"),
            (os.path.join(DIR_RESULTADOS, "few_shot.csv"),       "few_shot"),
        ],
        "caminho_validacao": os.path.join(DIR_RESULTADOS, "validacao_resultados.csv"),
        "obrigatorio": True,
        "baseline_split_por_lote": True,
    },
    {
        "nome": "Estudo de caso (5 perguntas ineditas)",
        "referencia": os.path.join(DIR_TESTES, "perguntas_ineditas.csv"),
        "arquivos": [
            (os.path.join(DIR_ESTUDO, "baseline.csv"), "baseline"),
            (os.path.join(DIR_ESTUDO, "zero_shot.csv"), "zero_shot"),
            (os.path.join(DIR_ESTUDO, "few_shot.csv"),  "few_shot"),
        ],
        "caminho_validacao": os.path.join(DIR_ESTUDO, "validacao_resultados.csv"),
        "obrigatorio": False,
        "baseline_split_por_lote": False,
    },
]

CAMPOS_ESPERADOS = [
    "id", "lote", "categoria", "pergunta", "cenario",
    "sql_esperado", "sql_gerado", "resultado", "gabarito",
    "acertou", "status", "mensagem/erro", "tempo_s",
]

CENARIOS_VALIDOS = {"baseline", "zero_shot", "few_shot"}
STATUS_VALIDOS = {"ACERTO", "ERRO", "ERRO_SQL", "ERRO_LLM", "ERRO_EXTRACAO"}
TIMEOUT_MAX_S = 120.0

RESULTADOS = []
CONJUNTO_ATUAL = None
METRICAS_GLOBAIS = {}

def registrar(secao, descricao, ok, detalhe=""):
    RESULTADOS.append((CONJUNTO_ATUAL, secao, descricao, ok, detalhe))
    marca = "[PASS]" if ok else "[FAIL]"
    linha = f"{marca} {descricao}"
    if detalhe:
        linha += f" ({detalhe})"
    print(linha)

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

def rotulo(caminho):
    caminho = os.path.normpath(caminho)
    base = os.path.normpath(os.path.dirname(BASE))
    if caminho.startswith(base):
        return caminho[len(base)+1:].replace("\\", "/")
    return os.path.basename(caminho)

# ============================================================
# A. Estrutura dos arquivos
# ============================================================
def secao_a(arquivos_info):
    print("\n--- A. Estrutura dos arquivos ---")
    for nome_arq, cenario, caminho, linhas in arquivos_info:
        registrar("A", f"{nome_arq}: existe", os.path.exists(caminho))
        with open(caminho, encoding="utf-8") as f:
            header = next(csv.reader(f))
        registrar("A", f"{nome_arq}: header com {len(CAMPOS_ESPERADOS)} colunas na ordem",
                  header == CAMPOS_ESPERADOS,
                  f"recebido={header[:3]}..." if header != CAMPOS_ESPERADOS else "")
        registrar("A", f"{nome_arq}: tem registros", len(linhas) > 0, f"total={len(linhas)}")

def secao_b(arquivos_info, lotes_ref, categorias_ref):
    print("\n--- B. Valores dos campos ---")
    for nome_arq, cenario, caminho, linhas in arquivos_info:
        ids_inv, lotes_inv, cats_inv, cens_inv = [], [], [], []
        acertou_inv, status_inv, tempo_inv, sql_vazio = [], [], [], []
        for i, r in enumerate(linhas, start=2):
            try:
                pid = int(r["id"])
                if pid < 1: ids_inv.append(i)
            except (ValueError, KeyError):
                ids_inv.append(i)
            if r.get("lote", "").strip() not in lotes_ref:
                lotes_inv.append((i, r.get("lote", "")))
            if r.get("categoria", "").strip() not in categorias_ref:
                cats_inv.append((i, r.get("categoria", "")))
            cen = r.get("cenario", "").strip()
            if cen not in CENARIOS_VALIDOS:
                cens_inv.append((i, cen))
            elif cen != cenario:
                cens_inv.append((i, f"{cen} (esperado {cenario})"))
            if r.get("acertou", "").strip() not in {"True", "False"}:
                acertou_inv.append((i, r.get("acertou", "")))
            if r.get("status", "").strip() not in STATUS_VALIDOS:
                status_inv.append((i, r.get("status", "")))
            try:
                t = float(r.get("tempo_s", ""))
                if t < 0 or t > TIMEOUT_MAX_S:
                    tempo_inv.append((i, t))
            except (ValueError, TypeError):
                tempo_inv.append((i, r.get("tempo_s", "")))
            if not r.get("sql_esperado", "").strip():
                sql_vazio.append(i)
        registrar("B", f"{nome_arq}: id valido", len(ids_inv) == 0,
                  f"{len(ids_inv)} invalidos" if ids_inv else "")
        registrar("B", f"{nome_arq}: lote valido", len(lotes_inv) == 0,
                  f"{lotes_inv[:3]}" if lotes_inv else "")
        registrar("B", f"{nome_arq}: categoria valida", len(cats_inv) == 0,
                  f"{cats_inv[:3]}" if cats_inv else "")
        registrar("B", f"{nome_arq}: cenario valido", len(cens_inv) == 0,
                  f"{cens_inv[:3]}" if cens_inv else "")
        registrar("B", f"{nome_arq}: acertou em True/False", len(acertou_inv) == 0,
                  f"{acertou_inv[:3]}" if acertou_inv else "")
        registrar("B", f"{nome_arq}: status no enum", len(status_inv) == 0,
                  f"{status_inv[:3]}" if status_inv else "")
        registrar("B", f"{nome_arq}: tempo_s numerico e dentro do limite", len(tempo_inv) == 0,
                  f"{tempo_inv[:3]}" if tempo_inv else "")
        registrar("B", f"{nome_arq}: sql_esperado nao vazio", len(sql_vazio) == 0,
                  f"{len(sql_vazio)} vazios" if sql_vazio else "")

def secao_c(arquivos_info):
    print("\n--- C. Consistencia interna ---")
    for nome_arq, cenario, caminho, linhas in arquivos_info:
        contradicoes, acertos_sem_sql, ids = [], [], []
        for r in linhas:
            pid = int(r["id"])
            ids.append(pid)
            acertou = r["acertou"].strip()
            status = r["status"].strip()
            if acertou == "True" and status != "ACERTO":
                contradicoes.append((pid, acertou, status))
            if acertou == "False" and status == "ACERTO":
                contradicoes.append((pid, acertou, status))
            if status == "ACERTO" and not r["sql_gerado"].strip():
                acertos_sem_sql.append(pid)
        duplicados = [pid for pid, n in Counter(ids).items() if n > 1]
        registrar("C", f"{nome_arq}: acertou == (status == ACERTO)", len(contradicoes) == 0,
                  f"{contradicoes[:3]}" if contradicoes else "")
        registrar("C", f"{nome_arq}: ACERTO tem sql_gerado", len(acertos_sem_sql) == 0,
                  f"{acertos_sem_sql[:3]}" if acertos_sem_sql else "")
        registrar("C", f"{nome_arq}: IDs sem duplicata", len(duplicados) == 0,
                  f"{duplicados[:3]}" if duplicados else "")

def secao_d(arquivos_info, ref_por_id):
    print("\n--- D. Consistencia com o CSV de referencia ---")
    for nome_arq, cenario, caminho, linhas in arquivos_info:
        ids_fora, lote_div, cat_div, sql_div, gab_div = [], [], [], [], []
        for r in linhas:
            pid = int(r["id"])
            if pid not in ref_por_id:
                ids_fora.append(pid)
                continue
            ref = ref_por_id[pid]
            if r["lote"].strip() != ref["lote"].strip():
                lote_div.append((pid, r["lote"], ref["lote"]))
            if r["categoria"].strip() != ref["categoria"].strip():
                cat_div.append((pid, r["categoria"], ref["categoria"]))
            if r["sql_esperado"].strip() != ref.get("sql_referencia", "").strip():
                sql_div.append(pid)
            if r["gabarito"].strip() != ref.get("resultado_esperado", "").strip():
                gab_div.append(pid)
        registrar("D", f"{nome_arq}: todos os IDs existem no CSV de referencia",
                  len(ids_fora) == 0, f"{ids_fora[:3]}" if ids_fora else "")
        registrar("D", f"{nome_arq}: lote bate com CSV de referencia",
                  len(lote_div) == 0, f"{lote_div[:3]}" if lote_div else "")
        registrar("D", f"{nome_arq}: categoria bate com CSV de referencia",
                  len(cat_div) == 0, f"{cat_div[:3]}" if cat_div else "")
        registrar("D", f"{nome_arq}: sql_esperado == sql_referencia",
                  len(sql_div) == 0, f"{sql_div[:3]}" if sql_div else "")
        registrar("D", f"{nome_arq}: gabarito == resultado_esperado",
                  len(gab_div) == 0, f"{gab_div[:3]}" if gab_div else "")

def secao_e(arquivos_info, ids_ref, ref_por_id, baseline_split_por_lote):
    print("\n--- E. Cobertura e coesao entre arquivos ---")
    ids_por_cenario = {cen: set() for cen in CENARIOS_VALIDOS}
    for nome_arq, cenario, caminho, linhas in arquivos_info:
        for r in linhas:
            ids_por_cenario[cenario].add(int(r["id"]))
    for cen, ids in ids_por_cenario.items():
        if not ids: continue
        faltando = sorted(ids_ref - ids)
        sobrando = sorted(ids - ids_ref)
        registrar("E", f"{cen}: cobre todos os IDs do CSV de referencia",
                  len(faltando) == 0,
                  f"faltando={faltando[:5]}" if faltando else f"{len(ids)} IDs")
        registrar("E", f"{cen}: nenhum ID inventado",
                  len(sobrando) == 0,
                  f"sobrando={sobrando[:5]}" if sobrando else "")
    if ids_por_cenario["zero_shot"] and ids_por_cenario["few_shot"]:
        diff = ids_por_cenario["zero_shot"] ^ ids_por_cenario["few_shot"]
        registrar("E", "zero_shot e few_shot tem o mesmo conjunto de IDs",
                  len(diff) == 0, f"simetrico={sorted(diff)[:5]}" if diff else "")
    if baseline_split_por_lote:
        ids_por_lote_ref = {}
        for pid, ref in ref_por_id.items():
            ids_por_lote_ref.setdefault(ref["lote"].strip(), set()).add(pid)
        for nome_arq, cenario, caminho, linhas in arquivos_info:
            if cenario != "baseline": continue
            if not linhas: continue
            lote_arq = linhas[0]["lote"].strip()
            ids_arq = {int(r["id"]) for r in linhas}
            ids_lote_ref = ids_por_lote_ref.get(lote_arq, set())
            faltando = sorted(ids_lote_ref - ids_arq)
            sobrando = sorted(ids_arq - ids_lote_ref)
            registrar("E", f"{nome_arq}: cobre o lote {lote_arq} do CSV de referencia",
                      len(faltando) == 0, f"faltando={faltando[:3]}" if faltando else "")
            registrar("E", f"{nome_arq}: sem IDs de outro lote",
                      len(sobrando) == 0, f"sobrando={sobrando[:3]}" if sobrando else "")

def secao_f(arquivos_info, ref_por_id, nome_conj):
    print("\n--- F. Metricas dos resultados (informativo) ---")
    por_cenario = {cen: {"acertos": 0, "total": 0, "por_lote": Counter(), "status": Counter()}
                   for cen in CENARIOS_VALIDOS}
    for nome_arq, cenario, caminho, linhas in arquivos_info:
        for r in linhas:
            por_cenario[cenario]["total"] += 1
            if r["acertou"].strip() == "True":
                por_cenario[cenario]["acertos"] += 1
                por_cenario[cenario]["por_lote"][r["lote"].strip()] += 1
            por_cenario[cenario]["status"][r["status"].strip()] += 1
    contagem_por_lote_ref = Counter()
    for ref in ref_por_id.values():
        contagem_por_lote_ref[ref["lote"].strip()] += 1
    for cen, d in por_cenario.items():
        if d["total"] == 0: continue
        acc = d["acertos"] / d["total"] * 100
        print(f"  {cen}: {d['acertos']}/{d['total']} = {acc:.1f}%")
        for lote in sorted(d["por_lote"]):
            total_lote = contagem_por_lote_ref.get(lote, "?")
            print(f"    L{lote}: {d['por_lote'][lote]}/{total_lote}")
        print(f"    status: {dict(d['status'])}")
    METRICAS_GLOBAIS[nome_conj] = por_cenario

def exportar_resultados_csv(caminho, nome_conj):
    linhas = [(c, s, d, ok, det) for (c, s, d, ok, det) in RESULTADOS if c == nome_conj]
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    with open(caminho, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";", quoting=csv.QUOTE_MINIMAL)
        w.writerow(["conjunto", "secao", "descricao", "ok", "detalhe"])
        for conjunto, secao, desc, ok, detalhe in linhas:
            w.writerow([conjunto or "", secao, desc, "True" if ok else "False", detalhe])
    print(f"\nCSV de validacao: {caminho}")
    print(f"  {len(linhas)} checagens exportadas (deste conjunto)")

def validar_conjunto(conj):
    global CONJUNTO_ATUAL
    CONJUNTO_ATUAL = conj["nome"]
    print(f"\n{'=' * 70}")
    print(f"CONJUNTO: {conj['nome']}")
    print(f"{'=' * 70}")

    ref_caminho = conj["referencia"]
    if not os.path.exists(ref_caminho):
        if conj["obrigatorio"]:
            print(f"  [FALHA] CSV de referencia nao encontrado: {ref_caminho}")
            return False
        # Conjunto opcional sem referencia -> nao configurado. Silent skip.
        return True

    ref_linhas = carregar_csv(ref_caminho)
    ref_por_id = {int(r["id"]): r for r in ref_linhas}
    ids_ref = set(ref_por_id.keys())
    lotes_ref = {r["lote"].strip() for r in ref_linhas}
    categorias_ref = {r["categoria"].strip() for r in ref_linhas}
    print(f"Referencia: {rotulo(ref_caminho)} ({len(ref_por_id)} IDs, lotes={sorted(lotes_ref)})")

    # Referencia existe. Agora TODOS os arquivos de resultado sao obrigatorios.
    arquivos_info = []
    for caminho, cenario in conj["arquivos"]:
        if not os.path.exists(caminho):
            print(f"  [FALHA] arquivo nao encontrado: {rotulo(caminho)}")
            print(f"    (CSV de referencia existe, mas este arquivo de resultado nao)")
            return False
        linhas = carregar_csv(caminho)
        arquivos_info.append((rotulo(caminho), cenario, caminho, linhas))

    secao_a(arquivos_info)
    secao_b(arquivos_info, lotes_ref, categorias_ref)
    secao_c(arquivos_info)
    secao_d(arquivos_info, ref_por_id)
    secao_e(arquivos_info, ids_ref, ref_por_id, conj["baseline_split_por_lote"])
    secao_f(arquivos_info, ref_por_id, conj["nome"])

    exportar_resultados_csv(conj["caminho_validacao"], conj["nome"])

    ok_conj = all(ok for conj_nome, _, _, ok, _ in RESULTADOS if conj_nome == conj["nome"])
    return ok_conj

def sumario_final():
    total = len(RESULTADOS)
    aprovadas = sum(1 for r in RESULTADOS if r[3])
    falhas = total - aprovadas
    print("\n" + "=" * 70)
    print("=== RESUMO GERAL ===")
    print(f"Checagens: {total}")
    print(f"Aprovadas: {aprovadas}")
    print(f"Falhas:    {falhas}")
    if falhas == 0:
        print("Status:    TUDO OK")
        return 0
    print("Status:    FALHAS ENCONTRADAS")
    print("\nDetalhes:")
    for conjunto, secao, desc, ok, detalhe in RESULTADOS:
        if not ok:
            prefix = f"[{conjunto}] " if conjunto else ""
            print(f"  {prefix}[{secao}] {desc} ({detalhe})")
    return 1

def main():
    print("=== VALIDACAO DE RESULTADOS E CENARIOS ===")
    print(f"Base: {os.path.abspath(BASE)}")
    print(f"Conjuntos declarados: {len(CONJUNTOS)}")
    for i, c in enumerate(CONJUNTOS, 1):
        obrig = "obrigatorio" if c["obrigatorio"] else "opcional"
        print(f"  {i}. {c['nome']} ({obrig}, {len(c['arquivos'])} arquivos)")

    for conj in CONJUNTOS:
        validar_conjunto(conj)

    sys.exit(sumario_final())

if __name__ == "__main__":
    main()
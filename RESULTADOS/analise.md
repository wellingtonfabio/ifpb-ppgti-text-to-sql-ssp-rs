# Análise Consolidada — Projeto PLN 2026.2

**Data:** 16/11/2026

**Nota LLM-assisted:** este relatório foi gerado pelo `analise.py` em processo human-in-the-loop LLM-assisted (DeepSeek), com o aluno como curador e validador.

---

## 1. Números oficiais

### 1.1 Accuracy geral

| Cenário | Acertos | Total | Accuracy |
|---|---|---|---|
| Baseline | 281 | 300 | 93,7% |
| Zero-shot | 69 | 300 | 23,0% |
| Few-shot | 115 | 300 | 38,3% |

### 1.2 Accuracy por lote

| Cenário | L1 | L2 | L3 | L4 | L5 |
|---|---|---|---|---|---|
| Baseline | 56/60 = 93,3% | 55/60 = 91,7% | 60/60 = 100,0% | 60/60 = 100,0% | 50/60 = 83,3% |
| Zero-shot | 3/60 = 5,0% | 26/60 = 43,3% | 19/60 = 31,7% | 21/60 = 35,0% | 0/60 = 0,0% |
| Few-shot | 18/60 = 30,0% | 26/60 = 43,3% | 25/60 = 41,7% | 19/60 = 31,7% | 27/60 = 45,0% |

### 1.3 Distribuição de status

| Cenário | ACERTO | ERRO | ERRO_SQL | ERRO_LLM |
|---|---|---|---|---|
| Baseline | 281 | 19 | 0 | 0 |
| Zero-shot | 69 | 227 | 4 | 0 |
| Few-shot | 115 | 180 | 5 | 0 |

## 2. Comparação zero-shot × few-shot

| Padrão | Casos | % |
|---|---|---|
| Ambos acertaram (`acertos_ambos`) | 60 | 20,0% |
| Só zero-shot acertou (`acertos_zero_shot`) | 9 | 3,0% |
| Só few-shot acertou (`acertos_few_shot`) | 55 | 18,3% |
| Ambos erraram (`erros_ambos`) | 176 | 58,7% |
| **Total** | **300** | **100,0%** |

## 3. Observações

**Saldo de zero-shot para few-shot:** +15,3 pp (69 para 115 acertos).

**Concentração do ganho:** L5 (+27) e L1 (+15) somam 88% do ganho total do few-shot.

**Regressões (few-shot pior que zero-shot):**
- L4: -2 acertos

**Gap baseline × few-shot:** 55,4 pp (baseline 93,7%, few-shot 38,3%). O baseline é teto otimista; o few-shot é piso honesto.

## 4. Erros classificados

Total de pares com erro em ambas as vias: **176**

Rascunho automático. **Precisa de revisão humana.**

Arquivos:
- `ERROS_CLASSIFICADOS_GERADO.csv` — não editar (sobrescrito)
- `ERROS_CLASSIFICADOS_REVISADO.csv` — editar este

### 4.0 Distribuição gerada

| Classificação | Casos |
|---|---|
| `4i` | 96 |
| `4a` | 34 |
| `4f` | 19 |
| `4h` | 10 |
| `indeterminado` | 5 |
| `4l` | 5 |
| `4j` | 3 |
| `4g` | 2 |
| `3` | 2 |

**Confiança:**
- `alta`: 72
- `media`: 33
- `baixa`: 66
- `indeterminado`: 5

### 4.1 Casos que precisam de revisão humana

**71 casos** no total: 5 indeterminado + 66 baixa.

#### Indeterminado (5)

**ID 15** (L1, `filtro_simples`)

- Pergunta: Me diga quantas lesões corporais simples ou graves foram registradas
- SQL referência: `SELECT COUNT(*) FROM ocorrencia WHERE unaccent(tipo_enquadramento) ILIKE ANY (ARRAY[unaccent('LESAO CORPORAL'), unaccent('LESAO CORPORAL GRAVE')]);`
- SQL zero-shot: `SELECT COUNT(*) FROM ocorrencia WHERE tipo_enquadramento IN ('Lesão Corporal Simples', 'Lesão Corporal Grave');`
- SQL few-shot: `SELECT COUNT(*) FROM ocorrencia WHERE unaccent(tipo_enquadramento) ILIKE unaccent('LESIONES CORPORÁIS SIMPLES') OR unaccent(tipo_enquadramento) ILIKE unaccent('LESIONES CORPORÁIS GRAVES');`

**ID 16** (L1, `filtro_simples`)

- Pergunta: Em Porto Alegre ou Caxias do Sul, quantas ocorrências?
- SQL referência: `SELECT COUNT(*) FROM ocorrencia WHERE unaccent(municipio_fato) ILIKE ANY (ARRAY[unaccent('PORTO ALEGRE'), unaccent('CAXIAS DO SUL')]);`
- SQL zero-shot: `SELECT COUNT(*) FROM ocorrencia WHERE municipio_fato IN ('Porto Alegre', 'Caxias do Sul')`
- SQL few-shot: `SELECT SUM(CASE WHEN unaccent(municipio_fato) ILIKE unaccent('PORTO ALEGRE') THEN 1 ELSE 0 END) AS porto_alegre,         SUM(CASE WHEN unaccent(municipio_fato) ILIKE unaccent('CAXIAS DO SUL') THEN 1 ELSE 0 END) AS caxias_do_sul  FROM ocorrencia`

**ID 73** (L2, `filtro_temporal`)

- Pergunta: Quantas ocorrências foram registradas no período da tarde?
- SQL referência: `SELECT COUNT(*) FROM ocorrencia WHERE hora_fato >= '12:00:00' AND hora_fato <= '17:59:59';`
- SQL zero-shot: `SELECT COUNT(*) FROM ocorrencia WHERE hora_fato BETWEEN '12:00:00' AND '18:00:00'`
- SQL few-shot: `SELECT COUNT(*) FROM ocorrencia WHERE hora_fato BETWEEN '12:00:00' AND '18:00:00'`

**ID 75** (L2, `filtro_temporal`)

- Pergunta: Quantas ocorrências à tarde foram registradas em 2026?
- SQL referência: `SELECT COUNT(*) FROM ocorrencia WHERE EXTRACT(YEAR FROM data_fato) = 2026 AND hora_fato >= '12:00:00' AND hora_fato <= '17:59:59';`
- SQL zero-shot: `SELECT COUNT(*) FROM ocorrencia WHERE EXTRACT(YEAR FROM data_fato) = 2026 AND hora_fato > '12:00:00'`
- SQL few-shot: `SELECT COUNT(*) FROM ocorrencia WHERE EXTRACT(HOUR FROM hora_fato) >= 12 AND EXTRACT(YEAR FROM data_fato) = 2026`

**ID 206** (L4, `filtro_vitima`)

- Pergunta: Qual a contagem de vítimas com idade entre 0 e 17 por município?
- SQL referência: `SELECT o.municipio_fato, COUNT(*) FROM vitima v JOIN ocorrencia o ON v.ano_ocorrencia = o.ano_ocorrencia AND v.sequencia_ocorrencia = o.sequencia WHERE v.idade <= 17 GROUP BY o.municipio_fato;`
- SQL zero-shot: `SELECT COUNT(*) AS total, municipio_fato FROM vitima JOIN ocorrencia ON vitima.ano_ocorrencia = ocorrencia.ano_ocorrencia AND vitima.sequencia_ocorrencia = ocorrencia.sequencia WHERE idade BETWEEN 0 AND 17 GROUP BY municipio_fato ORDER BY total DESC, municipio_fato ASC`
- SQL few-shot: `SELECT o.municipio_fato, COUNT(*) AS total FROM vitima v JOIN ocorrencia o ON v.ano_ocorrencia = o.ano_ocorrencia AND v.sequencia_ocorrencia = o.sequencia WHERE v.idade BETWEEN 0 AND 17 GROUP BY o.municipio_fato ORDER BY total DESC, o.municipio_fato ASC`

#### Baixa confiança (66)

| ID | Classificação | Relato |
|---|---|---|
| 10 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: LIKE em vez de ILIKE |
| 23 | `4h` | zero: LIKE em vez de ILIKE; few: faltou ORDER BY |
| 24 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: faltou ORDER BY |
| 25 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: faltou ORDER BY |
| 26 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: faltou ORDER BY |
| 35 | `4h` | zero: LIKE em vez de ILIKE; few: faltou ORDER BY |
| 36 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 39 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: COUNT em pergunta de listagem |
| 41 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 42 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 43 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 45 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 46 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 48 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: COUNT em pergunta de listagem |
| 49 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 51 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 52 | `4f` | zero: SELECT * em vez de colunas especificas; few: ORDER BY sem tiebreaker |
| 53 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 54 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 55 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: ORDER BY sem tiebreaker |
| 56 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 57 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 59 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 60 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: JOIN com vitima sem necessidade |
| 115 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 117 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 119 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: SELECT * em vez de colunas especificas |
| 145 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: JOIN com vitima sem necessidade |
| 149 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: literal corrompido pelo modelo |
| 156 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: literal corrompido pelo modelo |
| 173 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: JOIN com vitima sem necessidade |
| 178 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: literal corrompido pelo modelo |
| 181 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: gabarito inconsistente: ref projeta 7, gerado projeta 3 |
| 182 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: gabarito inconsistente: ref projeta 7, gerado projeta 3 |
| 183 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: gabarito inconsistente: ref projeta 7, gerado projeta 3 |
| 185 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: gabarito inconsistente: ref projeta 7, gerado projeta 3 |
| 186 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: gabarito inconsistente: ref projeta 7, gerado projeta 3 |
| 187 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: gabarito inconsistente: ref projeta 7, gerado projeta 3 |
| 188 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: gabarito inconsistente: ref projeta 7, gerado projeta 3 |
| 189 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: gabarito inconsistente: ref projeta 7, gerado projeta 3 |
| 190 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: gabarito inconsistente: ref projeta 7, gerado projeta 3 |
| 192 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: gabarito inconsistente: ref projeta 7, gerado projeta 3 |
| 194 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: gabarito inconsistente: ref projeta 7, gerado projeta 3 |
| 197 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: gabarito inconsistente: ref projeta 7, gerado projeta 3 |
| 199 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: gabarito inconsistente: ref projeta 7, gerado projeta 3 |
| 200 | `3` | zero: gabarito inconsistente: ref projeta 7, gerado projeta 3; few: sem unaccent e com = em vez de ILIKE |
| 225 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |
| 232 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |
| 235 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |
| 238 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |
| 251 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: alucinou municipio 'são paulo' |
| 273 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: faltou ORDER BY |
| 275 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: LIKE em vez de ILIKE |
| 277 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: LIKE em vez de ILIKE |
| 278 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: faltou ORDER BY |
| 279 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: faltou ORDER BY |
| 281 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |
| 282 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |
| 283 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |
| 284 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |
| 285 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |
| 286 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |
| 297 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |
| 298 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |
| 299 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |
| 300 | `4i` | zero: sem unaccent e com = em vez de ILIKE; few: falta bairro IS NOT NULL |

**Ação:** editar `ERROS_CLASSIFICADOS_REVISADO.csv`.

## 5. Referências cruzadas

- `analise_resumo.csv` — accuracy por cenário × lote
- `analise_comparativo.csv` — par a par com SQL de referência
- `ERROS_CLASSIFICADOS_GERADO.csv` / `ERROS_CLASSIFICADOS_REVISADO.csv`
- `PERGUNTAS_INEDITAS/analise_estudo_caso.csv` — estudo de caso
- `PERGUNTAS_INEDITAS/ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv` — erros do estudo
- `RELATORIO_EXECUCAO.md` — análise completa da Tarefa 8


## 6. Estudo de caso: 5 perguntas inéditas

Seção gerada apenas se a pasta `RESULTADOS/PERGUNTAS_INEDITAS/` existir. Objetivo: demonstrar empiricamente a assimetria baseline × LLM.

### 6.1 Resultado por pergunta

| ID | Lote | Categoria | Pergunta | Baseline | Zero-shot | Few-shot |
|---|---|---|---|---|---|---|
| 1 | L1 | filtro_simples | Qual o volume de homicídios dolosos na capital gaúcha? | ❌ | ❌ | ✅ |
| 2 | L2 | filtro_temporal | Quantos furtos ocorreram na última semana de dezembro de 2025? | ❌ | ❌ | ❌ |
| 3 | L3 | agregacao | Quais os três meses com maior número de roubos em 2025? | ❌ | ❌ | ❌ |
| 4 | L4 | filtro_vitima | Qual a idade média das vítimas de feminicídio? | ❌ | ❌ | ❌ |
| 5 | L5 | filtro_bairro | Quais os 10 bairros de Canoas com mais ameaças? | ✅ | ❌ | ❌ |

### 6.2 Comparativo 300 pares × 5 inéditas

| Cenário | 300 pares | 5 inéditas | Retenção |
|---|---|---|---|
| Baseline | 93,7% (281/300) | 20,0% (1/5) | 21% |
| Zero-shot | 23,0% (69/300) | 0,0% (0/5) | 0% |
| Few-shot | 38,3% (115/300) | 20,0% (1/5) | 52% |

### 6.3 Leitura

**Baseline:** caiu de 93,7% (300 pares) para 20,0% (5 inéditas), variação de -73,7 pp.

**Few-shot:** caiu de 38,3% (300 pares) para 20,0% (5 inéditas), variação de -18,3 pp.


### 6.4 Classificação dos erros do estudo de caso

**13** erros (um por par que errou em cada cenário).

Arquivos:
- `ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv` — não editar (sobrescrito)
- `ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv` — editar este

| Classificação | Casos |
|---|---|
| `indeterminado` | 6 |
| `4i` | 5 |
| `4j` | 1 |
| `4n` | 1 |

**Confiança:**
- `alta`: 7
- `indeterminado`: 6

### 6.5 Limitação

Amostra de 5 perguntas. Um acerto de diferença equivale a 20 pp. O resultado é **indicativo**, não estatisticamente significativo. Não é métrica principal; as 3 métricas oficiais permanecem como referência.

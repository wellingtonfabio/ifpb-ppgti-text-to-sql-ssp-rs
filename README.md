# Perguntas em Português, Respostas em SQL: Avaliação de um LLM Local sobre Ocorrências Policiais

**Autores:** Wellington Fábio Oliveira e Silva (wellington.fabio@academico.ifpb.edu.br), Flávio Vinicius Zeferino de Farias (vinicius.flavio@academico.ifpb.edu.br)
**Disciplina:** Tópicos Avançados em Ciência de Dados (IFPB, Programa de Mestrado Profissional em TI, 2026.2)
**Docentes:** Damires Souza e Alex Cunha
**Data desta versão:** 07/12/2026

**Aviso:** este é um projeto da disciplina, não uma dissertação.

**Nota LLM-assisted:** este projeto foi construído em processo human-in-the-loop LLM-assisted (DeepSeek e Google Gemini), com os alunos como curadores e validadores de todos os artefatos.

---

## Sobre o projeto

Este repositório contém o código, os dados de teste, os resultados e a documentação do experimento de avaliação do modelo **Qwen2.5-Coder 7B** (via Ollama local) na tarefa de traduzir perguntas em português sobre ocorrências policiais da SSP-RS em consultas SQL corretas no PostgreSQL.

A métrica principal é **Execution Accuracy**: compara o resultado da execução do SQL gerado com o resultado do SQL de referência, não a forma textual do SQL.

O trabalho entrega 5 contribuições:

1. **Conjunto de teste** em português, 300 pares pergunta-SQL validados por execução.
2. **Regras** (script determinístico baseado em regras, intitulado `baseline.py`), com 5 configurações de tradução, como teto de comparação.
3. **Análise de erros** com 16 classificações e 7 achados.
4. **Protocolo reprodutível** com 214 checagens de integridade.
5. **Estudo de caso** com 5 perguntas inéditas que evidencia a assimetria regras × LLM.

---

## Resultados (confirmados em 16/11/2026)

### Números oficiais

| Via | Acertos | Accuracy |
|---|---|---|
| Regras | 281/300 | 93,7% |
| LLM zero-shot | 69/300 | 23,0% |
| LLM few-shot (5 exemplos) | **115/300** | **38,3%** |

**Leitura:** as regras são calibradas nos 300 pares (teto otimista). O LLM nunca viu nenhum par (piso honesto). A diferença mede o custo da calibração manual. O few-shot melhora o zero-shot em +15,3 pp, concentrado em L5 (bairro) e L1 (filtro simples).

**Confirmação por reexecução:** o ciclo completo de 8 comandos foi reexecutado em 16/11/2026 e reproduziu exatamente os 3 números, o estudo de caso e as 214/214 checagens de integridade. O few-shot = 115 é estável.

### Mapa de acertos e erros (300 pares)

| Padrão | Casos |
|---|---|
| Ambos acertaram | 60 |
| Só zero-shot acertou | 9 |
| Só few-shot acertou | 55 |
| Erros ambos | 176 |
| **Total** | **300** |

### Distribuição por lote

| Lote | Regras | Zero-shot | Few-shot |
|---|---|---|---|
| L1 (filtro_simples) | 56/60 = 93,3% | 3/60 = 5,0% | 18/60 = 30,0% |
| L2 (filtro_temporal) | 55/60 = 91,7% | 26/60 = 43,3% | 26/60 = 43,3% |
| L3 (agregacao) | 60/60 = 100,0% | 19/60 = 31,7% | 25/60 = 41,7% |
| L4 (filtro_vitima) | 60/60 = 100,0% | 21/60 = 35,0% | 19/60 = 31,7% |
| L5 (filtro_bairro) | 50/60 = 83,3% | 0/60 = 0,0% | 27/60 = 45,0% |
| **TOTAL** | **281/300 = 93,7%** | **69/300 = 23,0%** | **115/300 = 38,3%** |

### Estudo de caso (5 perguntas inéditas)

| Cenário | Acertos | Accuracy | Pergunta que acertou |
|---|---|---|---|
| Regras | **1/5** | **20,0%** | L5 (10 bairros de Canoas com mais ameaças) |
| Zero-shot | **0/5** | **0,0%** | nenhuma |
| Few-shot | **1/5** | **20,0%** | L1 (homicídios dolosos na capital gaúcha) |

**Descoberta principal:** cada acertador acertou uma pergunta diferente. As regras acertaram o ranking de bairro (têm regra explícita). O few-shot acertou o apelido "capital gaúcha" (generalização semântica). O zero-shot não acertou nenhuma. **A assimetria não é hierárquica, é de competências distintas.**

**Queda vs 300 pares:**

| Via | 300 pares | 5 inéditas | Retenção |
|---|---|---|---|
| Regras | 93,7% | 20,0% | 21% |
| Zero-shot | 23,0% | 0,0% | 0% |
| Few-shot | 38,3% | 20,0% | 52% |

**Limitação:** amostra de 5 perguntas. Um acerto de diferença equivale a 20 pp. O resultado é **indicativo**, não estatisticamente significativo. Não é métrica principal.

---

## Estrutura do repositório (50 arquivos versionados)

```
IFPB_PROJETO_PLN/
├── .gitignore                                           # Regras de exclusão do Git
├── README.md                                            # Este arquivo (visão geral)
│
├── DOCUMENTACAO/                                        # Documentação formal (2)
│   ├── RELATORIO.md                                     # Relatório técnico completo
│   └── TUTORIAL_INSTALACAO_EXECUCAO.md                  # Tutorial de reprodução (v1.5)
│
├── SCRIPTS/                                             # Código Python e notebook (10)
│   ├── baseline_lote1_filtro_simples.py
│   ├── baseline_lote2_filtro_temporal.py
│   ├── baseline_lote3_agregacao.py
│   ├── baseline_lote4_filtro_vitima.py
│   ├── baseline_lote5_filtro_bairro.py
│   ├── baseline.py                                      # Orquestrador dos 5 lotes
│   ├── avaliacao_llm.py                                 # Avaliação zero-shot e few-shot
│   ├── analise.py                                       # Análise consolidada
│   ├── validacao_resultados_cenarios.py                 # Validação de integridade (214 checagens)
│   └── inspecao_dados.ipynb                             # Notebook exploratório (histórico)
│
├── TESTES/                                              # Conjuntos de entrada (2)
│   ├── conjunto_teste_ssp_rs.csv                        # 300 pares, 9 colunas, cp1252
│   └── perguntas_ineditas.csv                           # 5 pares do estudo de caso
│
├── RESULTADOS/                                          # Artefatos gerados pelo ciclo (24)
│   ├── baseline_lote1.csv a baseline_lote5.csv
│   ├── zero_shot.csv + zero_shot.log
│   ├── few_shot.csv + few_shot.log
│   ├── validacao_resultados.csv                         # 150 checagens
│   ├── analise_resumo.csv
│   ├── analise_comparativo.csv
│   ├── analise.md
│   ├── ERROS_CLASSIFICADOS_GERADO.csv
│   ├── ERROS_CLASSIFICADOS_REVISADO.csv
│   └── PERGUNTAS_INEDITAS/                              # 9 artefatos do estudo de caso
│       ├── baseline.csv, zero_shot.csv, few_shot.csv (+ logs)
│       ├── validacao_resultados.csv                     # 64 checagens
│       ├── analise_estudo_caso.csv
│       ├── ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv
│       └── ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv
│
├── DATASET/                                             # Dados compactados (3)
│   ├── dump-ocorrencias_ssp_rs_pln-202611181549.zip     # Dump do banco PostgreSQL
│   ├── SPJ_DADOS_ABERTOS_OCORRENCIAS_JAN_DEZ_2025.zip   # CSV 2025 compactado
│   └── SPJ_DADOS_ABERTOS_OCORRENCIAS_JAN_SET_2026.zip   # CSV 2026 compactado
│
└── TRABALHO_ESCRITO/                                    # Artigo SBC (7)
    ├── artigo_text_to_sql_ssp_rs.pdf                    # Artigo compilado (PDF final)
    ├── main.tex                                         # Fonte LaTeX principal
    ├── referencias.bib                                  # Referências bibliográficas
    ├── caption2.sty, sbc-template.sty, sbc.bst          # Estilo oficial SBC
    └── figuras/diagrama_compacto.pdf                    # Diagrama vetorial da arquitetura
```

**Notas sobre a estrutura:**

- **`DOCUMENTACAO/`** concentra os 2 relatórios técnicos detalhados (`RELATORIO.md` e `TUTORIAL_INSTALACAO_EXECUCAO.md`).
- **`RESULTADOS/PERGUNTAS_INEDITAS/`** é criada automaticamente pelos scripts na primeira execução do estudo de caso.
- **`DATASET/`** contém o dump do PostgreSQL e os dois arquivos `.zip` compactados das ocorrências da SSP-RS. Os CSVs descompactados originais (225 MB + 123 MB) não são versionados por excederem o limite de 100 MB por arquivo do GitHub (ver seção "Download dos dados").
- **`TRABALHO_ESCRITO/`** contém tanto o PDF compilado (`artigo_text_to_sql_ssp_rs.pdf`) quanto os fontes LaTeX no padrão SBC (compilar com pdfLaTeX + BibTeX).
- **Os scripts funcionam em qualquer caminho**, desde que a estrutura interna (`SCRIPTS/`, `TESTES/`, `RESULTADOS/`) seja mantida (ver tutorial seção 6.2).

---

## Requisitos

**Hardware:**
- GPU NVIDIA com pelo menos 8 GB de VRAM (o projeto usou RTX 4060 Laptop)
- 16 GB de RAM
- ~20 GB de espaço em disco (banco + modelo + resultados)
- Windows 11 (ou Linux, com adaptações)

**Software:**
- PostgreSQL 18.6
- Python 3.14.3
- psycopg2-binary 2.9.13
- Ollama **0.40.16**
- Modelo `qwen2.5-coder:7b` (digest `dae161e27b0e90dd...`)

---

## Como reproduzir

**O passo a passo completo está em `DOCUMENTACAO/TUTORIAL_INSTALACAO_EXECUCAO.md` (v1.5).** Resumo:

### Visão de alto nível

1. **Instalar o ambiente** (PostgreSQL + Python + psycopg2 + Ollama + Qwen).
2. **Preparar os dados da SSP-RS** em `DATASET/` (descompactar os `.zip` fornecidos ou baixar da fonte oficial).
3. **Restaurar o dump** (`DATASET/dump-ocorrencias_ssp_rs_pln-202611181549.zip`) no PostgreSQL.
4. **Manter a estrutura de pastas** `SCRIPTS/`, `TESTES/`, `RESULTADOS/`, `DOCUMENTACAO/`, `DATASET/`, `TRABALHO_ESCRITO/`.
5. **Rodar os 8 comandos** na ordem obrigatória.
6. **Ler e analisar os resultados** em `RESULTADOS/analise.md` ou nos CSVs.

**Tempo total:** ~50 min de execução + 30–60 min de setup.

### Os 8 comandos (ordem obrigatória)

```
cd /d C:\CAMINHO\DO\PROJETO\SCRIPTS

EXECUÇÃO (toca o banco):
  1. python baseline.py --senha "SUA_SENHA"
  2. python avaliacao_llm.py --cenario zero_shot --senha "SUA_SENHA" --fresh
  3. python avaliacao_llm.py --cenario few_shot --senha "SUA_SENHA" --fresh

ESTUDO DE CASO (se perguntas_ineditas.csv existir):
  4. python baseline.py --entrada ..\TESTES\perguntas_ineditas.csv --saida ..\RESULTADOS\PERGUNTAS_INEDITAS\baseline.csv --senha "SUA_SENHA"
  5. python avaliacao_llm.py --cenario zero_shot --entrada ..\TESTES\perguntas_ineditas.csv --saida ..\RESULTADOS\PERGUNTAS_INEDITAS\zero_shot.csv --senha "SUA_SENHA" --fresh
  6. python avaliacao_llm.py --cenario few_shot --entrada ..\TESTES\perguntas_ineditas.csv --saida ..\RESULTADOS\PERGUNTAS_INEDITAS\few_shot.csv --senha "SUA_SENHA" --fresh

VALIDAÇÃO (só lê CSVs, sem banco):
  7. python validacao_resultados_cenarios.py

ANÁLISE (só lê CSVs, sem banco):
  8. python analise.py
```

**Saída esperada:** 281/300, 69/300, 115/300 (300 pares); 1/5, 0/5, 1/5 (estudo); 214/214 PASS (validação); `[OK] Saidas consistentes` (análise).

**Para detalhes** (tempos, artefatos gerados, troubleshooting, como ler os resultados): ver o tutorial.

---

## Download dos dados

Os CSVs descompactados originais da SSP-RS **não são versionados neste repositório** (225 MB + 123 MB ultrapassam o limite do GitHub), mas suas versões compactadas encontram-se em `DATASET/` (`SPJ_DADOS_ABERTOS_OCORRENCIAS_JAN_DEZ_2025.zip` e `SPJ_DADOS_ABERTOS_OCORRENCIAS_JAN_SET_2026.zip`). Caso prefira baixar diretamente da fonte oficial, acesse:

**https://www.ssp.rs.gov.br/dados-abertos**

Baixe:
- Ocorrências jan–dez 2025
- Ocorrências jan–set 2026

E coloque em `DATASET/`:
- `DATASET/SPJ_DADOS_ABERTOS_OCORRENCIAS_JAN_DEZ_2025.csv`
- `DATASET/SPJ_DADOS_ABERTOS_OCORRENCIAS_JAN_SET_2026.csv`

**Características:** encoding Latin-1 (`cp1252`), separador `;`, até 183 colunas no arquivo de 2025 (vítimas em triplas repetidas).

**Importante:** os CSVs não são lidos pelos scripts de execução. O banco é restaurado a partir do dump (`dump-ocorrencias_ssp_rs_pln-202611181549.zip`). Os CSVs servem para auditoria e re-normalização futura.

---

## Documentação

| Documento | O que tem |
|---|---|
| `README.md` | Visão geral do projeto e resumo dos resultados (este arquivo) |
| `DOCUMENTACAO/TUTORIAL_INSTALACAO_EXECUCAO.md` (v1.5) | Reprodução do zero, com verificação a cada etapa, leitura e análise dos resultados |
| `DOCUMENTACAO/RELATORIO.md` (v1.5) | Relatório completo (metodologia, resultados, discussão, limitações, Apêndice A com a estrutura de funções dos scripts) |
| `TRABALHO_ESCRITO/artigo_text_to_sql_ssp_rs.pdf` | Artigo científico formatado no padrão SBC (PDF final) |
| `TRABALHO_ESCRITO/main.tex` + `referencias.bib` | Fontes LaTeX do artigo SBC |

---

## Metodologia em uma página

**Tarefa:** Text-to-SQL monolíngue (português → SQL PostgreSQL).

**Base:** ocorrências policiais da SSP-RS (2025 + 2026 jan-set). 1.354.884 ocorrências, 1.196.825 vítimas, preparadas em duas tabelas (Primeira Forma Normal).

**Conjunto de teste:** 300 pares pergunta-SQL, 60 por categoria, 5 categorias (filtro simples, filtro temporal, agregação, filtro por vítima, filtro por bairro). SQL de referência validado por execução. Construção human-in-the-loop LLM-assisted.

**Estudo de caso:** 5 perguntas inéditas, 1 por categoria, construções linguísticas novas. SQL de referência validado. Executado nos 3 cenários.

**Modelo:** Qwen2.5-Coder 7B, Q4_K_M, via Ollama 0.40.16. `temperature=0`, `num_predict=512`.

**Estratégias:**
- **Regras:** script determinístico baseado em regras (5 lotes). Calibrado nos 300 pares (teto otimista).
- **Zero-shot:** schema anotado + pergunta.
- **Few-shot:** schema anotado + 5 exemplos (1 por categoria) + pergunta.

**Métrica:** Execution Accuracy. Compara o **resultado** da execução do SQL gerado com o do SQL de referência, não o texto. Modos: `int` (contagens), `multiset` (listagens sem ordem), `ordenada` (rankings), `float` (médias, só no estudo).

**Fundamentação:** Spider (Yu et al., 2018), Finegan-Dollak et al. (2018), BIRD (Li et al., 2023), Beskorovainyi (2026).

---

## Análise de erros (resumo)

A análise dos 176 pares que erraram em ambas as vias identificou **16 classificações** de erro e **7 achados**. As três classificações mais frequentes:

| Classificação | Casos |
|---|---|
| 4i: sem unaccent ou match exato em vez de parcial | 95 |
| 4f: SELECT * ou projeção excessiva | 70 |
| 4a: "crime" como conceito, sem grupo_fato='CRIMES' | 57 |

**Os 7 achados:**

1. **Concentração do ganho:** 55 acertos few-shot concentram-se em L5 (27) e L1 (17) = 80%.
2. **Mecanismo em L5:** zero-shot errava em 3 dimensões simultâneas.
3. **Cópia rígida de padrões:** few-shot reproduz padrões literais dos exemplos (caixa alta, projeção excessiva).
4. **Sub-exemplificação:** few-shot não ensina o que omite ("crime" sem filtro de grupo persiste em 57 casos).
5. **Alucinação:** few-shot inventa "SÃO PAULO" (ID 251) e "CURIÚVA" (ID 255), em 2 casos confirmados.
6. **Gabarito inconsistente em L4:** 30 dos 36 erros são ambiguidade do gabarito.
7. **Corrupção de literal:** **6 casos** de textos deformados pelo few-shot (IDs 148, 149, 156, 176, 178, 180): `'LEÃOESO'` (148, 180), `'AMEA%C%C'` (149, 156, 178) e `'%LESÃO CORPORESCA%'` (176).

**Classificação por par (aproximação):**
- `ERROS_CLASSIFICADOS_GERADO.csv` (176 linhas, 300 pares). **Não editar** (sobrescrito).
- `ERROS_CLASSIFICADOS_REVISADO.csv` (editável, revisão humana pendente).
- `ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv` (13 linhas, estudo de caso).
- `ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv` (editável, revisão humana pendente).

**Ressalva:** a classificação por par força um rótulo único, então super-representa 4i e não captura sobreposição. A tabela das 16 classificações (com sobreposição) é a referência metodológica oficial. Uma limitação conhecida: a classificação automática do `analise.py` não marca 4q quando o SQL de referência também tem `%` no meio de letras (caso das referências com `LIKE '%X%'`); nesses casos, a corrupção aparece no relato, mas o rótulo fica 4i.

---

## Limitações declaradas

1. **Assimetria regras × LLM:** regras calibradas nos 300 pares, LLM nunca viu. A pergunta não é "quem é melhor?", mas "qual a diferença e por quê?".
2. **k=5 few-shot:** justificado por cobertura de categorias. Não foi conduzido estudo de ablação (k=3, k=10).
3. **Domínio único:** SSP-RS. Não há generalização para outros domínios.
4. **Sem RAG, sem fine-tuning:** declarado como trabalho futuro.
5. **Gabarito inconsistente em L4:** 30 dos 36 erros são ambiguidade do gabarito.
6. **Não-determinismo:** 116 em 12/11/2026, 115 em 15/11 e 16/11/2026. 115 é o oficial.
7. **Classificação por par é aproximação:** 71 casos de revisão humana pendente (300 pares) + 13 casos (estudo).
8. **Estudo de caso com 5 perguntas:** amostra pequena, resultado indicativo.
9. **CSV de teste com ~68 hashes desatualizados** (não afeta a métrica).

---

## Objetivos específicos da Proposta (cumprimento)

| # | Objetivo | Status |
|---|---|---|
| 1 | Conjunto de teste de 300 perguntas | ✅ Concluído |
| 2 | Comparar zero-shot, few-shot e regras | ✅ Concluído (281, 69, 115) |
| 3 | Medir Execution Accuracy geral e por categoria | ✅ Concluído |
| 4 | Categorizar e quantificar os erros | ✅ Concluído (16 classificações + 7 achados + estudo) |
| 5 | Analisar ausência de texto longo | ✅ Concluído (RELATORIO.md, seção 11.7) |

**Nenhum objetivo específico está pendente.**

---

## Trabalho futuro

1. Fine-tuning do modelo com os 300 pares.
2. RAG sobre os 300 pares (buscar exemplos similares por similaridade).
3. Estudo de ablação de k (few-shot com 3, 7, 10 exemplos).
4. Comparação com outros modelos locais e arquiteturas especializadas em Text-to-SQL ou domínios específicos.
5. Aplicação do pipeline a outros domínios.
6. Aplicação a uma base com relatos em texto livre.
7. Avaliação de legibilidade do SQL (não apenas execução).
8. Distribuição empírica do few-shot (10+ rodadas, desvio-padrão, IC).
9. Combinação de pós-processamento por regras com a generalização semântica do LLM.

---

## Licença

A definir.

---

## Contato

Wellington Fábio Oliveira e Silva — wellington.fabio@academico.ifpb.edu.br
Flávio Vinicius Zeferino de Farias — vinicius.flavio@academico.ifpb.edu.br
Mestrado Profissional em Tecnologia da Informação (IFPB)
Disciplina: Tópicos Avançados em Ciência de Dados (2026.2)
# Perguntas em Português, Respostas em SQL: Avaliação de um LLM Local sobre Ocorrências Policiais

**Relatório Completo — v1.5**

**Autores:** Wellington Fábio Oliveira e Silva, Flávio Vinicius Zeferino de Farias
**Disciplina:** Tópicos Avançados em Ciência de Dados
**Programa:** Mestrado Profissional em Tecnologia da Informação (IFPB)
**Período:** 2026.2
**Docentes:** Damires Souza e Alex Cunha
**Data:** 07/12/2026

**Nota LLM-assisted:** este relatório foi construído em processo human-in-the-loop LLM-assisted (DeepSeek e Google Gemini), com os alunos como curadores e validadores.

**Aviso:** este é um projeto da disciplina, não uma dissertação.

**Sobre esta versão (v1.5, 07/12/2026):** esta versão unifica o Relatório Técnico Completo (v0.97) e o Relatório de Execução, sem redundâncias, e adota a nomenclatura **Regras** (script determinístico baseado em regras, intitulado `baseline.py`). **Nomes de arquivos, scripts, colunas de dados e valores de cenário permanecem inalterados** (`baseline.py`, `baseline_lote1.csv`, `PERGUNTAS_INEDITAS/baseline.csv`, `cenario=baseline`). Nenhum script foi alterado. Os números oficiais (281 / 69 / 115) foram regenerados e confirmados em 16/11/2026. A taxonomia de erros foi verificada contra os CSVs atuais: são **6 casos de corrupção de literal** (IDs 148, 149, 156, 176, 178, 180) e **2 casos de alucinação de município** (IDs 251 e 255). Esta versão inclui o **Apêndice A** (estrutura de funções dos 5 scripts principais) e o Cap. 12.6 e 12.7 **sem menção a arquivos que não fazem parte do pacote entregue**.

---

## Sumário

1. [Identificação e visão geral](#capítulo-1--identificação-e-visão-geral)
2. [Introdução](#capítulo-2--introdução)
3. [Fundamentação teórica](#capítulo-3--fundamentação-teórica)
4. [Trabalhos relacionados](#capítulo-4--trabalhos-relacionados)
5. [Metodologia](#capítulo-5--metodologia)
6. [Ambiente experimental](#capítulo-6--ambiente-experimental)
7. [Scripts e execução](#capítulo-7--scripts-e-execução)
8. [Resultados](#capítulo-8--resultados)
9. [Análise de erros](#capítulo-9--análise-de-erros)
10. [Estudo de caso](#capítulo-10--estudo-de-caso)
11. [Discussão](#capítulo-11--discussão)
12. [Cronologia da execução](#capítulo-12--cronologia-da-execução)
13. [Conclusão](#capítulo-13--conclusão)
14. [Trabalhos futuros](#capítulo-14--trabalhos-futuros)
15. [Referências](#capítulo-15--referências)
16. [Apêndice A — Estrutura de Funções dos Scripts](#apêndice-a--estrutura-de-funções-dos-scripts)

---

## Capítulo 1 — Identificação e visão geral

### 1.1 O que é

O projeto avalia o modelo **Qwen2.5-Coder 7B** (via Ollama local) na tarefa de traduzir perguntas em português sobre ocorrências policiais da SSP-RS em consultas SQL corretas no PostgreSQL. A avaliação usa **Execution Accuracy**, que compara o resultado da execução do SQL gerado com o resultado do SQL de referência, não o texto.

O projeto compara três abordagens: as **Regras** (script determinístico baseado em regras, intitulado `baseline.py`), o **zero-shot** e o **few-shot**.

### 1.2 Por que existe

Dados públicos em formato tabular são abundantes, mas o acesso efetivo depende de quem sabe SQL. Analistas de domínio, gestores e pesquisadores que formulam as perguntas relevantes ficam dependentes de intermediários técnicos. O projeto viabiliza consultas objetivas sobre ocorrências policiais sem exigir conhecimento de SQL.

### 1.3 Os 3 números oficiais

| Via | Acertos | Accuracy |
|---|---|---|
| **Regras** | **281/300** | **93,7%** |
| **LLM zero-shot** | **69/300** | **23,0%** |
| **LLM few-shot** | **115/300** | **38,3%** |

As Regras são **teto otimista** (regras calibradas nos 300 pares). Os LLMs são **piso honesto** (nunca viram os pares).

### 1.4 Estudo de caso (5 perguntas inéditas)

| Cenário | Acertos | Pergunta que acertou |
|---|---|---|
| Regras | 1/5 (20,0%) | L5 (ranking de bairro) |
| Zero-shot | 0/5 (0,0%) | nenhuma |
| Few-shot | 1/5 (20,0%) | L1 (apelido "capital gaúcha") |

**Descoberta:** cada acertador acertou uma pergunta diferente. A assimetria não é hierárquica; é de competências distintas (padrão vs. semântica).

### 1.5 As 5 contribuições

1. **Conjunto de teste** em português, 300 pares pergunta-SQL, validado por execução.
2. **Regras** (script determinístico baseado em regras), com 5 configurações de tradução, servindo como teto de comparação.
3. **Análise de erros** com 16 classificações e 7 achados.
4. **Protocolo reprodutível** com 214 checagens de integridade.
5. **Estudo de caso** com 5 perguntas inéditas que evidencia a assimetria regras × LLM.

### 1.6 O que o trabalho entrega

- `TESTES/conjunto_teste_ssp_rs.csv` (300 pares)
- `TESTES/perguntas_ineditas.csv` (5 pares do estudo de caso)
- 9 scripts comentados em `SCRIPTS/`
- 24 artefatos em `RESULTADOS/` (15 dos 300 pares + 9 do estudo)
- 214 checagens de integridade (150 dos 300 pares + 64 do estudo)
- `README.md` na raiz; tutorial de reprodução (v1.6) e este relatório em `DOCUMENTACAO/`
- Artigo SBC em LaTeX e PDF compilado em `TRABALHO_ESCRITO/` (versão final de 29/11/2026)

---

## Capítulo 2 — Introdução

### 2.1 Motivação

A disponibilidade de dados públicos em formato tabular cresceu nas últimas décadas, mas o acesso efetivo continua restrito a quem domina linguagens e técnicas de consulta. Em bancos relacionais, a extração de informação depende da escrita de SQL, habilidade concentrada em profissionais de tecnologia. Analistas de domínio, gestores e pesquisadores que formulam as perguntas relevantes ficam dependentes de intermediários técnicos.

No contexto de segurança pública, esse gargalo é sensível: perguntas como "quantos furtos de veículo ocorreram em determinado município em janeiro de 2025?" ou "qual município concentra mais ameaças?" são típicas da rotina de análise e hoje dependem de um profissional de TI para serem respondidas. A relevância de o SQL gerado ser não apenas executável, mas legível e revisável por humano, é discutida por Gatterbauer (2026). A necessidade de investigações em português e em domínios reais é reforçada pelo fato de que os benchmarks Spider (Yu et al., 2018) e BIRD (Li et al., 2023) foram construídos em inglês.

### 2.2 Definição do problema

Dado o schema de ocorrências policiais da Secretaria de Segurança Pública do Rio Grande do Sul (SSP-RS) e uma pergunta em português formulada por um analista sem domínio de SQL, o problema é gerar automaticamente a consulta SQL que recupere o resultado correto. Como consultas sintaticamente distintas podem produzir respostas equivalentes, a avaliação adota Execution Accuracy, alinhada ao padrão do Spider (Yu et al., 2018) e ao cuidado metodológico de Finegan-Dollak et al. (2018).

Duas questões orientam a investigação:

- **QP1:** qual o desempenho geral de um LLM local de código aberto nessa tarefa?
- **QP2:** em quais categorias de pergunta o desempenho se degrada e por quê?

### 2.3 Objetivo geral

Avaliar a viabilidade de um LLM local (Qwen2.5-Coder 7B, via Ollama) para traduzir perguntas em português sobre ocorrências policiais provenientes dos dados abertos da SSP-RS em consultas SQL corretas, medindo o desempenho geral e por categoria de pergunta e identificando os tipos de erro mais frequentes.

### 2.4 Objetivos específicos

1. Construir um conjunto de teste de 300 perguntas em português com SQL de referência, estratificado em cinco categorias (filtro simples, filtro temporal, agregação com COUNT e GROUP BY, filtro por vítima e filtro por bairro).
2. Comparar o desempenho do modelo em dois cenários de instrução (zero-shot e few-shot com schema anotado) contra as Regras.
3. Medir Execution Accuracy geral e por categoria.
4. Categorizar e quantificar os erros.
5. Analisar em que medida a ausência de texto longo nos dados abertos atuais restringe o escopo do trabalho.

### 2.5 Estrutura deste relatório

O Capítulo 3 apresenta a fundamentação teórica. O Capítulo 4 discute os trabalhos relacionados. O Capítulo 5 detalha a metodologia. O Capítulo 6 descreve o ambiente experimental. O Capítulo 7 cataloga os scripts e a ordem de execução. O Capítulo 8 apresenta os resultados. O Capítulo 9 analisa os erros. O Capítulo 10 detalha o estudo de caso. O Capítulo 11 discute os achados. O Capítulo 12 registra a cronologia. O Capítulo 13 conclui. O Capítulo 14 aponta trabalhos futuros. O Capítulo 15 lista as referências. O Apêndice A descreve a estrutura de funções dos scripts.

---

## Capítulo 3 — Fundamentação teórica

### 3.1 Text-to-SQL

Text-to-SQL é a tarefa de traduzir uma pergunta em linguagem natural em uma consulta SQL executável sobre um banco de dados. A literatura da área consolidou três elementos: benchmarks multi-domínio, métricas de avaliação por execução e estratégias de prompting com schema anotado.

### 3.2 Execution Accuracy

A métrica principal do projeto é Execution Accuracy, que compara o resultado da execução do SQL gerado com o resultado do SQL de referência. O modo de comparação é declarado no CSV de teste em quatro variantes:

| Prefixo | Modo | Como compara |
|---|---|---|
| `multiset_sha256=` | multiset | Serializa, ordena as linhas, calcula hash, compara |
| `ordenada_sha256=` | ordenada | Serializa sem ordenar, calcula hash, compara |
| `float=` | float | Compara `round(valor, 2)` dos dois lados |
| (inteiro) | int | Compara o inteiro direto |

A serialização canônica mapeia NULL para `@@NULL@@`, separa colunas por `|`, linhas por `\n`, e reduz o resultado a SHA-256 em UTF-8. Consultas sintaticamente distintas que retornam o mesmo resultado contam como acerto.

### 3.3 Zero-shot e few-shot

A estratégia zero-shot fornece ao modelo apenas o schema anotado e a pergunta. A estratégia few-shot acrescenta exemplos resolvidos antes da pergunta-alvo. O número de exemplos (k) não é prescrito pelas referências centrais do projeto; a escolha de k=5 é justificada por cobertura de categorias (1 exemplo por lote) e pela restrição de contexto do Ollama (4.096 tokens efetivos).

### 3.4 Regras (script determinístico)

As Regras (script determinístico baseado em regras, intitulado `baseline.py`) são um sistema implementado em Python que recebe uma pergunta em português, extrai parâmetros por dicionários e regras, monta o SQL correspondente a partir de templates, executa no PostgreSQL e compara o resultado com o SQL de referência. Produz sempre o mesmo SQL para a mesma pergunta, sem amostragem, sem aprendizado e sem modelo de linguagem. É construído para servir como teto de comparação ao LLM.

### 3.5 Assimetria regras × LLM

As Regras foram calibradas nos 300 pares do conjunto de teste (teto otimista). O LLM nunca viu nenhum par. A comparação é assimétrica por design. A pergunta de pesquisa não é "quem é melhor?", mas "qual a diferença e por quê?". O estudo de caso com 5 perguntas inéditas (Capítulo 10) evidencia empiricamente essa assimetria, com a descoberta adicional de que **cada via acerta uma competência diferente** (não é hierárquico).

---

## Capítulo 4 — Trabalhos relacionados

### 4.1 Benchmarks e avaliação

**Spider.** Yu et al. (2018) apresentam o Spider, benchmark de grande escala para tarefas de parsing semântico e Text-to-SQL em múltiplos domínios. O Spider consolidou a avaliação por Execution Accuracy e estabeleceu a prática de fornecer o schema no prompt. O benchmark é integralmente em inglês e voltado a bancos de dados genéricos.

**BIRD.** Li et al. (2023) propõem o BIRD, benchmark com foco nas capacidades de LLMs em Text-to-SQL sobre bases de maior escala e complexidade. Os autores mostram que o desempenho dos modelos cai significativamente quando o schema é grande e quando a pergunta exige conhecimento externo ao banco. O BIRD também evidencia que a maioria dos LLMs é avaliada predominantemente em inglês.

**Finegan-Dollak et al.** Finegan-Dollak et al. (2018) discutem a metodologia de avaliação e mostram que a comparação textual de SQL gera falsos negativos. Propõem a serialização canônica do resultado, que o projeto adota.

### 4.2 Abordagens e resultados na literatura

**TeCoD.** Jivani et al. (2025) demonstram que o aproveitamento de templates recorrentes em cargas rotuladas eleva a precisão em consultas com padrões repetidos, fundamentando o uso de uma abordagem baseada em templates (as Regras) neste estudo.

**Liu e Xu.** Liu e Xu (2025) organizam os métodos de Text-to-SQL em quatro paradigmas: baseados em regras, em aprendizado de máquina, em modelos de linguagem pré-treinados (PLMs) e em LLMs.

**Gatterbauer.** Gatterbauer (2026) destaca a importância do SQL legível e revisável por humano, sustentando a escolha do SQL das Regras simples e auditável.

**AedesTAG.** Oliveira e Alves-Souza (2026) propõem textualização com RAG. Este trabalho segue o caminho oposto, gerando SQL diretamente sobre o schema relacional original.

**Beskorovainyi.** Beskorovainyi (2026) avalia modelos abertos de 7B em zero-shot no BIRD dev, reportando 42,6% para o Qwen2.5-Coder-7B e 23,73% para o CodeLlama-7B, faixa usada na comparação dos nossos resultados.

### 4.3 Posicionamento deste trabalho

Adotamos a serialização canônica de Finegan-Dollak et al. (2018), fundamentamos as Regras em templates em Jivani et al. (2025) e usamos a faixa de 7B reportada por Beskorovainyi (2026) como referência comparativa. Oposto à textualização com RAG (Oliveira e Alves-Souza, 2026), geramos SQL diretamente sobre o schema relacional. O diferencial do nosso trabalho é combinar três abordagens de dois paradigmas (Liu e Xu, 2025) — Regras por templates, zero-shot e few-shot por LLM — sobre uma base real em português, com análise de erros e estudo de caso empírico da assimetria.

---

## Capítulo 5 — Metodologia

### 5.1 Natureza da pesquisa

Pesquisa aplicada, com abordagem experimental e avaliação quantitativa complementada por análise qualitativa dos erros. A tarefa alvo de PLN é Text-to-SQL monolíngue, de português para SQL, avaliada por acurácia de execução.

### 5.2 Dados

Foram utilizados os dados abertos de ocorrências policiais publicados pela Secretaria de Segurança Pública do Rio Grande do Sul (SSP-RS), referentes aos anos de 2025 e 2026 parcial, em atendimento à Lei nº 15.610, de 29 de abril de 2021. A escolha decorre de três fatores objetivos: disponibilidade imediata, conformidade com a LGPD e viabilidade temporal.

Os CSVs originais (encoding Latin-1, separador `;`, até 183 colunas no arquivo de 2025) trazem as vítimas em triplas repetidas: `vitima_1_idade`, `vitima_1_sexo`, `vitima_1_cor`, `vitima_2_idade`, …, até o número máximo de vítimas.

### 5.3 Reorganização dos dados

A estrutura original tem dois problemas:

1. **Consultas sobre vítimas exigiriam UNION entre cada par de colunas repetidas.** Uma pergunta como "qual a idade média das vítimas de ameaça" precisaria de `UNION ALL` de 57 blocos (um por slot), gerando SQL extenso e artificial.
2. **A estrutura não corresponde ao formato que modelos de linguagem reconhecem como banco relacional.** A literatura de Text-to-SQL é construída sobre esquemas com tabelas e chaves explícitas.

**Solução:** decompor em duas tabelas (`ocorrencia` + `vitima`), o que aplica a Primeira Forma Normal. Uma ocorrência com 3 vítimas gera 1 linha em `ocorrencia` e 3 linhas em `vitima`. Uma ocorrência sem vítimas gera 1 linha em `ocorrencia` e 0 em `vitima`.

**Como foi feita:**
- **Staging:** o CSV foi carregado no PostgreSQL como tabela de passagem, com todas as 183 colunas originais.
- **`ocorrencia`:** criada por `INSERT … SELECT` das 11 colunas base da staging.
- **`vitima`:** criada por sequência de `INSERT … SELECT … UNION ALL`, uma para cada slot `n`, filtrada por `qtd_vitimas >= n`.
- **`DROP TABLE staging`:** após confirmar as contagens, a staging foi apagada.

Tudo em SQL, sem código Python.

### 5.4 Conjunto de teste

Foram elaborados 300 pares pergunta-SQL, em 60 pares por lote (cada lote é uma categoria de pergunta): filtro simples (L1), filtro temporal (L2), agregação (L3), filtro por vítima (L4) e filtro por bairro (L5). Cada SQL de referência foi validado por execução. A construção seguiu processo human-in-the-loop LLM-assisted, com o aluno como curador.

O conjunto inclui variação linguística controlada, com aproximadamente 70 construções em 6 eixos: formas de iniciar a pergunta ("Quantas...", "Quero saber..."), construções sem imperativo ("Me diga..."), elementos deslocados para o início ("Em Porto Alegre, ..."), ordem sintática invertida ("Nos municípios com 'Porto' no nome, ..."), referências geográficas indiretas ("capital gaúcha") e combinação de filtros (município + tipo + período).

Para o cenário few-shot, foram selecionados 5 exemplos, um por lote, externos aos 300 pares. Além disso, um estudo de caso com cinco perguntas inéditas (uma por categoria) usa construções ausentes no conjunto principal, para avaliar a generalização do modelo e das Regras.

### 5.5 Modelo e estratégias

Foram comparadas três estratégias.

**Regras.** Um programa em Python (intitulado `baseline.py`) que extrai parâmetros por dicionários e regras, monta SQL por templates e compara o resultado com o SQL de referência. Sem aprendizado, sem LLM. Suas regras foram escritas a partir dos 300 pares (teto otimista); apelidos de município não foram cadastrados, deixando esse caso como falha esperada. Os 5 lotes internos são implementados em `baseline_lote1_filtro_simples.py`, `baseline_lote2_filtro_temporal.py`, `baseline_lote3_agregacao.py`, `baseline_lote4_filtro_vitima.py` e `baseline_lote5_filtro_bairro.py`.

**Zero-shot.** O modelo recebe o schema da base de dados anotado (tabelas, colunas e convenções) e a pergunta, sem exemplos.

**Few-shot.** O modelo recebe o mesmo schema, cinco exemplos resolvidos e a pergunta.

Foi utilizado o Qwen2.5-Coder 7B (7,6 bilhões, Q4_K_M, digest `dae161e2...`), executado via Ollama 0.40.16 em GPU RTX 4060 Laptop (8 GB), com `temperature=0` e `num_predict=512`. O k=5 é justificado por cobertura de categorias (1 exemplo por lote) e pela restrição de contexto do Ollama (4.096 tokens efetivos).

### 5.6 Métrica e análise de erro

A métrica principal é **Execution Accuracy**: compara o resultado da execução do SQL gerado com o resultado do SQL de referência, não o texto da consulta. Consultas sintaticamente distintas que retornam o mesmo resultado contam como acerto. No conjunto de 300 pares, usa-se `int` (contagens), `multiset` (listagens sem ordem) e `ordenada` (rankings). O modo `float` (média com duas casas decimais) foi usado apenas em uma pergunta do estudo de caso que envolve média.

Os erros foram categorizados em cinco categorias:

1. **Bug de implementação:** defeito no script que viola a Tradução.
2. **Regra de extração insuficiente:** construção que a Tradução não previu.
3. **Resultado diferente do esperado:** SQL correto mas divergente por inconsistência do conjunto.
4. **Composição SQL errada:** template ou projeção montada diferente do gabarito.
5. **Resolução de referência:** expressão referencial que não existe no dataset.

A análise quantifica a frequência de cada categoria e a relaciona ao desempenho por categoria de pergunta.

### 5.7 Arquitetura

O fluxo da solução é composto por cinco etapas: a pergunta em português é recebida e combinada com o modelo de prompt escolhido; o prompt é enviado ao modelo local, que retorna um SQL candidato; o SQL é extraído da resposta e executado no PostgreSQL; o resultado é comparado ao resultado do SQL de referência; e a acurácia de execução é registrada por estratégia e por categoria de pergunta.

O conjunto de 300 pares alimenta três implementações por caminhos distintos: as Regras têm suas regras escritas a partir dos pares (seta forte), enquanto os dois LLMs nunca os viram (setas fracas). Cada implementação produz um SQL gerado; os três SQLs e o SQL de referência são executados no mesmo PostgreSQL e comparados por Execution Accuracy. O few-shot recebe cinco exemplos externos aos 300.

### 5.8 Escopo

Por restrição de prazo, o projeto não contempla ajuste fino, recuperação aumentada por geração nem comparação entre múltiplos modelos. Essas abordagens ficam registradas como trabalho futuro.

### 5.9 Ferramentas de análise

O projeto tem dois scripts de análise, ambos sem tocar o banco:

- **`validacao_resultados_cenarios.py`:** valida a integridade dos CSVs de resultado de forma genérica, sem números hardcoded. Motor único aplicado a dois conjuntos (300 pares e estudo de caso). 214 checagens divididas em 5 seções por conjunto. Exporta um CSV de validação por conjunto.
- **`analise.py`:** gera `analise_resumo.csv`, `analise_comparativo.csv`, `analise.md` e a classificação de erros. Auto-valida a consistência das saídas.

### 5.10 Ordem dos scripts

A ordem é imutável. Todo ciclo roda nesta sequência:

```
EXECUÇÃO (toca o banco):
  1. python baseline.py --senha "..."
  2. python avaliacao_llm.py --cenario zero_shot --senha "..." --fresh
  3. python avaliacao_llm.py --cenario few_shot --senha "..." --fresh

ESTUDO DE CASO (se perguntas_ineditas.csv existir):
  4. python baseline.py --entrada ..\TESTES\perguntas_ineditas.csv --saida ..\RESULTADOS\PERGUNTAS_INEDITAS\baseline.csv --senha "..."
  5. python avaliacao_llm.py --cenario zero_shot --entrada ... --saida ... --fresh
  6. python avaliacao_llm.py --cenario few_shot --entrada ... --saida ... --fresh

VALIDAÇÃO (só lê CSVs, sem banco):
  7. python validacao_resultados_cenarios.py

ANÁLISE (só lê CSVs, sem banco):
  8. python analise.py
```

**Por que a ordem importa:**
- **Validação antes de análise:** a análise assume que os CSVs são confiáveis.
- **Execução antes de validação:** os CSVs precisam existir.
- **Estudo de caso entre execução e validação:** os 3 CSVs do estudo entram como segundo conjunto.
- **Análise por último:** consolida tudo.

### 5.11 Separação de responsabilidades

- **Scripts de execução** (`baseline.py`, `baseline_loteN`, `avaliacao_llm.py`): tocam o banco (executam SQL).
- **Scripts de análise** (`analise.py`, `validacao_resultados_cenarios.py`): só leem CSVs. Não pedem senha.

---

## Capítulo 6 — Ambiente experimental

### 6.1 Hardware

| Componente | Especificação |
|---|---|
| CPU | Intel Core i7-13650HX (14 núcleos físicos, 20 threads lógicos) |
| RAM | 16 GB |
| GPU | NVIDIA GeForce RTX 4060 Laptop, 8 GB VRAM (8188 MiB) |
| Disco 1 | Kingston SNV3S1000G, 932 GB (SSD) |
| Disco 2 | Micron 3400 MTFDKBA1T0TFH, 954 GB (SSD) |
| SO | Windows 11 Home Single Language, 10.0, build 26300 |

### 6.2 Software

| Software | Versão |
|---|---|
| Python | 3.14.3 |
| psycopg2-binary | 2.9.13 |
| PostgreSQL | 18.6 (build msvc-19.44.35229) |
| DBeaver | 26.2.3 |
| Ollama | **0.40.16** |
| Endpoint Ollama | http://localhost:11434 |

### 6.3 Banco de dados

- **Nome:** `ocorrencias_ssp_rs_pln`
- **Encoding:** UTF8
- **Collation:** Portuguese_Brazil.1252
- **Ctype:** Portuguese_Brazil.1252
- **Template:** false
- **TimeZone:** America/Sao_Paulo
- **DateStyle:** ISO DMY
- **Extensões:** plpgsql 1.0, unaccent 1.1
- **Tamanho:** 538 MB
- **Tabelas no schema `public`:** `ocorrencia`, `vitima`
- **`staging`:** não existe (apagada após a normalização)
- **Índices:** apenas as PKs (`ocorrencia_pkey`, `vitima_pkey`)

**`public.ocorrencia`:** 11 colunas, 1.354.884 linhas, PK composta `(ano_ocorrencia, sequencia)`.

| Coluna | Tipo | NULL |
|---|---|---|
| ano_ocorrencia | smallint | NO |
| sequencia | integer | NO |
| data_fato | date | NO |
| hora_fato | time | YES |
| grupo_fato | text | YES |
| tipo_enquadramento | text | NO |
| tipo_fato | text | YES |
| municipio_fato | text | NO |
| local_fato | text | YES |
| bairro | text | YES |
| qtd_vitimas | smallint | NO |

**`public.vitima`:** 6 colunas, 1.196.825 linhas, PK composta `(ano_ocorrencia, sequencia_ocorrencia, slot)`, FK composta `fk_vitima_ocorrencia` com `ON DELETE CASCADE`.

| Coluna | Tipo | NULL |
|---|---|---|
| ano_ocorrencia | smallint | NO |
| sequencia_ocorrencia | integer | NO |
| slot | smallint | NO |
| idade | smallint | YES |
| sexo | text | YES |
| cor | text | YES |

### 6.4 Distribuições relevantes

- grupo_fato (2): CRIMES=1.268.847; CONTRAVENCOES=86.037
- tipo_enquadramento: 295 valores
- municipio_fato: 497 valores
- local_fato: 9 valores
- bairro: 29.078 bruto → 19.694 com unaccent+LOWER (1.474 grafias só resolvidas por unaccent)
- bairro NULL: 263.650 (19,4%)
- Idades anômalas: -1 (1 vítima), 126 (6 vítimas)
- 2026 parcial (jan a set)

### 6.5 Modelo Qwen2.5-Coder 7B

- **Nome:** `qwen2.5-coder:latest` (= `:7b`, digest `dae161e27b0e90dd...`)
- **Parâmetros:** 7,6 bilhões
- **Quantização:** Q4_K_M
- **Contexto máximo:** 32.768 tokens
- **Contexto efetivo em runtime:** 4.096 tokens
- **Inferência:** 100% GPU
- **VRAM ocupada:** ~4,8 GB de 8 GB
- **Tempo médio por chamada:** 3,4 segundos

### 6.6 Reprodutibilidade

Os scripts estão documentados com cabeçalho de 5 linhas e seções `# ----`. O ambiente está integralmente especificado. O conjunto de teste, os CSVs de resultado e os logs estão em `RESULTADOS/`. O projeto pode ser reproduzido em qualquer máquina com PostgreSQL 18+, Python 3.14+, Ollama 0.40+ e GPU com 8 GB de VRAM. O tutorial completo está em `DOCUMENTACAO/TUTORIAL_INSTALACAO_EXECUCAO.md` (v1.6).

---

## Capítulo 7 — Scripts e execução

### 7.1 Visão geral

O projeto tem **9 scripts** em `SCRIPTS/`, divididos em duas categorias:

| Categoria | Scripts | Toca o banco? | Pede senha? |
|---|---|---|---|
| **Execução** | `baseline.py`, `baseline_lote1_filtro_simples.py` a `baseline_lote5_filtro_bairro.py`, `avaliacao_llm.py` | **Sim** | **Sim** |
| **Análise** | `analise.py`, `validacao_resultados_cenarios.py` | Não (só lê CSVs) | **Não** |

**Regra de ouro:** se um script de análise pedir senha, é bug.

### 7.2 Os 5 lotes das Regras

Cada lote é um script Python independente que lê o CSV `conjunto_teste_ssp_rs.csv`, filtra os pares do seu lote (60 pares), extrai parâmetros da pergunta, monta SQL, executa o SQL gerado e o de referência, compara os resultados e grava um CSV de resultado.

| Lote | Arquivo | Extrai | Acertos | Tempo |
|---|---|---|---|---|
| L1 | `baseline_lote1_filtro_simples.py` | Tipo, grupo, município (igualdade, ILIKE, IN) | 56/60 = 93,3% | ~50s |
| L2 | `baseline_lote2_filtro_temporal.py` | Data (BETWEEN, comparação aberta, EXTRACT), hora, dia da semana, mês, trimestre | 55/60 = 91,7% | ~19s |
| L3 | `baseline_lote3_agregacao.py` | GROUP BY (tipo, município, mês, dia da semana, período do dia), ORDER BY, LIMIT | 60/60 = 100% | ~63s |
| L4 | `baseline_lote4_filtro_vitima.py` | Idade (BETWEEN, >=, <=), sexo, cor, JOIN com `vitima` | 60/60 = 100% | ~82s |
| L5 | `baseline_lote5_filtro_bairro.py` | Bairro (igualdade, LIKE), município + bairro, ranking de bairro | 50/60 = 83,3% | ~40s |

**Total:** 281/300 = 93,7%.

**Os 19 erros das Regras** (não confundir com os 176 erros dos LLMs):
- L1: 4 erros
- L2: 5 erros
- L3: 0 erros
- L4: 0 erros
- L5: 10 erros

**Causas:** apelidos de município não cadastrados, construções linguísticas não previstas, gabarito inconsistente. Esses 19 erros **não estão nas 16 classificações** (que explicam os 176 erros dos LLMs). Para estudá-los, ler `baseline_loteN.csv` filtrando `acertou = "False"`.

### 7.3 `baseline.py` v2 (orquestrador)

4 modos:

| Modo | Sintaxe | O que faz |
|---|---|---|
| Default | `python baseline.py --senha "..."` | Executa os 5 lotes em sequência |
| `--lote N` | `python baseline.py --lote 3 --senha "..."` | Executa só o lote N |
| `--pergunta` | `python baseline.py --pergunta "..." --senha "..."` | Classifica a pergunta em um lote (1 a 5) e exibe o SQL gerado, sem comparar (demo) |
| `--entrada/--saida` | `python baseline.py --entrada X --saida Y --senha "..."` | Processa um CSV customizado e grava CSV único (estudo de caso) |

**Limitação do `--pergunta`:** classificação aproximada. Perguntas híbridas podem cair no lote errado. O próprio docstring diz "a demo aceita, a métrica não usa".

### 7.4 `avaliacao_llm.py` v3 (avaliação do LLM)

5 parâmetros:

| Parâmetro | O que faz |
|---|---|
| `--cenario` | Define o prompt (zero ou few) |
| `--senha` | Senha do PostgreSQL |
| `--fresh` | Apaga o CSV anterior e começa do zero |
| `--entrada` | CSV customizado (default: `conjunto_teste_ssp_rs.csv`) |
| `--saida` | CSV de saída (default: `RESULTADOS/<cenario>.csv`) |

**Sessão PostgreSQL read-only:** `con.set_session(readonly=True, autocommit=False)`. O SQL gerado pelo LLM não pode modificar o banco.

**Palavras proibidas:** `PALAVRAS_PROIBIDAS` bloqueia comandos que não começam com SELECT/WITH (DROP, DELETE, INSERT, UPDATE, TRUNCATE, etc.).

**Checkpoint:** o script retoma de onde parou, a menos que `--fresh` seja passado.

**Os 5 exemplos do prompt few-shot:**
- Ex1: "Quantos casos de roubo de celular foram registrados?" (L1)
- Ex2: "Quantas ocorrências no quarto trimestre de 2025?" (L2)
- Ex3: "Quantas ocorrências existem em cada tipo de ocorrência?" (L3)
- Ex4: "Quais os 10 municípios com mais vítimas com idade entre 40 e 50 anos?" (L4)
- Ex5: "Quantas ocorrências no bairro Cidade Baixa em Porto Alegre?" (L5)

### 7.5 `validacao_resultados_cenarios.py` v5 (validação de integridade)

Valida a integridade dos 10 CSVs de resultado (7 dos 300 pares + 3 do estudo) de forma genérica, sem números hardcoded.

**2 conjuntos:**
- Conjunto principal (300 pares): 7 arquivos → **150 checagens**.
- Estudo de caso (5 perguntas): 3 arquivos → **64 checagens**.
- **Total: 214 checagens.**

**5 seções por conjunto:** estrutura, campos, consistência interna, consistência com o CSV de referência, cobertura.

**Gate do estudo de caso:**
- Se `perguntas_ineditas.csv` não existe: conjunto pulado silenciosamente.
- Se existe mas algum resultado falta: script **falha** (estado inconsistente).

**Exit code:** 0 se tudo OK, 1 se alguma falha.

### 7.6 `analise.py` v5 (análise consolidada)

Lê os 7 CSVs de resultado + o CSV de teste, e gera 8 artefatos:

| Artefato | Conteúdo | Linhas |
|---|---|---|
| `analise_resumo.csv` | Accuracy por cenário × lote | 18 |
| `analise_comparativo.csv` | Par a par, com 3 SQLs gerados | 300 |
| `analise.md` | Relatório em Markdown | 6 seções |
| `ERROS_CLASSIFICADOS_GERADO.csv` | Classificação dos 176 erros | 176 |
| `ERROS_CLASSIFICADOS_REVISADO.csv` | Cópia editável | 176 |
| `analise_estudo_caso.csv` | Tabela dos 5 pares × 3 cenários | 5 |
| `ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv` | 13 erros do estudo | 13 |
| `ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv` | Cópia editável | 13 |

**Classificação por par:** `_classificar_um_sql()` com 14 checks em ordem de prioridade (detalhados no Capítulo 9, seção 9.6).

**Auto-validação:** `validar_saida()` checa consistência entre resumo, comparativo, análise e erros.

### 7.7 Tempos de execução (16/11/2026)

| # | Comando | Tempo |
|---|---|---|
| 1 | `baseline.py` (5 lotes) | ~7,5 min |
| 2 | `avaliacao_llm.py zero_shot` | ~22 min |
| 3 | `avaliacao_llm.py few_shot` | ~24 min |
| 4 | `baseline.py --entrada` (estudo) | ~7 s |
| 5 | `avaliacao_llm.py zero_shot --entrada` (estudo) | ~30 s |
| 6 | `avaliacao_llm.py few_shot --entrada` (estudo) | ~30 s |
| 7 | `validacao_resultados_cenarios.py` | ~10 s |
| 8 | `analise.py` | ~10 s |
| **Total** | | **~50 min** |

---

## Capítulo 8 — Resultados

### 8.1 Números oficiais (07/12/2026)

| Via | Acertos | Accuracy | Observação |
|---|---|---|---|
| Regras | 281/300 | 93,7% | calibrado nos 300, teto otimista |
| Zero-shot | 69/300 | 23,0% | piso honesto |
| Few-shot | **115/300** | **38,3%** | piso honesto com 5 exemplos |

**Distribuição por lote:**

| Lote | Regras | Zero-shot | Few-shot |
|---|---|---|---|
| L1 (filtro_simples) | 56/60 = 93,3% | 3/60 = 5,0% | 18/60 = 30,0% |
| L2 (filtro_temporal) | 55/60 = 91,7% | 26/60 = 43,3% | 26/60 = 43,3% |
| L3 (agregacao) | 60/60 = 100,0% | 19/60 = 31,7% | 25/60 = 41,7% |
| L4 (filtro_vitima) | 60/60 = 100,0% | 21/60 = 35,0% | **19/60 = 31,7%** |
| L5 (filtro_bairro) | 50/60 = 83,3% | 0/60 = 0,0% | 27/60 = 45,0% |
| **TOTAL** | **281/300 = 93,7%** | **69/300 = 23,0%** | **115/300 = 38,3%** |

**Tempo:** zero-shot ~19,5 min (3,3 s/par); few-shot ~20,9 min (3,4 s/par).

### 8.2 Divergência registrada: 116 → 115

O histórico (rodada de 12/11/2026) tinha few-shot = 116/300, com L4 = 20/60. A reexecução de 15/11/2026 gerou **115/300**, com L4 = 19/60. Como o Ollama é o mesmo (0.40.16), o modelo é o mesmo (digest `dae161e27b0e90dd...`) e `temperature=0`, a diferença de 1 par é atribuída a **não-determinismo do modelo**. A reexecução de 16/11/2026 confirmou 115 (seção 8.7). **115/300 é o oficial.** O número está no CSV, na análise e na validação. O 116 sai de cena.

### 8.3 Leitura inicial dos resultados

- Few-shot funciona seletivamente. +15,3 pp globais, mas concentrado em L5 (+45 pp) e L1 (+25 pp). L2 e L4 sem ganho (L4 com leve regressão de 3,3 pp).
- O ganho vem das convenções do banco. Onde o zero-shot não aplica unaccent (L5), few-shot corrige 45 pp. Onde o SQL já é básico (L2), few-shot não acrescenta.
- Zero-shot 23,0% alinhado com CodeLlama-7B no BIRD dev (23,73%; Beskorovainyi, 2026) e abaixo do Qwen2.5-Coder-7B no mesmo benchmark (42,6%). A diferença é explicada por convenções específicas do banco, idioma português e natureza das perguntas.
- Diferença Regras × few-shot (55,4 pp) é o custo da calibração. 5 exemplos não substituem 300 pares calibrados.

### 8.4 Comparação com a literatura

| Modelo | Benchmark | Zero-shot |
|---|---|---|
| Qwen2.5-Coder-7B | BIRD dev (Beskorovainyi, 2026) | 42,6% |
| CodeLlama-7B | BIRD dev (Beskorovainyi, 2026) | 23,73% |
| **Qwen2.5-Coder-7B** | **SSP-RS (este trabalho)** | **23,0%** |

O zero-shot do projeto (23,0%) está 19,6 pp abaixo do mesmo modelo no BIRD. Quatro fatores explicam a diferença: língua portuguesa, convenções específicas do banco, limitação de modelos 7B em seguir instruções longas, e a natureza das perguntas (variedade linguística controlada).

### 8.5 Distribuição de status

| Cenário | ACERTO | ERRO | ERRO_SQL | ERRO_LLM |
|---|---|---|---|---|
| Regras | 281 | 19 | 0 | 0 |
| Zero-shot | 69 | 227 | 4 | 0 |
| Few-shot | 115 | 180 | 5 | 0 |

**Nota:** os 9 `ERRO_SQL` (4 + 5) são pares em que o SQL gerado foi rejeitado por `validar_sql` (não começa com SELECT/WITH ou contém palavra proibida) ou deu erro de execução no PostgreSQL. Estão dentro dos 176 erros que o Capítulo 9 analisa.

### 8.6 Validação de integridade (214/214)

O `validacao_resultados_cenarios.py` v5 fez 214 checagens de integridade em 16/11/2026:

| Conjunto | Checagens | Status |
|---|---|---|
| 300 pares | 150 | ✅ Todas PASS |
| 5 inéditas | 64 | ✅ Todas PASS |
| **Total** | **214** | **✅ 214/214** |

**As checagens cobrem:**
- **A. Estrutura** (arquivo existe, header de 13 colunas, registros > 0): 21 (300 pares) + 9 (estudo) = 30
- **B. Campos** (id, lote, categoria, cenario, acertou, status, tempo, sql_esperado): 56 (300 pares) + 24 (estudo) = 80
- **C. Consistência interna** (acertou ↔ status, ACERTO tem sql_gerado, IDs sem duplicata): 21 (300 pares) + 9 (estudo) = 30
- **D. Consistência com o CSV de referência** (IDs, lote, categoria, sql_esperado, gabarito): 35 (300 pares) + 15 (estudo) = 50
- **E. Cobertura** (cada cenário cobre todos os IDs, cada Script cobre seu lote, sem IDs inventados): 17 (300 pares) + 7 (estudo) = 24

### 8.7 Não-determinismo do few-shot

**Histórico:**
- **12/11/2026:** 116/300 (L4 = 20)
- **15/11/2026:** 115/300 (L4 = 19)
- **16/11/2026:** 115/300 (L4 = 19)

**Mesmo Ollama (0.40.16), mesmo modelo (digest `dae161e27b0e90dd...`), `temperature=0`.**

**Decisão:** 115 é o oficial. A diferença de 1 par (0,33 pp) é não-determinismo residual do Qwen 7B. A reexecução de 16/11 não reproduziu o 116, o que sugere que **115 é o valor estável**.

**Para a defesa:** se a banca perguntar por que 115 e não 116, a resposta é: "o modelo tem não-determinismo residual; 116 foi uma rodada isolada, 115 foi reproduzido em duas execuções independentes; adotamos o valor reproduzível".

---

## Capítulo 9 — Análise de erros

### 9.1 Mapa de acertos e erros

| Lote | N | Acertos Ambos | Acertos Zero-shot | Acertos Few-shot | Erros Ambos |
|---|---|---|---|---|---|
| L1 | 60 | 1 | 2 | 17 | 40 |
| L2 | 60 | 24 | 2 | 2 | 32 |
| L3 | 60 | 19 | 0 | 6 | 35 |
| L4 | 60 | 16 | 5 | 3 | 36 |
| L5 | 60 | 0 | 0 | 27 | 33 |
| **TOTAL** | 300 | **60** | **9** | **55** | **176** |

*(Recalculado com 115 no few-shot. Substitui 61/8/55/176 do histórico com 116.)*

**Legenda:** Acertos Ambos = zero e few acertaram. Acertos Zero-shot = só zero. Acertos Few-shot = só few. Erros Ambos = ambos erraram.

### 9.2 Os 9 Acertos Zero-shot

| Classificação | IDs | Descrição |
|---|---|---|
| Uppercase indevido em valor literal | 221, 230, 231, 236, 240 (5) | Few-shot forçou "FEMININO", "INDÍGENA" etc. (cópia rígida de padrões do Ex1). |
| Projeção excessiva com COUNT(*) | 58, 86 (2) | Few-shot adicionou COUNT(*) AS total em listagem (cópia rígida de padrões do Ex3). |
| Erro semântico de operador ou domínio | 12, 95 (2) | 12: LIKE em vez de ILIKE; 95: DOW (0,6) → (5,6) |

**Nota:** com 116 (histórico), o par 240 virava "ambos acertaram" e o total era 8. Com 115, o par 240 volta para "só zero-shot" e o total é 9.

### 9.3 Os 55 Acertos Few-shot

Concentração: L5 (27 casos, 49%), L1 (17 casos, 31%), L3 (6 casos, 11%), L4 (3 casos, 5%), L2 (2 casos, 4%).

**Padrão em L5 (27 casos):** zero-shot errava em 3 dimensões simultâneas (coluna, operador, unaccent). Few-shot aprendeu o Ex5.

**Padrão em L1 (17 casos):** zero-shot errava em 2 dimensões (operador, unaccent). Coluna correta. Few-shot aprendeu o Ex1.

### 9.4 As 16 classificações de erro

As 16 classificações foram identificadas a partir da análise dos **176 pares que erraram em ambas as vias**. A grade completa tem 5 categorias e ~30 subpadrões; 16 foram observados.

| Classificação | Categoria | Casos (ZERO) | Casos (FEW) | Total |
|---|---|---|---|---|
| 4i: sem unaccent ou match exato em vez de parcial | 4 | 71 | 24 | 95 |
| 4f: SELECT * ou projeção excessiva | 4 | 35 | 35 | 70 |
| 4a: "crime" como conceito, sem grupo_fato='CRIMES' | 4 | 27 | 30 | 57 |
| 4j: ORDER BY sem tiebreaker | 4 | 28 | 27 | 55 |
| 3: gabarito inconsistente (L4 projeção reduzida) | 3 | 15 | 15 | 30 |
| 4l: EXTRACT em vez de CASE WHEN/faixa | 4 | 12 | 12 | 24 |
| 4n: falta bairro IS NOT NULL | 4 | 4 | 18 | 22 |
| 4m: bairro/município invertido ou concatenado | 4 | 6 | 15 | 21 |
| 4d: coluna errada, inventada ou invertida | 4 | 12 | 8 | 20 |
| 4e: literal truncado | 4 | 5 | 6 | 11 |
| 4k: JOIN desnecessário | 4 | 4 | 6 | 10 |
| 4g: projeção reduzida/errada (COUNT em listagem) | 4 | 4 | 5 | 9 |
| 5a: apelido não resolvido | 5 | 6 | 3 | 9 |
| 4h: LIKE em vez de ILIKE | 4 | 7 | 0 | 7 |
| 4q: literal corrompido pelo few-shot | 4 | 0 | **6** | **6** |
| 5b: alucinação de município | 5 | 0 | 2 | 2 |

*(A soma é maior que 176 porque um par pode ter mais de uma classificação simultânea.)*

**Nota sobre 4q e 5b:** os **6 casos de 4q** são os IDs 148, 149, 156, 176, 178 e 180. Os três tipos observados:
- `'AMEA%C%C'` (IDs 149, 156, 178): `%` no meio da palavra
- `'LEÃOESO'` (IDs 148, 180): palavra inventada
- `'%LESÃO CORPORESCA%'` (ID 176): palavra deformada

Os **2 casos de 5b** são os IDs 251 (`SÃO PAULO`) e 255 (`CURIÚVA`).

**Definição das 5 categorias:**

1. **Bug de implementação:** defeito no script que viola a Tradução (0 casos).
2. **Regra de extração insuficiente:** construção que a Tradução não previu (0 casos).
3. **Resultado diferente do esperado:** SQL correto mas divergente por inconsistência do gabarito (30 casos).
4. **Composição SQL errada:** template ou projeção montada diferente do gabarito (14 subpadrões observados, 410 ocorrências com sobreposição).
5. **Resolução de referência:** expressão referencial que não existe no dataset (2 subpadrões observados, 11 ocorrências com sobreposição).

**Nota:** as categorias 1 e 2 **não ocorreram** nos resultados finais. Isso é informativo: mostra que as Regras são robustas (nenhum bug de sintaxe, nenhuma extração nula) e que o LLM não falha na estrutura do SQL, só na superfície.

### 9.5 Os 7 achados

**Achado 1 (concentração do ganho).** Os 55 Acertos Few-shot concentram-se em L5 (27) e L1 (17). Juntas, somam 44 dos 55 casos (80%). O few-shot ensina convenção do banco, não SQL básico.

**Achado 2 (mecanismo do ganho em L5).** Os 27 Acertos Few-shot em L5 seguem o mesmo padrão. Zero-shot errava em 3 dimensões simultâneas; few-shot aprendeu o Ex5.

**Achado 3 (cópia rígida de padrões).** Few-shot copia hábitos estruturais dos exemplos. 9 Acertos Zero-shot concentram-se em maiúsculas indevidas (5), projeção excessiva (2) e erros semânticos (2).

**Achado 4 (sub-exemplificação).** Few-shot não ensina o que os 5 exemplos omitem. `grupo_fato='CRIMES'` para "crime" persiste como erro em 57 casos. Fronteira do período do dia persiste em 24 casos.

**Achado 5 (alucinação).** Em ambiguidade, few-shot alucina. IDs 251 (SÃO PAULO) e 255 (CURIÚVA), ambos com referência indireta ("na capital" / "na capital gaúcha"). São 2 casos confirmados.

**Achado 6 (gabarito inconsistente em L4).** Dos 36 Erros Ambos em L4, aproximadamente 30 são gabarito inconsistente (categoria 3), não erro do LLM. "Liste as vítimas" admite 3 ou 7 colunas de projeção.

**Achado 7 (corrupção de literal).** Few-shot gera literais corrompidos em **6 casos** (IDs 148, 149, 156, 176, 178, 180). Três tipos:
- `'AMEA%C%C'` (149, 156, 178)
- `'LEÃOESO'` (148, 180)
- `'%LESÃO CORPORESCA%'` (176)

Ruído de geração mesmo com `temperature=0`.

### 9.6 Classificação por par (aproximação)

Além da tabela agregada das 16 classificações (com sobreposição), o projeto tem uma classificação por par, gerada pelo `analise.py`:

- `ERROS_CLASSIFICADOS_GERADO.csv` (176 linhas): saída automática, sobrescrita a cada execução. Não editar.
- `ERROS_CLASSIFICADOS_REVISADO.csv`: cópia editável, preservada entre execuções. Editar este.
- `ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv` (13 linhas): saída automática dos erros do estudo de caso, com coluna extra `cenario`.
- `ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv`: cópia editável dos erros do estudo.

**Os 14 checks da classificação por par (em ordem de prioridade):**

1. `5b` — alucinação de município
2. `4q` — literal corrompido
3. `4a` — "crime" sem `grupo_fato`
4. `4h` — LIKE em vez de ILIKE
5. `4i` — sem unaccent
6. `4n` — falta `bairro IS NOT NULL`
7. `4m` — bairro/município invertido
8. `4l` — EXTRACT em vez de CASE WHEN
9. `4k` — JOIN desnecessário
10. `4f` — SELECT * ou projeção excessiva
11. `4g` — COUNT em listagem
12. `3` — gabarito inconsistente em L4
13. `4e` — literal truncado
14. `4j` — ORDER BY sem tiebreaker

**Onde detectado:** `analise.py` cobre 14. **Manual:** 4d e 5a (classificados na revisão humana no `REVISADO`). **`indeterminado`:** 5 casos.

**Distribuição da classificação por par (300 pares):** 4i=96, 4a=34, 4f=19, 4h=10, indeterminado=5, 4l=5, 4j=3, 4g=2, 3=2.

**Confiança (300 pares):** alta=72, media=33, baixa=66, indeterminado=5.

**Revisão humana pendente:** 71 casos do `ERROS_CLASSIFICADOS_REVISADO.csv` + 13 casos do `ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv`, a cargo de outro integrante do grupo.

**Ressalva metodológica:** a classificação por par força um rótulo único (retorna no primeiro match), então super-representa 4i e não captura sobreposição. A tabela das 16 classificações (seção 9.4) permanece como referência metodológica oficial.

**Limitação conhecida do check 4q:** o check `4q` não dispara quando o `sql_referencia` também tem `%` no meio de letras (caso das referências com `LIKE '%X%'`). Nesses casos, a corrupção aparece no relato (baixa confiança), mas o rótulo fica 4i. Por isso, a tabela oficial das 16 classificações (manual, com sobreposição) registra **6 casos de 4q**, enquanto o `ERROS_CLASSIFICADOS_GERADO.csv` registra **0**. A tabela oficial é a referência metodológica.

### 9.7 Os 19 erros das Regras

As Regras têm **19 erros** (281/300 acertos). Distribuição:

| Lote | Acertos | Erros |
|---|---|---|
| L1 | 56/60 | 4 |
| L2 | 55/60 | 5 |
| L3 | 60/60 | 0 |
| L4 | 60/60 | 0 |
| L5 | 50/60 | 10 |

**Causas prováveis:**
- **Categoria 5 (resolução de referência):** apelidos de município não cadastrados.
- **Categoria 2 (regra de extração insuficiente):** construções não previstas.
- **Categoria 3 (gabarito inconsistente):** casos de L4 que admitem múltiplas projeções.

**Onde encontrar:** `RESULTADOS/baseline_lote1.csv`, `baseline_lote2.csv`, `baseline_lote5.csv`. Cada linha com `acertou = "False"` tem `sql_gerado` e `sql_esperado`; comparar os dois mostra a causa.

**Nota:** os 19 erros das Regras **não têm a grade de 16 classificações**. Para estudá-los, ler o CSV. Para o artigo, basta citar "19 falhas declaradas" e remeter ao CSV.

---

## Capítulo 10 — Estudo de caso

### 10.1 Objetivo

Evidenciar empiricamente a assimetria regras × LLM. Espera-se que as Regras caiam mais que os LLMs em dados novos, porque suas regras foram escritas sobre os 300 pares do conjunto de teste.

### 10.2 As 5 perguntas inéditas

| # | Lote | Categoria | Pergunta | SQL validado | Resultado |
|---|---|---|---|---|---|
| 1 | L1 | filtro_simples | Qual o volume de homicídios dolosos na capital gaúcha? | `COUNT(*) + HOMICIDIO DOLOSO + PORTO ALEGRE` | 284 |
| 2 | L2 | filtro_temporal | Quantos furtos ocorreram na última semana de dezembro de 2025? | `COUNT(*) + %FURTO% + BETWEEN 2025-12-25 e 2025-12-31` | 1810 |
| 3 | L3 | agregacao | Quais os três meses com maior número de roubos em 2025? | `EXTRACT(MONTH) + %ROUBO% + GROUP BY + ORDER BY + LIMIT 3` | 3 linhas (meses 3, 5, 7) |
| 4 | L4 | filtro_vitima | Qual a idade média das vítimas de feminicídio? | `AVG(v.idade) + JOIN + FEMINICIDIO` | 38.91 |
| 5 | L5 | filtro_bairro | Quais os 10 bairros de Canoas com mais ameaças? | `bairro + COUNT(*) + CANOAS + AMEACA + ORDER BY + LIMIT 10` | 10 linhas |

**Justificativa de cada pergunta (por que é "inédita"):**
- **L1:** "capital gaúcha" é apelido (não aparece nos 300); "homicídios dolosos" é tipo composto (os 300 têm "homicídios", não "dolosos").
- **L2:** "última semana de" é construção nova (os 300 têm "entre março e junho", "setembro de", mas não "última semana").
- **L3:** "três" por extenso + "maior número" (superlativo que não aparece); os 300 usam "5 meses", "top 10", "mais frequentes".
- **L4:** AVG não aparece nos 300 (só filtros por faixa). E "feminicídio" não está nos 300.
- **L5:** "bairros + tipo + ranking" (os 300 têm "bairros + ranking" ou "bairros + tipo" separadamente).

### 10.3 Resultado por pergunta

| # | Pergunta | Regras | Zero-shot | Few-shot |
|---|---|---|---|---|
| 1 | Homicídios dolosos na capital gaúcha (L1) | ❌ | ❌ | ✅ |
| 2 | Furtos na última semana de dez/2025 (L2) | ❌ | ❌ | ❌ |
| 3 | Três meses com mais roubos em 2025 (L3) | ❌ | ❌ | ❌ |
| 4 | Idade média de vítimas de feminicídio (L4) | ❌ | ❌ | ❌ |
| 5 | 10 bairros de Canoas com mais ameaças (L5) | ✅ | ❌ | ❌ |
| **Total** | | **1/5** | **0/5** | **1/5** |

**Distribuição de status:**

| Cenário | ACERTO | ERRO | ERRO_SQL |
|---|---|---|---|
| Regras | 1 | 4 | 0 |
| Zero-shot | 0 | 5 | 0 |
| Few-shot | 1 | 3 | 1 |

### 10.4 Queda vs 300 pares

| Via | 300 pares | 5 inéditas | Queda | Retenção |
|---|---|---|---|---|
| Regras | 93,7% | 20,0% | −73,7 pp | **21%** |
| Zero-shot | 23,0% | 0,0% | −23,0 pp | 0% |
| Few-shot | 38,3% | 20,0% | −18,3 pp | **52%** |

**As Regras são o que mais despencam** (−73,7 pp, retêm só 21%). Confirma que sua acurácia alta é calibração, não generalização. **O few-shot retém metade** (52%). **O zero-shot zera** (−23,0 pp).

### 10.5 Descoberta principal

**Cada acertador acertou uma pergunta diferente.**

- **Regras acertaram L5** porque têm regra de ranking de bairro com `ORDER BY + LIMIT`. A pergunta L5 está dentro do escopo delas.
- **Few-shot acertou L1** porque o LLM resolveu o apelido "capital gaúcha" → Porto Alegre. Isso é generalização semântica.
- **Zero-shot não acertou nenhuma.** Ele não tem nem a regra das Regras (não é template) nem o exemplo do few-shot (não viu apelido nem ranking).

**A assimetria não é hierárquica. É de competências distintas:**
- Regras: cobertura de padrão (regras explícitas).
- Few-shot: generalização semântica (apelido).
- Zero-shot: nem um nem outro.

### 10.6 Limitação metodológica

Amostra de 5 perguntas. Um acerto de diferença equivale a 20 pp. **O resultado é indicativo, não estatisticamente significativo.** Não é métrica principal; as 3 métricas oficiais (281, 69, 115) permanecem como referência.

### 10.7 Artefatos em `RESULTADOS/PERGUNTAS_INEDITAS/`

**Resultados:**
- `baseline.csv`, `zero_shot.csv`, `few_shot.csv` (13 colunas cada)
- `baseline.log`, `zero_shot.log`, `few_shot.log`

**Validação (pelo `validacao_resultados_cenarios.py` v5):**
- `validacao_resultados.csv` (64 checagens, todas PASS)

**Análise (pelo `analise.py` v5):**
- `analise_estudo_caso.csv` (5 linhas + totais)
- `ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv` (13 linhas)
- `ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv` (cópia editável, revisão humana pendente)

### 10.8 Os 13 erros do estudo de caso

**13 linhas** (4 das Regras + 5 zero-shot + 4 few-shot):

- **Regras (4 erros):** L1, L2, L3, L4 (acertou só L5).
- **Zero-shot (5 erros):** todas as 5.
- **Few-shot (4 erros):** L2, L3, L4, L5 (acertou só L1).

A distribuição por classificação está no `analise.md` seção 6.4. A classificação por par segue por padrão do SQL gerado vs. referência, seguindo o mesmo motor dos 300 pares. As 13 linhas precisam de revisão humana (outro integrante), igual aos 71 casos dos 300 pares.

---

## Capítulo 11 — Discussão

### 11.1 Resposta à QP1

O desempenho geral do Qwen2.5-Coder 7B em Text-to-SQL sobre ocorrências da SSP-RS é: 23,0% zero-shot e 38,3% few-shot. Ambos os números estão na faixa da literatura para modelos 7B em domínio novo (20 a 45%). O few-shot melhora o zero-shot em +15,3 pp.

### 11.2 Resposta à QP2

O desempenho se degrada de forma desigual entre categorias:

- **L5 (bairro):** 0% zero-shot. O modelo não descobre sozinho a convenção tripla (`unaccent+ILIKE`, `municipio_fato` como contexto, `bairro IS NOT NULL`).
- **L1 (filtro simples):** 5,0% zero-shot. O modelo não aplica `unaccent+ILIKE`.
- **L2 (temporal):** 43,3% em ambos. Date filter é SQL padrão. Few-shot não acrescenta.
- **L4 (vítima):** 35,0% e 31,7% (regressão de 3,3 pp). Cópia rígida de padrões do Ex1 e Ex3.
- **L3 (agregação):** 31,7% e 41,7%. Grupo + agregação é parcialmente aprendido.

### 11.3 Assimetria regras × LLM

A diferença de 55,4 pp entre as Regras (93,7%) e o few-shot (38,3%) mede o custo da calibração manual. As Regras são teto otimista (calibradas nos 300 pares). O LLM é piso honesto (nunca viu nenhum par). A pergunta de pesquisa não é "quem é melhor?", mas "qual a diferença e por quê?".

**O estudo de caso (Capítulo 10) evidenciou empiricamente:** as Regras caem 73,7 pp (93,7 → 20,0); o few-shot cai 18,3 pp (38,3 → 20,0); o zero-shot cai 23,0 pp (23,0 → 0,0). As Regras são o que mais despencam (retêm só 21% do desempenho); o few-shot retém metade (52%).

### 11.4 O que o few-shot ensina (e o que não ensina)

O few-shot ensina convenção do banco: onde a convenção está nos exemplos (unaccent+ILIKE no Ex1, aplicação completa no Ex5), o modelo aprende. Onde a convenção não está (grupo_fato='CRIMES' para "crime", fronteira do período do dia), o modelo persiste no erro. 5 exemplos ensinam o que está nos exemplos, não ensinam o que falta, e podem prejudicar o que eles estilisticamente impõem (cópia rígida de padrões).

### 11.5 A questão do k=5

A escolha de k=5 é justificada por cobertura de categorias (1 por lote) e pela restrição de contexto (4.096 tokens efetivos). A literatura externa, não citada no projeto, sugere que few-shot em Text-to-SQL estagna ou declina após 4 a 5 exemplos. Estudo de ablação (k=3, k=10) fica como trabalho futuro.

### 11.6 O que o estudo de caso acrescenta

A descoberta de que **cada via acertou uma pergunta diferente** é mais forte do que "as Regras caíram mais". Mostra que a assimetria não é hierárquica, é de competências:

- **Regras:** cobertura de padrão (regras explícitas). Acertaram L5 porque têm a regra de ranking.
- **Few-shot:** generalização semântica. Acertou L1 porque resolveu o apelido.
- **Zero-shot:** nem um nem outro.

**Implicação para a prática:** a escolha entre Regras e LLM não é "qual é melhor". É "qual competência é mais importante no contexto de uso". Para perguntas previsíveis (ranking, filtros por tipo), as Regras são mais confiáveis. Para perguntas com variação linguística (apelido, construção nova), o LLM (especialmente few-shot) tem vantagem.

### 11.7 Ausência de texto longo e escopo do trabalho

A base de dados utilizada (dados abertos da SSP-RS) é composta por registros tabulares que incluem campos de texto curto (município, bairro, tipo de enquadramento), mas não dispõem de campos de texto longo, como relatos ou narrativas. Essa característica restringe o escopo a tarefas que operam sobre vocabulário controlado e estrutura relacional, tornando a tradução de linguagem natural para SQL a tarefa de PLN mais adequada ao problema.

Tarefas que dependem de texto longo, como reconhecimento de entidades em narrativas ou sumarização, não encontram insumo suficiente nesta base. O trabalho, portanto, se concentra na camada de consulta estruturada. Isso tem três consequências metodológicas:

1. **Não é possível avaliar o modelo em tarefas de extração de informação a partir de texto livre**, o que limitaria o escopo a uma comparação de modelos de PLN em tarefas de consulta. A avaliação se concentra em Text-to-SQL, que é a tarefa de PLN viável com o insumo disponível.

2. **A ausência de texto longo significa que a base não tem campos como "relato do solicitante" ou "narrativa do atendimento"**, que seriam o insumo para uma segunda camada de análise (mineração de texto sobre narrativas). Essa camada fica como trabalho futuro, quando a base for ampliada com os relatos.

3. **O trabalho é uma prova de conceito do pipeline de consulta**, não da mineração de texto. O que se transfere para outras bases é o procedimento (normalização, construção de conjunto de teste, prompt, métrica, análise), não o schema particular da SSP-RS.

### 11.8 Limitações

1. **Assimetria por design:** Regras calibradas, LLM cru.
2. **Domínio único:** SSP-RS.
3. **Sem RAG, sem fine-tuning:** declarado como trabalho futuro.
4. **Gabarito inconsistente em L4:** 30 dos 36 Erros Ambos em L4 são ambiguidade do gabarito.
5. **Não-determinismo:** 116 em 12/11/2026, 115 em 15/11/2026 e 16/11/2026. 115 é o oficial.
6. **k=5 não ablacionado.**
7. **CSV de teste com ~68 hashes desatualizados** (não afeta a métrica, mas é pendência de documentação).
8. **Classificação por par (aproximação):** 71 casos de revisão humana pendente (300 pares) + 13 casos (estudo de caso).
9. **Estudo de caso com 5 perguntas:** amostra pequena, resultado indicativo, não estatisticamente significativo.

### 11.9 Ameaças à validade

- **Validade interna:** a assimetria regras × LLM é declarada, não controlada.
- **Validade externa:** os resultados são de um domínio e de um modelo. Não generalizam para outros.
- **Validade de constructo:** Execution Accuracy é o padrão da área, mas não captura qualidade textual do SQL (legibilidade, revisabilidade).
- **Validade de conclusão:** 1 par de 300 (0,33 pp) é ruído. Não determina tendência.

### 11.10 Estabilidade dos resultados

A rodada de 12/11/2026 tinha few-shot = 116/300. A reexecução de 15/11/2026 deu 115/300. A reexecução de 16/11/2026 (ciclo completo) **reproduziu 115/300**, sem cair novamente no não-determinismo que gerou o 116.

**Interpretação:** o valor 115 é o comportamento estável do par (modelo, prompts, temperature, digests). O 116 de 12/11 é a exceção, não a regra. A diferença de 1 par (0,33 pp) é compatível com não-determinismo residual de Qwen 7B mesmo com `temperature=0`, mas a reprodução em duas execuções independentes reduz a preocupação.

**Implicação prática:** qualquer avaliação futura deste par (modelo + prompts) deve usar 115 como referência, não 116.

**Implicação metodológica:** o projeto documenta o não-determinismo de forma explícita (não apenas "temperature=0 garante determinismo"). Isso é mais honesto do que fingir que a reprodução é perfeita, e alinha o trabalho com a literatura recente sobre não-determinismo em LLMs.

**O que não foi feito:** não foi executada uma terceira rodada para estimar a distribuição empírica do few-shot (por exemplo, 10 rodadas, medindo desvio-padrão). Isso fica como trabalho futuro, mas duas execuções independentes com o mesmo resultado (115) são um sinal razoável de estabilidade para o escopo do projeto.

---

## Capítulo 12 — Cronologia da execução

### 12.1 Escopo do projeto

| Fase | Descrição | Status |
|---|---|---|
| Tarefa 1 | Ollama + Qwen2.5-Coder 7B | Concluída |
| Tarefa 2 | PostgreSQL, banco, staging | Concluída |
| Tarefa 3 | Normalização (ocorrencia + vitima) | Concluída |
| Tarefas 4-5 | 300 pares validados (60 × 5) | Concluída |
| Tarefa 6 | Regras + orquestrador | Concluída |
| Tarefa 7 | Avaliação LLM (zero-shot e few-shot) | Concluída |
| Tarefa 8 | Análise de acertos e erros | Concluída |
| Tarefa 9 | Reorganização (unificação + tutorial + análise única) | Fases 1–14 concluídas; Fase 15 pendente |
| Tarefa 10 | Artigo SBC (6+1 páginas) | Concluída em 29/11/2026 |
| Tarefa 11 | Slides + ensaio (sem demo ao vivo) | Pendente |

### 12.2 Fases da reorganização

| Fase | O que | Status |
|---|---|---|
| 1 | Backup | Concluída |
| 2 | Remoção de resultados e scripts antigos | Concluída |
| 3 | Reescrita do `baseline_lote1` | Concluída |
| 4 | Reescrita dos lotes 2 a 5 | Concluída |
| 5 | Reescrita do `baseline.py` | Concluída |
| 6 | Reescrita do `avaliacao_llm.py` | Concluída |
| 7 | Regeneração dos CSVs do LLM | Concluída |
| 8 | Validação formal dos 7 CSVs | Concluída (150/150 PASS) |
| 9 | `analise.py` (resumo, comparativo, markdown) | Concluída |
| 10 | Classificação de erros (300 pares) | Concluída com aproximação; revisão humana pendente |
| 11 | `TUTORIAL.md` v0.3 (seções 5 e 6) | Concluída; atualizada para v0.4 em 17/11; v1.5 em 30/11; v1.6 em 07/12 |
| 12 | Revisar `README.md` | Concluída em 30/11 (v3.2) |
| 13 | Reescrever `RELATORIO_TECNICO_COMPLETO.md` (v0.96) | Concluída em 16/11; unificada em v1.0 em 25/11; v1.5 em 07/12 |
| 14 | Triar `.md` de `TEMP/` → `DOCUMENTACAO/` | Concluída em 25/11 (2 arquivos em `DOCUMENTACAO/` e `README.md` na raiz) |
| 15 | Validar tutorial em cópia do banco | Pendente |

### 12.3 Decisões Q1–Q7

| # | Decisão |
|---|---|
| Q1 | Scripts de análise antigos: apagados |
| Q2 | Incluir `lote` e `categoria` no schema |
| Q3 | `analise.py` monolítico, sem `--tudo` |
| Q4 | Relatório técnico reescrito ao final |
| Q5 | 1 CSV por lote; sem CSV consolidado |
| Q6 | `analise_comparativo.csv` inclui `sql_referencia` |
| Q7 | 5 lotes como 5 módulos internos |

### 12.4 Itens 18, 20 e 21

**Item 18 (estudo de caso, concluído em 15/11/2026).** As 5 perguntas inéditas estão criadas e validadas no banco. Os 3 cenários foram executados (Regras 1/5, zero 0/5, few 1/5). A descoberta principal é que cada acertador acertou uma pergunta diferente.

**Item 20 (`--entrada`/`--saida` nos scripts, concluído em 15/11/2026).** `baseline.py` v2 e `avaliacao_llm.py` v3 ganharam os mesmos 2 parâmetros. Testados nas Regras (default, `--lote 3`, `--pergunta`) e no LLM v3 (zero-shot 69, few-shot 115, validação 214/214, análise OK). Modo `float` também adicionado.

**Item 21 (`ON DELETE CASCADE` na FK de `vitima`).** Descoberto em 15/11/2026 na extração do DDL. A FK `fk_vitima_ocorrencia` referencia `ocorrencia` com `ON DELETE CASCADE`.

### 12.5 Reexecução de 16/11/2026

O ciclo completo de 8 comandos foi reexecutado em 16/11/2026, na ordem obrigatória, com backup em `RESULTADOS_BK/`. Objetivo: confirmar empiricamente que os 3 números oficiais e o estudo de caso são reproduzíveis.

**Sequência executada:**

| # | Comando | Tempo | Resultado |
|---|---|---|---|
| 1 | `baseline.py` | ~7,5 min | 281/300 |
| 2 | `avaliacao_llm.py zero_shot` | 21,8 min | 69/300 |
| 3 | `avaliacao_llm.py few_shot` | 24,3 min | **115/300** |
| 4 | `baseline.py --entrada` (estudo) | 6,9 s | 1/5 |
| 5 | `avaliacao_llm.py zero_shot --entrada` | 28,0 s | 0/5 |
| 6 | `avaliacao_llm.py few_shot --entrada` | 27,6 s | 1/5 |
| 7 | `validacao_resultados_cenarios.py` | ~10 s | 214/214 PASS |
| 8 | `analise.py` | ~10 s | `[OK] Saidas consistentes` |

**Tempo total:** ~50 min.

**Confirmações:** 281/69/115, mapa 60/9/55/176, L4 few-shot = 19, estudo 1/0/1 com acertos cruzados, 214/214 checagens.

**Observação sobre os `REVISADO`:** antes da reexecução, os `ERROS_CLASSIFICADOS_REVISADO.csv` e `ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv` **não existiam em disco**. O `analise.py` os recriou como cópia inicial do `GERADO`. Os 71 + 13 casos de revisão humana continuam pendentes (outro integrante). Se havia versões editadas em `RESULTADOS_BK/`, é preciso restaurá-las manualmente.

### 12.6 Evolução dos documentos finais

Os 3 documentos formais do projeto (`TUTORIAL_INSTALACAO_EXECUCAO.md`, `README.md`, `RELATORIO.md`) passaram por evoluções até chegar à versão entregue:

| Documento | Versão final | O que sintetiza |
|---|---|---|
| `TUTORIAL_INSTALACAO_EXECUCAO.md` | v1.6 (07/12/2026) | Reprodução completa (instalação, dump, execução, leitura, análise, troubleshooting) |
| `README.md` | v3.2 (07/12/2026) | Visão geral do projeto, contribuições, requisitos, resumo do "como reproduzir" |
| `RELATORIO.md` | v1.5 (07/12/2026) | Este relatório completo (metodologia, resultados, discussão, cronologia, Apêndice A) |

As versões anteriores (TUTORIAL v0.3–v1.4, README v3.0–v3.1, RELATORIO v0.96–v1.4) foram substituídas ao longo da execução e não fazem parte do pacote entregue. A evolução de cada documento foi motivada por:

- **Correções factuais** (ex.: 116 → 115 no few-shot; 6 → 3 → 6 casos de 4q, conforme verificação contra os CSVs; CURIÚVA-MG → CURIÚVA).
- **Padronização de nomenclatura** ("Script Determinístico" → "Regras", mantendo "baseline" apenas em nomes técnicos).
- **Inclusão do estudo de caso** (item 18) como seção própria.
- **Expansão de verificações** (214 checagens em vez de 150) e de seções de leitura/análise/troubleshooting.
- **Correção de inconsistências entre documentos** (ex.: contagem de artefatos, referências a scripts).

### 12.7 Reestruturação final (25/11 a 07/12/2026)

**25/11/2026.** Reorganização da estrutura do repositório:

- **`DOCUMENTACAO/`** concentra os documentos técnicos formais (`TUTORIAL_INSTALACAO_EXECUCAO.md` e `RELATORIO.md`, além do `README.md` inicialmente, posteriormente movido para a raiz na revisão final de 07/12/2026).
- **`DATASET/`** contém o dump (`dump-ocorrencias_ssp_rs_pln-202611181549.zip`). Os CSVs originais da SSP-RS não são versionados.
- **Tutorial** reescrito na v1.2: parte do dump (não da normalização); verificação a cada etapa.
- **README** reescrito na v3.0: estrutura atualizada.

**26 e 27/11/2026.** Atualização da nomenclatura em prosa:

- **Relatório, tutorial e README** atualizados para usar **Regras** (script determinístico baseado em regras, intitulado `baseline.py`) em prosa. Nomes técnicos de arquivos, scripts, comandos e valores de cenário mantidos.

**29/11/2026.** Finalização do artigo SBC:

- **`main.tex`** finalizado. Nomenclatura adotada: "Regras" como abreviação de "script determinístico baseado em regras (doravante regras)". Artigo entregue. A pasta `TRABALHO_ESCRITO/` contém `main.tex`, `referencias.bib`, os arquivos do template SBC (`caption2.sty`, `sbc-template.sty`, `sbc.bst`) e a pasta `figuras/` com o `diagrama_compacto.pdf`.

**30/11/2026.** Atualização dos documentos finais:

- **`README.md` v3.2:** nomenclatura "Regras", 4q com 6 casos (IDs 148, 149, 156, 176, 178, 180), "heurística" removida da prosa.
- **`TUTORIAL_INSTALACAO_EXECUCAO.md` v1.5:** nomenclatura "Regras", adendo 9.4.11 (inspeção de múltiplos IDs), 4q com 6 casos, expansão de exemplos e troubleshooting.

**01/12/2026.** Versão do relatório:

- **`RELATORIO.md` v1.5:** nomenclatura "Regras", 4q com 6 casos, nota sobre o check 4q não disparar quando a referência tem `%`.

**07/12/2026.** Revisão final e preparação do repositório:

- **`README.md` v3.2 (revisado):** posicionado na raiz do repositório, estrutura com `TRABALHO_ESCRITO/`, dump com o nome real, referência ao Apêndice A do relatório.
- **`RELATORIO.md` v1.5 (revisado):** Cap. 12.6 e 12.7 **sem menção a arquivos que não fazem parte do pacote entregue**, estrutura atualizada.
- **`TUTORIAL_INSTALACAO_EXECUCAO.md` v1.6:** estrutura de pastas e terminologia alinhadas.
- **Preparação do repositório GitHub:** o `README.md` fica na raiz; `TUTORIAL_INSTALACAO_EXECUCAO.md` e `RELATORIO.md` ficam em `DOCUMENTACAO/`; o artigo LaTeX e o PDF compilado (`artigo_text_to_sql_ssp_rs.pdf`) são empacotados em `TRABALHO_ESCRITO/`; o dump vai em `DATASET/`; os CSVs da SSP-RS não são versionados.

---

## Capítulo 13 — Conclusão

O projeto avaliou o Qwen2.5-Coder 7B em Text-to-SQL sobre ocorrências policiais da SSP-RS. Três números fecham o estado de 07/12/2026:

| Via | Acertos | Accuracy |
|---|---|---|
| Regras | 281/300 | 93,7% |
| Zero-shot | 69/300 | 23,0% |
| Few-shot | 115/300 | 38,3% |

O zero-shot está alinhado com CodeLlama-7B no BIRD dev (23,73%) e 19,6 pp abaixo do Qwen no BIRD (42,6%). O few-shot fecha parte da diferença (+15,3 pp), concentrado em L5 (bairro) e L1 (filtro simples).

A diferença entre as Regras e o LLM (55,4 pp) mede o custo da calibração manual, não falha do modelo. As Regras são piso determinístico calibrado nos 300 pares; o LLM é uso cru do modelo.

A análise de erros identificou 16 classificações e 7 achados. O padrão dominante é a ausência de unaccent+ILIKE (95 casos), seguida de projeção excessiva (70 casos) e do conceito de "crime" sem filtro de grupo (57 casos). O few-shot ensina o que está nos exemplos, não o que falta.

O estudo de caso com 5 perguntas inéditas evidenciou empiricamente a assimetria: as Regras caem 73,7 pp, few-shot cai 18,3 pp, zero-shot cai 23,0 pp. Mas o achado mais forte é que **cada via acerta uma competência diferente** (Regras → padrão, few-shot → semântica, zero-shot → nenhuma). A assimetria não é hierárquica.

A reexecução de 16/11/2026 confirmou os 3 números oficiais e o estudo de caso. O few-shot = 115 é reprodutível.

O projeto entrega: conjunto de teste em português (300 pares), Regras, análise de erro por categoria, protocolo reprodutível (com 214 checagens de integridade), tutorial e estudo de caso. A contextualização com Beskorovainyi (2026) situa o resultado na literatura.

---

## Capítulo 14 — Trabalhos futuros

1. **Fine-tuning:** treinar o modelo com os 300 pares e avaliar em conjunto de teste separado.
2. **RAG:** buscar exemplos similares por similaridade em vez de 5 exemplos fixos.
3. **Ablação de k:** testar k=3, k=7, k=10 para confirmar a hipótese do "sweet spot".
4. **Outros modelos:** comparar com 3B, 13B, 70B e com modelos especializados em código.
5. **Outros domínios:** aplicar o pipeline a uma base diferente para testar generalização.
6. **Texto longo:** aplicar o pipeline a uma base com relatos em texto livre (segunda camada).
7. **Legibilidade do SQL:** avaliar não apenas execução, mas revisabilidade humana (Gatterbauer, 2026).
8. **Avaliação com LLM-as-judge:** comparar a classificação por par com uma avaliação por outro LLM.
9. **Reprodutibilidade em outros ambientes:** testar o tutorial em Linux, macOS, GPU diferentes.
10. **Distribuição empírica do few-shot:** executar N rodadas (por exemplo, 10) para medir desvio-padrão e intervalo de confiança. Duas execuções deram 115 (seção 11.10), mas uma estimativa empírica seria mais robusta.

---

## Capítulo 15 — Referências

- BESKOROVAINYI, V. How far do on-premises open LLMs get on Text-to-SQL? A cross-family size and technique frontier on BIRD. arXiv:2606.29733v2 [cs.CL], 2026. DOI: 10.48550/arXiv.2606.29733. Disponível em: https://arxiv.org/abs/2606.29733. Acesso em: 10 nov. 2026.
- FINEGAN-DOLLAK, C., CHU, J., GARDNER, M., KRISHNAMURTHY, J., RAVIKUMAR, P., RUDINGER, R., SHRIVASTAVA, D., SRIVASTAVA, D., and ROTH, D. (2018). Improving Text-to-SQL Evaluation Methodology. In Proceedings of ACL. p. 351–360. Disponível em: https://aclanthology.org/P18-1033/.
- GATTERBAUER, W. (2026). An Extended Tutorial and Vocabulary for Relational Language Design in an Era of AI-Assisted Query Generation. Proceedings of the VLDB Endowment. DOI: 10.14778/3827998.3828153. Disponível em: https://doi.org/10.14778/3827998.3828153.
- HUI, B., YANG, J., CUI, Z., YANG, J., LIU, D., ZHANG, L., LIU, T., ZHANG, J., YU, B., LU, K., DANG, K., FAN, Y., ZHANG, Y., YANG, A., MEN, R., HUANG, F., ZHENG, B., MIAO, Y., QUAN, S., FENG, Y., REN, X., REN, X., ZHOU, J., and LIN, J. (2024). Qwen2.5-Coder Technical Report. arXiv:2409.12186 [cs.SE]. Disponível em: https://arxiv.org/abs/2409.12186.
- JIVANI, S., MAHESHWARI, S., and SARAWAGI, S. (2025). Reliable Answers for Recurring Questions: Boosting Text-to-SQL Accuracy with Template Constrained Decoding. Proceedings of the ACM on Management of Data. DOI: 10.1145/3769822.
- LI, J., HUI, B., QU, G., YANG, J., LI, B., LI, B., WANG, B., QIN, B., GENG, R., HUO, N., ZHOU, X., MA, C., LI, G., CHANG, K. C. C., HUANG, F., CHENG, R., and LI, Y. (2023). Can LLM Already Serve as A Database Interface? A BIg Bench for Large-Scale Database Grounded Text-to-SQLs. In Advances in Neural Information Processing Systems (NeurIPS). v. 36, p. 42330–42357. Disponível em: https://arxiv.org/abs/2305.03111.
- LIU, M., and XU, J. (2025). NLI4DB: A Systematic Review of Natural Language Interfaces for Databases. Frontiers of Computer Science. DOI: 10.1007/s11704-025-50592-w.
- OLIVEIRA, R. B. D. de, and ALVES-SOUZA, S. N. (2026). AedesTAG: vigilância de arboviroses com documentos semanticamente estruturados e Retrieval-Augmented Generation. In Anais Estendidos do XXVI Simpósio Brasileiro de Computação Aplicada à Saúde (SBCAS). SBC. DOI: 10.5753/sbcas_estendido.2026.25262.
- RIO GRANDE DO SUL. Lei n. 15.610, de 29 de abril de 2021. Dispõe sobre a transparência dos registros da área da segurança pública no Estado do Rio Grande do Sul. Disponível em: https://www.al.rs.gov.br/legis.
- BRASIL. Lei n. 13.709, de 14 de agosto de 2018. Dispõe sobre a proteção de dados pessoais e altera a Lei n. 12.965, de 23 de abril de 2014 (Marco Civil da Internet). Disponível em: https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm.
- SSP-RS. Dados Abertos — Ocorrências Policiais. Disponível em: https://www.ssp.rs.gov.br/dados-abertos. Acesso em: 15 nov. 2026.
- YU, T., ZHANG, R., YANG, K., YASUNAGA, M., WANG, D., LI, Z., MA, J., LI, I., YAO, Q., ROMAN, S., ZHANG, Z., and RADEV, D. (2018). Spider: A Large-Scale Human-Labeled Dataset for Complex and Cross-Domain Semantic Parsing and Text-to-SQL Task. In Proceedings of EMNLP. p. 3911–3921. Disponível em: https://aclanthology.org/D18-1425/.

---

## Apêndice A — Estrutura de Funções dos Scripts

Este apêndice descreve, em nível de bloco, a estrutura de funções dos 5 scripts principais (o `baseline_lote1` representa os 5 lotes; o `baseline.py` é o orquestrador; o `avaliacao_llm.py` avalia o LLM; o `analise.py` consolida; o `validacao_resultados_cenarios.py` valida). Não é documentação linha a linha — é o mapa de execução, útil para auditoria e para a defesa.

### A.1 Cabeçalho comum a todos os scripts

Todos os scripts começam com um cabeçalho de 5 linhas (nome do script, lote/categoria, processo human-in-the-loop, fluxo resumido) e usam seções `# ----` para separar os blocos lógicos. Exemplo:

```python
# baseline_lote1_filtro_simples.py
# Lote 1 (IDs 1-60) do baseline determinístico: categoria filtro_simples.
# Construido em processo human-in-the-loop LLM-assisted (DeepSeek);
# aluno como curador e validador.
# Fluxo: CSV -> extrai -> monta SQL -> executa -> hash -> CSV (13 colunas unificadas).
```

Isso permite que qualquer leitor identifique o propósito do script sem abrir o código.

### A.2 `baseline_lote1_filtro_simples.py` (representa os 5 lotes)

**Fluxo de execução:**

```
1. detectar_encoding(caminho)          → detecta cp1252 / utf-8 / latin-1
2. detectar_separador(caminho, enc)    → detecta ; ou ,
3. _conectar(senha)                    → conecta ao PostgreSQL (com tratamento de senha)
4. carregar_catalogos(cur)             → carrega municípios (497), tipos (295),
                                          bairros (19.694), locais (9)
5. abrir ARQ_ENTRADA + filtrar LOTE    → lê o CSV de teste, filtra os 60 pares do lote
6. para cada par:
   a. extrair(pergunta, catálogos)     → dicionários + regras → parâmetros
   b. montar_sql(params)               → templates → SQL candidato
   c. cur.execute(sql_base)            → executa SQL gerado
   d. cur.execute(sql_referencia)      → executa SQL de referência
   e. serializar(rows, ordenada)       → serialização canônica + SHA-256
   f. comparar (int / multiset / ordenada)
   g. gravar linha no CSV de saída     → 13 colunas
7. imprimir resumo (Total, Acertos, Erros, Accuracy, Tempo)
8. con.close()
```

**Funções auxiliares:** `extrair_temporal` (só L2), `detectar_like` (só L5), `_classificar_um_sql` (não — esse é do `analise.py`).

**Saída:** `RESULTADOS/baseline_loteN.csv` (60 registros + header).

### A.3 `baseline.py` v2 (orquestrador)

**Fluxo de execução:**

```
1. main()                              → lê sys.argv
2. detectar conflito entre modos       → --entrada/--saida vs. --lote vs. --pergunta
3. despacha para um dos 4 modos:
   - modo_default(senha)               → executa os 5 lotes em sequência
   - modo_lote(n, senha)               → executa só o lote N
   - modo_pergunta(pergunta, senha)    → classifica em lote + exibe SQL (demo)
   - modo_estudo_caso(entrada, saida)  → processa CSV customizado (estudo de caso)
```

**Funções auxiliares:** `classificar_pergunta` (usada só em `--pergunta`), `carregar_modulo_lote(n)` (importa `baseline_loteN` dinamicamente), `_conectar`, `_detectar_encoding`, `_detectar_separador`.

**Saída:** `RESULTADOS/baseline_lote1.csv` a `baseline_lote5.csv` (modo default), ou o CSV único em `--entrada/--saida`.

### A.4 `avaliacao_llm.py` v3

**Fluxo de execução:**

```
1. main()                              → lê sys.argv (--cenario, --senha, --fresh,
                                          --entrada, --saida)
2. executar_cenario(...)               → orquestra o ciclo
3. detectar_encoding + validar_entrada → verifica encoding + campos obrigatórios
4. (se --fresh) remover CSV anterior
5. carregar_progresso(ARQ_SAIDA)       → lê checkpoint (IDs já processados)
6. _conectar(senha) + set_session(readonly=True)
7. para cada par pendente:
   a. montar_prompt_zero(pergunta)     → ou montar_prompt_few (5 exemplos)
   b. chamar_ollama(prompt)            → inferência (temperature=0, num_predict=512)
   c. extrair_sql(resposta)            → cascata: ```sql → bloco genérico → linha SELECT/WITH
   d. validar_sql(sql_llm)             → PALAVRAS_PROIBIDAS, começa com SELECT/WITH, sem ;
   e. cur.execute(sql_llm)             → executa (read-only)
   f. cur.execute(sql_referencia)      → executa gabarito
   g. serializar + comparar            → int / multiset / ordenada / float
   h. gravar linha (fsync por linha)   → CSV + log
   i. barra_progresso(...)             → exibe progresso + ETA
8. imprimir resumo (Total, Acertos, Accuracy, Tempo)
9. con.close()
```

**Funções auxiliares:** `detectar_modo(res_e)` (lê o prefixo do resultado esperado), `barra_progresso`, `gravar_linha`.

**Saída:** `RESULTADOS/<cenario>.csv` (300 registros) + `RESULTADOS/<cenario>.log`.

### A.5 `validacao_resultados_cenarios.py` v5

**Fluxo de execução:**

```
1. main()                              → itera sobre CONJUNTOS (2 conjuntos)
2. para cada conjunto:
   a. verifica se o CSV de referência existe
      - se não existe e é opcional → pula silenciosamente
      - se não existe e é obrigatório → FALHA
   b. verifica se todos os arquivos de resultado existem
      - se algum falta → FALHA (estado inconsistente)
   c. carrega o CSV de referência (ref_por_id, ids_ref)
   d. seção A: secao_a(arquivos)       → estrutura (arquivo existe, header, registros)
   e. seção B: secao_b(arquivos, ...)  → campos (id, lote, status, tempo, etc.)
   f. seção C: secao_c(arquivos)       → consistência interna (acertou ↔ status)
   g. seção D: secao_d(arquivos, ref)  → consistência com o CSV de referência
   h. seção E: secao_e(arquivos, ...)  → cobertura (todos os IDs, sem invenção)
   i. seção F: secao_f(...)            → métricas informativas (não conta como checagem)
   j. exportar_resultados_csv(...)     → grava CSV de validação do conjunto
3. sumario_final()                     → RESUMO GERAL + exit code
```

**Funções auxiliares:** `registrar(secao, descricao, ok, detalhe)` (empilha cada checagem), `carregar_csv`, `rotulo`.

**Saída:** `RESULTADOS/validacao_resultados.csv` (150 checagens) + `RESULTADOS/PERGUNTAS_INEDITAS/validacao_resultados.csv` (64 checagens). Exit code 0 (TUDO OK) ou 1 (FALHAS).

### A.6 `analise.py` v5

**Fluxo de execução:**

```
1. main()                              → lê flags (--resumo, --comparativo,
                                          --markdown, --erros-classificados, --estudo-caso)
2. validar_entrada()                   → confere os 7 arquivos em ARQUIVOS_ENTRADA
3. carregar_teste()                    → lê TESTES/conjunto_teste_ssp_rs.csv
4. carregar_cenarios()                 → agrupa os 7 CSVs por cenário
5. calcular_resumo(cenarios)           → accuracy por cenário × lote (18 linhas)
6. calcular_comparativo(cenarios, teste) → 300 linhas com 3 SQLs gerados lado a lado
7. (se --erros-classificados)
   gerar_erros_classificados(comparativo)
     a. filtra pares com padrao = "erros_ambos"
     b. para cada par: classificar_par(...) → _classificar_um_sql(...) (14 checks)
     c. grava ERROS_CLASSIFICADOS_GERADO.csv + ERROS_CLASSIFICADOS_REVISADO.csv (se não existe)
8. (se estudo de caso completo)
   calcular_estudo_caso()              → 5 pares × 3 cenários
   gerar_erros_classificados_estudo()  → 13 linhas
9. (se --markdown)
   gerar_markdown(resumo, comparativo, cenarios, erros_stats)
   + gerar_secao_estudo_caso_md(...)   → 6 seções
10. validar_saida(...)                 → auto-validação (consistência entre arquivos)
```

**Funções auxiliares:** `_classificar_um_sql(p, r, s, lote)` (14 checks em ordem), `_contar_colunas_select`, `escrever_csv`, `escrever_markdown`, `pct` (troca `.` por `,`).

**Saída:** 8 artefatos (resumo, comparativo, markdown, erros gerado, erros revisado, estudo de caso, erros inéditas gerado, erros inéditas revisado).

### A.7 Ordem de execução no ciclo

A ordem reflete a dependência entre os scripts (Cap. 5, seção 5.10):

```
1. baseline.py              → 5 CSVs (baseline_lote1..5.csv)
2. avaliacao_llm.py zero    → zero_shot.csv + zero_shot.log
3. avaliacao_llm.py few     → few_shot.csv + few_shot.log
4. baseline.py --entrada    → PERGUNTAS_INEDITAS/baseline.csv
5. avaliacao_llm.py --entrada zero → PERGUNTAS_INEDITAS/zero_shot.csv
6. avaliacao_llm.py --entrada few  → PERGUNTAS_INEDITAS/few_shot.csv
7. validacao_resultados_cenarios.py → 2 CSVs de validação
8. analise.py               → 8 artefatos consolidados
```

A validação (7) roda **antes** da análise (8), porque a análise assume CSVs confiáveis. A execução (1–6) roda antes da validação, porque os CSVs precisam existir. O estudo de caso (4–6) entra entre a execução principal e a validação, para que os 3 CSVs do estudo sejam incluídos como segundo conjunto.

### A.8 Observações

- **Nenhum script altera os dados de entrada.** Os scripts de execução são read-only na sessão PostgreSQL (`set_session(readonly=True)`); os de análise só leem CSVs.
- **Nenhum script depende de biblioteca externa** além de `psycopg2-binary` (execução) e da biblioteca padrão do Python (`csv`, `re`, `os`, `time`, `hashlib`, `unicodedata`, `urllib`).
- **Todas as funções de comparação** (`serializar`, `int`, `multiset`, `ordenada`, `float`) estão implementadas no próprio script, sem dependência de bibliotecas externas.
- **Os scripts são autoexplicativos**: o cabeçalho de 5 linhas, as seções `# ----` e os nomes de função (`detectar_encoding`, `carregar_catalogos`, `montar_sql`, `serializar`) permitem que o leitor entenda o fluxo sem precisar de documentação separada.

---

**Fim do relatório completo (v1.5).**
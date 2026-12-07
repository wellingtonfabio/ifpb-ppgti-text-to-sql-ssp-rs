# Tutorial de Instalação e Execução — Projeto PLN 2026.2

**Versão:** 1.6
**Data:** 07/12/2026
**Autores:** Wellington Fábio Oliveira e Silva, Flávio Vinicius Zeferino de Farias
**Nota LLM-assisted:** este tutorial foi construído em processo human-in-the-loop LLM-assisted (DeepSeek e Google Gemini), com os alunos como curadores e validadores.

**Objetivo:** permitir que qualquer pessoa reproduza o experimento completo (instalação do ambiente, restauração do banco, execução dos scripts, leitura e análise dos resultados) em uma máquina com GPU NVIDIA, Windows 11, PostgreSQL 18+ e Ollama.

**O que NÃO é este tutorial:**
- Não é tutorial de instalação do PostgreSQL do zero (o banco vem de um dump `.zip` com um `.sql` dentro).
- Não é tutorial de treinamento do modelo (o Qwen é baixado pronto via Ollama).
- Não é tutorial de normalização dos CSVs da SSP-RS (a normalização já está no dump).

**Nomenclatura:** em prosa, usa-se **Regras** (script determinístico baseado em regras, intitulado `baseline.py`). Nomes de arquivos, scripts, comandos e valores de cenário mantêm `baseline` (`baseline.py`, `baseline_lote1.csv`, `--cenario baseline`).

---

## Sumário

1. [Visão geral](#1-visão-geral)
2. [Requisitos](#2-requisitos)
3. [Instalação do ambiente](#3-instalação-do-ambiente)
4. [Obtenção dos dados da SSP-RS](#4-obtenção-dos-dados-da-ssp-rs)
5. [Restauração do banco de dados](#5-restauração-do-banco-de-dados)
6. [Estrutura de pastas](#6-estrutura-de-pastas)
7. [Roteiro de execução](#7-roteiro-de-execução)
8. [Execuções opcionais](#8-execuções-opcionais)
9. [Leitura dos resultados](#9-leitura-dos-resultados)
10. [Análise dos resultados](#10-análise-dos-resultados)
11. [Troubleshooting](#11-troubleshooting)
12. [Checklist final](#12-checklist-final)

---

## 1. Visão geral

O projeto tem **5 fases**, executadas nesta ordem:

| Fase | O que faz | Tempo estimado | Artefatos gerados |
|---|---|---|---|
| **Instalação** | PostgreSQL + Python + psycopg2 + Ollama + modelo | 30–60 min | Ambiente verificado |
| **Dados** | Download dos CSVs da SSP-RS + restauração do dump | 15–30 min | `DATASET/` populada, banco restaurado |
| **Execução** | 8 comandos (1 das Regras, 2 do LLM, 3 do estudo, 1 validação, 1 análise) | ~50 min | 24 arquivos em `RESULTADOS/` |
| **Leitura** | Abrir CSVs, `analise.md`, planilhas | 10–20 min | Compreensão dos números |
| **Análise** | Interpretar os números, identificar padrões, extrair conclusões | 20–40 min | Conclusões sobre o experimento |

**Números oficiais esperados ao final:**

| Cenário | Acertos | Accuracy |
|---|---|---|
| Regras | 281/300 | 93,7% |
| Zero-shot | 69/300 | 23,0% |
| Few-shot | 115/300 | 38,3% |

**Estudo de caso (5 perguntas inéditas):** Regras 1/5, zero-shot 0/5, few-shot 1/5.

**Validação de integridade:** 214/214 checagens PASS.

---

## 2. Requisitos

### 2.1 Hardware

| Componente | Mínimo | Recomendado |
|---|---|---|
| CPU | Intel Core i5 ou equivalente | Intel Core i7 (o projeto usou i7-13650HX, 14 núcleos, 20 threads) |
| RAM | 16 GB | 16 GB |
| GPU | NVIDIA com 8 GB VRAM | RTX 4060 ou superior (o projeto usou RTX 4060 Laptop, 8188 MiB) |
| Disco livre | ~10 GB | ~20 GB (banco 538 MB + modelo 4,7 GB + espaço de trabalho) |
| Sistema | Windows 11 | Windows 11 Home/Pro, build 26300 |

**Nota sobre GPU:** o projeto usa Ollama com GPU. Sem GPU NVIDIA com 8 GB VRAM, o LLM roda em CPU, mas fica ~30× mais lento. O restante do projeto (Regras, validação, análise) funciona sem GPU.

### 2.2 Software

| Software | Versão testada | Onde obter |
|---|---|---|
| PostgreSQL | 18.6 | https://www.postgresql.org/download/windows/ |
| Python | 3.14.3 | https://www.python.org/downloads/ |
| psycopg2-binary | 2.9.13 | `pip install psycopg2-binary==2.9.13` |
| Ollama | 0.40.16 | https://ollama.com/download |
| Qwen2.5-Coder 7B | digest `dae161e2...` | `ollama pull qwen2.5-coder:7b` |

**Tolerância:** versões superiores do PostgreSQL (18.7+), Python (3.15+) e Ollama (0.41+) devem funcionar, mas os números podem variar levemente. Se o ambiente não for idêntico ao documentado, os resultados podem não se reproduzir exatamente (ex.: few-shot pode dar 116 ou 117 em vez de 115, por não-determinismo residual do modelo).

---

## 3. Instalação do ambiente

### 3.1 PostgreSQL

**3.1.1** Baixar o instalador em https://www.postgresql.org/download/windows/. Versão 18.6.

**3.1.2** Executar o instalador. Durante a instalação:
- **Senha do superusuário `postgres`:** anote (usada em todos os scripts).
- **Porta:** 5432 (padrão).
- **Locale:** Portuguese_Brazil.1252 (ou padrão do sistema).
- **Componentes:** Stack Builder é opcional; pode desmarcar.

**3.1.3** Verificar a instalação. O `psql` **não fica no PATH** por padrão. Use o caminho completo:

```
"C:\Program Files\PostgreSQL\18\bin\psql.exe" --version
```

**Saída esperada:**
```
psql (PostgreSQL) 18.6
```

**Se aparecer `'psql' não é reconhecido...`:** o `psql` não está no PATH e você não usou o caminho completo. Use `"C:\Program Files\PostgreSQL\18\bin\psql.exe"` em vez de `psql`.

**Se a versão for diferente de 18.6:** pode funcionar (18.5, 18.7, 19.0), mas os números podem variar levemente. Anote a versão.

**3.1.4** Se o PostgreSQL foi instalado em outro drive ou versão, ajuste o caminho nos comandos abaixo. Para localizar:

```
where /r "C:\Program Files\PostgreSQL" psql.exe
```

**Saída esperada:**
```
C:\Program Files\PostgreSQL\18\bin\psql.exe
```

(ou o caminho correspondente à sua instalação, se você instalou em outro drive/versão)

### 3.2 Python e psycopg2

**3.2.1** Baixar Python 3.14.3 em https://www.python.org/downloads/. **Marcar "Add Python to PATH"** durante a instalação.

**3.2.2** Verificar:

```
python --version
```

**Saída esperada:**
```
Python 3.14.3
```

**Se aparecer `'python' não é reconhecido...`:** o Python não foi adicionado ao PATH. Reinstale marcando a opção, ou use o caminho completo (ex.: `C:\Users\SEU_NOME\AppData\Local\Programs\Python\Python314\python.exe`).

**3.2.3** Instalar psycopg2-binary:

```
pip install psycopg2-binary==2.9.13
```

**Saída esperada (resumida):**
```
Collecting psycopg2-binary==2.9.13
  Downloading psycopg2_binary-2.9.13-cp314-cp314-win_amd64.whl (2.8 MB)
Installing collected packages: psycopg2-binary
Successfully installed psycopg2-binary-2.9.13
```

**Se aparecer `error: Microsoft Visual C++ 14.0 or greater is required`:** você está tentando instalar a versão `psycopg2` (sem `-binary`). Use `psycopg2-binary` (que tem os binários pré-compilados). O comando acima já usa `-binary`.

**3.2.4** Verificar:

```
pip show psycopg2-binary | findstr Version
```

**Saída esperada:**
```
Version: 2.9.13
```

**Se o output estiver vazio:** o psycopg2-binary não foi instalado. Volte ao passo 3.2.3.

### 3.3 Ollama e modelo

**3.3.1** Baixar Ollama em https://ollama.com/download e executar o instalador.

**3.3.2** Verificar:

```
ollama --version
```

**Saída esperada:**
```
ollama version is 0.40.16
```

(ou superior)

**Se aparecer `'ollama' não é reconhecido...`:** o Ollama não foi adicionado ao PATH, ou o serviço não está rodando. Reinicie o terminal. Se persistir, verifique se o serviço do Windows está ativo (`services.msc` → "Ollama").

**3.3.3** Baixar o modelo:

```
ollama pull qwen2.5-coder:7b
```

**Tamanho:** ~4,7 GB. O tempo depende da velocidade da internet.

**Saída esperada (resumida):**
```
pulling manifest
pulling dae161e27b0e... 100% ▕████████████████████████████████████████▏ 4.7 GB
pulling 62fbfd9edfff... 100% ▕████████████████████████████████████████▏ 1.6 KB
...
success
```

**Se aparecer `Error: pull model manifest: ...`:** falha de rede. Tente novamente; se persistir, verifique firewall/proxy.

**3.3.4** Verificar o download:

```
ollama list
```

**Saída esperada:**
```
NAME                       ID              SIZE      MODIFIED
qwen2.5-coder:7b           dae161e27b0e    4.7 GB    X minutes ago
qwen2.5-coder:latest       dae161e27b0e    4.7 GB    X minutes ago
```

**Atenção ao digest `dae161e27b0e`:** se o digest for diferente, a versão do modelo mudou e os números podem não se reproduzir. Se aparecer **outros modelos** (ex.: `qwen3.5`, `qwen2.5-coder:1.5b-base`), eles **não interferem** no projeto.

**3.3.5** Testar a inferência:

```
ollama run qwen2.5-coder:7b "SELECT COUNT(*) FROM tabela;"
```

**Saída esperada (algo como):**
```
SELECT COUNT(*) FROM tabela;
```

Ou uma explicação sobre o SQL. O modelo responde em português ou inglês.

**Para sair:** digite `/bye` e Enter.

**3.3.6** Verificar que a GPU está sendo usada. Enquanto uma chamada estiver rodando (ou logo após), abra **outro terminal**:

```
ollama ps
```

**Saída esperada:**
```
NAME                       ID              SIZE      PROCESSOR    UNTIL
qwen2.5-coder:7b           dae161e27b0e    4.7 GB    100% GPU     4 minutes from now
```

**Atenção à coluna `PROCESSOR`:** deve mostrar `100% GPU`. Se mostrar `100% CPU`, a GPU não foi detectada. Verifique:
- Driver NVIDIA atualizado (`nvidia-smi` deve funcionar).
- Ollama instalado com suporte a CUDA.
- Reinicie o serviço do Ollama.

**Se aparecer `NAME` vazio:** nenhum modelo está carregado (normal, se o teste do 3.3.5 já terminou). Rode `ollama run` novamente e depois `ollama ps` em outro terminal.

---

## 4. Obtenção dos dados da SSP-RS

A pasta `DATASET/` contém os **arquivos originais da SSP-RS** (CSVs) e o **dump do banco** (`.zip` com `.sql` dentro). Ela é **necessária** para a reprodutibilidade completa: o dump é a fonte de verdade do experimento, e os CSVs originais permitem auditoria e re-normalização futura.

### 4.1 Download dos CSVs da SSP-RS

**4.1.1** Acessar https://www.ssp.rs.gov.br/dados-abertos.

**4.1.2** Baixar os dois arquivos de ocorrências policiais:
- **Ocorrências jan–dez 2025** (~225 MB)
- **Ocorrências jan–set 2026** (~123 MB)

**Os arquivos não são versionados no repositório do projeto** (ultrapassam o limite do GitHub). O download é manual.

**Características dos arquivos:**
- Encoding: Latin-1 (`cp1252`)
- Separador: `;`
- Até 183 colunas no arquivo de 2025 (vítimas em triplas repetidas)
- Header: com nomes de colunas

### 4.2 Organização da pasta `DATASET/`

Colocar na pasta `DATASET/`:

```
DATASET/
├── dump-ocorrencias_ssp_rs_pln-202611181549.zip   ← dump do banco (fornecido)
├── SPJ_DADOS_ABERTOS_OCORRENCIAS_JAN_DEZ_2025.csv  ← download da SSP-RS
└── SPJ_DADOS_ABERTOS_OCORRENCIAS_JAN_SET_2026.csv  ← download da SSP-RS
```

**O dump vem zipado.** Antes de restaurar, extraia o conteúdo:
- Botão direito no `dump-ocorrencias_ssp_rs_pln-202611181549.zip` → "Extrair tudo".
- O resultado será um arquivo `dump-ocorrencias_ssp_rs_pln-202611181549.sql` (sem `.zip`).

**Se o dump tiver outro nome**, ajuste o comando da seção 5.3. Os nomes dos CSVs são sugestão (o tutorial usa esses nomes, mas você pode renomear desde que ajuste os comandos de verificação).

### 4.3 Verificação dos CSVs

**4.3.1** Ver o header do CSV de 2025 (primeira linha):

```
powershell -Command "Get-Content 'DATASET\SPJ_DADOS_ABERTOS_OCORRENCIAS_JAN_DEZ_2025.csv' -TotalCount 1"
```

**Saída esperada (resumida):**
```
ano_ocorrencia;sequencia;data_fato;hora_fato;grupo_fato;tipo_enquadramento;tipo_fato;municipio_fato;local_fato;bairro;qtd_vitimas;vitima_1_idade;vitima_1_sexo;...
```

(uma linha longa com nomes de colunas separados por `;`)

**Se aparecer caracteres estranhos (`Ã§`, `Ã£`):** o CSV está em Latin-1 (`cp1252`), e o PowerShell está renderizando como Latin-1. **É normal**. Use Notepad para ver acentos corretamente. Ou abra no Excel/LibreOffice.

**4.3.2** Contar linhas do CSV de 2025 (aproximado):

```
powershell -Command "(Get-Content 'DATASET\SPJ_DADOS_ABERTOS_OCORRENCIAS_JAN_DEZ_2025.csv').Length"
```

**Saída esperada:** ~1.400.000 (incluindo o header).

**Se aparecer um número muito menor (ex.: 1000):** o arquivo está incompleto. Baixe novamente.

**Nota:** os CSVs **não são lidos pelos scripts de execução**. Os scripts leem de `TESTES/` e do banco. Os CSVs em `DATASET/` existem para documentação e auditoria.

---

## 5. Restauração do banco de dados

O banco `ocorrencias_ssp_rs_pln` vem de um **dump em formato SQL** (arquivo `.sql` gerado com `pg_dump`, dentro do `.zip` fornecido). O dump contém:
- As duas tabelas prontas: `ocorrencia` (1.354.884 linhas, 11 colunas) e `vitima` (1.196.825 linhas, 6 colunas).
- A chave estrangeira `fk_vitima_ocorrencia` com `ON DELETE CASCADE`.
- A extensão `unaccent` (ou a instrução para criá-la, dependendo de como o dump foi gerado).

**O nome do banco restaurado precisa ser exatamente `ocorrencias_ssp_rs_pln`.** Os scripts têm esse nome hardcoded; se restaurar com outro nome, os scripts falham com "database does not exist".

### 5.1 Criar o banco vazio

Abra o `cmd` na raiz do projeto (`D:\Documents\IFPB_PROJETO_PLN\`) e execute:

```
"C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -c "CREATE DATABASE ocorrencias_ssp_rs_pln WITH ENCODING 'UTF8' LC_COLLATE 'Portuguese_Brazil.1252' LC_CTYPE 'Portuguese_Brazil.1252' TEMPLATE template0;"
```

**Saída esperada:**
```
CREATE DATABASE
```

**Se aparecer `ERROR: database "ocorrencias_ssp_rs_pln" already exists`:** o banco já existe. Se for de uma tentativa anterior, pode ser usado (pule para a verificação 5.4). Se for um banco corrompido, apague e recrie:

```
"C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -c "DROP DATABASE ocorrencias_ssp_rs_pln;"
```

E depois recrie.

### 5.2 Criar a extensão `unaccent`

A extensão `unaccent` precisa existir **antes** da restauração, caso o dump não a inclua. Para garantir:

**Conectar ao banco recém-criado:**

```
"C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d ocorrencias_ssp_rs_pln
```

**Saída esperada:**
```
psql (PostgreSQL) 18.6
Digite "help" para ajuda.

ocorrencias_ssp_rs_pln=#
```

**Dentro do `psql`, executar:**

```sql
CREATE EXTENSION IF NOT EXISTS unaccent;
```

**Saída esperada:**
```
CREATE EXTENSION
```

**Sair do `psql`:** digitar `\q` e Enter.

```
ocorrencias_ssp_rs_pln=# \q
D:\Documents\IFPB_PROJETO_PLN>
```

### 5.3 Restaurar o dump

Com o `cmd` aberto na raiz do projeto, **descompacte o `.zip`** primeiro (botão direito → "Extrair tudo"). O resultado será `dump-ocorrencias_ssp_rs_pln-202611181549.sql`. Depois:

```
"C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d ocorrencias_ssp_rs_pln -f "DATASET\dump-ocorrencias_ssp_rs_pln-202611181549.sql"
```

**Tempo de restauração:** ~5–10 min (depende do disco).

**O que aparece durante a restauração:** o `psql -f` executa cada comando SQL do dump em sequência e imprime o resultado. Você verá uma sequência longa de:

```
SET
SET
CREATE TABLE
ALTER TABLE
CREATE TABLE
ALTER TABLE
COPY 1354884
COPY 1196825
CREATE INDEX
ALTER TABLE
...
```

No final, o prompt do Windows volta a aparecer (`D:\Documents\IFPB_PROJETO_PLN>`). **Não há mensagem de "sucesso"** — a ausência de `ERROR:` é o sinal de que deu certo.

**Se aparecer `ERROR: extension "unaccent" already exists`:** inofensivo. A seção 5.2 já criou a extensão. A restauração continua.

**Se aparecer `could not open file`:** o caminho do arquivo `.sql` está errado. Confirme que o arquivo extraído está em `DATASET\dump-ocorrencias_ssp_rs_pln-202611181549.sql` e que você está rodando o comando da raiz do projeto.

**Se aparecer `permission denied`:** o usuário do Windows não tem permissão de leitura no arquivo. Verifique as permissões.

**Se aparecer `ERROR:` no meio da restauração:** veja a seção 11.3 (Troubleshooting) antes de continuar.

### 5.4 Verificação da restauração

**5.4.1** Contagens:

```
"C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d ocorrencias_ssp_rs_pln -c "SELECT COUNT(*) FROM ocorrencia;" -c "SELECT COUNT(*) FROM vitima;"
```

**Saída esperada:**
```
  count
---------
 1354884
(1 linha)

  count
---------
 1196825
(1 linha)
```

**Se os números forem diferentes:** o dump está corrompido ou incompleto. Restaure de novo.

**5.4.2** Extensões:

```
"C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d ocorrencias_ssp_rs_pln -c "SELECT extname FROM pg_extension;"
```

**Saída esperada:**
```
 extname
---------
 plpgsql
 unaccent
(2 linhas)
```

**Se faltar `unaccent`:** execute o passo 5.2 novamente.

**5.4.3** Encoding:

```
"C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d ocorrencias_ssp_rs_pln -c "SHOW server_encoding;"
```

**Saída esperada:**
```
 server_encoding
-----------------
 UTF8
(1 linha)
```

**5.4.4** Vítimas órfãs (integridade referencial):

```
"C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d ocorrencias_ssp_rs_pln -c "SELECT COUNT(*) FROM vitima v LEFT JOIN ocorrencia o ON v.ano_ocorrencia = o.ano_ocorrencia AND v.sequencia_ocorrencia = o.sequencia WHERE o.ano_ocorrencia IS NULL;"
```

**Saída esperada:**
```
 count
-------
     0
(1 linha)
```

**Se o número for diferente de 0:** há vítimas sem ocorrência correspondente. O banco está inconsistente.

**5.4.5** Índices (apenas as PKs):

```
"C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d ocorrencias_ssp_rs_pln -c "SELECT indexname FROM pg_indexes WHERE schemaname = 'public' AND tablename IN ('ocorrencia', 'vitima') ORDER BY tablename, indexname;"
```

**Saída esperada:**
```
   indexname
----------------
 ocorrencia_pkey
 vitima_pkey
(2 linhas)
```

**Se aparecerem outros índices:** ok, mas o esperado é só as 2 PKs. Índices extras não afetam o experimento, só o tempo de execução.

**Se qualquer número estiver diferente** (contagens, extensões, encoding, órfãs), o dump está corrompido ou incompleto. Restaure de novo (seção 5.3).

---

## 6. Estrutura de pastas

### 6.1 Estrutura padrão (testada)

A estrutura testada é:

```
D:\Documents\IFPB_PROJETO_PLN\
├── README.md                         (visão geral do projeto)
├── DOCUMENTACAO\                     (documentação técnica detalhada)
│   ├── TUTORIAL_INSTALACAO_EXECUCAO.md   (este arquivo)
│   └── RELATORIO.md                      (relatório completo)
├── SCRIPTS\                          (9 scripts Python)
├── TESTES\                           (conjunto_teste_ssp_rs.csv e perguntas_ineditas.csv)
├── RESULTADOS\                       (24 artefatos gerados pelo ciclo)
│   └── PERGUNTAS_INEDITAS\           (9 artefatos do estudo de caso)
├── DATASET\                          (CSVs originais + dump do banco)
│   ├── dump-ocorrencias_ssp_rs_pln-202611181549.zip
│   ├── dump-ocorrencias_ssp_rs_pln-202611181549.sql   (extraído do zip)
│   ├── SPJ_DADOS_ABERTOS_OCORRENCIAS_JAN_DEZ_2025.csv
│   └── SPJ_DADOS_ABERTOS_OCORRENCIAS_JAN_SET_2026.csv
└── TRABALHO_ESCRITO\                 (artigo SBC em LaTeX e PDF compilado)
    ├── main.tex
    ├── referencias.bib
    ├── caption2.sty, sbc-template.sty, sbc.bst
    ├── artigo_text_to_sql_ssp_rs.pdf
    └── figuras\
        └── diagrama_compacto.pdf
```

**Para criar essa estrutura do zero, use os comandos abaixo no `cmd`:**

```
mkdir D:\Documents\IFPB_PROJETO_PLN
cd /d D:\Documents\IFPB_PROJETO_PLN
mkdir DOCUMENTACAO
mkdir SCRIPTS
mkdir TESTES
mkdir RESULTADOS
mkdir RESULTADOS\PERGUNTAS_INEDITAS
mkdir DATASET
mkdir TRABALHO_ESCRITO
mkdir TRABALHO_ESCRITO\figuras
```

**O que aparece:** no Windows, os `mkdir` são **silenciosos** em caso de sucesso. Nada é impresso na tela. Se a pasta já existir, aparece:

```
A subpasta ou o arquivo D:\Documents\IFPB_PROJETO_PLN\SCRIPTS já existe.
```

Isso é **inofensivo** — a pasta já está criada.

**Para verificar se tudo existe:**

```
dir D:\Documents\IFPB_PROJETO_PLN
```

**Saída esperada (resumida):**
```
 Pasta de D:\Documents\IFPB_PROJETO_PLN

07/12/2026  10:00    <DIR>          .
07/12/2026  10:00    <DIR>          ..
07/12/2026  10:00    <DIR>          DATASET
07/12/2026  10:00    <DIR>          DOCUMENTACAO
07/12/2026  10:00             8.192 README.md
07/12/2026  10:00    <DIR>          RESULTADOS
07/12/2026  10:00    <DIR>          SCRIPTS
07/12/2026  10:00    <DIR>          TESTES
07/12/2026  10:00    <DIR>          TRABALHO_ESCRITO
```

As 6 pastas listadas (`DATASET`, `DOCUMENTACAO`, `RESULTADOS`, `SCRIPTS`, `TESTES`, `TRABALHO_ESCRITO`) e o `README.md` na raiz devem aparecer. Se faltar alguma pasta, crie.

**Conteúdo a colocar em cada pasta:**

| Pasta/arquivo | O que colocar |
|---|---|
| `README.md` (raiz) | Visão geral do repositório |
| `DOCUMENTACAO\` | Os 2 `.md` de documentação técnica (tutorial e relatório) |
| `SCRIPTS\` | Os 9 scripts Python (baixar do repositório) |
| `TESTES\` | `conjunto_teste_ssp_rs.csv` (300 pares) e `perguntas_ineditas.csv` (5 pares) |
| `RESULTADOS\` | **Vazia** (os scripts preenchem) |
| `RESULTADOS\PERGUNTAS_INEDITAS\` | **Vazia** (os scripts preenchem) |
| `DATASET\` | Os 2 CSVs da SSP-RS (seção 4) + o dump `dump-ocorrencias_ssp_rs_pln-202611181549.zip` |
| `TRABALHO_ESCRITO\` | `main.tex`, `referencias.bib`, `caption2.sty`, `sbc-template.sty`, `sbc.bst`, `artigo_text_to_sql_ssp_rs.pdf` |
| `TRABALHO_ESCRITO\figuras\` | `diagrama_compacto.pdf` |

### 6.2 Os scripts funcionam em outro caminho?

**Sim, desde que a estrutura interna seja mantida.**

Os scripts usam `os.path.dirname(os.path.abspath(__file__))` para descobrir a própria localização e, a partir dela, acessar `../TESTES/`, `../RESULTADOS/`, etc. Isso significa que:

- **O nome da pasta raiz não importa.** Pode ser `IFPB_PROJETO_PLN`, `meu_projeto`, `teste_reproducao`, etc.
- **O drive não importa.** Pode ser `D:\`, `C:\Users\SEU_NOME\Documents\`, `E:\projetos\`, etc.
- **O que importa é a estrutura relativa:** `SCRIPTS/`, `TESTES/` e `RESULTADOS/` precisam ser irmãos.

**Exemplo válido (funciona):**
```
C:\Users\joao\Desktop\PLN\
├── SCRIPTS\
├── TESTES\
└── RESULTADOS\
```

**Exemplo inválido (não funciona):**
```
C:\Users\joao\PLN\
├── scripts\        ← minúsculo (o script procura "SCRIPTS")
├── tests\          ← nome diferente
└── results\
```

**Regra prática:** se os nomes das pastas forem **exatamente** `SCRIPTS`, `TESTES`, `RESULTADOS` (maiúsculos) e forem **irmãs**, funciona em qualquer caminho.

**Os arquivos de documentação (o `README.md` na raiz e os arquivos em `DOCUMENTACAO/`) e o artigo (em `TRABALHO_ESCRITO/`) não são lidos pelos scripts.** Eles podem estar em qualquer lugar, ou nem existir. O banco e as pastas `TESTES/`, `SCRIPTS/`, `RESULTADOS/` são as únicas dependências.

**Verificação rápida:** rode `python SCRIPTS\baseline.py --lote 3 --senha "SUA_SENHA"` no diretório novo. Se achar o CSV e gerar o resultado, está OK.

**Saída esperada (resumida):**
```
Detectado: encoding=cp1252, separador=';'

Catalogos carregados: 497 municipios, 295 tipos, 19694 bairros, 9 locais

Lote 3: 60 pares carregados.

Total:    60
Acertos:  60
Erros:    0
Accuracy: 100.0%
Tempo:    ... segundos

CSV gerado: D:\...\RESULTADOS\baseline_lote3.csv
```

---

## 7. Roteiro de execução

### 7.1 Antes de começar

**Confirme 4 coisas:**

1. O banco `ocorrencias_ssp_rs_pln` está restaurado (seção 5.4 passou).
2. Os 9 scripts estão em `SCRIPTS\`.
3. Os 2 CSVs estão em `TESTES\`.
4. A pasta `RESULTADOS\PERGUNTAS_INEDITAS\` existe.

**Abra o `cmd` na pasta `SCRIPTS\`:**

```
cd /d D:\Documents\IFPB_PROJETO_PLN\SCRIPTS
```

**Substitua `D:\Documents\IFPB_PROJETO_PLN` pelo caminho onde você colocou o projeto.** Se estiver usando o caminho padrão, copie literal.

**Tempo total estimado:** ~50 minutos.

### 7.2 Comando 1 — Regras, 300 pares (~7,5 min)

```
python baseline.py --senha "SUA_SENHA"
```

**O que faz:** processa os 300 pares com as Regras (script determinístico baseado em regras, intitulado `baseline.py`). O script executa os 5 lotes internamente, em sequência.

**Artefatos gerados:**
- `RESULTADOS\baseline_lote1.csv` (60 registros + header)
- `RESULTADOS\baseline_lote2.csv`
- `RESULTADOS\baseline_lote3.csv`
- `RESULTADOS\baseline_lote4.csv`
- `RESULTADOS\baseline_lote5.csv`

**Saída esperada** (bloco por lote):
```
======================================================================
Executando Lote 1
======================================================================
Detectado: encoding=cp1252, separador=';'

Catalogos carregados: 497 municipios, 295 tipos, 19694 bairros, 9 locais

Lote 1: 60 pares carregados.

Total:    60
Acertos:  56
Erros:    4
Accuracy: 93.3%
Tempo:    ~50.0 segundos

CSV gerado: D:\...\RESULTADOS\baseline_lote1.csv
```

E assim por diante para os 5 lotes:
- L1: `Acertos: 56`, `Accuracy: 93.3%`
- L2: `Acertos: 55`, `Accuracy: 91.7%`
- L3: `Acertos: 60`, `Accuracy: 100.0%`
- L4: `Acertos: 60`, `Accuracy: 100.0%`
- L5: `Acertos: 50`, `Accuracy: 83.3%`

**Reportar:** as 5 linhas finais (Acertos/Accuracy de cada lote).

**Se algum lote der número diferente:** veja o Troubleshooting 11.6 (banco inconsistente) ou 11.8 (contagem por lote deu errado).

### 7.3 Comando 2 — Zero-shot, 300 pares (~22 min)

```
python avaliacao_llm.py --cenario zero_shot --senha "SUA_SENHA" --fresh
```

**O que faz:** envia as 300 perguntas ao Qwen com prompt zero-shot (schema + pergunta). Executa o SQL gerado no PostgreSQL e compara com o resultado do SQL de referência.

**Artefatos gerados:**
- `RESULTADOS\zero_shot.csv` (300 registros + header)
- `RESULTADOS\zero_shot.log` (respostas cruas dos erros)

**Saída esperada (resumida):**
```
Cenario:  zero_shot
Entrada:  D:\...\TESTES\conjunto_teste_ssp_rs.csv
Saida:    D:\...\RESULTADOS\zero_shot.csv
Log:      D:\...\RESULTADOS\zero_shot.log
Detectado: encoding=cp1252, separador=';'

Pares a processar: 300 de 300.

Sessao PostgreSQL: read-only.

[##############################] 300/300 (100.0%) acc= 23.0% t_medio= 3.4s ETA=00:00
Total no CSV: 300/300
Acertos:      69
Erros:        231
Accuracy:     23.0%
Tempo nesta rodada: ~1308 s

CSV: D:\...\RESULTADOS\zero_shot.csv
Log: D:\...\RESULTADOS\zero_shot.log
```

**Tempo médio por par:** 3,4 s (100% GPU).

**Aviso:** `--fresh` apaga o `zero_shot.csv` anterior. É o que queremos (reexecução limpa).

**Se demorar mais de 30 min:** verifique se a GPU está sendo usada (`ollama ps`). Sem GPU, o tempo sobe para ~11 horas.

### 7.4 Comando 3 — Few-shot, 300 pares (~24 min)

```
python avaliacao_llm.py --cenario few_shot --senha "SUA_SENHA" --fresh
```

**O que faz:** o mesmo do Comando 2, mas com prompt few-shot (schema + 5 exemplos resolvidos + pergunta). Os 5 exemplos são Ex1 a Ex5, um por lote.

**Artefatos gerados:**
- `RESULTADOS\few_shot.csv` (300 registros + header)
- `RESULTADOS\few_shot.log`

**Saída esperada (resumida):**
```
[##############################] 300/300 (100.0%) acc= 38.3% t_medio= 3.4s ETA=00:00
Total no CSV: 300/300
Acertos:      115
Erros:        185
Accuracy:     38.3%
Tempo nesta rodada: ~1455 s
```

**Aviso:** pode dar 115, 116 ou 117 por não-determinismo residual do Qwen 7B (mesmo com `temperature=0`). **115 é o oficial.** Se der outro valor, anote, mas continue.

**Se der 116 ou 117:** veja o Troubleshooting 11.11.

### 7.5 Comando 4 — Regras no estudo de caso (~10 s)

```
python baseline.py --entrada ..\TESTES\perguntas_ineditas.csv --saida ..\RESULTADOS\PERGUNTAS_INEDITAS\baseline.csv --senha "SUA_SENHA"
```

**O que faz:** processa as 5 perguntas inéditas (1 por categoria) com as Regras.

**Artefato gerado:**
- `RESULTADOS\PERGUNTAS_INEDITAS\baseline.csv` (5 registros + header)

**Saída esperada:**
```
Entrada: ..\TESTES\perguntas_ineditas.csv
Detectado: encoding=cp1252, separador=';'
Saida:   ..\RESULTADOS\PERGUNTAS_INEDITAS\baseline.csv

Pares a processar: 5

Catalogos: 497 municipios, 295 tipos, 19694 bairros, 9 locais

Total:    5
Acertos:  1
Erros:    4
Accuracy: 20.0%
Tempo:    ~7 segundos

CSV gerado: ..\RESULTADOS\PERGUNTAS_INEDITAS\baseline.csv
```

**Atenção:** acertou só L5 (ranking de bairro).

### 7.6 Comando 5 — Zero-shot no estudo de caso (~30 s)

```
python avaliacao_llm.py --cenario zero_shot --entrada ..\TESTES\perguntas_ineditas.csv --saida ..\RESULTADOS\PERGUNTAS_INEDITAS\zero_shot.csv --senha "SUA_SENHA" --fresh
```

**O que faz:** processa as 5 perguntas inéditas com o Qwen em modo zero-shot.

**Artefatos gerados:**
- `RESULTADOS\PERGUNTAS_INEDITAS\zero_shot.csv` (5 registros + header)
- `RESULTADOS\PERGUNTAS_INEDITAS\zero_shot.log`

**Saída esperada (resumida):**
```
[##############################] 5/5 (100.0%) acc=  0.0% t_medio= 4.9s ETA=00:00
Total no CSV: 5/5
Acertos:      0
Erros:        5
Accuracy:     0.0%
Tempo nesta rodada: ~28.0 s
```

**Atenção:** zero-shot não acertou nenhuma.

### 7.7 Comando 6 — Few-shot no estudo de caso (~30 s)

```
python avaliacao_llm.py --cenario few_shot --entrada ..\TESTES\perguntas_ineditas.csv --saida ..\RESULTADOS\PERGUNTAS_INEDITAS\few_shot.csv --senha "SUA_SENHA" --fresh
```

**O que faz:** processa as 5 perguntas inéditas com o Qwen em modo few-shot.

**Artefatos gerados:**
- `RESULTADOS\PERGUNTAS_INEDITAS\few_shot.csv` (5 registros + header)
- `RESULTADOS\PERGUNTAS_INEDITAS\few_shot.log`

**Saída esperada (resumida):**
```
[##############################] 5/5 (100.0%) acc= 20.0% t_medio= 4.8s ETA=00:00
Total no CSV: 5/5
Acertos:      1
Erros:        4
Accuracy:     20.0%
Tempo nesta rodada: ~27.6 s
```

**Atenção:** acertou só L1 (apelido "capital gaúcha").

### 7.8 Comando 7 — Validação de integridade (~10 s)

```
python validacao_resultados_cenarios.py
```

**O que faz:** valida a integridade dos 10 CSVs de resultado (7 dos 300 pares + 3 do estudo). Verifica estrutura, campos, consistência interna, consistência com o CSV de teste e cobertura. **Não toca o banco.**

**Artefatos gerados:**
- `RESULTADOS\validacao_resultados.csv` (150 checagens)
- `RESULTADOS\PERGUNTAS_INEDITAS\validacao_resultados.csv` (64 checagens)

**Saída esperada (final):**
```
======================================================================
=== RESUMO GERAL ===
Checagens: 214
Aprovadas: 214
Falhas:    0
Status:    TUDO OK
```

**Aviso:** se der falha, o script mostra o bloco `Detalhes:`. **Pare e me avise** antes de continuar. Não rode o Comando 8 com falha na validação.

**Se aparecer `Falhas: > 0`:** veja o Troubleshooting 11.10.

### 7.9 Comando 8 — Análise consolidada (~10 s)

```
python analise.py
```

**O que faz:** lê os CSVs, calcula a accuracy por cenário × lote, gera o comparativo par a par, classifica os 176 erros comuns, gera o relatório em Markdown, adiciona a seção 6 (estudo de caso).

**Artefatos gerados:**
- `RESULTADOS\analise_resumo.csv` (18 linhas)
- `RESULTADOS\analise_comparativo.csv` (300 linhas)
- `RESULTADOS\analise.md` (relatório com 6 seções)
- `RESULTADOS\ERROS_CLASSIFICADOS_GERADO.csv` (176 linhas)
- `RESULTADOS\ERROS_CLASSIFICADOS_REVISADO.csv` (cópia editável, 176 linhas)
- `RESULTADOS\PERGUNTAS_INEDITAS\analise_estudo_caso.csv` (5 linhas)
- `RESULTADOS\PERGUNTAS_INEDITAS\ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv` (13 linhas)
- `RESULTADOS\PERGUNTAS_INEDITAS\ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv` (cópia editável, 13 linhas)

**Saída esperada:**
```
=== ANALISE CONSOLIDADA ===
Resultados:  D:\...\RESULTADOS
CSV de teste:D:\...\TESTES\conjunto_teste_ssp_rs.csv
Modo: todos (default)

Validando arquivos de entrada...
  [OK] 7 arquivos de entrada e 1 CSV de teste

Arquivos por cenario (declarados em ARQUIVOS_ENTRADA):
  baseline: ['baseline_lote1.csv', ..., 'baseline_lote5.csv']
  zero_shot: ['zero_shot.csv']
  few_shot: ['few_shot.csv']

Calculando dados (300 pares)...

Gerando analise_resumo.csv...
  Gerado: ...\analise_resumo.csv (18 linhas)

Gerando analise_comparativo.csv...
  Gerado: ...\analise_comparativo.csv (300 linhas)

Gerando classificacao de erros (300 pares)...
  Gerado: ...\ERROS_CLASSIFICADOS_GERADO.csv (176 linhas)
  Gerado: ...\ERROS_CLASSIFICADOS_REVISADO.csv (copia inicial)
  176 pares com erro em ambas as vias

Processando estudo de caso (5 perguntas ineditas)...
  Gerado: ...\analise_estudo_caso.csv (5 linhas)

Gerando classificacao de erros do estudo de caso...
  Gerado: ...\ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv (13 linhas)
  13 erros classificados

Gerando analise.md...

Verificando consistencia das saidas...
  [OK] Saidas consistentes
Concluido.
```

**Aviso:** o `analise.py` **não sobrescreve** os `REVISADO` se já existirem. Se você rodar de novo, ele preserva o conteúdo editado.

### 7.10 Verificação após o ciclo

Para confirmar que os números oficiais estão corretos:

```
python -c "import csv; [print(f, sum(1 for r in csv.DictReader(open(r'..\RESULTADOS\{}.csv'.format(f), encoding='utf-8')) if r['acertou']=='True')) for f in ['zero_shot','few_shot']]"
```

**Saída esperada:**
```
zero_shot 69
few_shot 115
```

---

## 8. Execuções opcionais

### 8.1 Demo interativa (uma pergunta)

```
python baseline.py --pergunta "Quantas ocorrências de ameaça em Porto Alegre?" --senha "SUA_SENHA"
```

**O que faz:** classifica a pergunta em um lote (1 a 5) e exibe o SQL gerado, sem comparar. **Não é usado na métrica** — é só para demonstração.

**Artefato gerado:** nenhum (só imprime na tela).

**Saída esperada:**
```
Lote classificado: 1
Pergunta: Quantas ocorrências de ameaça em Porto Alegre?

SQL gerado:
SELECT COUNT(*) FROM ocorrencia WHERE unaccent(tipo_enquadramento) ILIKE unaccent('AMEACA') AND unaccent(municipio_fato) ILIKE unaccent('PORTO ALEGRE')

Resultado (1 linha(s)):
  (24114,)
```

**Atenção:** a classificação do lote é aproximada. Perguntas híbridas podem cair no lote errado (o próprio docstring diz "a demo aceita, a métrica não usa").

### 8.2 Um lote só

```
python baseline.py --lote 3 --senha "SUA_SENHA"
```

**O que faz:** processa apenas o Lote 3 (60 pares).

**Artefato gerado:** `RESULTADOS\baseline_lote3.csv` (sobrescreve o existente).

**Saída esperada:**
```
Total:    60
Acertos:  60
Erros:    0
Accuracy: 100.0%
```

### 8.3 Retomar a avaliação LLM (sem `--fresh`)

```
python avaliacao_llm.py --cenario zero_shot --senha "SUA_SENHA"
```

**O que faz:** retoma do ponto em que parou (checkpoint), sem apagar o CSV. Útil se a execução foi interrompida no meio.

**Artefato gerado:** continua o `zero_shot.csv` existente, adicionando os pares que faltam.

**O que aparece:**

**Cenário A — o CSV está incompleto** (a execução anterior foi interrompida):

```
Cenario:  zero_shot
...
Checkpoint: 150 pares ja processados (retomando).
Pares a processar: 150 de 300.
...
```

O script reprocessa apenas os 150 pares que faltam e adiciona ao CSV. No final, mostra `Acertos: 69`, `Accuracy: 23.0%` (se completar).

**Cenário B — o CSV está completo** (300 registros):

```
Cenario:  zero_shot
...
Checkpoint: 300 pares ja processados (retomando).
Pares a processar: 0 de 300.
...
Total no CSV: 300/300
...
```

O script não reprocessa nada e termina em ~2 segundos. O CSV existente é preservado.

### 8.4 Um artefato da análise só

```
python analise.py --resumo
python analise.py --comparativo
python analise.py --markdown
python analise.py --erros-classificados
python analise.py --estudo-caso
```

**O que faz:** gera só o artefato indicado, sem os outros.

**O que aparece (exemplo para `--resumo`):**

```
Gerando analise_resumo.csv...
  Gerado: ...\RESULTADOS\analise_resumo.csv (18 linhas)
Verificando consistencia das saidas...
  [OK] Saidas consistentes
```

**Saídas esperadas por flag:**

| Flag | O que aparece |
|---|---|
| `--resumo` | `Gerado: analise_resumo.csv (18 linhas)` |
| `--comparativo` | `Gerado: analise_comparativo.csv (300 linhas)` |
| `--markdown` | `Gerado: analise.md` |
| `--erros-classificados` | `Gerado: ERROS_CLASSIFICADOS_GERADO.csv (176 linhas)` |
| `--estudo-caso` | `Gerado: analise_estudo_caso.csv (5 linhas)` + `ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv (13 linhas)` |

Todos terminam com `[OK] Saidas consistentes`.

---

## 9. Leitura dos resultados

Esta seção ensina a **abrir e visualizar** os 24 arquivos gerados. Para interpretação, ver a seção 10 (Análise dos resultados).

### 9.1 Inventário completo dos 24 arquivos

Após os 8 comandos, `RESULTADOS/` deve ter **24 arquivos** (15 dos 300 pares + 9 do estudo). Confira cada um:

**Em `RESULTADOS/` (15 arquivos):**

| # | Arquivo | O que é | Linhas esperadas |
|---|---|---|---|
| 1 | `baseline_lote1.csv` | Resultado do Lote 1 | 61 físicas (60 + header) |
| 2 | `baseline_lote2.csv` | Resultado do Lote 2 | 61 |
| 3 | `baseline_lote3.csv` | Resultado do Lote 3 | 61 |
| 4 | `baseline_lote4.csv` | Resultado do Lote 4 | 61 |
| 5 | `baseline_lote5.csv` | Resultado do Lote 5 | 61 |
| 6 | `zero_shot.csv` | Resultado do zero-shot | 300 registros (>300 físicas) |
| 7 | `zero_shot.log` | Log do zero-shot | — |
| 8 | `few_shot.csv` | Resultado do few-shot | 300 registros (>300 físicas) |
| 9 | `few_shot.log` | Log do few-shot | — |
| 10 | `validacao_resultados.csv` | Validação dos 300 pares | 151 (150 + header) |
| 11 | `analise_resumo.csv` | Accuracy por cenário × lote | 19 (18 + header) |
| 12 | `analise_comparativo.csv` | Par a par, 3 SQLs lado a lado | 301 (300 + header) |
| 13 | `analise.md` | Relatório em Markdown | 6 seções |
| 14 | `ERROS_CLASSIFICADOS_GERADO.csv` | 176 erros classificados | 177 (176 + header) |
| 15 | `ERROS_CLASSIFICADOS_REVISADO.csv` | Cópia editável | 177 |

**Em `RESULTADOS/PERGUNTAS_INEDITAS/` (9 arquivos):**

| # | Arquivo | O que é | Linhas esperadas |
|---|---|---|---|
| 16 | `baseline.csv` | Regras no estudo | 6 (5 + header) |
| 17 | `zero_shot.csv` | Zero-shot no estudo | 6 |
| 18 | `zero_shot.log` | Log do zero-shot no estudo | — |
| 19 | `few_shot.csv` | Few-shot no estudo | 6 |
| 20 | `few_shot.log` | Log do few-shot no estudo | — |
| 21 | `validacao_resultados.csv` | Validação do estudo | 65 (64 + header) |
| 22 | `analise_estudo_caso.csv` | Tabela dos 5 pares × 3 cenários | 6 |
| 23 | `ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv` | 13 erros do estudo | 14 (13 + header) |
| 24 | `ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv` | Cópia editável | 14 |

### 9.2 Abrir o `analise.md` no editor

**O que é:** o relatório em Markdown, mais completo em linguagem natural. É o primeiro arquivo a abrir.

**Como abrir:**

```
notepad RESULTADOS\analise.md
```

Ou, se preferir VS Code (com syntax highlight de Markdown):

```
code RESULTADOS\analise.md
```

**O que você vai ver (cabeçalho e primeiras linhas):**

```
# Análise Consolidada — Projeto PLN 2026.2

**Data:** 16/11/2026

**Nota LLM-assisted:** este relatório foi gerado pelo `analise.py`
em processo human-in-the-loop LLM-assisted (DeepSeek),
com o aluno como curador e validador.

---

## 1. Números oficiais

### 1.1 Accuracy geral

| Cenário | Acertos | Total | Accuracy |
|---|---|---|---|
| Regras | 281 | 300 | 93,7% |
| Zero-shot | 69 | 300 | 23,0% |
| Few-shot | 115 | 300 | 38,3% |
...
```

**Atenção ao encoding:** se o `notepad` mostrar caracteres estranhos (`Ã§` em vez de `ç`), o arquivo está correto — é só o Notepad renderizando UTF-8 como Latin-1. Use VS Code (`code RESULTADOS\analise.md`) ou outro editor com suporte a UTF-8.

**O que você vai ver (6 seções):**

| Seção | Conteúdo |
|---|---|
| **1** | Números oficiais (281 / 69 / 115) + distribuição por lote + status |
| **2** | Mapa de acertos e erros (60 / 9 / 55 / 176) |
| **3** | Observações (concentração do ganho, regressões) |
| **4** | As 16 classificações de erro + 7 achados |
| **5** | Referências cruzadas (remete aos CSVs) |
| **6** | Estudo de caso (5 perguntas inéditas) |

**Dica:** abra com um editor que renderiza Markdown (VS Code com preview, Typora, Obsidian). A leitura fica mais agradável.

### 9.3 Abrir os CSVs em planilha

**O que é:** cada CSV pode ser aberto no Excel ou LibreOffice Calc com duplo-clique. Cada um tem uma finalidade.

**Como abrir cada um:**

| CSV | Para que abrir | Como filtrar |
|---|---|---|
| `analise_resumo.csv` | Ver accuracy por cenário × lote | Filtrar `lote = TOTAL` mostra os 3 números oficiais |
| `analise_comparativo.csv` | Comparar os 3 SQLs lado a lado | Filtrar `padrao = erros_ambos` mostra os 176 erros compartilhados |
| `ERROS_CLASSIFICADOS_GERADO.csv` | Ver a classificação dos erros | Filtrar `classificacao = 4i` mostra os 96 casos |
| `zero_shot.csv` / `few_shot.csv` | Ver o SQL gerado e o esperado | Filtrar `acertou = False` mostra os erros; `status = ERRO_SQL` mostra os rejeitados |
| `baseline_lote1.csv` a `baseline_lote5.csv` | Ver os erros das Regras | Filtrar `acertou = False` mostra os 19 erros (4 + 5 + 0 + 0 + 10) |
| `validacao_resultados.csv` | Ver as 150 checagens | Filtrar `ok = False` mostra as falhas (esperado: nenhuma) |

**Dica importante:** em `analise_comparativo.csv`, as colunas mais úteis são:
- `pergunta`
- `sql_referencia`
- `sql_gerado_baseline`
- `sql_gerado_zero_shot`
- `sql_gerado_few_shot`

Coloque-as lado a lado para comparar o SQL gerado com o SQL de referência, par a par.

**Aviso:** em `zero_shot.csv` e `few_shot.csv`, o `sql_gerado` frequentemente tem múltiplas linhas. O Excel trata cada linha física como uma linha da planilha, o que pode **desalinhar o conteúdo**. Para análise correta, prefira Python (seção 9.4) ou carregue o CSV no Excel usando o "Assistente de importação" (delimitador `,`, aspas `"`).

### 9.4 Comandos `cmd` para inspeção rápida

**9.4.1 Contar registros de um CSV (via Python, correto para multi-linha):**

```
python -c "import csv; print(len(list(csv.DictReader(open(r'RESULTADOS\zero_shot.csv', encoding='utf-8')))))"
```

**Saída esperada:**
```
300
```

**Por que não usar `find /c`:** o `sql_gerado` do LLM frequentemente vem multi-linha. O `find /c` conta linhas físicas (>300), não registros (300).

**9.4.2 Contar acertos de um cenário:**

```
python -c "import csv; print(sum(1 for r in csv.DictReader(open(r'RESULTADOS\few_shot.csv', encoding='utf-8')) if r['acertou']=='True'))"
```

**Saída esperada:**
```
115
```

**9.4.3 Contar acertos por lote (Regras):**

```
for %f in (RESULTADOS\baseline_lote*.csv) do @echo === %f === & findstr /c:",True," %f | find /c /v ""
```

**Saída esperada:**
```
=== RESULTADOS\baseline_lote1.csv ===
56
=== RESULTADOS\baseline_lote2.csv ===
55
=== RESULTADOS\baseline_lote3.csv ===
60
=== RESULTADOS\baseline_lote4.csv ===
60
=== RESULTADOS\baseline_lote5.csv ===
50
```

**9.4.4 Contar status em um cenário:**

```
python -c "import csv; from collections import Counter; print(dict(Counter(r['status'] for r in csv.DictReader(open(r'RESULTADOS\few_shot.csv', encoding='utf-8')))))"
```

**Saída esperada:**
```
{'ACERTO': 115, 'ERRO': 180, 'ERRO_SQL': 5}
```

**9.4.5 Contar acertos por lote (zero-shot e few-shot):**

```
python -c "import csv; from collections import Counter; [print(f, dict(Counter(r['lote'] for r in csv.DictReader(open(r'RESULTADOS\{}.csv'.format(f), encoding='utf-8')) if r['acertou']=='True'))) for f in ['zero_shot','few_shot']]"
```

**Saída esperada:**
```
zero_shot {'1': 3, '2': 26, '3': 19, '4': 21, '5': 0}
few_shot {'1': 18, '2': 26, '3': 25, '4': 19, '5': 27}
```

**9.4.6 Ver UMA pergunta específica (ID 251, caso de alucinação):**

```
python -c "import csv; [print(r) for r in csv.DictReader(open(r'RESULTADOS\few_shot.csv', encoding='utf-8')) if r['id']=='251']"
```

**Saída esperada:**
```
{'id': '251', 'lote': '5', 'categoria': 'filtro_bairro', 'pergunta': 'O bairro Cristal, na capital, registrou quantas ocorrências?', 'cenario': 'few_shot', 'sql_esperado': "SELECT COUNT(*) FROM ocorrencia WHERE unaccent(bairro) ILIKE unaccent('Cristal') AND unaccent(municipio_fato) ILIKE unaccent('PORTO ALEGRE');", 'sql_gerado': "SELECT COUNT(*) FROM ocorrencia WHERE unaccent(bairro) ILIKE unaccent('Cristal') AND unaccent(municipio_fato) ILIKE unaccent('SÃO PAULO')", 'resultado': '0', 'gabarito': '4062', 'acertou': 'False', 'status': 'ERRO', 'mensagem/erro': '', 'tempo_s': '3.1'}
```

**Atenção ao `sql_gerado`:** tem `'SÃO PAULO'` (inventado) em vez de `'PORTO ALEGRE'` (correto).

**9.4.7 Buscar termo em todos os CSVs:**

```
findstr /i /c:"SÃO PAULO" RESULTADOS\*.csv
```

**Saída esperada:** pelo menos o ID 251 (com `sql_gerado` contendo `'SÃO PAULO'`).

**Atenção:** o `findstr` do Windows não lida bem com UTF-8 acentuado. Se não encontrar nada, use Python.

**9.4.8 Ver os 5 primeiros registros de um CSV:**

```
powershell -Command "Get-Content RESULTADOS\analise_resumo.csv -Head 6"
```

**Saída esperada:**
```
cenario;lote;categoria;total;acertos;accuracy_pct
baseline;1;filtro_simples;60;56;93.3
baseline;2;filtro_temporal;60;55;91.7
baseline;3;agregacao;60;60;100.0
baseline;4;filtro_vitima;60;60;100.0
baseline;5;filtro_bairro;60;50;83.3
```

(1 header + 5 linhas de dados; a 6ª linha seria `baseline;TOTAL;...;300;281;93.7`)

**9.4.9 Ver o `analise.md` paginado no terminal (primeiras 50 linhas):**

```
powershell -Command "Get-Content RESULTADOS\analise.md -Head 50"
```

**Saída esperada (primeiras 10 linhas, de ~50):**

```
# Análise Consolidada — Projeto PLN 2026.2

**Data:** 16/11/2026

**Nota LLM-assisted:** este relatório foi gerado pelo `analise.py`
em processo human-in-the-loop LLM-assisted (DeepSeek),
com o aluno como curador e validador.

---

## 1. Números oficiais
```

(O restante das 50 linhas cobre as seções 1.1 a 1.3: accuracy geral, distribuição por lote e status.)

**9.4.10 Contar linhas físicas de um CSV (atenção: para CSVs multi-linha, não é o número de registros):**

```
find /c /v "" RESULTADOS\analise_resumo.csv
```

**Saída esperada:**
```
19
```

(18 registros + 1 header)

**9.4.11 Ver vários IDs de uma vez (com SQL lado a lado):**

```
python -c "import csv; ids={148,149,156,176,178,180}; [print(f'ID {r[\"id\"]}: {r[\"pergunta\"]}\n  REF: {r[\"sql_esperado\"]}\n  FEW: {r[\"sql_gerado\"]}\n') for r in csv.DictReader(open(r'RESULTADOS\few_shot.csv', encoding='utf-8')) if int(r['id']) in ids]"
```

**O que faz:** lê o `few_shot.csv`, filtra os IDs 148, 149, 156, 176, 178 e 180, e imprime a pergunta, o SQL de referência (REF) e o SQL gerado (FEW) de cada um.

**Saída esperada (caso da corrupção de literal):** 6 blocos, um por ID. Os IDs 148 e 180 mostram `'LEÃOESO'` no `sql_gerado`; os IDs 149, 156 e 178 mostram `'AMEA%C%C'`; o ID 176 mostra `'%LESÃO CORPORESCA%'`. Todos divergem do `sql_esperado`, que tem o literal correto.

**Para usar com outros IDs:** troque o conteúdo de `ids={148,149,156,176,178,180}` pelos IDs que quer investigar. Por exemplo, para os casos de alucinação (IDs 251 e 255):

```
python -c "import csv; ids={251,255}; [print(f'ID {r[\"id\"]}: {r[\"pergunta\"]}\n  REF: {r[\"sql_esperado\"]}\n  FEW: {r[\"sql_gerado\"]}\n') for r in csv.DictReader(open(r'RESULTADOS\few_shot.csv', encoding='utf-8')) if int(r['id']) in ids]"
```

**Saída esperada (caso de alucinação):** 2 blocos. ID 251 tem `'SÃO PAULO'` no `FEW` (deveria ser `'PORTO ALEGRE'`). ID 255 tem `'CURIÚVA'` no `FEW` (deveria ser `'PORTO ALEGRE'`).

**9.4.12 Decomposição dos 300 pares por combinação de acertos (8 buckets):**

```
python -c "import csv; from collections import Counter; rows=list(csv.DictReader(open(r'RESULTADOS\analise_comparativo.csv', encoding='utf-8'))); cont=Counter((r['acertou_baseline']=='True', r['acertou_zero_shot']=='True', r['acertou_few_shot']=='True') for r in rows); [print(p, cont.get(p, 0)) for p in [(True,True,True),(True,True,False),(True,False,True),(True,False,False),(False,True,True),(False,True,False),(False,False,True),(False,False,False)]]; print('Total:', sum(cont.values()))"
```

**O que faz:** lê o `analise_comparativo.csv`, conta os 300 pares em 8 categorias, conforme quem acertou.

**Saída esperada (valores atuais do projeto):**
```
(True, True, True) 60
(True, True, False) 9
(True, False, True) 52
(True, False, False) 160
(False, True, True) 0
(False, True, False) 0
(False, False, True) 3
(False, False, False) 16
Total: 300
```

**O que cada linha significa:**

| Tupla | Significado |
|---|---|
| `(True, True, True)` | Todos acertaram (Regras + zero + few) |
| `(True, True, False)` | Regras + zero acertaram, few errou |
| `(True, False, True)` | Regras + few acertaram, zero errou |
| `(True, False, False)` | Apenas Regras acertaram |
| `(False, True, True)` | Zero + few acertaram, Regras erraram (0 no projeto) |
| `(False, True, False)` | Apenas zero acertou (0 no projeto) |
| `(False, False, True)` | Apenas few acertou (3 no projeto) |
| `(False, False, False)` | Nenhum acertou (16 no projeto) |

**A soma deve dar 300.** Se a soma não der 300, o CSV `analise_comparativo.csv` está inconsistente.

**9.4.13 Ver um intervalo de IDs no `analise_comparativo.csv`:**

```
python -c "import csv; ids={148,149,156,176,178,180,251,255}; [print(f'ID {r[\"id\"]} | padrao={r[\"padrao\"]}\n  Pergunta: {r[\"pergunta\"][:80]}\n  SQL_REF: {r[\"sql_referencia\"][:120]}\n  SQL_FEW: {r[\"sql_gerado_few_shot\"][:120]}\n') for r in csv.DictReader(open(r'RESULTADOS\analise_comparativo.csv', encoding='utf-8')) if int(r['id']) in ids]"
```

**O que faz:** mostra a pergunta, o `padrao`, o `sql_referencia` e o `sql_gerado_few_shot` dos IDs escolhidos. **Não tem coluna `status`** (essa coluna existe só no `few_shot.csv` e `zero_shot.csv`).

**Saída esperada (resumida):** 8 blocos, um por ID, com `padrao = erros_ambos` em todos. Os SQLs visíveis não mostram `'LEÃOESO'`/`'AMEA%C%C'`/`'SÃO PAULO'`/`'CURIÚVA'` porque o `[:120]` corta antes desses literais. Para ver os literais, use o comando 9.4.15.

**9.4.14 Ver status + SQL de um intervalo de IDs no `few_shot.csv`:**

```
python -c "import csv; ids={148,149,156,176,178,180,251,255}; [print(f'ID {r[\"id\"]} | status={r[\"status\"]} | {r[\"pergunta\"][:60]}...\n  SQL_REF: {r[\"sql_esperado\"][:100]}\n  SQL_FEW: {r[\"sql_gerado\"][:100]}\n') for r in csv.DictReader(open(r'RESULTADOS\few_shot.csv', encoding='utf-8')) if int(r['id']) in ids]"
```

**O que faz:** mostra o `status` (ACERTO, ERRO, ERRO_SQL), a pergunta, o `sql_esperado` e o `sql_gerado` dos IDs escolhidos. **Atenção:** no `few_shot.csv`, as colunas são `sql_esperado` e `sql_gerado` (não `sql_referencia` e `sql_gerado_few_shot`, que é como aparecem no `analise_comparativo.csv`).

**Saída esperada (resumida):** 8 blocos, um por ID. O `status` deve ser `ERRO` em todos (são os 8 casos de erro escolhidos). Os SQLs visíveis ainda podem estar truncados antes dos literais problemáticos (dependendo do comprimento do SQL).

**9.4.15 Extração de literais (REF e FEW) dos IDs escolhidos:**

```
python -c "import csv, re; ids={148,149,156,176,178,180,251,255}; [print(f'ID {r[\"id\"]}:\n  REF: {re.findall(chr(39)+chr(91)+chr(94)+chr(39)+chr(93)+chr(43)+chr(39), r[\"sql_esperado\"])}\n  FEW: {re.findall(chr(39)+chr(91)+chr(94)+chr(39)+chr(93)+chr(43)+chr(39), r[\"sql_gerado\"])}\n') for r in csv.DictReader(open(r'RESULTADOS\few_shot.csv', encoding='utf-8')) if int(r['id']) in ids]"
```

**O que faz:** lê o `few_shot.csv`, filtra os IDs escolhidos e imprime **apenas os literais** (valores entre aspas simples) do `sql_esperado` (REF) e do `sql_gerado` (FEW). É o comando mais útil para **confirmar visualmente** os casos de corrupção de literal e alucinação.

**Saída esperada (valores atuais do projeto):**
```
ID 148:
  REF: ["'%LESAO%'"]
  FEW: ["'LEÃOESO'"]

ID 149:
  REF: ["'AMEACA'"]
  FEW: ["'AMEA%C%C'"]

ID 156:
  REF: ["'AMEACA'"]
  FEW: ["'AMEA%C%C'"]

ID 176:
  REF: ["'%LESAO%'"]
  FEW: ["'%LESÃO CORPORESCA%'"]

ID 178:
  REF: ["'AMEACA'"]
  FEW: ["'AMEA%C%C'"]

ID 180:
  REF: ["'%LESAO%'"]
  FEW: ["'LEÃOESO'"]

ID 251:
  REF: ["'Cristal'", "'PORTO ALEGRE'"]
  FEW: ["'Cristal'", "'SÃO PAULO'"]

ID 255:
  REF: ["'Hípica'", "'PORTO ALEGRE'"]
  FEW: ["'Hípica'", "'CURIÚVA'"]
```

**Como interpretar:**

| ID | REF | FEW | O que confirma | Tipo |
|---|---|---|---|---|
| 148 | `'%LESAO%'` | `'LEÃOESO'` | Palavra inventada | 4q |
| 149 | `'AMEACA'` | `'AMEA%C%C'` | `%` no meio da palavra | 4q |
| 156 | `'AMEACA'` | `'AMEA%C%C'` | `%` no meio da palavra | 4q |
| 176 | `'%LESAO%'` | `'%LESÃO CORPORESCA%'` | Palavra deformada | 4q |
| 178 | `'AMEACA'` | `'AMEA%C%C'` | `%` no meio da palavra | 4q |
| 180 | `'%LESAO%'` | `'LEÃOESO'` | Palavra inventada | 4q |
| 251 | `'PORTO ALEGRE'` | `'SÃO PAULO'` | Município inventado | 5b |
| 255 | `'PORTO ALEGRE'` | `'CURIÚVA'` | Município inventado | 5b |

**Os 6 casos de 4q** (corrupção de literal): 148, 149, 156, 176, 178, 180. Três tipos: `'AMEA%C%C'` (149, 156, 178), `'LEÃOESO'` (148, 180), `'%LESÃO CORPORESCA%'` (176).

**Os 2 casos de 5b** (alucinação de município): 251 (`'SÃO PAULO'`) e 255 (`'CURIÚVA'`).

### 9.5 Verificar integridade com os CSVs de validação

**9.5.1 Ver o número de checagens dos 2 CSVs de validação:**

```
type RESULTADOS\validacao_resultados.csv | find /c /v ""
type RESULTADOS\PERGUNTAS_INEDITAS\validacao_resultados.csv | find /c /v ""
```

**Saída esperada:**
```
151
65
```

(150 + 1 header, 64 + 1 header)

**9.5.2 Ver se há alguma falha:**

```
findstr /c:",False," RESULTADOS\validacao_resultados.csv RESULTADOS\PERGUNTAS_INEDITAS\validacao_resultados.csv
```

**Saída esperada:** **nenhuma linha** (todas as checagens PASS = `ok=True`).

**Se aparecer alguma linha:** uma checagem falhou. Veja o Troubleshooting 11.10.

**9.5.3 Conferir que os 3 números oficiais aparecem no resumo:**

```
findstr /c:",TOTAL," RESULTADOS\analise_resumo.csv
```

**Saída esperada:**
```
baseline;TOTAL;;300;281;93.7
zero_shot;TOTAL;;300;69;23.0
few_shot;TOTAL;;300;115;38.3
```

As 3 linhas com `281`, `69`, `115`.

### 9.6 Checklist de leitura (antes de analisar)

Antes de partir para a análise (seção 10), confirme:

- [ ] Os 24 arquivos existem (lista da seção 9.1)
- [ ] `analise_resumo.csv` tem 18 linhas de dados (+ 1 header)
- [ ] `analise_comparativo.csv` tem 300 linhas de dados (+ 1 header)
- [ ] `analise.md` tem as 6 seções
- [ ] `ERROS_CLASSIFICADOS_GERADO.csv` tem 176 linhas de dados (+ 1 header)
- [ ] `validacao_resultados.csv` tem 150 checagens, **todas PASS** (não há nenhuma linha com `,False,`)
- [ ] `PERGUNTAS_INEDITAS/validacao_resultados.csv` tem 64 checagens, **todas PASS**

Se algum item falhar, volte ao Troubleshooting (seção 11) antes de analisar. **Números de CSV corrompido não são confiáveis.**

---

## 10. Análise dos resultados

Esta seção ensina a **interpretar** os números da seção 9. Não é sobre abrir arquivos (isso já foi feito); é sobre **extrair conclusões**.

### 10.1 Primeiro: os 3 números oficiais

**Onde encontrar:**

```
findstr /c:",TOTAL," RESULTADOS\analise_resumo.csv
```

Ou, em `analise.md` seção 1, ou em `README.md`.

**Os 3 números:**

| Cenário | Acertos | Accuracy |
|---|---|---|
| Regras | 281/300 | 93,7% |
| Zero-shot | 69/300 | 23,0% |
| Few-shot | 115/300 | 38,3% |

**Como interpretar:**

- **As Regras são o teto otimista.** Elas foram calibradas nos 300 pares (as regras foram escritas olhando para os pares). 93,7% mede o **custo da calibração**, não a capacidade de generalização.
- **Zero-shot e few-shot são pisos honestos.** Nunca viram nenhum par. Medem a capacidade **real** do modelo.
- **O few-shot melhora o zero-shot em +15,3 pp.** Este é o **ganho real** de fornecer 5 exemplos.
- **A diferença entre Regras e few-shot (55,4 pp)** mede **o quanto a calibração manual ajuda** quando o problema já é conhecido. Não significa que as Regras são "melhores" em geral.

### 10.2 Como ler a distribuição por lote

**Onde encontrar:** `analise_resumo.csv` (colunas `cenario`, `lote`, `total`, `acertos`, `accuracy_pct`) ou `analise.md` seção 1.2.

**Tabela (de `analise.md`):**

| Lote | Regras | Zero-shot | Few-shot |
|---|---|---|---|
| L1 (filtro simples) | 93,3% | 5,0% | 30,0% |
| L2 (filtro temporal) | 91,7% | 43,3% | 43,3% |
| L3 (agregação) | 100,0% | 31,7% | 41,7% |
| L4 (filtro por vítima) | 100,0% | 35,0% | 31,7% |
| L5 (filtro por bairro) | 83,3% | **0,0%** | 45,0% |

**O que cada lote revela:**

- **L5 é o pior caso do zero-shot (0,0%).** Exige 3 convenções simultâneas (`unaccent+ILIKE`, `municipio_fato` como contexto, `bairro IS NOT NULL`). O few-shot sobe para 45% porque **o Ex5 ensina a convenção tripla**.
- **L1 melhora muito com few-shot (5,0% → 30,0%).** O Ex1 ensina `unaccent+ILIKE`. Sem o exemplo, o modelo não descobre.
- **L2 é estável (43,3% em ambos).** Filtros de data são SQL padrão. Few-shot não acrescenta (o modelo já sabia).
- **L4 tem regressão (35,0% → 31,7%).** Few-shot **piora** o L4, porque o Ex1 e o Ex3 induzem cópia rígida de padrões (o modelo copia a projeção e o uso de maiúsculas indevidos).
- **L3 melhora pouco (31,7% → 41,7%).** GROUP BY é parcialmente aprendido.

**Conclusão da leitura:** o few-shot **não é monotonicamente melhor**. Ganha seletivamente, onde os exemplos ensinam a convenção. Onde a convenção não está nos exemplos, não acrescenta (ou piora).

### 10.3 Como ler o mapa de acertos e erros

**Onde encontrar:** `analise.md` seção 2, ou calcular a partir de `analise_comparativo.csv` (coluna `padrao`).

**O mapa:**

| Padrão | Casos | % |
|---|---|---|
| Ambos acertaram | 60 | 20,0% |
| Só zero-shot acertou | 9 | 3,0% |
| Só few-shot acertou | 55 | 18,3% |
| Ambos erraram | 176 | 58,7% |

**Como interpretar:**

- **60 acertos por ambos:** os 60 pares em que o modelo consegue, mesmo sem os 5 exemplos, gerar o SQL correto. Concentram-se em L2 (24) e L3 (19).
- **9 acertos exclusivos do zero-shot:** os casos em que o **few-shot piorou** (cópia rígida de padrões). São eles: maiúsculas indevidas em 5 casos (IDs 221, 230, 231, 236, 240), projeção excessiva em 2 (58, 86), erro semântico em 2 (12, 95).
- **55 acertos exclusivos do few-shot:** os casos em que o **few-shot melhorou**. Concentram-se em L5 (27) e L1 (17), juntos 80% do ganho.
- **176 erros compartilhados:** os casos em que **ambos falham**. É o universo da análise de erros (seção 10.5).

**Conclusão da leitura:** o saldo líquido (55 − 9 = +46 pares) explica a diferença de +15,3 pp. O few-shot **ganha seletivamente**, não uniformemente.

**Para ver os 8 buckets (decomposição por combinação de acertos), use o comando 9.4.12.** Os valores atuais: 60/9/52/160/0/0/3/16. O "55" do mapa acima se decompõe em 52 (Regras + few) + 3 (apenas few). O "9" se decompõe em 9 (Regras + zero) + 0 (apenas zero).

### 10.4 Como ler o estudo de caso

**Onde encontrar:** `analise.md` seção 6, `PERGUNTAS_INEDITAS/analise_estudo_caso.csv`, ou `README.md`.

**Tabela:**

| # | Pergunta | Regras | Zero-shot | Few-shot |
|---|---|---|---|---|
| 1 | Homicídios dolosos na capital gaúcha | ❌ | ❌ | ✅ |
| 2 | Furtos na última semana de dez/2025 | ❌ | ❌ | ❌ |
| 3 | Três meses com mais roubos em 2025 | ❌ | ❌ | ❌ |
| 4 | Idade média de vítimas de feminicídio | ❌ | ❌ | ❌ |
| 5 | 10 bairros de Canoas com mais ameaças | ✅ | ❌ | ❌ |
| **Total** | | **1/5** | **0/5** | **1/5** |

**Como interpretar:**

- **Regras acertaram L5 (ranking de bairro).** Porque têm a regra explícita de `ORDER BY + LIMIT`. A pergunta está dentro do escopo delas.
- **Few-shot acertou L1 (capital gaúcha).** Porque resolveu o apelido "capital gaúcha" → "Porto Alegre". Isso é **generalização semântica**.
- **Zero-shot não acertou nenhuma.** Sem regra (como as Regras) e sem exemplo (como o few-shot), não tem como acertar.

**A descoberta principal:** cada via acertou uma pergunta **diferente**. A assimetria não é hierárquica — é de competências distintas. As Regras cobrem **padrão**; o few-shot cobre **semântica**; o zero-shot não cobre nenhum dos dois.

**Queda vs 300 pares:**

| Via | 300 pares | 5 inéditas | Retenção |
|---|---|---|---|
| Regras | 93,7% | 20,0% | 21% |
| Zero-shot | 23,0% | 0,0% | 0% |
| Few-shot | 38,3% | 20,0% | 52% |

**As Regras são o que mais despencam** (retêm 21%). Confirma que sua acurácia alta é calibração, não generalização. **O few-shot retém metade** (52%). É a via mais robusta em dados novos.

**Limitação:** 5 perguntas é amostra pequena. Um acerto equivale a 20 pp. O resultado é **indicativo**, não estatisticamente significativo.

### 10.5 Como ler as 16 classificações de erro

**Onde encontrar:** `analise.md` seção 4, `ERROS_CLASSIFICADOS_GERADO.csv`, ou `RELATORIO.md` capítulo 9.

**As 3 mais frequentes:**

| Classificação | Casos (com sobreposição) |
|---|---|
| 4i: sem unaccent ou match exato em vez de parcial | 95 |
| 4f: SELECT * ou projeção excessiva | 70 |
| 4a: "crime" como conceito, sem grupo_fato='CRIMES' | 57 |

**O que cada uma revela:**

- **4i (95 casos):** o modelo **não descobre sozinho** a convenção `unaccent+ILIKE`. Onde o exemplo ensina (Ex1, Ex5), ele aprende. Onde não ensina, erra.
- **4f (70 casos):** o modelo projeta colunas a mais. Frequentemente **copia o padrão dos exemplos** (cópia rígida de padrões). IDs 58 e 86 são exemplos claros.
- **4a (57 casos):** o modelo **não entende que "crime" é conceito genérico**, que precisa de `grupo_fato='CRIMES'`. Nenhum dos 5 exemplos ensina isso, então persiste.

**Os 7 achados (resumo):**

1. **Concentração do ganho:** 44 dos 55 acertos few-shot estão em L5 (27) + L1 (17) = 80%.
2. **Mecanismo em L5:** zero-shot errava em 3 dimensões; few-shot aprendeu o Ex5.
3. **Cópia rígida de padrões:** few-shot copia hábitos estruturais dos exemplos (maiúsculas indevidas em 5 casos, projeção excessiva em 2).
4. **Sub-exemplificação:** few-shot não ensina o que os 5 exemplos omitem (4a persiste em 57).
5. **Alucinação:** few-shot inventa SÃO PAULO (ID 251) e CURIÚVA (ID 255).
6. **Gabarito inconsistente em L4:** ~30 dos 36 erros são ambiguidade do gabarito.
7. **Corrupção de literal:** **6 casos** (IDs 148, 149, 156, 176, 178, 180), em três tipos: `'AMEA%C%C'` (149, 156, 178), `'LEÃOESO'` (148, 180) e `'%LESÃO CORPORESCA%'` (176).

**Como acessar cada um:**

| Para ver | Onde |
|---|---|
| Classificação por par | `ERROS_CLASSIFICADOS_GERADO.csv` (filtrar `classificacao = "4i"` mostra os 96 casos) |
| Revisão humana (em andamento) | `ERROS_CLASSIFICADOS_REVISADO.csv` (71 casos a revisar) |
| Os 3 achados mais fortes | `analise.md` seção 4 |
| Os 7 achados completos | `RELATORIO.md` capítulo 9, seção 9.5 |

**Nota sobre os 6 casos de 4q:** são os IDs 148, 149, 156, 176, 178, 180. Você pode vê-los com o comando 9.4.15, que extrai só os literais (REF e FEW) de cada um:

```
python -c "import csv, re; ids={148,149,156,176,178,180}; [print(f'ID {r[\"id\"]}:\n  REF: {re.findall(chr(39)+chr(91)+chr(94)+chr(39)+chr(93)+chr(43)+chr(39), r[\"sql_esperado\"])}\n  FEW: {re.findall(chr(39)+chr(91)+chr(94)+chr(39)+chr(93)+chr(43)+chr(39), r[\"sql_gerado\"])}\n') for r in csv.DictReader(open(r'RESULTADOS\few_shot.csv', encoding='utf-8')) if int(r['id']) in ids]"
```

### 10.6 Fluxo recomendado de análise

Para uma leitura completa e coerente, siga esta ordem:

**10.6.1 Primeiro, os 3 números:**

```
notepad RESULTADOS\analise.md
```

Ler a **seção 1** (números oficiais + distribuição por lote + status).

**10.6.2 Depois, o mapa de acertos e erros:**

Ler a **seção 2** (60 / 9 / 55 / 176). Entender que o few-shot ganha seletivamente.

**10.6.3 Verificar se os números fazem sentido:**

Conferir a **seção 3** (observações). Se houver "regressões" (few-shot pior que zero-shot em algum lote), entender onde e por quê.

**10.6.4 Decompor os 8 buckets:**

Usar o comando 9.4.12 para ver a decomposição exata (60/9/52/160/0/0/3/16). Entender que o "55" do mapa anterior se decompõe em 52 (Regras + few) + 3 (apenas few), e o "9" em 9 (Regras + zero) + 0 (apenas zero).

**10.6.5 Olhar os erros:**

Abrir `ERROS_CLASSIFICADOS_GERADO.csv` em planilha. Filtrar `classificacao = "4i"` (96 casos como rótulo primário; 95 com sobreposição na tabela da seção 10.5), depois `"4f"` (19 primários; 70 com sobreposição), depois `"4a"` (34 primários; 57 com sobreposição). Para cada um, ler 3-5 linhas para entender o padrão.

**10.6.6 Estudar o caso de 5 perguntas:**

Ler a **seção 6** do `analise.md`. Ver a tabela dos acertos cruzados. Entender que a assimetria é de competências.

**10.6.7 Conferir a integridade:**

Verificar que os 2 `validacao_resultados.csv` estão com 150 e 64 checagens, todas PASS. Se algo falhou, **parar e diagnosticar** (Troubleshooting).

**10.6.8 Investigar casos específicos:**

Para entender um padrão, use o comando 9.4.11 (SQLs completos) ou 9.4.15 (só literais). Por exemplo:

- Corrupção de literal (IDs 148, 149, 156, 176, 178, 180)
- Alucinação (IDs 251, 255)
- Cópia rígida de padrões no few-shot (IDs 58, 86, 221, 230, 231, 236, 240)
- Erro semântico (IDs 12, 95)

**10.6.9 Documentar conclusões:**

Escrever um parágrafo de conclusão pessoal, respondendo:

- **QP1 (desempenho geral):** o modelo atinge 23,0% zero-shot e 38,3% few-shot. Está dentro da faixa de 7B (23,7% a 42,6% da literatura).
- **QP2 (onde degrada):** L5 é o pior caso zero-shot (0%); L2 é o mais estável (43,3%); L4 tem regressão com few-shot (cópia rígida de padrões).
- **Descoberta principal:** cada via acerta uma competência distinta (padrão vs. semântica).
- **Limitações:** amostra de 5 perguntas é indicativa; k=5 não foi ablacionado; domínio único.

### 10.7 Perguntas que a análise responde

| Pergunta | Onde encontrar a resposta |
|---|---|
| "Qual o desempenho geral?" | Seção 10.1 (281 / 69 / 115) |
| "Onde o modelo erra mais?" | Seção 10.2 (L5 = 0% zero-shot) |
| "O few-shot ajuda quanto?" | Seção 10.1 (+15,3 pp) |
| "O few-shot ajuda onde?" | Seção 10.2 (L5 + 45 pp, L1 + 25 pp) |
| "O few-shot atrapalha onde?" | Seção 10.2 (L4 − 3,3 pp) |
| "Por que as Regras são tão melhores?" | Seção 10.1 (calibração, não generalização) |
| "As Regras generalizam?" | Seção 10.4 (caem 73,7 pp no estudo de caso) |
| "Qual a diferença de competência?" | Seção 10.4 (padrão vs. semântica) |
| "Quais os erros mais comuns?" | Seção 10.5 (4i = 95, 4f = 70, 4a = 57) |
| "O few-shot ensina o que?" | Seção 10.5 (Achado 4: só o que está nos exemplos) |
| "O modelo alucina?" | Seção 10.5 (Achado 5: 2 casos confirmados) |
| "Os números são confiáveis?" | Seção 10.6 (214/214 checagens PASS) |

### 10.8 Checklist de interpretação

Ao final da análise, você deve conseguir responder:

- [ ] Quais são os 3 números oficiais (Regras, zero-shot, few-shot)
- [ ] Qual a distribuição por lote (5 lotes × 3 cenários)
- [ ] A decomposição exata dos 8 buckets (60/9/52/160/0/0/3/16)
- [ ] Quais as 3 classificações de erro mais frequentes (4i, 4f, 4a) e seus números (95, 70, 57)
- [ ] Quais os 7 achados principais (concentração do ganho, cópia rígida de padrões, sub-exemplificação, alucinação, gabarito inconsistente, corrupção)
- [ ] O que o estudo de caso revela (cada via acerta uma competência: padrão / semântica / nenhuma)
- [ ] Por que as Regras caem 73,7 pp no estudo de caso (calibração, não generalização)
- [ ] Por que o few-shot = 115 e não 116 (não-determinismo residual)
- [ ] Que a validação de integridade (214/214) confirma que os números são confiáveis

Se algum item não estiver claro, revisitar a seção correspondente ou consultar o `RELATORIO.md` (capítulos 8, 9, 10 e 11).

---

## 11. Troubleshooting

### 11.1 Senha errada

`ERRO: senha incorreta ou falha de autenticacao.` + exit 1. A senha do `postgres` está errada. Verifique a senha na seção 3.1.2.

### 11.2 Banco não existe

`database "ocorrencias_ssp_rs_pln" does not exist`. O dump não foi restaurado ou foi restaurado com outro nome. Volte à seção 5.

### 11.3 Restauração do dump falhou

Se o `psql -f` mostrar erros, veja a mensagem exata:
- `database "ocorrencias_ssp_rs_pln" does not exist` → crie o banco (seção 5.1).
- `could not open file` → o caminho do arquivo `.sql` está errado. Confirme que o arquivo extraído do `.zip` está em `DATASET\dump-ocorrencias_ssp_rs_pln-202611181549.sql` e que você está rodando o comando da raiz do projeto.
- `permission denied` → o usuário do Windows não tem permissão de leitura no arquivo. Verifique as permissões.
- `ERROR: extension "unaccent" already exists` → **inofensivo**; a seção 5.2 já criou.

### 11.4 `unaccent` não existe

`function unaccent(text) does not exist`. A extensão não foi criada. Execute:

```
"C:\Program Files\PostgreSQL\18\bin\psql.exe" -U postgres -d ocorrencias_ssp_rs_pln -c "CREATE EXTENSION IF NOT EXISTS unaccent;"
```

**Saída esperada:**
```
CREATE EXTENSION
```

### 11.5 Ollama não responde

`Connection refused` ou `Timeout`. O Ollama não está rodando. Abra outro terminal e execute `ollama serve`, ou reinicie o serviço do Windows (`services.msc` → "Ollama" → restart).

### 11.6 GPU não usada

`ollama ps` mostrando `100% CPU`. Verifique drivers NVIDIA e `nvidia-smi`. Sem GPU, o tempo sobe muito (pode passar de 4 horas).

**Como corrigir:**
1. Verifique driver NVIDIA: `nvidia-smi` deve mostrar a GPU.
2. Verifique se o Ollama está com suporte a CUDA.
3. Reinicie o serviço do Ollama.

### 11.7 Encoding estranho no PowerShell

`Ãª` em vez de `ê`. É o PowerShell renderizando UTF-8 como Latin-1. **Os arquivos estão corretos.** Use Notepad ou VS Code para ver.

### 11.8 Contagem por lote deu errado

Se você usou `findstr /c:",1," few_shot.csv | findstr /c:",True,"` e o número ficou abaixo do esperado, é porque o `sql_gerado` do LLM tem múltiplas linhas. **Use Python** (`csv.DictReader`) para contagens por lote, não `findstr`. Veja o comando 9.4.5.

### 11.9 `analise.py` diz "arquivo nao encontrado"

Confira o nome exato dos CSVs em `ARQUIVOS_ENTRADA`. O script valida **antes** de qualquer cálculo. Se o `VALIDADO` diz `[FALHA] arquivo nao encontrado: ...`, o nome precisa bater exatamente.

### 11.10 Validação falhou

Se o `validacao_resultados_cenarios.py` terminar com `Status: FALHAS ENCONTRADAS`, **não rode o `analise.py`** (vai gerar números errados). Me mande o bloco `Detalhes:` do final para diagnosticar.

### 11.11 Few-shot deu 116 ou 117

Não-determinismo residual do Qwen. **115 é o oficial.** Se der outro valor, anote como observação, mas os números do artigo são 115.

### 11.12 Scripts em outro drive/pasta

Funcionam, desde que a estrutura interna seja mantida (seção 6.2). Se der erro de "arquivo não encontrado", confira que `SCRIPTS`, `TESTES` e `RESULTADOS` estão como irmãos, com nomes exatos.

### 11.13 `DATASET` ausente

Se você só quer rodar o experimento (não reconstruir o banco do zero), a `DATASET/` pode estar sem os CSVs da SSP-RS. Mas o **dump** (`dump-ocorrencias_ssp_rs_pln-202611181549.zip`, ou o `.sql` extraído) precisa estar em `DATASET/` para a restauração (seção 5.3). Os scripts de execução não leem de `DATASET/`.

### 11.14 Dump com outro nome

Se o seu dump tem outro nome (ex.: `backup.sql` em vez de `dump-ocorrencias_ssp_rs_pln-202611181549.sql`), ajuste o comando da seção 5.3 com o nome real. Os nomes dos CSVs da SSP-RS também podem ser diferentes, desde que você ajuste os comandos de verificação.

### 11.15 `findstr` não encontra termo acentuado

O `findstr` do Windows não lida bem com UTF-8 acentuado. Se você buscar `'SÃO PAULO'` e não encontrar nada, use Python:

```
python -c "import csv; [print(r['id'], '|', r['sql_gerado'][:200]) for r in csv.DictReader(open(r'RESULTADOS\few_shot.csv', encoding='utf-8')) if 'SÃO PAULO' in r['sql_gerado'].upper()]"
```

### 11.16 `notepad` mostra caracteres estranhos

Se o `notepad` mostrar `Ã§` em vez de `ç`, o arquivo está correto (UTF-8). Use VS Code (`code arquivo`) ou outro editor com suporte a UTF-8.

### 11.17 CSV do LLM desalinhado no Excel

O `sql_gerado` do LLM frequentemente vem multi-linha. O Excel trata cada linha física como uma linha da planilha, o que pode desalinhar o conteúdo. Use Python (seção 9.4) ou carregue o CSV usando o "Assistente de importação" do Excel (delimitador `,`, aspas `"`).

### 11.18 Python não encontra o módulo `csv`

`ModuleNotFoundError: No module named 'csv'`. Improvável (o `csv` é built-in), mas se acontecer, verifique se o Python está instalado corretamente (`python --version`).

### 11.19 `analise.py` pediu senha

**É bug.** O `analise.py` não deve pedir senha (só lê CSVs). Se pedir, verifique se você está executando o script correto (não o `baseline.py`). O `analise.py` está em `SCRIPTS/analise.py`.

### 11.20 `ollama pull` falha por falta de espaço

O modelo ocupa ~4,7 GB. Se o disco estiver cheio, libere espaço antes (Windows → Configurações → Sistema → Armazenamento). O disco precisa de ~20 GB livres para o experimento completo (banco + modelo + resultados).

### 11.21 `analise_comparativo.csv` com problema no comando 9.4.13 ou 9.4.14

Se o comando 9.4.13 retornar `KeyError: 'status'`, é porque o `analise_comparativo.csv` **não tem a coluna `status`** (só o `few_shot.csv` e o `zero_shot.csv` têm). O comando 9.4.13 foi ajustado para não usar `status`. Se o comando 9.4.14 retornar `KeyError: 'sql_gerado_few_shot'`, é porque o `few_shot.csv` usa `sql_gerado` (não `sql_gerado_few_shot`). Use os comandos exatos da seção 9.4.13 e 9.4.14.

### 11.22 Dump zipado não restaura

O `psql -f` não lê `.zip`. Antes de rodar o comando da seção 5.3, **descompacte** o `dump-ocorrencias_ssp_rs_pln-202611181549.zip` (botão direito → "Extrair tudo"). O resultado será um arquivo `.sql`. Use esse `.sql` no comando.

---

## 12. Checklist final

### 12.1 Antes de executar

- [ ] PostgreSQL instalado (`psql --version` = 18.6)
- [ ] Python instalado (`python --version` = 3.14.3)
- [ ] psycopg2 instalado (`pip show psycopg2-binary` = 2.9.13)
- [ ] Ollama instalado (`ollama --version` = 0.40.16)
- [ ] Modelo baixado (`ollama list` mostra `qwen2.5-coder:7b` com digest `dae161e2...`)
- [ ] GPU funciona (`ollama ps` mostra `100% GPU`)
- [ ] Banco restaurado (`SELECT COUNT(*)` retorna 1354884 e 1196825)
- [ ] Estrutura de pastas criada (`README.md` na raiz + pastas `DOCUMENTACAO/`, `SCRIPTS/`, `TESTES/`, `RESULTADOS/`, `DATASET/`, `TRABALHO_ESCRITO/`)
- [ ] Documentação em `DOCUMENTACAO/` (`TUTORIAL_INSTALACAO_EXECUCAO.md` e `RELATORIO.md`)
- [ ] Scripts em `SCRIPTS/` (9 scripts)
- [ ] CSVs em `TESTES/` (`conjunto_teste_ssp_rs.csv` e `perguntas_ineditas.csv`)
- [ ] Dump em `DATASET/` (`.zip` e `.sql` extraído)
- [ ] Artigo em `TRABALHO_ESCRITO/` (`main.tex`, `referencias.bib`, `artigo_text_to_sql_ssp_rs.pdf`, `figuras/diagrama_compacto.pdf`)

### 12.2 Após os 8 comandos

**Arquivos gerados (24 arquivos):**

- [ ] `RESULTADOS\baseline_lote1.csv` a `baseline_lote5.csv` (5 arquivos, 61 linhas físicas cada)
- [ ] `RESULTADOS\zero_shot.csv` (300 registros) + `zero_shot.log`
- [ ] `RESULTADOS\few_shot.csv` (300 registros) + `few_shot.log`
- [ ] `RESULTADOS\validacao_resultados.csv` (150 checagens + 1 header)
- [ ] `RESULTADOS\analise_resumo.csv` (18 linhas + 1 header)
- [ ] `RESULTADOS\analise_comparativo.csv` (300 linhas + 1 header)
- [ ] `RESULTADOS\analise.md` (6 seções)
- [ ] `RESULTADOS\ERROS_CLASSIFICADOS_GERADO.csv` (176 linhas + 1 header)
- [ ] `RESULTADOS\ERROS_CLASSIFICADOS_REVISADO.csv` (176 linhas + 1 header)
- [ ] `RESULTADOS\PERGUNTAS_INEDITAS\baseline.csv` (5 registros + 1 header)
- [ ] `RESULTADOS\PERGUNTAS_INEDITAS\zero_shot.csv` (5 registros) + `.log`
- [ ] `RESULTADOS\PERGUNTAS_INEDITAS\few_shot.csv` (5 registros) + `.log`
- [ ] `RESULTADOS\PERGUNTAS_INEDITAS\validacao_resultados.csv` (64 checagens + 1 header)
- [ ] `RESULTADOS\PERGUNTAS_INEDITAS\analise_estudo_caso.csv` (5 linhas + 1 header)
- [ ] `RESULTADOS\PERGUNTAS_INEDITAS\ERROS_CLASSIFICADOS_INEDITAS_GERADO.csv` (13 linhas + 1 header)
- [ ] `RESULTADOS\PERGUNTAS_INEDITAS\ERROS_CLASSIFICADOS_INEDITAS_REVISADO.csv` (13 linhas + 1 header)

**Números oficiais:**

- [ ] Regras: 281/300 (93,7%)
- [ ] Zero-shot: 69/300 (23,0%)
- [ ] Few-shot: 115/300 (38,3%)
- [ ] Estudo de caso: 1/5, 0/5, 1/5
- [ ] Validação: 214/214 PASS

**Decomposição dos 8 buckets (comando 9.4.12):**

- [ ] 60 (todos acertaram) + 9 (Regras + zero) + 52 (Regras + few) + 160 (apenas Regras) + 0 (zero + few) + 0 (apenas zero) + 3 (apenas few) + 16 (nenhum) = 300

**Análise (você deve conseguir responder):**

- [ ] Onde o modelo erra mais? (L5: 0% zero-shot)
- [ ] Onde o few-shot ajuda? (L5 + 45 pp, L1 + 25 pp)
- [ ] Quais os 3 erros mais comuns? (4i = 95, 4f = 70, 4a = 57)
- [ ] O que o estudo de caso revela? (cada via acerta uma competência)
- [ ] Os números são confiáveis? (214/214 PASS)

**Se tudo estiver OK**, a reprodução está completa e validada. O projeto está pronto para ser citado e reusado.

---

**Fim do tutorial v1.6.**
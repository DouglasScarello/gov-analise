# 🏛️ gov-analise

![Python](https://img.shields.io/badge/python-3.12+-blue.svg)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688.svg)
![DuckDB](https://img.shields.io/badge/warehouse-DuckDB-FFF000.svg)
![Next.js](https://img.shields.io/badge/frontend-Next.js%2016-black.svg)
![Streamlit](https://img.shields.io/badge/dashboard%20legado-Streamlit-ff4b4b.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)

Plataforma de dados públicos do governo brasileiro. Coleta, limpa e cruza **11 fontes oficiais**
num warehouse DuckDB único, servido por uma API FastAPI e consumido por um frontend Next.js.

---

## ⚠️ Estado do projeto — leia antes de clonar

Este é um projeto de estudo em desenvolvimento, não um produto. O que é verdade hoje:

| | |
|---|---|
| **Pipeline de ETL** | ✅ funciona de ponta a ponta |
| **API FastAPI** | ✅ 9 routers, 31 endpoints, sobe e responde |
| **Frontend Next.js** | ✅ busca única e perfil de político |
| **Dashboard Streamlit** | ⚠️ funciona, mas é o único sem **nenhuma** cobertura de teste (2.778 linhas) |
| **Testes automatizados** | ✅ 32 testes (`poetry run pytest`) — ETL, API e contrato com o frontend |
| **Rodar logo após o clone** | ❌ **não dá** — ver abaixo |

### Auditoria de 2026-12-01

O código passou por uma leitura linha a linha, registrada em
[`AUDITORIA_2026-12-01.md`](AUDITORIA_2026-12-01.md). Vale ler antes de confiar em qualquer
número que este projeto exibe. Os dois achados que mudam como o dado deve ser interpretado:

- **Sanções e contratos são CANDIDATOS, não vínculos confirmados.** O cruzamento com político é
  por nome normalizado, porque não existe CPF comparável entre as bases — o TSE mascara o CPF no
  dado público. Medido na base real: **101 candidatos do TSE 2024 se chamam "JOSE CARLOS DA
  SILVA"**. Por isso os campos se chamam `sancoesPossiveis`/`contratosPossiveis` e vêm
  acompanhados de `sancoesCriterio`/`contratosCriterio`, que trazem a ressalva por escrito.
  Até 2026-12-01 o cruzamento era por **substring**, e atribuía a sanção de "MARIANA SILVA" a
  "ANA SILVA" — corrigido.
- **O índice de legibilidade é aproximação, não medida.** Usa a adaptação de Flesch para o
  português de Martins et al. (1996), e o contador de sílabas é por regra, sem dicionário: erra
  em palavras onde ditongo e hiato só se distinguem pela tônica (`ra-í-nha`). O limite está
  documentado no código e travado por teste.

**Por que não dá pra só clonar e rodar:** `data/raw/`, `data/warehouse/` e `data/cache/` são
gitignored porque são regeneráveis e um dos arquivos passa de 200 MB, acima do limite do GitHub.
Para ter o warehouse você precisa rodar os coletores primeiro, e algumas fontes (TSE, DataJud)
levam bastante tempo. Não é um `docker compose up`.

---

## 🧱 Arquitetura

```
  11 fontes oficiais
         │
         ▼
  modules/<fonte>_tracker/          config.py · extractor.py · collector.py
         │
         ▼
  data/raw/<fonte>/<recurso>/<YYYYMMDD>.json|.parquet      (gitignored)
         │
         ├─ etl/loaders.py          carrega o snapshot mais recente
         ├─ etl/clean.py            um limpar_<fonte>_<recurso> por fonte
         ├─ etl/unify.py            cruza fontes: pessoas, sanções, contratos, TSE
         └─ etl/build_warehouse.py  orquestra e grava
         │
         ▼
  data/warehouse/camara_analytics.duckdb
         │
         ├──────────────┬──────────────────────┐
         ▼              ▼                      ▼
   api/ (FastAPI)   web/ (Next.js 16)   modules/parlamentar_dashboard/
   conexão por       App Router,          (Streamlit — módulo original,
   requisição,       React 19             anterior à API, ainda funciona)
   read-only
```

---

## 🔌 Fontes coletadas

Cada módulo em `modules/` segue o mesmo padrão `config.py` / `extractor.py` / `collector.py`:

| Módulo | Fonte | O que traz |
|---|---|---|
| `camara_tracker` | Câmara dos Deputados | Snapshot dos deputados |
| `senado_tracker` | Senado Federal | Senadores, processos, votações |
| `tse_tracker` | TSE (CKAN) | Candidatos por ano de eleição (1994–2022 gerais, 1996–2024 municipais) |
| `bacen_tracker` | Banco Central (SGS) | Séries econômicas (Selic, IPCA, câmbio) |
| `siconfi_tracker` | SICONFI / Tesouro | Entes federativos e DCA (balanço) |
| `ibge_tracker` | IBGE | População estimada, PIB por UF |
| `compras_tracker` | Compras.gov.br (PNCP) | Contratações públicas |
| `datajud_tracker` | CNJ DataJud | Processos (STJ, TST, TRF1, TJSP, TJRJ, TJMG) |
| `transparencia_tracker` | Portal da Transparência | CEIS, CNEP, contratos, órgãos SIAFI |
| `municipal_tracker` | TSE (municipal) | Eleições municipais |
| `legis_notifier` | Câmara | Monitor de proposições com alerta por Telegram |

Mais os módulos de análise: `network_analyst` (grafos de frentes parlamentares),
`tema_miner` (classificação de ementas) e `tracker_gastos` (despesas CEAP).

---

## 🚀 Rodar

```bash
git clone https://github.com/DouglasScarello/gov-analise.git
cd gov-analise
poetry install
```

**1. Coletar (necessário na primeira vez — demorado):**
```bash
poetry run python -m modules.camara_tracker.collector
poetry run python -m modules.senado_tracker.collector
# ... um por fonte desejada
```

**2. Montar o warehouse:**
```bash
poetry run python -m etl.build_warehouse
```

**3. Subir a API** — docs interativas em `http://localhost:8000/docs`:
```bash
poetry run uvicorn api.main:app --reload
```

**4. Frontend Next.js:**
```bash
cd web && npm install && npm run dev
```

**Rodar os testes** (não precisa de warehouse nem de coleta — monta um banco de ensaio
a partir de fixtures, sendo algumas respostas reais capturadas das APIs oficiais):
```bash
poetry run pytest
```

**Dashboard Streamlit** (não depende do warehouse, consome a API da Câmara ao vivo):
```bash
poetry run streamlit run modules/parlamentar_dashboard/app.py
```

> ⚠️ `web/AGENTS.md` avisa: o projeto usa **Next.js 16**, que tem breaking changes em relação ao
> que a maioria dos modelos de linguagem tem no treino. Ler `node_modules/next/dist/docs/` antes
> de mexer no frontend.

---

## 🌐 API

9 routers, 31 endpoints. Uma conexão DuckDB read-only por requisição.

| Rota | Entrega |
|---|---|
| `GET /busca` | Busca única entre pessoas, órgãos e empresas |
| `GET /pessoas` · `/pessoas/{slug}` | Listagem e perfil consolidado de político |
| `GET /cargos/politicos` · `/cargos/tipos` · `/cargos/anos` | Cargos unificados federal / estadual / municipal |
| `GET /municipais/politicos` · `/municipais/municipios` | Recorte municipal (TSE) |
| `GET /economia/series` · `/indicadores/uf` | Séries do Bacen e indicadores por UF |
| `GET /financas/entes` · `/financas/balanco` | SICONFI |
| `GET /judicial/processos` · `/judicial/tribunais` | CNJ DataJud |
| `GET /legislativo/senado/votacoes` · `/legislativo/senado/processos` | Senado |
| `GET /contratos` · `/sancoes` · `/orgaos` · `/proposicoes` | Transparência, PNCP e Câmara |

---

## ⚠️ Limitações conhecidas dos dados

O cruzamento de fontes públicas do governo brasileiro tem lacunas estruturais que vale documentar,
para não serem confundidas com bugs:

- **Vice-presidente e vice-governador eleitos antes de 2014 não são identificáveis.** O arquivo de
  candidatos do TSE (`consulta_cand_<ano>_BRASIL.csv`) não preenche `DS_SIT_TOT_TURNO` para esses
  cargos nas eleições de 1994 a 2010 — todos os candidatos a vice aparecem com situação `#NULO`,
  vencedores e perdedores igual. Não há, nesses anos, nenhum campo confiável (número de urna,
  coligação, partido) que ligue de forma consistente o vice à chapa do titular eleito — testamos a
  hipótese de casar pelo número de urna e o padrão só se confirmou em ~38% dos casos (validado
  contra os 27 governadores eleitos de 1994 a 2010). Por isso, esses vices ficam de fora das
  listagens de "eleitos" desses anos — a alternativa seria adivinhar, o que arriscaria atribuir o
  cargo à pessoa errada.
- **Vice-prefeito eleito antes de 2012 tem a mesma lacuna, com corte diferente.** Nas eleições
  municipais de 1996, 2000, 2004 e 2008, `DS_SIT_TOT_TURNO` também vem `#NULO`/`#NULO#` para todos
  os candidatos a vice-prefeito. A partir de 2012 o TSE passou a registrar a situação normalmente.
  Prefeito e vereador não têm essa lacuna em nenhum ano coletado.
- **Eleição de 2006 para presidente/vice-presidente não tem resultado no dado do TSE.** Só nesse
  ano específico, `DS_SIT_TOT_TURNO` vem `#NULO#` para todos os candidatos a presidente e
  vice-presidente (governadores de 2006 não têm esse problema).
- **Só há foto para políticos de nível federal** (deputados/senadores, via API da Câmara/Senado).
  Presidente, governadores, deputados estaduais/distritais, prefeitos e vereadores vêm do registro
  de candidatura do TSE, que não inclui foto — o frontend mostra as iniciais do nome nesses casos.
- **Câmara/Senado mostram só o mandato atual, não o histórico de legislaturas passadas.** Já o TSE
  cobre candidatos de todas as eleições gerais (1994-2022) e municipais (1996-2024) desde a
  redemocratização. Um vereador ou deputado federal de legislaturas anteriores só aparece pelo lado
  de candidatura, dentro dos anos já coletados, não pelo lado de mandato exercido.
- **Cruzamento de sanções (CEIS/CNEP) é por nome, não por CPF.** O CPF nas bases públicas do TSE
  vem mascarado/redigido, então não há identificador único entre as fontes — o cruzamento por nome
  normalizado pode incluir homônimos.

---

## 📄 Licença

MIT — ver [`LICENSE`](LICENSE). Uso educacional e de pesquisa.

Os dados são públicos e pertencem às respectivas fontes oficiais; este projeto apenas os coleta e
cruza. Cada fonte tem seus próprios termos de uso.

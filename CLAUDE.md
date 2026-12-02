# CLAUDE.md

## O que é

Plataforma de dados públicos do governo brasileiro: coleta de **11 fontes
oficiais** → limpeza → cruzamento → warehouse DuckDB único → servido por API
FastAPI e consumido por frontend Next.js. O dashboard Streamlit é o módulo
original, anterior à API, e ainda funciona.

Hoje são **~8,7 milhões de linhas em 36 tabelas**.

## A ambição, e o tamanho real da lacuna

O objetivo declarado é cobrir **tudo** do governo brasileiro: todo político
que já existiu e existe, tudo que votaram, todos os partidos, todos os
gastos. O que existe hoje é uma fração — e vale saber **qual** fração, para
não confundir "o dado diz X" com "o dado disponível diz X".

| Dimensão | O que há | O que falta |
|---|---|---|
| Políticos | 594 federais em exercício + 3,5M candidaturas TSE | TSE começa em **1994**; antes disso não existe em dado aberto. E candidatura ≠ mandato exercido. |
| Votações | 88.876 do **Senado** | **A Câmara não tem coletor de votação.** Não existe `collect_votacoes` em `modules/camara_tracker/`. |
| Partidos | só como campo (`SG_PARTIDO`, `siglaPartido`) | nenhuma entidade partido: sem histórico de fundação, fusão, federação, filiação |
| Gastos | 19.560 contratações do PNCP | janela de **21 dias** (`DIAS_JANELA` em `compras_tracker/config.py`) e teto de 20 páginas por modalidade. Não é o histórico. |
| Despesas CEAP | `modules/tracker_gastos` coleta | **não entra no warehouse** — zero referências em `build_warehouse.py` |
| Sanções | — | precisa de `PORTAL_TRANSPARENCIA_API_KEY` |
| Judicial | — | precisa de `DATAJUD_API_KEY` |

**Ver [`ROADMAP.md`](ROADMAP.md)** — o plano completo: 8 blocos, ~45 itens,
tudo que da pra puxar do governo brasileiro, com ordem sugerida.

**Ver [`FONTES.md`](FONTES.md)** — catálogo de TODAS as fontes de dado do
governo brasileiro, por esfera, com o HTTP real de cada uma.

**Ver [`PLANO_COBERTURA.md`](PLANO_COBERTURA.md)** — mapa das fontes com cada
endpoint sondado (código HTTP real, não documentação), ordem de prioridade e
o que não é alcançável por dado aberto.

## Stack

- Python **3.12+**, Poetry (não usar pip direto)
- ETL: pandas, pyarrow; warehouse em **DuckDB**
- API: **FastAPI**, 9 routers, 31 endpoints, conexão read-only por requisição
- Frontend: **Next.js 16** + React 19 em `web/` — ler `web/AGENTS.md` antes de
  mexer, essa versão tem breaking changes vs. o treino dos modelos
- Dashboard legado: Streamlit + Plotly

## Estrutura

```
modules/<fonte>_tracker/   config.py · extractor.py · collector.py
civic_framework/           base compartilhada por 8 coletores
etl/                       loaders → clean → unify → build_warehouse
api/                       FastAPI (routers/ por domínio)
web/                       Next.js
tests/                     66 testes
```

## Comandos

```bash
poetry run pytest                                  # 66 testes, não precisa de warehouse
poetry run python -m modules.<fonte>_tracker.collector
poetry run python -m etl.build_warehouse
poetry run uvicorn api.main:app --reload           # docs em /docs
cd web && npm run dev
poetry run streamlit run modules/parlamentar_dashboard/app.py
```

## Armadilhas já pagas (ver AUDITORIA_2026-12-01.md)

**Cruzamento por nome nunca afirma vínculo.** Não há CPF comparável entre TSE
e Portal da Transparência — o TSE mascara. Medido: **101 candidatos do TSE
2024 se chamam "JOSE CARLOS DA SILVA"**. Por isso os campos são
`sancoesPossiveis`/`contratosPossiveis` com `sancoesCriterio` junto. Nunca
usar `ILIKE '%nome%'` para vincular: substring atribuía a sanção de "MARIANA
SILVA" a "ANA SILVA". `ILIKE` é correto para **buscar**, errado para **vincular**.

**Os dois ramos de uma união precisam declarar as mesmas colunas.** Aconteceu
duas vezes (`contratos_publicos` e `pessoas_politicas`): com só uma fonte
coletada a tabela saía sem as colunas da outra, e a API quebrava com
`Binder Error`. Warehouse parcial é o estado normal de quem clona.

**Coluna totalmente nula vira INTEGER na inferência do DuckDB.** Comparar com
texto estoura `ConversionException`. Criar com `dtype="string"` — medido:
`None`→INTEGER, `object`→INTEGER, `string`→VARCHAR.

**"0 registros" no build é indistinguível de "a fonte não tinha dado".** Foi
assim que quatro coletores órfãos (`camara/legislaturas`, `camara/proposicoes`,
`senado/autorias`, `senado/legislaturas`) passaram meses sem ser chamados pelo
`collect_all` do próprio módulo. Há teste travando a concordância entre o que
o build espera e o que os coletores produzem.

**O build do frontend não valida o contrato com a API.** O TypeScript confere
o código contra `web/src/lib/api.ts`, não contra o que o servidor devolve —
um campo renomeado na API passa pelo `npm run build` e quebra em runtime.
`tests/test_contrato_api_frontend.py` fecha isso.

**Erro de parâmetro é 400**, convenção já usada no projeto — não 422.

## Convenções

- Formatação: black + isort + ruff (padrão, sem config custom)
- Toda correção entra com teste que **falha na versão anterior**. Teste que
  passa dos dois lados não prova conserto.
- Não commitar `.env`; usar `.env.example`
- Não adicionar dependência fora do `pyproject.toml`/poetry

# Plano de cobertura — de onde vem cada dado

**Levantado em 2026-12-01.** Todo endpoint nesta página foi **sondado**, não
copiado de documentação: a coluna "Verificado" traz o código HTTP real que a
fonte devolveu hoje. Documentação de governo envelhece, portal migra, API é
descontinuada sem aviso — a sondagem é o que separa "deveria existir" de
"existe".

O objetivo do projeto é cobrir o governo brasileiro inteiro: todo político,
toda votação, todo partido, todo gasto. Este documento mapeia o caminho até
lá e, principalmente, **onde o caminho não existe**.

---

## Onde o projeto está

**8,7 milhões de linhas, 36 tabelas, 11 fontes.** O que já entra:

| Fonte | O que traz hoje |
|---|---|
| Câmara | 513 deputados, 6.236 legislaturas, 513.978 proposições |
| Senado | 81 senadores, 88.876 votações **com voto nominal**, 56.342 autorias, 10.978 processos |
| TSE | 3,5M candidaturas municipais + 172k gerais, 1994–2024 |
| SICONFI | 88.259 registros de balanço, 5.598 entes |
| Compras.gov.br | 19.560 contratações |
| Bacen | 9.887 pontos de série econômica |
| IBGE | 540 indicadores por UF, 40 de PIB |

---

## 🔴 Prioridade 1 — fonte aberta, falta só coletor

Estes três não dependem de chave, permissão ou negociação. É trabalho de
código, e são o maior salto de cobertura disponível.

### 1.1 Votações nominais da Câmara — **o maior buraco do projeto**

O Senado tem voto nominal no warehouse; a Câmara **não tem coletor de votação
nenhum**. Metade do Congresso está ausente na dimensão que mais importa para
"o que cada político votou".

**Descoberta que muda a estratégia:** o voto individual **não vem pela API
REST**. Sondei `/votacoes/{id}/votos` em 58 votações de três períodos
diferentes (2023, 2026) e **todas devolveram zero**. A documentação explica:
os votos por parlamentar são publicados como **arquivo anual em massa**, e
só existem para votações *nominais* — as simbólicas e de procedimento
("Redação Final") não registram voto individual.

```
https://dadosabertos.camara.leg.br/arquivos/votacoesVotos/json/votacoesVotos-<ano>.json
```

| | |
|---|---|
| Verificado | HTTP 206 para 2001, 2003, 2010, 2023, 2026 · **404 para 2000** |
| Cobertura | **2001 a 2026** (25 anos) |
| Volume | ~75 MB/ano em JSON → ~1,8 GB no total |
| Conteúdo | `idVotacao`, `dataHoraVoto`, `voto` ("Sim"/"Não"/…), e o deputado com nome, partido, UF e legislatura |
| Estratégia | download em massa por ano, igual ao `tse_tracker` — **não** é coletor REST paginado |

**Atenção ao escrever isso:** o `camara_tracker` hoje é todo REST paginado.
Este recurso precisa do padrão do TSE (baixar arquivo, extrair, salvar
Parquet). Não dá para reaproveitar o `_paginate`.

### 1.2 Despesas CEAP no warehouse

`modules/tracker_gastos` **já coleta** a cota parlamentar e **nada disso
entra no warehouse** — zero referências em `build_warehouse.py`. É o único
caso de dado já coletado e jogado fora.

| | |
|---|---|
| Verificado | `/deputados/{id}/despesas` → HTTP 200 |
| Observação | o arquivo em massa `arquivos/despesas/json/despesas-<ano>.json` deu **404**; o caminho é por deputado, via REST |
| Custo | 513 requisições por ano coletado |

### 1.3 Janela do PNCP

`compras_tracker/config.py` tem `DIAS_JANELA = 21` e
`MAX_PAGINAS_POR_MODALIDADE = 20`. Os 19.560 contratos no warehouse são um
retrato de **três semanas**, não o histórico. Parametrizar a janela e varrer
para trás.

---

## 🟡 Prioridade 2 — fonte aberta, entidade nova

### 2.1 Partidos como entidade

Hoje partido existe só como **campo de texto** (`SG_PARTIDO`,
`siglaPartido`). Não há histórico de fundação, fusão, federação nem
filiação — então "quantos deputados o PP tinha em 2015" não é respondível.

| | |
|---|---|
| Verificado | `dadosabertos.camara.leg.br/api/v2/partidos` → **HTTP 200** |

### 2.2 Órgãos e frentes parlamentares

| Recurso | Verificado |
|---|---|
| `/orgaos` (comissões) | HTTP 200 |
| `/frentes` | HTTP 200 |

O `network_analyst` já usa frentes para montar grafos, mas fora do warehouse.

### 2.3 Deputados históricos

`arquivos/deputados/json/deputados.json` → **HTTP 206**. Traz todos os
deputados de todas as legislaturas, não só os 513 em exercício.

---

## 🟠 Prioridade 3 — exige chave

| Fonte | Chave | Situação |
|---|---|---|
| Portal da Transparência | `PORTAL_TRANSPARENCIA_API_KEY` | gratuita, mas exige **gov.br nível Prata/Ouro ou 2FA**. Destrava CEIS, CNEP, contratos, servidores, emendas. É o que falta para `entidades_sancionadas` existir. |
| CNJ DataJud | `DATAJUD_API_KEY` | processo próprio no CNJ |
| dados.gov.br | sim | sondado: **HTTP 401**. É o catálogo central — útil para *descobrir* fontes, não como fonte. |

---

## 🟢 Fontes novas verificadas, ainda não usadas

| Fonte | Verificado | O que acrescenta |
|---|---|---|
| **Tesouro Transparente** (CKAN) | HTTP 200 | execução orçamentária, despesas diárias, emendas parlamentares |
| **SIOP** | HTTP 200 | orçamento federal: alterações, emendas individuais, precatórios |
| **Bacen Olinda** (OData) | HTTP 200 | complementa o SGS que já é usado |
| **Minha Receita** (CNPJ) | HTTP 200 | espelho da base de CNPJ da Receita — **a peça que falta para cruzar empresa por documento em vez de por nome** |

A última merece destaque: hoje todo cruzamento de empresa é por nome
normalizado, com a ressalva de homônimo registrada em `sancoesCriterio`. Com
CNPJ confiável, o cruzamento empresa↔contrato↔sanção deixa de ser candidato e
vira vínculo.

---

## ⛔ O que não é alcançável por dado aberto

Para não virar meta frustrada:

- **Político anterior a 1994.** O TSE só publica candidatura a partir de
  1994 (municipal desde 1996). Mandato exercido antes disso não existe em
  dado aberto estruturado.
- **Voto nominal da Câmara antes de 2001** — `votacoesVotos-2000.json` dá 404.
- **Voto em votação simbólica.** Grande parte das deliberações é simbólica e
  não registra posição individual, por desenho do regimento. Isso não é
  lacuna de coleta, é lacuna do processo legislativo.
- **CPF para cruzar pessoa.** O TSE mascara CPF no dado público. Por isso
  cruzamento de pessoa será sempre por nome, sempre candidato, sempre com
  ressalva.

---

## Ordem sugerida

1. **Votações nominais da Câmara** — maior salto de valor, fonte aberta, 25 anos
2. **CEAP no warehouse** — dado já coletado, só falta ligar
3. **Partidos como entidade** — destrava análise temporal de bancada
4. **Janela do PNCP** — transforma retrato em histórico
5. **CNPJ** — troca cruzamento por nome por cruzamento por documento
6. **Transparência** — quando houver chave

---

## Regras para quem for implementar

- **Sondar antes de escrever coletor.** Esta página existe porque endpoint
  documentado e endpoint que responde são coisas diferentes.
- Recurso novo no `build_warehouse` **exige** coletor que o produza — há teste
  travando isso (`test_todo_recurso_json_que_o_build_espera_tem_coletor_que_o_produz`).
  Sem ele, a tabela sai com 0 registros e "0" se confunde com "a fonte não
  tinha dado hoje".
- Arquivo em massa (Câmara votos, TSE) usa padrão diferente do REST paginado.
  Seguir `tse_tracker`, não `camara_tracker`.
- Ver `CLAUDE.md` para as armadilhas de schema e cruzamento já pagas.

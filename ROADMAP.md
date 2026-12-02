# Roadmap — tudo que dá para puxar do governo brasileiro

Documento de longo prazo. Não é lista de tarefas para esta semana: é o mapa
inteiro do que existe, para pegar um pedaço quando der vontade.

**Objetivo final:** um site onde qualquer pessoa consulte o governo brasileiro
de forma legível — quem são, o que votam, quanto custam, quem financia.

**Levantado em 2026-12-01.** Toda URL foi sondada; a coluna traz o HTTP real
devolvido hoje. Catálogo por esfera em [`FONTES.md`](FONTES.md); armadilhas
técnicas em [`CLAUDE.md`](CLAUDE.md).

---

## Onde estamos

| Dimensão | Hoje | Honestamente |
|---|---|---|
| Candidaturas | 3.682.340 | 1994–2024, bem coberto |
| Proposições | 570.320 | Câmara + Senado |
| Votações | 88.876 | **só Senado** — falta metade do Congresso |
| Finanças de entes | 88.259 | todos os municípios e estados |
| Contratos | 19.560 | **janela de 21 dias**, não é histórico |
| Séries econômicas | 9.927 | Bacen + IBGE |
| Políticos federais | 594 | mandato atual |

**O desequilíbrio que define a prioridade:** o cadastro está bom e o **fluxo
de dinheiro é quase inexistente**. É em dinheiro que mora a pergunta
interessante.

| | Hoje | Alcançável |
|---|---|---|
| Quem é político | ~80% | ~90% |
| O que votaram | ~15% | ~75% |
| O que propuseram | ~70% | ~85% |
| **Quanto custa, para quem vai** | **~5%** | ~60% |
| **Quem financia quem** | **0%** | ~70% |
| Município | ~10% | ~35% |

---

## A pergunta que justifica o projeto

> *"A empresa que doou para o político X recebeu contrato do órgão que ele
> influencia?"*

Hoje **nenhuma das três pontas** existe de forma utilizável. Ela exige três
peças que, juntas, valem mais que a soma:

1. **Doador de campanha** (TSE, prestação de contas) — HTTP 200, sem chave
2. **CNPJ confiável** (Minha Receita) — HTTP 200, sem chave
3. **Contrato público com histórico** (PNCP sem janela) — já coletado, mal

É o bloco 3 do roadmap, e é o de maior retorno do documento inteiro.

---

# BLOCO 1 — Fechar o Legislativo

*Fonte aberta, sem chave. Completa a dimensão onde a cobertura é 15%.*

| # | O quê | Fonte | Sondado | Observação |
|---|---|---|---|---|
| 1.1 | **Votos nominais da Câmara** | `arquivos/votacoesVotos/json/votacoesVotos-{ano}.json` | **206** (2001–2026) | **Não vem pela API REST** — testei 58 votações, todas zero. É arquivo anual de ~75 MB. Usar o padrão do `tse_tracker`, não do `camara_tracker`. |
| 1.2 | Presença e faltas | `/api/v2/eventos` | **200** | frequência em sessão e comissão |
| 1.3 | Discursos da Câmara | `/api/v2/deputados/{id}/discursos` | **200** | permite comparar **o que diz** com **como vota** |
| 1.4 | Discursos do Senado | `legis.senado.leg.br/.../discursos` | **206** | idem |
| 1.5 | Órgãos e comissões | `/api/v2/orgaos` | **200** | onde a decisão acontece antes do plenário |
| 1.6 | Frentes parlamentares | `/api/v2/frentes` | **200** | o `network_analyst` já usa, fora do warehouse |
| 1.7 | Blocos partidários | `/api/v2/blocos` | **200** | coalizão real vs. partido formal |
| 1.8 | Deputados históricos | `arquivos/deputados/json/deputados.json` | **206** | todos, não só os 513 atuais |

**Por que 1.3 é mais interessante do que parece:** discurso e voto divergem.
Essa divergência é a informação, e ninguém a publica — só dá para calcular
tendo os dois.

---

# BLOCO 2 — Patrimônio e trajetória

*O dado mais potente que está aberto e ninguém usa.*

| # | O quê | Fonte | Sondado |
|---|---|---|---|
| 2.1 | **Bens declarados por candidato** | TSE CKAN, `bens candidatos` | **200** |
| 2.2 | Filiação partidária | TSE CKAN, `filiacao` | **200** |
| 2.3 | Pesquisas eleitorais registradas | TSE CKAN, `pesquisa` | **200** |

**2.1 merece destaque.** Todo candidato declara patrimônio a cada eleição.
Com 1994–2024 no mesmo lugar, dá para montar a **trajetória patrimonial de
um político ao longo de 30 anos** — e você já tem o cadastro de candidato
para cruzar. É provavelmente o maior retorno por esforço do documento.

---

# BLOCO 3 — Dinheiro de campanha *(o bloco-chave)*

| # | O quê | Fonte | Sondado |
|---|---|---|---|
| 3.1 | **Doadores de campanha** | TSE CKAN, grupo `prestacao-de-contas-eleitorais` | **200** |
| 3.2 | Despesas de campanha e fornecedores | idem | **200** |
| 3.3 | Extratos bancários de candidatos e partidos | idem | **200** |
| 3.4 | CNPJ de campanha | idem | **200** |
| 3.5 | **Base de CNPJ** (sócios, CNAE, endereço) | `minhareceita.org/{cnpj}` | **200** |
| 3.6 | Fundo Partidário e FEFC | TSE | a verificar |

**Está no mesmo CKAN que o projeto já consome para candidatos.** O coletor
existe, a autenticação não é problema, e isso nunca foi coletado.

**3.5 muda a natureza do cruzamento.** Hoje empresa é cruzada por nome
normalizado, sempre candidata, sempre com ressalva de homônimo. Com CNPJ,
vira vínculo.

---

# BLOCO 4 — Gasto público com granularidade

| # | O quê | Fonte | Sondado |
|---|---|---|---|
| 4.1 | **Itens de compra com preço unitário** | PNCP | **000** — URL a reverificar |
| 4.2 | PNCP sem janela de 21 dias | `compras_tracker/config.py` | código local |
| 4.3 | **CEAP no warehouse** | `tracker_gastos` já coleta | zero referências no build |
| 4.4 | Emendas parlamentares e "emendas Pix" | Transferegov | **200** |
| 4.5 | Convênios e transferências voluntárias | Transferegov | **200** |
| 4.6 | Execução orçamentária | Tesouro CKAN | **200** |
| 4.7 | Orçamento federal (alterações, precatórios) | SIOP | **200** |
| 4.8 | Cartão corporativo, diárias, passagens | Portal da Transparência | **401** (chave) |
| 4.9 | Servidores e remunerações | Portal da Transparência | **401** (chave) |

**4.1 é a detecção clássica de sobrepreço:** o mesmo item comprado a preços
muito diferentes por entes diferentes. Hoje só há o valor total do contrato,
que esconde isso.

**4.3 é o mais barato do roadmap inteiro** — o dado já é coletado e jogado
fora.

---

# BLOCO 5 — Integridade e risco

| # | O quê | Fonte | Sondado |
|---|---|---|---|
| 5.1 | CEIS, CNEP, **CEPIM** | Portal da Transparência | **401** (chave) |
| 5.2 | Acordos de leniência | CGU | **206** |
| 5.3 | Obras paradas | TCU | **404** — reverificar |
| 5.4 | Processos judiciais | CNJ DataJud | chave |
| 5.5 | Nomeações e exonerações | DOU / Imprensa Nacional | **403** (bloqueia robô) |
| 5.6 | **Agendas de autoridades** | `eagendas.cgu.gov.br` | **200** |

**5.6 é a aproximação mais honesta de registro de lobby que existe no
Brasil:** quem se reuniu com quem, oficialmente.

**5.5 destrava a rede de indicação** — "quem nomeou quem". O DOU bloqueia
robô direto; o caminho prático é via Querido Diário ou o dado estruturado da
Imprensa Nacional.

---

# BLOCO 6 — Partido como organização

Hoje partido existe só como **campo de texto**. "Quantos deputados o PP tinha
em 2015" não é respondível.

| # | O quê | Fonte | Sondado |
|---|---|---|---|
| 6.1 | Partidos como entidade | `/api/v2/partidos` | **200** |
| 6.2 | Histórico de fusão e federação | TSE | a verificar |
| 6.3 | Filiados por partido e ano | TSE | **200** |

---

# BLOCO 7 — Municipal e estadual

Onde mora a maior parte do gasto público e a menor parte da transparência.

| # | O quê | Fonte | Sondado |
|---|---|---|---|
| 7.1 | **Diários oficiais municipais** | Querido Diário | **200** |
| 7.2 | Balanços de todos os entes | SICONFI | **200** — já coletado |
| 7.3 | Portais estaduais (27) | cada um o seu | sem padrão |
| 7.4 | TCEs (27) | cada um o seu | sem padrão |
| 7.5 | Adaptador municipal | `civic_framework/adapters/` | padrão já existe no projeto |

---

# BLOCO 8 — Contexto e setorial

Para dar denominador aos números: gasto por habitante, por PIB, por leito.

| # | Fonte | Sondado | O que acrescenta |
|---|---|---|---|
| 8.1 | IBGE agregados (SIDRA) | **200** | censo, PNAD, PIB, população |
| 8.2 | IPEA / ipeadata | **308** | séries macro, regionais, sociais |
| 8.3 | INEP | **401** | Censo Escolar, ENEM, IDEB |
| 8.4 | DATASUS / OpenDataSUS | **302** | mortalidade, internações, vacinação |
| 8.5 | Bacen Olinda | **200** | câmbio, instituições, PIX |
| 8.6 | ANATEL, ANS, ANEEL, ANP, ANVISA | **200/206** | ~290 datasets setoriais |
| 8.7 | CVM | **200** | companhias abertas, fundos |
| 8.8 | Estatais, SPU, terceirizados | — | estrutura que quase ninguém olha |

---

## Ordem sugerida

Por retorno sobre esforço, não por bloco:

1. **4.3 CEAP no warehouse** — dado já coletado, só ligar
2. **1.1 Votos nominais da Câmara** — fecha o Legislativo, 25 anos
3. **3.1–3.4 Prestação de contas** — abre a dimensão dinheiro, sem chave
4. **3.5 CNPJ** — troca cruzamento por nome por cruzamento por documento
5. **2.1 Bens declarados** — trajetória patrimonial de 30 anos
6. **4.2 PNCP sem janela** — transforma retrato em histórico
7. **6.1 Partidos** — destrava análise temporal de bancada
8. **7.1 Querido Diário** — abre o município
9. Chave da Transparência → blocos 4.8, 4.9, 5.1
10. O resto, conforme der vontade

Os quatro primeiros, juntos, respondem a pergunta do topo deste documento.

---

## O que não é alcançável

Para não virar meta frustrada:

- **Antes de 1994** (TSE), **2001** (voto da Câmara), **2020** (DataJud).
  Não há via aberta.
- **Votação simbólica** não registra posição individual — é desenho do
  regimento, não lacuna de coleta.
- **CPF** vem mascarado em todo dado público. Cruzamento de pessoa será
  sempre por nome, sempre candidato, sempre com ressalva.
- **A maioria dos 5.570 municípios** não tem portal, API nem padrão.

---

## Regra ao pegar qualquer item

**Sondar antes de escrever coletor.** Nesta rodada, quatro URLs de fontes que
**existem** deram `404`/`000`/`403` — portal migrou, caminho mudou, robô
bloqueado. E o item 1.1 só saiu certo porque a sondagem revelou que o voto
nominal não vem pela API REST: sem ela, o coletor teria sido escrito no
padrão errado.

Recurso novo no `build_warehouse` **exige** coletor que o produza — há teste
travando. Sem isso a tabela sai com 0 registros, e "0" se confunde com "a
fonte não tinha dado hoje".

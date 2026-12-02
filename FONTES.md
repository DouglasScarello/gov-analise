# Mapa de fontes — de onde dá para tirar dado do governo brasileiro

**Levantado em 2026-12-01.** A coluna **Sondado** traz o código HTTP que a URL
devolveu hoje, desta máquina. Onde está vazio, a fonte foi identificada na
pesquisa mas não sondada — tratar como "a verificar", não como "funciona".

Códigos: `200`/`206` responde · `30x` redireciona (seguir) · `401`/`403` exige
chave ou bloqueia robô · `404` caminho errado ou fora do ar · `000` não
respondeu.

> Catálogo, não plano. Para a ordem de implementação e os buracos do projeto,
> ver [`PLANO_COBERTURA.md`](PLANO_COBERTURA.md).

---

## 1. Legislativo federal

| Fonte | URL | Sondado | O que traz |
|---|---|---|---|
| Câmara — API REST | `dadosabertos.camara.leg.br/api/v2` | **200** | deputados, proposições, eventos, votações (metadados) |
| Câmara — partidos | `/api/v2/partidos` | **200** | partidos com registro na Câmara |
| Câmara — órgãos | `/api/v2/orgaos` | **200** | comissões, mesa, plenário |
| Câmara — frentes | `/api/v2/frentes` | **200** | frentes parlamentares |
| Câmara — legislaturas | `/api/v2/legislaturas` | **200** | histórico de legislaturas |
| Câmara — despesas CEAP | `/api/v2/deputados/{id}/despesas` | **200** | cota parlamentar por deputado |
| **Câmara — votos nominais** | `arquivos/votacoesVotos/json/votacoesVotos-{ano}.json` | **206** (2001–2026) | **voto individual de cada deputado**. Não vem pela API REST — é arquivo anual, ~75 MB. Só votação nominal; simbólica não registra. |
| Câmara — proposições em massa | `arquivos/proposicoes/json/proposicoes-{ano}.json` | **206** | histórico completo |
| Câmara — deputados históricos | `arquivos/deputados/json/deputados.json` | **206** | todos de todas as legislaturas |
| Senado — dados abertos | `legis.senado.leg.br/dadosabertos` | **200** | senadores, processos, votações **com voto nominal**, comissões, discursos |
| Congresso Nacional | `congressonacional.leg.br` | — | sessões conjuntas, vetos, orçamento |

## 2. Executivo federal — transparência e gasto

| Fonte | URL | Sondado | O que traz |
|---|---|---|---|
| Portal da Transparência | `api.portaldatransparencia.gov.br/api-de-dados` | exige chave | CEIS, CNEP, contratos, convênios, servidores e remunerações, emendas, despesas, Bolsa Família/Auxílio |
| Compras.gov.br (PNCP) | `dadosabertos.compras.gov.br` | **200** | contratações públicas |
| SIOP (orçamento) | `siop.planejamento.gov.br` | **200** | alterações orçamentárias, emendas individuais, precatórios, execução |
| Tesouro Transparente | `tesourotransparente.gov.br/ckan/api/3` | **206** | execução orçamentária, despesas diárias, emendas |
| SICONFI | `apidatalake.tesouro.gov.br/ords/siconfi/tt` | **200** | balanço de todos os entes (DCA, RREO, RGF) |
| Portal Brasileiro de Dados Abertos | `dados.gov.br` | **401** | catálogo central, **216 organizações**. Serve para *descobrir* fonte. |
| Catálogo de APIs gov.br (Conecta) | `gov.br/conecta/catalogo` | — | ~100 APIs catalogadas |

## 3. Judiciário e controle

| Fonte | URL | Sondado | O que traz |
|---|---|---|---|
| CNJ DataJud | `api-publica.datajud.cnj.jus.br` | exige chave | metadados processuais de **todos** os tribunais |
| CNJ — Justiça em Números | `cnj.jus.br/programas-e-acoes/estatistica` | — | estatística consolidada do Judiciário |
| STJ dados abertos | `dadosabertos.web.stj.jus.br` | — | CKAN próprio |
| STF | `portal.stf.jus.br` | — | acervo, pauta, julgados |
| TCU | `dados-abertos.apps.tcu.gov.br` | **404** | acórdãos, licitações, CPF sancionado — **URL a reverificar** |
| TRTs / TRFs / TJs | portal de cada tribunal | — | cada um publica o seu; dezenas de endpoints |
| AGU, CGU, MPF | portais próprios | — | pareceres, acordos de leniência, ações |

## 4. Eleitoral

| Fonte | URL | Sondado | O que traz |
|---|---|---|---|
| TSE — dados abertos (CKAN) | `dadosabertos.tse.jus.br/api/3` | **200** | candidatos, resultados, eleitorado, filiados |
| **TSE — prestação de contas** | mesmo CKAN, grupo `prestacao-de-contas-eleitorais` | **200** | **receitas e despesas de campanha, doadores, fornecedores, extratos bancários, CNPJ de campanha** |
| TSE — DivulgaCandContas | `divulgacandcontas.tse.jus.br` | **403** | consulta interativa; bloqueia robô |
| TSE — repositório de dados eleitorais | `dadosabertos.tse.jus.br` | **200** | resultados por seção/zona, comparecimento, abstenção |

**O grupo de prestação de contas é a maior fonte não usada hoje.** Ele liga
político a **dinheiro de campanha** — quem doou, quanto, para quem. É a ponte
entre o cadastro de candidato que já está no warehouse e o financiamento.

## 5. Estatística e pesquisa

| Fonte | URL | Sondado | O que traz |
|---|---|---|---|
| IBGE — agregados (SIDRA) | `servicodados.ibge.gov.br/api/v3/agregados` | **200** | censo, PNAD, PIB, inflação, população |
| IBGE — localidades | `/api/v3/localidades` | **000** | municípios, UFs — **fora do ar na sondagem de hoje** |
| IPEA — ipeadata | `ipeadata.gov.br/api/odata4` | **308** (redireciona) | séries macroeconômicas, regionais, sociais |
| INEP | `gov.br/inep` microdados | **401** | Censo Escolar, ENEM, IDEB, Censo da Educação Superior |
| DATASUS / OpenDataSUS | `opendatasus.saude.gov.br/api/3` | **302** | mortalidade, nascimentos, internações, vacinação |
| Banco Central — SGS | `api.bcb.gov.br/dados/serie` | **200** | ~20 mil séries temporais |
| Banco Central — Olinda | `olinda.bcb.gov.br/olinda/servico` | **200** | OData: câmbio, instituições, PIX |

## 6. Agências reguladoras

Todas publicam em CKAN próprio ou no `dados.gov.br`.

| Agência | Datasets | Sondado | Exemplos |
|---|---|---|---|
| ANATEL | 111 | **206** | acessos, reclamações, qualidade, antenas |
| ANS (saúde suplementar) | 58 | **206** | operadoras, beneficiários, reclamações |
| ANEEL | 47 | **200** | geração, tarifas, outorgas |
| ANP | 43 | — | preços de combustível, produção |
| ANVISA | 32 | **206** | medicamentos, preços CMED, bulário |
| ANAC, ANTT, ANTAQ, ANM, ANA | — | — | transporte, mineração, água |

## 7. Receita e empresa

| Fonte | URL | Sondado | O que traz |
|---|---|---|---|
| **Minha Receita** (espelho CNPJ) | `minhareceita.org/{cnpj}` | **200** | base completa de CNPJ: sócios, CNAE, endereço, situação |
| Receita Federal — dados abertos | `gov.br/receitafederal` | — | arquivos brutos de CNPJ (fonte do espelho acima) |
| CVM | `dados.cvm.gov.br` | — | companhias abertas, fundos, demonstrações |

**O CNPJ é estrategicamente a peça mais importante da lista.** Hoje todo
cruzamento de empresa no projeto é por **nome normalizado**, com ressalva de
homônimo. Com CNPJ confiável, empresa↔contrato↔sanção↔doação de campanha
deixa de ser candidato e vira vínculo.

## 8. Sociedade civil — espelhos e dados tratados

Frequentemente mais fáceis de consumir que a fonte oficial, e às vezes com
dado que o governo publica mal.

| Projeto | URL | Sondado | O que traz |
|---|---|---|---|
| **Querido Diário** (OKBR) | `queridodiario.ok.org.br/api` | **200** | **diários oficiais municipais** unificados — a única via prática para o nível municipal |
| Serenata de Amor / Jarbas | `jarbas.serenata.ai` | **000** | auditoria de CEAP com suspeitas classificadas — **verificar se segue de pé** |
| Brasil.io | `brasil.io/api/dataset/` | **404** | datasets tratados — **URL a reverificar** |
| Open Knowledge Brasil | `ok.org.br` | — | índices de transparência |

## 9. Estadual e municipal

Não há padrão nacional. Cada ente publica como quer, e a maioria não publica.

| Caminho | Observação |
|---|---|
| Portais de transparência estaduais | 27 portais, formatos diferentes, qualidade desigual |
| SICONFI | **a melhor via para o nível subnacional** — já usado no projeto, cobre todos os entes com balanço padronizado |
| TCEs (tribunais de contas estaduais) | 27, cada um com seu portal |
| Querido Diário | melhor via para ato municipal |
| `civic_framework/adapters/florianopolis.py` | o projeto já tem o padrão de adaptador municipal — é por onde escalar |

---

## O que esta lista não cobre

- **Dado anterior à internet.** TSE começa em 1994, voto nominal da Câmara em
  2001, DataJud em 2020. Não há via aberta para antes disso.
- **Deliberação simbólica.** Boa parte das votações não registra posição
  individual, por desenho do regimento — não é lacuna de coleta.
- **CPF.** Mascarado em todo dado público. Cruzamento de pessoa será sempre
  por nome, sempre candidato, sempre com ressalva.
- **A maioria dos 5.570 municípios.** Sem portal, sem API, sem padrão.

---

## Regra ao usar esta página

Sondar de novo antes de escrever coletor. Quatro URLs desta lista deram
`404`/`000` hoje em fontes que **existem** — portal migrou, caminho mudou,
servidor caiu. Endpoint documentado e endpoint que responde são coisas
diferentes, e essa diferença já custou caro neste projeto.

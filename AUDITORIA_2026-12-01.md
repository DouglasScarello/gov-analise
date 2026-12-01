# Auditoria de código — gov-analise

**Data:** 2026-12-01 · **Commit:** `9df2b3a` · **Escopo:** 14.297 linhas (9.755 Python em 95 arquivos + 4.542 do frontend Next.js)

Leitura linha a linha procurando duas coisas distintas:

1. **Alucinação de IA** — código que *parece* fazer algo e não faz. Assinaturas conhecidas: função com `pass` fingindo trabalhar, valor fixo disfarçado de cálculo, texto placeholder no lugar de conteúdo.
2. **Apodrecimento** — código que estava certo e o mundo mudou. Num projeto que consome 11 APIs de governo, esse é o risco dominante.

---

## Resumo

Este repositório **não tem o padrão de fachada** que apareceu em outros projetos da mesma época. Varredura por assinatura de alucinação voltou limpa: zero texto placeholder, zero retorno fixo disfarçado de cálculo, zero stub. O ETL, a API e os coletores são código real e coerente.

Os 12 achados abaixo são de outra natureza: **viés de medição, chave de cruzamento frouxa e falta de procedência do dado**. Nenhum é "a IA inventou"; vários são "a decisão está errada e ninguém mediu".

| | |
|---|---|
| Alto | 1 |
| Médio | 5 |
| Baixo | 3 |
| Informativo | 3 |

## Situação em 2026-12-01 (fim do dia)

| # | Achado | Estado |
|---|---|---|
| 1 | Sanção/contrato por substring de nome | ✅ **corrigido** — eram 4 ocorrências, não 1 |
| 2 | Sentimento constante sem chave de API | ✅ corrigido |
| 3 | Faixas de interpretação inglesas | ✅ corrigido — **e o achado original estava errado**, ver nota |
| 4 | Contador de sílabas enviesado | ✅ corrigido — erro medido caiu de +6 para −1 |
| 5 | Slug sem unicidade | ✅ corrigido |
| 6 | Warehouse sem procedência | ✅ corrigido — colunas `_coletado_em`, `_snapshot_arquivo`, `_gravado_em` |
| 7 | `_ultimo_arquivo` pegava `_meta.json` | ✅ corrigido |
| 8 | `nivel` inválido virava 500 | ✅ corrigido — agora 422 |
| 9 | `except:` nu | ✅ corrigido |
| 10 | IBGE inacessível | ✅ **resolvido** — era endpoint `/localidades`, não a rede; código já estava certo |
| 11 | Comentário desatualizado | ✅ corrigido |
| 12 | `Google Gemini.pdf` versionado | ✅ destrackeado |

**Achados novos, surgidos durante a correção:**

- O achado #1 tinha **4 ocorrências**, não 1: três de sanção (`cargos.py`, `pessoas.py`, `municipais.py`) e uma de **contrato público** em `pessoas.py` que a leitura não pegou. Esta última é pior: afirma que um político é fornecedor do poder público.
- `google-generativeai` emite aviso de que **todo o suporte acabou**; o caminho atual é `google-genai`.
- `grpcio 1.78.1`, puxado por essa mesma cadeia, está **yanked** no PyPI.
- `package-lock.json` do `web/` está **dessincronizado**: `npm ci` recusa instalar. Quem clona e segue o caminho reproduzível não consegue.
- O projeto não tinha **nenhuma** infraestrutura de teste. Agora tem 23 testes, com fixtures capturadas de API real.

**Evidência em dado real (warehouse montado em 2026-12-01 com 463.935 candidatos do TSE 2024):**

O achado #1 deixou de ser hipotético. Numa amostra de **200 nomes**, o
`ILIKE '%nome%'` antigo produziria **4 atribuições erradas**:

| Nome do político | Sanção que seria atribuída a ele |
|---|---|
| `RAQUEL DA SILVA` | `VALQUIRIA RAQUEL DA SILVA CARVALHO` |
| `TELMA DA SILVA` | `MARIA TELMA DA SILVA RODRIGUES` |
| `MAGNO DE SOUZA` | `EDINELSON MAGNO DE SOUZA` |
| `JOSE CANDIDO` | `JOSE CANDIDO LACERDA` |

~2% de taxa de erro numa amostra pequena, sobre uma base de 463 mil pessoas.

**E o limite que sobra, medido:** mesmo com igualdade exata de nome
normalizado, **101 candidatos distintos** se chamam `JOSE CARLOS DA SILVA`
(75 se chamam `JOSE CARLOS DOS SANTOS`, 70 `JOAO BATISTA DA SILVA`). Esses
são indistinguíveis sem CPF — é precisamente por isso que o campo virou
`sancoesPossiveis` com `sancoesCriterio`. A correção levou o cruzamento de
*catastroficamente errado* para *honestamente limitado*; ela não o tornou
correto, porque o dado público não permite.

**O que NÃO era bug, e ficou intacto:** `busca.py` e `sancoes.py` usam `ILIKE '%x%'` porque o usuário digitou um fragmento e quer busca parcial; `orgaos.py` casa em `orgaoSancionador`, o órgão que *aplicou* a sanção. `ILIKE` é correto para buscar e errado para vincular.

---

## O que foi verificado e está correto

- **Sem código morto.** `civic_framework/` é a base compartilhada por 8 coletores; `network_analyst`, `tema_miner`, `legis_notifier` e `municipal_tracker` são todos consumidos por `parlamentar_dashboard/app.py`. Todo arquivo tem quem o chame.
- **Sem segredo versionado.** `git grep` por chave/token/senha nos arquivos rastreados: nada. A correção de agosto (token do CMF para variável de ambiente) aguentou.
- **SQL parametrizado corretamente.** O valor do usuário sempre vai para a lista `params` com `?`; o que é interpolado em f-string é só estrutura vinda de dicionário fixo no código (`NIVEIS[nivel]["tabela"]`). Não há injeção.
- **Conexão DuckDB `read_only=True` por requisição** (`api/db.py`), sem estado compartilhado entre requisições concorrentes.
- **CORS configurável** por `CORS_ALLOWED_ORIGINS`, com default restrito a `localhost:3000` — não é `["*"]`.
- **Isolamento de falha na coleta.** `etl/refresh.py` roda cada fonte em `try/except` próprio: uma fonte fora do ar não derruba as outras, e o dado anterior é mantido.
- **`etl/clean.py` é defensivo:** toda função checa `df.empty`, usa `errors="coerce"` em conversão de tipo e `drop_duplicates` com chave explícita.

### Sondagem das APIs externas (2026-12-01)

| Fonte | Resultado |
|---|---|
| Câmara dos Deputados | ✅ HTTP 200 |
| Senado Federal | ✅ HTTP 200 |
| Bacen SGS | ✅ HTTP 200 |
| SICONFI / Tesouro | ✅ HTTP 200 |
| TSE (CKAN) | ✅ HTTP 200 |
| Compras.gov.br (PNCP) | ✅ HTTP 200 — testado com os parâmetros exatos do `extractor.py` |
| IBGE | ⚠️ inacessível desta máquina (ver achado #10) |

---

## Achados

### 🔴 #1 — `sancoesVinculadas` casa por substring de nome (ALTO)

**Onde:** `api/routers/cargos.py:248` e `:283`

```python
"SELECT * FROM entidades_sancionadas WHERE sancionadoNome ILIKE ? LIMIT 20",
[f"%{pessoa['nome']}%"]
```

O `%nome%` faz casamento por **substring**, não por nome igual. Consequência concreta: `%ANA SILVA%` casa com **"MARIANA SILVA"**, porque "MARIANA SILVA" contém "ANA SILVA". A API então devolve, no campo `sancoesVinculadas` de Ana Silva, uma sanção que é de Mariana Silva.

O README avisa que o cruzamento é por nome e "pode incluir homônimos" — mas homônimo é nome **idêntico**. Substring é uma classe de erro mais larga, e o aviso não cobre.

Numa ferramenta de transparência pública, atribuir sanção à pessoa errada é o pior erro possível: o dano é a reputação de um terceiro que não pediu para estar ali.

**Correção:** trocar por igualdade em nome normalizado (`nome_normalizado = ?`), que é a chave que o próprio ETL já calcula, e marcar explicitamente na resposta que o vínculo é por nome e não por documento.

---

### 🟠 #2 — Sentimento é uma constante quando não há chave de API (MÉDIO)

**Onde:** `modules/tema_miner/ai_core.py`, `analisar_sentimento_llm`

```python
res = AICore._call_gemini(prompt, cache_key)
if res: return res
# Fallback Local Heurístico
return "Técnico (Análise Local)"
```

Sem `GOOGLE_API_KEY`, `_call_gemini` devolve `None` e a função retorna a string fixa. E `.env` é gitignored — **quem clonar o repositório nunca tem a chave**. Resultado: **todos os deputados recebem exatamente o mesmo "sentimento"**, e o dashboard exibe isso como se fosse análise individual.

O comentário chama de "Fallback Local Heurístico", mas não há heurística nenhuma: é um `return` de constante. É o mesmo padrão de `isAdult = avg < 200` — valor fixo ocupando o lugar de uma medição.

**Correção:** devolver `None`/`"indisponível"` e a interface exibir "análise indisponível (sem chave de API)". Melhor admitir ausência do que fabricar uniformidade.

---

### 🟠 #3 — A fórmula está certa; as faixas de interpretação é que são de outro idioma (MÉDIO)

> **CORRIGIDO EM 2026-12-01, poucas horas depois de escrito.** A versão original
> deste achado afirmava que `248.835 / 1.015 / 84.6` eram a fórmula espanhola
> Fernández-Huerta e que o docstring mentia. **Isso estava errado, e era
> alucinação minha** — afirmei de memória sem verificar. Duas fontes
> independentes confirmam que esses coeficientes **são** a adaptação de Martins
> et al. (1996) para o português brasileiro, feita no ICMC/USP São Carlos. O
> docstring do código está correto. Deixo o erro registrado em vez de apagá-lo,
> porque é o mesmo vício que esta auditoria cataloga nos outros achados.

**Onde:** `modules/tema_miner/ai_core.py`, `calcular_indice_complexidade`

A fórmula está certa:

```python
flesch = 248.835 - (1.015 * asl) - (84.6 * asw)   # ✅ Martins et al. (1996)
```

O problema está na régua logo abaixo dela:

```python
if flesch > 75:   nivel = "Muito Fácil"
elif flesch > 60: nivel = "Fácil"
elif flesch > 50: nivel = "Razoável"
elif flesch > 30: nivel = "Difícil"
else:             nivel = "Muito Difícil (Jurídico)"
```

São **5 faixas com cortes em 75/60/50/30** — a escala do Flesch **original em
inglês**. A adaptação brasileira usa **4 faixas, com cortes em 75/50/25**:

| Índice | Nível | Escolaridade |
|---|---|---|
| 75–100 | Fácil | 1ª a 4ª série |
| 50–75 | Médio | 5ª a 8ª série |
| 25–50 | Difícil | Ensino médio |
| 0–25 | Muito difícil | Ensino superior |

Ou seja: calcula com a fórmula brasileira e interpreta com a régua inglesa. Um
texto de score 28 é rotulado "Difícil" quando pela escala brasileira é "Muito
difícil"; um de 55 vira "Razoável" em vez de "Médio".

**Ressalva de honestidade:** a referência consultada avisa que essas faixas
"ainda não foram conferidas com o texto original de Martins et al. (1996)".
Então a tabela acima é a melhor disponível, não verdade estabelecida — e o
código deve dizer isso.

**Correção:** adotar as 4 faixas, citar a fonte no docstring e registrar a
incerteza sobre os cortes.

---

### 🟠 #4 — Contador de sílabas ignora ditongo, com viés numa direção só (MÉDIO)

**Onde:** `modules/tema_miner/ai_core.py`, `contar_silabas`

```python
return len(re.findall(r'[aeiouáéíóúâêîôûãõ]', palavra))
```

Conta vogais, não sílabas. "pai" tem 3 vogais e 1 sílaba; "saudade" tem 4 vogais e 3 sílabas. O erro **não é aleatório**: ditongo e hiato sempre inflam a contagem, nunca reduzem.

Isso infla o ASW (sílabas por palavra), que entra na fórmula multiplicado por **−84.6**. Ou seja: todo texto é sistematicamente classificado como **mais difícil do que é**. Um viés de direção única é pior que ruído, porque não se cancela na média.

**Correção:** tratar ditongos crescentes/decrescentes, ou declarar a limitação junto do número exibido.

---

### 🟠 #5 — `slug` não tem garantia de unicidade (MÉDIO)

**Onde:** `etl/unify.py`, `unificar_pessoas_politicas`

```python
out["slug"] = out["nome_normalizado"].str.lower().str.replace(" ", "-", regex=False)
```

Dois políticos com o mesmo nome normalizado produzem o **mesmo slug**. A API expõe `GET /pessoas/{slug}`, então em caso de colisão **um dos dois fica inalcançável** — `query_one` devolve o primeiro e o outro simplesmente não existe pela API.

Pior: o `pd.merge(..., how="outer", on="nome_normalizado")` logo acima vira **produto cartesiano** se houver repetição dos dois lados (um deputado e um senador homônimos geram linhas duplicadas).

**Correção:** compor o slug com um desambiguador estável (id da casa) quando houver colisão, e validar unicidade no build do warehouse.

---

### 🟠 #6 — O warehouse não guarda procedência nem frescor do dado (MÉDIO)

**Onde:** `etl/loaders.py` + `etl/build_warehouse.py`

`carregar_recurso_json` registra a origem:

```python
df.attrs["snapshot_arquivo"] = str(arquivo)
df.attrs["coletado_em"] = payload.get("_meta", {}).get("coletado_em")
```

Mas `df.attrs` é metadado de runtime do pandas: **não sobrevive ao `con.register()`**. Nada disso chega ao DuckDB.

Isso se combina mal com um comportamento que, isolado, é bom: quando uma fonte falha, `_gravar_tabela` não sobrescreve a tabela, e o dado anterior é preservado (`refresh.py` até avisa isso no log). O efeito combinado é um warehouse onde dado de hoje e dado de três meses atrás convivem **sem nenhuma coluna que os distinga**.

Para um projeto cujo produto é dado público cruzado, não saber a data do dado é uma lacuna de primeira ordem.

**Correção:** gravar `coletado_em` e `snapshot_arquivo` como colunas em cada tabela `stg_*`, e expor a data na API.

---

### 🟡 #7 — `_ultimo_arquivo` pode devolver o arquivo de metadados (BAIXO)

**Onde:** `etl/loaders.py`

```python
arquivos = sorted(diretorio.glob(f"*.{extensao}"))
return arquivos[-1] if arquivos else None
```

O docstring do módulo diz que o formato Parquet grava `<YYYYMMDD>.parquet` **e** `<YYYYMMDD>_meta.json`. Numa pasta assim, `carregar_recurso_json` ordenaria:

- `20260815.json` — o ponto é `0x2E`
- `20260815_meta.json` — o underscore é `0x5F`

Underscore vem **depois** do ponto na tabela ASCII, então `[-1]` escolhe o `_meta.json` e o loader devolve o metadado no lugar do dado. Hoje não quebra porque recurso Parquet é lido pelo loader de Parquet, mas é uma armadilha armada.

**Correção:** filtrar o glob com um padrão de data (`[0-9]*.json`) ou excluir explicitamente `*_meta.json`.

---

### 🟡 #8 — `nivel` inválido vira erro 500 (BAIXO)

**Onde:** `api/routers/cargos.py`, `_listar_tse`

```python
cfg = NIVEIS[nivel]
```

Acesso direto ao dicionário. Um `nivel` fora de `nacional|estadual|municipal` levanta `KeyError`, que o FastAPI converte em **500 Internal Server Error** — quando o correto seria 422/404. Não é injeção (a chave é consultada num dicionário fixo), é erro de contrato.

`detalhe_politico`, logo abaixo, faz certo: testa `if nivel in NIVEIS`.

**Correção:** tipar o parâmetro como `Literal["nacional","estadual","municipal"]` e deixar o FastAPI validar.

---

### 🟡 #9 — `except:` nu engole sinal de interrupção (BAIXO)

**Onde:** `modules/tema_miner/ai_core.py`, `load_persistent_cache`

```python
except:
    return {}
```

`except` sem classe captura `BaseException`, o que inclui `KeyboardInterrupt` e `SystemExit`. Na prática: Ctrl+C durante a leitura do cache é silenciosamente engolido.

**Correção:** `except (OSError, json.JSONDecodeError)`.

---

### ✅ #10 — RESOLVIDO: é um endpoint do IBGE, não a rede

> **Fechado em 2026-12-01, rodando o coletor com dado real.** A hipótese
> original (abaixo) estava errada: o IBGE **não** está inacessível.

O coletor rodou e trouxe **540 indicadores por UF** e **40 pontos de PIB
nacional**. Só o recurso `estados` falhou, e o próprio código reportou
honestamente: *"Catálogo de estados indisponível no momento"*.

Teste direto, no **mesmo host**:

| Caminho | Resultado |
|---|---|
| `/api/v3/agregados/...` | responde em **0,2 s** |
| `/api/v3/localidades/estados` | **timeout em 25 s** |

Host idêntico, um caminho responde e o outro não — logo não é bloqueio de
rede, não é país, não é User-Agent (testei com o do projeto e com o de
navegador). É o endpoint `/localidades/` do IBGE que está fora do ar.

**O código está correto** e degrada com mensagem clara. Nada a corrigir.

**Lição:** a medição de manhã (curl isolado) produziu a hipótese errada porque
testei só o endpoint quebrado e generalizei para o host. Rodar o coletor
inteiro, que exercita três recursos, mostrou a diferença.

<details>
<summary>Hipótese original, mantida por honestidade</summary>

### ℹ️ #10 — IBGE inacessível desta máquina (INFORMATIVO, não conclusivo)

`servicodados.ibge.gov.br` deu timeout e `www.ibge.gov.br` deu **HTTP 403**. O DNS resolve normalmente (Cloudflare, `104.18.2.213`). Testei com o User-Agent do projeto e com User-Agent de navegador: os dois falham igual, então **não é o User-Agent**.

**Não é possível concluir que o coletor está quebrado.** Daqui não dá para distinguir três hipóteses: o IBGE bloqueia esta rede, o IBGE está fora do ar, ou o código está errado. Falha de medição pode ser culpa do instrumento.

**Próximo passo:** testar de outra rede antes de mexer em `modules/ibge_tracker/`.

</details>

---

### ℹ️ #11 — Comentário desatualizado em `build_warehouse.py` (INFORMATIVO)

```python
# (fonte, recurso, tipo_arquivo, função_de_limpeza) -> nome da tabela staging
FONTES_JSON = [
    ("camara", "deputados", clean.limpar_camara_deputados),
```

O comentário descreve 4 elementos; as tuplas têm 3. `tipo_arquivo` foi removido e o comentário ficou.

---

### ℹ️ #12 — `Google Gemini.pdf` versionado na raiz (INFORMATIVO)

192 KB sem relação com o código, no diretório raiz do repositório.

---

## Como o projeto funciona de verdade

### Fluxo do dado

```
11 APIs oficiais
      │  modules/<fonte>_tracker/{config,extractor,collector}.py
      │  (os 8 principais herdam de civic_framework/)
      ▼
data/raw/<fonte>/<recurso>/<YYYYMMDD>.json|.parquet      ← gitignored
      │  etl/loaders.py      pega o snapshot mais recente por nome de arquivo
      │  etl/clean.py        um limpar_<fonte>_<recurso> por fonte: tipagem,
      │                      achatamento de dict aninhado, drop_duplicates
      │  etl/unify.py        cruza fontes por nome normalizado ou CPF/CNPJ
      │  etl/build_warehouse.py   orquestra e grava
      ▼
data/warehouse/camara_analytics.duckdb
      │
      ├── api/ (FastAPI)              conexão read-only por requisição
      ├── web/ (Next.js 16 + React 19)  busca única e perfil de político
      └── modules/parlamentar_dashboard/ (Streamlit, anterior à API)
```

### Por que a chave de cruzamento é nome e não CPF

Não existe identificador único entre as bases do governo brasileiro. O CPF vem mascarado nas bases públicas do TSE, então `etl/utils.py:normalizar_nome` (maiúsculas, sem acento, espaços colapsados) é a melhor chave disponível — com o custo documentado de homônimo. Onde há CNPJ (contratos, sanções), `somente_digitos` é usado e é mais confiável.

### Por que `CONTRATO_HASH_ID` existe

`contratos_publicos` é união de duas fontes sem chave em comum, então nenhuma linha tem id próprio. `api/db.py` gera um `md5` estável do conteúdo da linha para servir de identificador na página de detalhe. Toda query que devolve contrato precisa incluir a mesma expressão, senão o link de detalhe quebra.

### Por que falha de coleta não apaga tabela

`_gravar_tabela` só executa `CREATE OR REPLACE` quando o DataFrame tem linhas. Fonte fora do ar não zera o histórico — é decisão deliberada, registrada no log do `refresh.py`. O custo dessa escolha está no achado #6.

---

## Ordem de correção sugerida

1. **#1** — é o único com dano a terceiro.
2. **#2, #3, #4** — todos no `ai_core.py`, podem ser um só trabalho; são números apresentados como medição.
3. **#6** — procedência do dado; é o que falta para o warehouse ser confiável.
4. **#5, #7, #8, #9** — robustez, baratos.
5. **#10** — investigar de outra rede antes de tocar em código.
6. **#11, #12** — limpeza.

Nenhum deles impede o projeto de rodar hoje.

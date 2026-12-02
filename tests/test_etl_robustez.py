"""
Regressão dos achados #5, #6 e #7 da AUDITORIA_2026-12-01.md.
"""

import json

import pandas as pd

from etl import unify
from etl.build_warehouse import _gravar_tabela
from etl.loaders import _ultimo_arquivo


# ── #5: slug único ───────────────────────────────────────────────────

def _deputado(id_, nome):
    return {
        "id": id_, "nome": nome, "nome_normalizado": nome.upper(),
        "siglaPartido": "XX", "siglaUf": "SC", "urlFoto": None,
    }


def test_homonimos_nao_compartilham_slug():
    """Dois políticos de mesmo nome não podem gerar a mesma URL.

    `/pessoas/{slug}` usa query_one: com slug repetido, o segundo homônimo
    fica inalcançável pela API — some sem erro, que é o pior modo de falhar.
    """
    deps = pd.DataFrame([_deputado(1, "Joao Silva"), _deputado(2, "Joao Silva")])
    out = unify.unificar_pessoas_politicas(deps, pd.DataFrame())

    assert out["slug"].is_unique, f"Slugs repetidos: {out['slug'].tolist()}"


def test_slug_continua_limpo_quando_nao_ha_colisao():
    """O desempate só entra em caso de colisão — nome único mantém slug legível."""
    deps = pd.DataFrame([_deputado(1, "Joao Silva"), _deputado(2, "Maria Souza")])
    out = unify.unificar_pessoas_politicas(deps, pd.DataFrame())

    assert set(out["slug"]) == {"joao-silva", "maria-souza"}


# ── #6: procedência ──────────────────────────────────────────────────

def test_tabela_carrega_de_onde_e_de_quando_veio(tmp_path):
    """Sem coluna de auditoria, dado de hoje e de 3 meses atrás ficam iguais.

    Isso importa porque quando uma fonte falha a tabela antiga é PRESERVADA
    (decisão deliberada do refresh.py). Sem carimbo, ninguém sabe qual é qual.
    """
    import duckdb

    con = duckdb.connect(str(tmp_path / "t.duckdb"))
    df = pd.DataFrame([{"id": 1, "nome": "X"}])
    procedencia = {"coletado_em": "2026-11-30T10:00:00", "snapshot_arquivo": "/raw/camara/20261130.json"}

    _gravar_tabela(con, "stg_teste", df, procedencia)
    linha = con.execute("SELECT * FROM stg_teste").fetchdf().iloc[0]
    con.close()

    assert linha["_coletado_em"] == "2026-11-30T10:00:00"
    assert linha["_snapshot_arquivo"].endswith("20261130.json")
    assert linha["_gravado_em"], "Falta o carimbo de quando o warehouse foi montado"


# ── #7: glob do snapshot ─────────────────────────────────────────────

def test_loader_ignora_arquivo_de_metadados(tmp_path):
    """'20260815_meta.json' ordena DEPOIS de '20260815.json' ('.'=0x2E < '_'=0x5F).

    Com glob '*.json' e [-1], o loader devolvia o metadado no lugar do dado.
    """
    (tmp_path / "20260815.json").write_text(json.dumps({"dados": [1]}), encoding="utf-8")
    (tmp_path / "20260815_meta.json").write_text(json.dumps({"linhas": 1}), encoding="utf-8")

    escolhido = _ultimo_arquivo(tmp_path, "json")
    assert escolhido is not None
    assert escolhido.name == "20260815.json", f"Pegou {escolhido.name}"


def test_loader_pega_o_snapshot_mais_recente(tmp_path):
    """A correção não pode ter quebrado o comportamento normal."""
    for dia in ("20260101", "20260815", "20260704"):
        (tmp_path / f"{dia}.json").write_text("{}", encoding="utf-8")

    assert _ultimo_arquivo(tmp_path, "json").name == "20260815.json"


# ── 500 em warehouse parcial (achado surgido ao RODAR, não ao ler) ──

def test_tabela_nao_coletada_devolve_vazio_em_vez_de_500(tmp_path, monkeypatch):
    """Coleta parcial é o estado normal de quem clona — não pode dar 500.

    `_gravar_tabela` não cria tabela quando a fonte vem vazia (para não zerar
    histórico se a fonte cair). Numa coleta parcial, metade das tabelas não
    existe e a API estourava 'Catalog Error: Table ... does not exist'.
    """
    import duckdb

    import api.db as db

    banco = tmp_path / "parcial.duckdb"
    con = duckdb.connect(str(banco))
    con.execute("CREATE TABLE pessoas_politicas (slug VARCHAR, nome VARCHAR)")
    con.close()
    monkeypatch.setattr(db, "WAREHOUSE_PATH", banco)

    # entidades_sancionadas é tabela conhecida do ETL, mas não foi coletada
    assert db.query("SELECT * FROM entidades_sancionadas") == []


def test_nome_de_tabela_desconhecido_continua_estourando(tmp_path, monkeypatch):
    """Erro de digitação NÃO pode virar lista vazia.

    Trocar um 500 barulhento por um resultado vazio mentiroso seria pior que
    o bug original: some com o sintoma e mantém a causa.
    """
    import duckdb
    import pytest as _pytest

    import api.db as db

    banco = tmp_path / "parcial.duckdb"
    con = duckdb.connect(str(banco))
    con.execute("CREATE TABLE pessoas_politicas (slug VARCHAR)")
    con.close()
    monkeypatch.setattr(db, "WAREHOUSE_PATH", banco)

    with _pytest.raises(duckdb.CatalogException):
        db.query("SELECT * FROM pessoas_politicaz")  # digitado errado de propósito


# ── schema estável da união de contratos ─────────────────────────────

CONTRATO_COLUNAS = {
    "fonte", "orgaoNome", "orgaoDocumento", "uf", "objeto", "modalidade",
    "valor", "data", "situacao",
    "fornecedorNome", "fornecedorDocumento", "fornecedorNomeNormalizado",
}


def _compras_minimo():
    return pd.DataFrame([{
        "orgaoEntidadeRazaoSocial": "MUNICIPIO X", "orgaoEntidadeCnpjDigitos": "1",
        "unidadeOrgaoUfSigla": "SC", "objetoCompra": "obra", "modalidadeNome": "Pregão",
        "valorTotalHomologado": 10.0, "valorTotalEstimado": 9.0,
        "dataPublicacaoPncp": pd.Timestamp("2026-01-01"), "situacaoCompraNomePncp": "ok",
    }])


def _transparencia_minimo():
    return pd.DataFrame([{
        "orgaoNome": "ORGAO Y", "objeto": "servico", "valorFinalCompra": 20.0,
        "valorInicialCompra": 19.0, "dataAssinatura": pd.Timestamp("2026-02-01"),
        "situacaoContrato": "ativo", "fornecedorNome": "EMPRESA Z",
        "fornecedorDocumentoDigitos": "2",
    }])


def test_schema_de_contratos_nao_depende_de_quais_fontes_foram_coletadas():
    """Os dois ramos da união têm que declarar as MESMAS colunas.

    Com só o compras coletado, contratos_publicos saía sem nenhuma coluna de
    fornecedor, e a query da API estourava 'Binder Error: Referenced column
    "fornecedorNomeNormalizado" not found'. Schema que muda conforme a coleta
    faz uma query funcionar num ambiente e quebrar em outro.
    """
    so_compras = unify.unificar_contratos_publicos(_compras_minimo(), pd.DataFrame())
    so_transp = unify.unificar_contratos_publicos(pd.DataFrame(), _transparencia_minimo())
    ambos = unify.unificar_contratos_publicos(_compras_minimo(), _transparencia_minimo())

    for nome, df in [("só compras", so_compras), ("só transparência", so_transp), ("ambos", ambos)]:
        faltando = CONTRATO_COLUNAS - set(df.columns)
        assert not faltando, f"{nome}: faltam colunas {faltando}"


# ── nomenclatura dos recursos do TSE ─────────────────────────────────

def test_recurso_do_tse_leva_o_ano_no_nome_exceto_o_corrente():
    """Cada ano de eleição precisa de um arquivo próprio.

    `collect_all` gravava SEMPRE em `candidatos`, ignorando o `--ano`: coletar
    2018 sobrescrevia 2024, e as 14 tabelas históricas que o build_warehouse
    espera nunca eram preenchidas.

    A exceção do ano corrente é deliberada e está documentada em
    `nome_recurso`: a API consulta `stg_tse_candidatos` em três pontos de
    municipais.py, e sufixar o ano renomearia a tabela.
    """
    from modules.tse_tracker.collector import nome_recurso
    from modules.tse_tracker.config import ANO_ELEICAO

    assert nome_recurso(ANO_ELEICAO) == "candidatos"
    for ano in (1994, 2002, 2018, 2020):
        assert nome_recurso(ano) == f"candidatos_{ano}", f"ano {ano}"


def test_todo_ano_que_o_warehouse_espera_tem_nome_derivavel():
    """O build_warehouse e o coletor têm que concordar sobre os nomes.

    Se o build espera `candidatos_1994` e o coletor grava outra coisa, a
    tabela sai vazia sem ninguém notar — é o modo de falha mais silencioso
    de um pipeline de dados.
    """
    from etl.build_warehouse import (ANOS_ELEICAO_GERAL,
                                     ANOS_ELEICAO_MUNICIPAL, FONTES_PARQUET)
    from modules.tse_tracker.collector import nome_recurso

    esperados_pelo_build = {recurso for _, recurso, _ in FONTES_PARQUET}
    produzidos = {nome_recurso(a) for a in ANOS_ELEICAO_GERAL + ANOS_ELEICAO_MUNICIPAL}
    produzidos.add("candidatos")

    orfaos = esperados_pelo_build - produzidos
    assert not orfaos, (
        f"O build espera recursos que o coletor nunca produz: {sorted(orfaos)}"
    )


def test_todo_recurso_json_que_o_build_espera_tem_coletor_que_o_produz():
    """Fecha a mesma lacuna do TSE, agora nas fontes JSON.

    Quatro funções de coleta existiam e nunca eram chamadas pelo `collect_all`
    do seu módulo — camara/legislaturas, camara/proposicoes, senado/autorias
    e senado/legislaturas. O build esperava essas tabelas, elas saíam com 0
    registros, e "0" se confunde com "a fonte não tinha dado hoje".

    O teste lê o CÓDIGO dos coletores procurando a chamada de `_salvar_snapshot`
    com cada nome de recurso. Não é perfeito — é estático —, mas pega a falha
    real: função de coleta órfã.
    """
    import inspect
    from pathlib import Path

    from etl.build_warehouse import FONTES_JSON

    # Fontes que dependem de chave de API indisponível neste ambiente, e por
    # isso não têm como ser exercitadas aqui.
    SEM_CHAVE = {"datajud", "transparencia"}

    faltando = []
    for fonte, recurso, _ in FONTES_JSON:
        if fonte in SEM_CHAVE:
            continue
        caminho = Path("modules") / f"{fonte}_tracker" / "collector.py"
        if not caminho.exists():
            faltando.append(f"{fonte}/{recurso} (sem módulo {caminho})")
            continue
        codigo = caminho.read_text(encoding="utf-8")
        # o recurso precisa ser salvo em disco E alcançado pelo collect_all
        corpo_collect_all = codigo.split("def collect_all")[-1].split("\nif __name__")[0]
        salva = f'"{recurso}"' in codigo
        alcancado = recurso in corpo_collect_all or f"collect_{recurso}" in corpo_collect_all
        if not (salva and alcancado):
            faltando.append(f"{fonte}/{recurso}")

    assert not faltando, (
        f"O build espera recursos que nenhum collect_all produz: {faltando}"
    )

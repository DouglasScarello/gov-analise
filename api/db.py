"""
Acesso ao warehouse DuckDB. Cada requisição abre sua própria conexão
somente-leitura (barato no DuckDB — apenas mapeia o arquivo) para não
compartilhar estado entre requisições concorrentes.
"""

import logging
import math
import re
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

log = logging.getLogger(__name__)

WAREHOUSE_PATH = Path(__file__).parent.parent / "data" / "warehouse" / "camara_analytics.duckdb"

# contratos_publicos não tem uma coluna de ID própria (é uma união de duas
# fontes sem chave em comum) — usamos um hash estável do conteúdo da linha
# como identificador para a página de detalhe. Toda query que devolve
# contratos para o frontend precisa incluir essa mesma expressão.
CONTRATO_HASH_ID = (
    "md5(fonte || orgaoNome || COALESCE(orgaoDocumento,'') || COALESCE(uf,'') || "
    "objeto || COALESCE(modalidade,'') || COALESCE(CAST(valor AS VARCHAR),'') || "
    "COALESCE(CAST(data AS VARCHAR),'') || COALESCE(situacao,'') || "
    "COALESCE(fornecedorNome,'') || COALESCE(fornecedorDocumento,'')) AS id"
)


SANCOES_CRITERIO = (
    "Cruzamento por nome completo normalizado (maiúsculas, sem acento). "
    "Não há CPF comparável entre as bases do TSE e do Portal da Transparência "
    "— o CPF vem mascarado no dado público do TSE. Portanto estas sanções são "
    "CANDIDATAS, não vínculos confirmados: homônimos exatos aparecem aqui."
)


def sancoes_candidatas(nome_normalizado: str | None) -> list[dict]:
    """Sanções cujo nome normalizado é IGUAL ao da pessoa.

    Era `sancionadoNome ILIKE '%<nome>%'` em quatro routers — casamento por
    substring, que fazia "ANA SILVA" casar com "MARIANA SILVA" e atribuía a
    sanção de uma à outra (AUDITORIA_2026-12-01.md #1).

    Igualdade em nome normalizado ainda deixa passar homônimo exato, que é
    limite do dado e não do código: não existe identificador comum entre TSE e
    Portal da Transparência. Por isso toda resposta que usa esta função
    precisa devolver `sancoesCriterio` junto, declarando a ressalva.
    """
    if not nome_normalizado:
        return []
    return query(
        "SELECT * FROM entidades_sancionadas WHERE sancionadoNomeNormalizado = ? LIMIT 20",
        [nome_normalizado],
    )


def get_connection() -> duckdb.DuckDBPyConnection:
    if not WAREHOUSE_PATH.exists():
        raise FileNotFoundError(
            f"Warehouse não encontrado em {WAREHOUSE_PATH}. "
            "Rode: poetry run python -m etl.build_warehouse"
        )
    return duckdb.connect(str(WAREHOUSE_PATH), read_only=True)


def _limpar_valor(v: Any) -> Any:
    if isinstance(v, float) and math.isnan(v):
        return None
    if pd.isna(v):
        return None
    if isinstance(v, pd.Timestamp):
        return v.isoformat() if not pd.isna(v) else None
    return v


def _tabelas_do_warehouse() -> set[str]:
    """Nomes que o ETL sabe produzir. Importado tarde para não pagar o custo no boot."""
    from etl.build_warehouse import FONTES_JSON, FONTES_PARQUET

    nomes = {f"stg_{fonte}_{recurso}" for fonte, recurso, _ in FONTES_JSON}
    nomes |= {f"stg_{fonte}_{recurso}" for fonte, recurso, _ in FONTES_PARQUET}
    nomes |= {
        "stg_tse_candidatos_geral", "stg_tse_candidatos_municipal_geral",
        "stg_indicadores_economicos", "pessoas_politicas",
        "entidades_sancionadas", "contratos_publicos", "proposicoes_legislativas",
    }
    return nomes


def _tabela_ausente(erro: Exception) -> str | None:
    """Extrai o nome da tabela de um CatalogException, se for esse o caso."""
    m = re.search(r"Table with name (\w+) does not exist", str(erro))
    return m.group(1) if m else None


def query(sql: str, params: list | None = None) -> list[dict]:
    """Executa uma query e retorna uma lista de dicts, JSON-safe.

    Tabela ausente do warehouse devolve lista vazia em vez de estourar 500 —
    mas SÓ se o nome for um dos que o ETL sabe produzir.

    A distinção importa. `_gravar_tabela` não cria tabela quando a fonte vem
    vazia (decisão deliberada: fonte fora do ar não zera histórico). O efeito
    colateral é que, numa coleta parcial — o estado normal de quem acabou de
    clonar o projeto —, metade das tabelas não existe e a API quebrava com
    'Catalog Error' em vez de responder "sem dado dessa fonte".

    Engolir qualquer CatalogException esconderia erro de digitação em nome de
    tabela, trocando um 500 barulhento por uma lista vazia mentirosa. Por isso
    o nome é conferido contra o catálogo do ETL: desconhecido, relança.
    """
    con = get_connection()
    try:
        df = con.execute(sql, params or []).fetchdf()
    except duckdb.CatalogException as e:
        ausente = _tabela_ausente(e)
        if ausente and ausente in _tabelas_do_warehouse():
            log.warning(
                "[api] tabela '%s' não existe no warehouse — fonte ainda não "
                "coletada. Devolvendo vazio. Rode 'poetry run python -m "
                "etl.build_warehouse' depois de coletar.", ausente
            )
            return []
        raise
    finally:
        con.close()

    registros = df.to_dict(orient="records")
    return [{k: _limpar_valor(v) for k, v in reg.items()} for reg in registros]


def query_one(sql: str, params: list | None = None) -> dict | None:
    registros = query(sql, params)
    return registros[0] if registros else None


def paginar(select: str, from_where: str, order_by: str, params: list, limit: int, offset: int) -> dict:
    """Executa uma listagem paginada, retornando o envelope padrão
    { items, total, limit, offset } usado por todos os endpoints de lista.

    `from_where` é o trecho "FROM tabela [WHERE ...]" compartilhado entre a
    query de itens e a de contagem total (sem LIMIT/OFFSET).
    """
    itens = query(f"SELECT {select} {from_where} {order_by} LIMIT ? OFFSET ?", [*params, limit, offset])
    total_row = query_one(f"SELECT COUNT(*) AS total {from_where}", params)
    total = total_row["total"] if total_row else 0
    return {"items": itens, "total": total, "limit": limit, "offset": offset}


CONTRATOS_CRITERIO = (
    "Cruzamento por nome de fornecedor normalizado, igualdade exata. Não há "
    "CPF/CNPJ comparável entre o cadastro do TSE e o de contratos, então estes "
    "contratos são CANDIDATOS: homônimo exato aparece aqui, e um contrato de "
    "pessoa jurídica com nome parecido NÃO aparece (é o lado seguro do erro)."
)


def contratos_candidatos(nome_normalizado: str | None, hash_id: str) -> list[dict]:
    """Contratos cujo nome de fornecedor normalizado é IGUAL ao da pessoa.

    Era `fornecedorNome ILIKE '%<nome>%'` em pessoas.py — afirmava que um
    político é fornecedor de contrato público com base em substring de nome.
    Mesma classe do achado #1 e consequência pior: a acusação implícita é de
    contratar com o poder público.
    """
    if not nome_normalizado:
        return []
    return query(
        f"SELECT *, {hash_id} FROM contratos_publicos "
        "WHERE fornecedorNomeNormalizado = ? ORDER BY data DESC LIMIT 20",
        [nome_normalizado],
    )

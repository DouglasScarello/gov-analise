"""
Monta um warehouse DuckDB mínimo em disco temporário a partir das fixtures,
passando pelas MESMAS funções de `etl/clean.py` e `etl/unify.py` que o
pipeline de produção usa — não por SQL escrito à mão no teste.

Isso importa: se o teste criasse as tabelas direto, validaria o SQL do teste
e não a transformação real. Passando pelo `clean`/`unify`, uma regressão na
limpeza quebra os testes da API também.
"""

import json
from pathlib import Path

import duckdb
import pandas as pd
import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def carregar_fixture(nome: str) -> pd.DataFrame:
    """Lê uma fixture no mesmo formato dos snapshots de data/raw/."""
    payload = json.loads((FIXTURES / f"{nome}.json").read_text(encoding="utf-8"))
    return pd.DataFrame(payload["dados"])


@pytest.fixture(scope="session")
def warehouse(tmp_path_factory) -> Path:
    """Warehouse de ensaio: fixtures → clean → unify → DuckDB."""
    from etl import clean, unify

    destino = tmp_path_factory.mktemp("warehouse") / "teste.duckdb"
    con = duckdb.connect(str(destino))

    deputados = clean.limpar_camara_deputados(carregar_fixture("camara_deputados"))
    sancoes_brutas = carregar_fixture("transparencia_sancoes")
    sancoes = clean.limpar_transparencia_sancoes(sancoes_brutas)

    # senadores: a fixture real do Senado tem outro envelope; para os testes
    # desta rodada basta a Câmara, então entra vazio.
    pessoas = unify.unificar_pessoas_politicas(deputados, pd.DataFrame())
    entidades = unify.unificar_entidades_sancionadas(sancoes, pd.DataFrame())

    # Uma política chamada ANA SILVA, para exercitar o cruzamento por nome.
    # ANA SILVA é substring de MARIANA SILVA, que está nas sanções.
    extra = pd.DataFrame([{
        "nome_normalizado": "ANA SILVA", "nome": "ANA SILVA",
        "camaraId": 999999, "camaraPartido": "XX", "camaraUf": "SC",
        "camaraFoto": None, "casa": "Câmara", "slug": "ana-silva",
    }])
    pessoas = pd.concat([pessoas, extra], ignore_index=True)

    for nome, df in [("pessoas_politicas", pessoas), ("entidades_sancionadas", entidades)]:
        con.register("tmp_df", df)
        con.execute(f"CREATE OR REPLACE TABLE {nome} AS SELECT * FROM tmp_df")
        con.unregister("tmp_df")

    con.close()
    return destino


@pytest.fixture()
def cliente(warehouse, monkeypatch):
    """TestClient da API apontando para o warehouse de ensaio."""
    from fastapi.testclient import TestClient

    import api.db as db

    monkeypatch.setattr(db, "WAREHOUSE_PATH", warehouse)

    from api.main import app

    return TestClient(app)

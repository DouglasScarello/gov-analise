"""
Coleta dados eleitorais do TSE e persiste em disco local.

Diferente das demais fontes (JSON pequeno), o dataset de candidatos é grande
(~460 mil registros nacionais) — por isso é salvo em Parquet, seguindo o
padrão já usado pelo modules.tracker_gastos, ao invés do snapshot JSON.

Formato: data/raw/tse/<recurso>/<YYYYMMDD>.parquet + _meta.json
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .config import ANO_ELEICAO
from .extractor import get_candidatos

log = logging.getLogger(__name__)

RAW_DATA_ROOT = Path(__file__).parent.parent.parent / "data" / "raw"
BASE_PATH = RAW_DATA_ROOT / "tse"


def _today() -> str:
    return datetime.now(tz=timezone.utc).strftime("%Y%m%d")


def _salvar_snapshot_parquet(recurso: str, registros: list[dict], inicio: datetime) -> Path:
    duracao_ms = int((datetime.now(tz=timezone.utc) - inicio).total_seconds() * 1000)
    destino = BASE_PATH / recurso
    destino.mkdir(parents=True, exist_ok=True)

    arquivo = destino / f"{_today()}.parquet"
    pd.DataFrame(registros).to_parquet(arquivo, index=False)

    meta = {
        "recurso": recurso,
        "fonte": "tse",
        "coletado_em": inicio.isoformat(),
        "duracao_ms": duracao_ms,
        "total_registros": len(registros),
        "versao_schema": "1.0",
        "arquivo": arquivo.name,
    }
    with open(destino / f"{_today()}_meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    log.info(f"[tse] {recurso}: {len(registros)} registros → {arquivo}")
    return arquivo


def nome_recurso(ano: int) -> str:
    """Nome do recurso em disco para um ano de eleição.

    O ano corrente (ANO_ELEICAO) fica SEM sufixo, como `candidatos`, e os
    demais vão como `candidatos_<ano>`. Não é capricho: a API consulta
    `stg_tse_candidatos` em três pontos de `api/routers/municipais.py`
    (listagem, detalhe e municípios), e esse nome vem direto do recurso.
    Sufixar o ano corrente renomearia a tabela e quebraria esses endpoints.

    A convenção já existia implícita no `build_warehouse` — só estava
    escrita num comentário, não no código. Agora é uma função, com teste.
    """
    return "candidatos" if ano == ANO_ELEICAO else f"candidatos_{ano}"


def collect_candidatos(ano: int = ANO_ELEICAO, recurso: str | None = None) -> list[dict]:
    inicio = datetime.now(tz=timezone.utc)
    candidatos = get_candidatos(ano)
    if candidatos:
        _salvar_snapshot_parquet(recurso or nome_recurso(ano), candidatos, inicio)
    return candidatos


def collect_all(ano: int = ANO_ELEICAO) -> dict:
    """Coleta candidatos de um ano de eleição. Retorna {recurso: total}.

    Antes gravava sempre em `candidatos`, independente do `--ano` recebido —
    então coletar 2018 sobrescrevia 2024 e as 14 tabelas históricas que o
    `build_warehouse` espera nunca eram preenchidas.
    """
    candidatos = collect_candidatos(ano)
    return {nome_recurso(ano): len(candidatos)}


if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    parser = argparse.ArgumentParser(description="Coleta dados eleitorais do TSE")
    parser.add_argument("--ano", type=int, default=ANO_ELEICAO, help="Ano da eleição")
    args = parser.parse_args()

    print("\n🗳️  TSE Tracker — Coleta de Dados Eleitorais")
    print("─" * 45)

    resultado = collect_all(ano=args.ano)

    print("\n── Resultado da Coleta ──")
    for recurso, total in resultado.items():
        print(f"  {'✅' if total > 0 else '⚠️ '} {recurso}: {total} registros")
    print(f"\nSalvo em: {BASE_PATH}")

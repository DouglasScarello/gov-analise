"""
Coleta o registro de deputados da Câmara e persiste em disco local, em
snapshots JSON versionados por data — mesmo padrão usado pelo
civic_framework.collector e demais trackers do projeto.

Formato: data/raw/camara/<recurso>/<YYYYMMDD>.json
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from .extractor import (
    get_deputados_atuais,
    get_deputados_por_legislaturas,
    get_proposicoes_todos_deputados,
)

log = logging.getLogger(__name__)

RAW_DATA_ROOT = Path(__file__).parent.parent.parent / "data" / "raw"
BASE_PATH = RAW_DATA_ROOT / "camara"


def _today() -> str:
    return datetime.now(tz=timezone.utc).strftime("%Y%m%d")


def _salvar_snapshot(recurso: str, dados: list[dict], inicio: datetime) -> Path:
    duracao_ms = int((datetime.now(tz=timezone.utc) - inicio).total_seconds() * 1000)
    payload = {
        "_meta": {
            "recurso": recurso,
            "fonte": "camara",
            "coletado_em": inicio.isoformat(),
            "duracao_ms": duracao_ms,
            "total_registros": len(dados),
            "versao_schema": "1.0",
        },
        "dados": dados,
    }

    destino = BASE_PATH / recurso
    destino.mkdir(parents=True, exist_ok=True)
    arquivo = destino / f"{_today()}.json"

    with open(arquivo, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    log.info(f"[camara] {recurso}: {len(dados)} registros → {arquivo}")
    return arquivo


def collect_deputados() -> list[dict]:
    inicio = datetime.now(tz=timezone.utc)
    deputados = get_deputados_atuais()
    if deputados:
        _salvar_snapshot("deputados", deputados, inicio)
    return deputados


def collect_legislaturas() -> list[dict]:
    inicio = datetime.now(tz=timezone.utc)
    registros = get_deputados_por_legislaturas()
    if registros:
        _salvar_snapshot("legislaturas", registros, inicio)
    return registros


def collect_proposicoes(deputados: list[dict]) -> list[dict]:
    inicio = datetime.now(tz=timezone.utc)
    ids = [d["id"] for d in deputados if d.get("id")]
    registros = get_proposicoes_todos_deputados(ids)
    if registros:
        _salvar_snapshot("proposicoes", registros, inicio)
    return registros


def collect_all(incluir_proposicoes: bool = True) -> dict:
    """Coleta os três recursos que o warehouse espera desta fonte.

    `collect_legislaturas` e `collect_proposicoes` existiam e nunca eram
    chamadas aqui — as tabelas `stg_camara_legislaturas` e
    `stg_camara_proposicoes` ficavam permanentemente vazias, sem erro nenhum.
    É o modo de falha mais silencioso de um pipeline: o build avisa "0
    registros" e isso se confunde com "a fonte não tinha dado hoje".

    `incluir_proposicoes` existe porque esse recurso faz uma requisição por
    deputado (513 chamadas) — útil poder pular num refresh rápido.
    """
    resultado = {}

    deputados = collect_deputados()
    resultado["deputados"] = len(deputados)

    resultado["legislaturas"] = len(collect_legislaturas())

    if incluir_proposicoes and deputados:
        resultado["proposicoes"] = len(collect_proposicoes(deputados))

    return resultado


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    print("\n🏛️  Câmara Tracker — Snapshot de Deputados")
    print("─" * 45)

    resultado = collect_all()

    print("\n── Resultado da Coleta ──")
    for recurso, total in resultado.items():
        print(f"  {'✅' if total > 0 else '⚠️ '} {recurso}: {total} registros")
    print(f"\nSalvo em: {BASE_PATH}")

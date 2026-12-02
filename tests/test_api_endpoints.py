"""
Varredura dos 31 endpoints da API.

Até aqui a cobertura da API era indireta: o teste de contrato exercita duas
rotas e o de sanções mais uma. As outras 28 nunca tinham sido chamadas por
teste nenhum.

O que se verifica aqui é o caso que mais acontece na prática e menos recebe
atenção: **warehouse incompleto**. Quem clona o projeto coleta duas ou três
fontes e as demais tabelas não existem. Nessa situação a API tem que
responder 200 com lista vazia — não 500. Era o bug achado rodando a
aplicação em 2026-12-01, e estes testes impedem que volte endpoint por
endpoint.

Não valida conteúdo: valida que a rota responde e que o envelope de
paginação é o mesmo em todas as listagens.
"""

import pytest


def _caminhos_sem_parametro(cliente) -> list[str]:
    """Rotas do OpenAPI que não exigem parâmetro de caminho.

    Lido do `app.openapi()` de propósito: é o contrato público e estável.
    Introspeccionar `app.routes` quebrou quando o FastAPI 0.139 passou a
    guardar routers como `_IncludedRouter` em vez de achatar as rotas.
    """
    spec = cliente.app.openapi()
    return sorted(p for p in spec["paths"] if "{" not in p)


def test_openapi_descreve_todos_os_routers(cliente):
    """Trava sobre a própria varredura: se o spec encolher, os testes abaixo
    passariam a cobrir menos sem ninguém notar."""
    spec = cliente.app.openapi()
    assert len(spec["paths"]) >= 30, (
        f"OpenAPI descreve só {len(spec['paths'])} caminhos — algum router "
        f"deixou de ser registrado?"
    )


def test_toda_rota_sem_parametro_responde(cliente):
    """Nenhuma rota pode dar 500 com warehouse incompleto."""
    falhas = []
    for caminho in _caminhos_sem_parametro(cliente):
        r = cliente.get(caminho)
        if r.status_code >= 500:
            falhas.append(f"{caminho} -> {r.status_code}: {r.text[:120]}")

    assert not falhas, "Rotas com erro de servidor:\n  " + "\n  ".join(falhas)


def test_listagens_usam_o_mesmo_envelope_de_paginacao(cliente):
    """`{items, total, limit, offset}` é o contrato que o frontend espera.

    Uma listagem que devolva lista crua em vez do envelope quebra o cliente
    em tempo de execução, e o TypeScript não pega — foi exatamente assim que
    o rename de campo passou batido hoje.
    """
    divergentes = []
    for caminho in _caminhos_sem_parametro(cliente):
        r = cliente.get(caminho, params={"limit": 1})
        if r.status_code != 200:
            continue
        corpo = r.json()
        if isinstance(corpo, dict) and "items" in corpo:
            faltando = {"items", "total", "limit", "offset"} - set(corpo)
            if faltando:
                divergentes.append(f"{caminho}: falta {sorted(faltando)}")

    assert not divergentes, "Envelope de paginação inconsistente:\n  " + "\n  ".join(divergentes)


@pytest.mark.parametrize(
    "caminho",
    [
        "/pessoas/nao-existe-mesmo",
        "/sancoes/999999999",
        "/contratos/naoexiste",
        "/orgaos/00000",
        "/cargos/politicos/federal/nao-existe-mesmo",
        "/municipais/politicos/999999999",
    ],
)
def test_recurso_inexistente_devolve_404_e_nao_500(cliente, caminho):
    """Id que não existe é situação do usuário, não falha do servidor."""
    r = cliente.get(caminho)
    assert r.status_code != 500, f"{caminho} deu 500: {r.text[:200]}"
    assert r.status_code in (404, 422), f"{caminho} devolveu {r.status_code}"


def test_nivel_invalido_e_erro_de_cliente_nao_do_servidor(cliente):
    """Regressão do achado #8: `NIVEIS[nivel]` direto virava KeyError -> 500."""
    r = cliente.get("/cargos/politicos", params={"nivel": "interplanetario"})
    # 400 e a convencao ja usada pelo projeto para parametro fora do dominio
    # (listar_anos_disponiveis, listar_politicos). O que nao pode e 500.
    assert r.status_code == 400, f"devolveu {r.status_code}: {r.text[:150]}"
    assert "nivel" in r.json().get("detail", "").lower(), "erro sem mensagem util"


def test_limite_de_paginacao_e_respeitado(cliente):
    """`limit` sem teto deixa um cliente pedir a tabela inteira numa chamada."""
    r = cliente.get("/pessoas", params={"limit": 999999})
    assert r.status_code == 422, (
        f"limit=999999 foi aceito ({r.status_code}) — falta teto na paginação"
    )

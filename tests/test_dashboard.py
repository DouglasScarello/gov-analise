"""
Testes do dashboard Streamlit (modules/parlamentar_dashboard).

São 2.778 linhas que até 2026-12-01 não tinham nenhuma cobertura — a maior
superfície descoberta do projeto, e a que trava o `pillow` numa versão
vulnerável, porque sem teste não dá para subir o Streamlit com segurança.

A estratégia segue a testabilidade de cada camada:

- `charts.py`  — funções puras (DataFrame/list → figura Plotly). Testáveis
                 direto. O risco real é dado vazio: num projeto que consome
                 API de governo, "deputado sem despesa nesse ano" é rotina,
                 e um gráfico que estoura com lista vazia derruba a página.
- `data_loader.py` — camada HTTP. Testável com sessão falsa. É onde mora
                 retry, backoff e paginação, que não dá para exercitar à mão.
- `app.py`     — script de UI. Coberto por AppTest (framework oficial do
                 Streamlit), que roda o script sem navegador. Prova o
                 mínimo que ninguém sabia: que o app sobe sem exceção.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from modules.parlamentar_dashboard import charts


# ─────────────────────────────────────────────────────────────────────
# charts.py — resiliência a dado vazio
# ─────────────────────────────────────────────────────────────────────

GRAFICOS_DE_DATAFRAME = [
    "plot_despesas_categoria",
    "plot_votacoes_timeline",
    "plot_discursos_timeline",
    "plot_eventos_presenca",
    "plot_spending_ranking",
]

GRAFICOS_DE_LISTA = [
    "plot_donut_partidos",
    "plot_orgaos_table",
    "plot_frentes_table",
]


@pytest.mark.parametrize("nome", GRAFICOS_DE_DATAFRAME)
def test_grafico_de_dataframe_sobrevive_a_dataframe_vazio(nome):
    """DataFrame vazio é o caso COMUM, não o excepcional.

    Deputado que não lançou despesa no ano, que não discursou, que não tem
    evento registrado — a API devolve lista vazia e o dashboard tem que
    desenhar alguma coisa em vez de estourar.
    """
    fig = getattr(charts, nome)(pd.DataFrame())
    assert fig is not None, f"{nome} devolveu None com DataFrame vazio"
    assert hasattr(fig, "to_dict"), f"{nome} não devolveu uma figura Plotly"


@pytest.mark.parametrize("nome", GRAFICOS_DE_LISTA)
def test_grafico_de_lista_sobrevive_a_lista_vazia(nome):
    fig = getattr(charts, nome)([])
    assert fig is not None, f"{nome} devolveu None com lista vazia"
    assert hasattr(fig, "to_dict")


def test_gauge_aceita_zero_sem_dividir_por_zero():
    """Participação de 0 em 0 é divisão por zero esperando acontecer."""
    fig = charts.plot_gauge_participacao(0, total_esperado=0)
    assert fig is not None


def test_gauge_nao_estoura_quando_passa_do_total():
    """Mais votações que o esperado não pode quebrar a escala."""
    fig = charts.plot_gauge_participacao(500, total_esperado=300)
    assert fig is not None


# ─────────────────────────────────────────────────────────────────────
# charts.py — formatação de moeda
# ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "valor,esperado_contem",
    [
        (1234.56, "1.234,56"),   # separador brasileiro: ponto no milhar, vírgula no decimal
        (0, "0,00"),
        (1000000, "1.000.000,00"),
    ],
)
def test_formata_moeda_no_padrao_brasileiro(valor, esperado_contem):
    saida = charts._fmt_brl(valor)
    assert esperado_contem in saida, f"_fmt_brl({valor}) = {saida!r}"


# ─────────────────────────────────────────────────────────────────────
# data_loader.py — camada HTTP
# ─────────────────────────────────────────────────────────────────────

def _resposta(status=200, payload=None, headers=None):
    r = MagicMock()
    r.status_code = status
    r.headers = headers or {}
    r.json.return_value = payload if payload is not None else {}
    return r


def test_get_devolve_none_em_vez_de_levantar_quando_a_api_cai():
    """Fonte fora do ar não pode derrubar a página inteira."""
    from modules.parlamentar_dashboard import data_loader as dl

    with patch.object(dl.session, "get", side_effect=OSError("rede fora")):
        assert dl._get("https://exemplo/x") is None


def test_get_respeita_retry_after_em_429():
    """A API da Câmara responde 429 com Retry-After; ignorar isso é tomar ban.

    O teste trava DUAS coisas: que o retry acontece, e que o tempo de espera
    sai do header em vez de ser chutado.
    """
    from modules.parlamentar_dashboard import data_loader as dl

    respostas = [
        _resposta(429, headers={"Retry-After": "2"}),
        _resposta(200, {"dados": [{"id": 1}]}),
    ]
    with patch.object(dl.session, "get", side_effect=respostas), \
         patch("time.sleep") as dormir:
        resultado = dl._get("https://exemplo/x")

    assert resultado == {"dados": [{"id": 1}]}
    assert dormir.called, "não esperou antes de retentar"
    assert dormir.call_args[0][0] == 2, "não usou o valor do header Retry-After"


def test_get_desiste_depois_do_limite_de_tentativas():
    """Retry sem limite vira laço infinito com a API fora do ar."""
    from modules.parlamentar_dashboard import data_loader as dl

    sempre_429 = _resposta(429, headers={"Retry-After": "1"})
    with patch.object(dl.session, "get", return_value=sempre_429) as chamada, \
         patch("time.sleep"):
        assert dl._get("https://exemplo/x", _max_retries=3) is None

    assert chamada.call_count == 3, f"tentou {chamada.call_count}x, esperado 3"


def test_paginate_para_quando_a_pagina_vem_vazia():
    from modules.parlamentar_dashboard import data_loader as dl

    paginas = [
        {"dados": [{"id": 1}], "links": [{"rel": "next", "href": "u2"}]},
        {"dados": [], "links": []},
    ]
    with patch.object(dl, "_get", side_effect=paginas), patch("time.sleep"):
        assert dl._paginate("https://exemplo/x", {}) == [{"id": 1}]


def test_paginate_respeita_o_teto_de_paginas():
    """Sem teto, um 'next' que sempre aponta pra frente puxa a API inteira."""
    from modules.parlamentar_dashboard import data_loader as dl

    sempre_tem_mais = {"dados": [{"id": 1}], "links": [{"rel": "next", "href": "u"}]}
    with patch.object(dl, "_get", return_value=sempre_tem_mais) as get, \
         patch("time.sleep"):
        resultado = dl._paginate("https://exemplo/x", {}, max_paginas=5)

    assert get.call_count == 5, f"buscou {get.call_count} páginas, teto era 5"
    assert len(resultado) == 5


# ─────────────────────────────────────────────────────────────────────
# app.py — fumaça com o AppTest oficial do Streamlit
# ─────────────────────────────────────────────────────────────────────

# Caminho ABSOLUTO de propósito. O Streamlit 1.68 mudou como resolve caminho
# relativo no AppTest — antes era contra o diretório de trabalho, agora é
# contra o arquivo que chama `from_file()`, o que transformava
# "modules/..." em "tests/modules/...". Absoluto não depende da semântica.
APP = str(Path(__file__).resolve().parent.parent / "modules" / "parlamentar_dashboard" / "app.py")


def test_app_tem_sintaxe_valida():
    """Checagem separada porque o AppTest NÃO pega erro de sintaxe.

    Descoberto testando o próprio teste: com um `SyntaxError` no arquivo, o
    `AppTest.run()` não levanta nada e `app.exception` fica VAZIO — o teste
    de fumaça passaria com o app impossível de carregar. Com erro em tempo
    de execução ele funciona; com erro de sintaxe, não.

    `compile()` fecha esse buraco.
    """
    fonte = Path(APP).read_text(encoding="utf-8")
    compile(fonte, APP, "exec")  # levanta SyntaxError se houver


def test_app_sobe_sem_excecao():
    """Prova o mínimo que ninguém sabia: que as 1.653 linhas do app rodam.

    `AppTest` executa o script do Streamlit sem navegador. Não valida layout
    nem conteúdo — valida que a página carrega. Num arquivo desse tamanho,
    sem nenhum teste até hoje, um import quebrado ou um erro no topo do
    script passaria despercebido até alguém abrir o dashboard.

    Toda chamada de rede é interceptada: o teste não pode depender da API da
    Câmara estar no ar, senão fica vermelho por motivo alheio ao código —
    e teste que fica vermelho sem culpa do código é teste que se aprende a
    ignorar.
    """
    from streamlit.testing.v1 import AppTest

    from modules.parlamentar_dashboard import data_loader as dl

    with patch.object(dl, "_get", return_value=None), \
         patch.object(dl, "_paginate", return_value=[]):
        app = AppTest.from_file(APP, default_timeout=60)
        app.run()

    assert not app.exception, (
        f"O app levantou exceção ao carregar: {app.exception}"
    )

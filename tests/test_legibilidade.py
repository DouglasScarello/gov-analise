"""
Regressão dos achados #2, #3 e #4 da AUDITORIA_2026-12-01.md.

Os três vivem em modules/tema_miner/ai_core.py e têm o mesmo vício: número
apresentado como medição quando não é.
"""

import pytest

from modules.tema_miner.ai_core import AICore

# ─────────────────────────────────────────────────────────────────────
# Gabarito de sílabas. Contado à mão, separado em dois grupos de
# propósito: sem gabarito eu só trocaria um viés por outro.
#
# O contador antigo fazia len(re.findall(r'[aeiou...]')) — contava VOGAL,
# não sílaba. O erro não é aleatório: ditongo sempre infla, nunca reduz.
# E esse termo entra na fórmula multiplicado por −84,6, então todo texto
# saía classificado como mais difícil do que é. Viés de direção única não
# se cancela na média.
# ─────────────────────────────────────────────────────────────────────

# Casos onde contar vogal DÁ CERTO (hiato: cada vogal é uma sílaba).
# Servem de trava: a correção não pode quebrar o que já funcionava.
HIATOS = [
    ("casa", 2),
    ("poesia", 4),      # po-e-si-a
    ("saída", 3),       # sa-í-da (o acento marca o hiato, a regra enxerga)
]

# Casos que a implementação por regra NÃO acerta, e nós sabemos por quê.
# Estão aqui em vez de fora do gabarito de propósito: apagá-los faria a suíte
# mostrar 100% e esconder o limite. O que se mede aqui é se o erro continua
# pequeno e conhecido, não se ele sumiu.
LIMITES_CONHECIDOS = [
    # "ai" é ditongo em "pai" e hiato em "ra-í-nha". A diferença é onde cai a
    # tônica; sem dicionário de acentuação, regra nenhuma distingue os dois.
    ("rainha", 3, 2),   # (palavra, correto, o que a regra devolve hoje)
]

# Casos onde contar vogal ERRA — são os que o conserto precisa acertar.
DITONGOS = [
    ("pai", 1),         # ditongo decrescente
    ("saudade", 3),     # sau-da-de
    ("água", 2),        # á-gua (u mudo depois de g)
    ("quando", 2),      # quan-do (u mudo depois de q)
    ("nação", 2),       # na-ção
    ("coisa", 2),       # coi-sa
    ("deputado", 4),    # de-pu-ta-do
]


@pytest.mark.parametrize("palavra,esperado", HIATOS + DITONGOS)
def test_contagem_de_silabas(palavra, esperado):
    assert AICore.contar_silabas(palavra) == esperado, (
        f"'{palavra}' deveria ter {esperado} sílaba(s)"
    )


@pytest.mark.parametrize("palavra,correto,regra_devolve", LIMITES_CONHECIDOS)
def test_limites_conhecidos_continuam_os_mesmos(palavra, correto, regra_devolve):
    """Trava sobre o que a regra NÃO acerta, para o limite não crescer calado.

    Se alguém melhorar o contador e '{palavra}' passar a dar o valor certo,
    este teste falha — e o certo é mover a palavra para o gabarito principal,
    não relaxar a trava.
    """
    obtido = AICore.contar_silabas(palavra)
    assert obtido == regra_devolve, (
        f"'{palavra}': a regra mudou de comportamento (era {regra_devolve}, "
        f"virou {obtido}; o correto é {correto}). Se melhorou, promova a "
        f"palavra para DITONGOS/HIATOS."
    )
    assert abs(obtido - correto) <= 1, "Erro conhecido não pode passar de 1 sílaba"


def test_contador_nao_tem_vies_de_uma_direcao_so():
    """O erro residual não pode ser sempre na mesma direção.

    Esse importa mais que qualquer caso isolado. Contador que erra para os
    dois lados produz ruído, que se cancela na média. Contador que erra
    sempre para cima produz viés sistemático: todo texto sai mais difícil do
    que é, porque o termo entra na fórmula multiplicado por −84,6.

    O contador antigo (contagem de vogal) errava SÓ para cima.
    """
    todos = [(p, e) for p, e in HIATOS + DITONGOS]
    todos += [(p, correto) for p, correto, _ in LIMITES_CONHECIDOS]
    erros = [AICore.contar_silabas(p) - esperado for p, esperado in todos]
    nao_nulos = [e for e in erros if e != 0]

    assert not (nao_nulos and all(e > 0 for e in nao_nulos)), (
        f"Todos os erros são para cima — viés sistemático. Erros: {erros}"
    )


# ─────────────────────────────────────────────────────────────────────
# #3 — faixas de interpretação
# ─────────────────────────────────────────────────────────────────────

def test_faixas_seguem_a_escala_brasileira():
    """Martins et al. (1996) usa 4 faixas (75/50/25), não as 5 do inglês.

    A fórmula do projeto já é a brasileira; era a régua de interpretação que
    vinha do Flesch original em inglês (cortes 75/60/50/30).
    """
    assert AICore.nivel_de_legibilidade(90) == "Fácil"
    assert AICore.nivel_de_legibilidade(60) == "Médio"
    assert AICore.nivel_de_legibilidade(55) == "Médio", (
        "55 caía em 'Razoável' pela régua inglesa; na brasileira é Médio"
    )
    assert AICore.nivel_de_legibilidade(35) == "Difícil"
    assert AICore.nivel_de_legibilidade(28) == "Difícil"
    assert AICore.nivel_de_legibilidade(20) == "Muito difícil", (
        "20 caía em 'Difícil' pela régua inglesa; na brasileira é Muito difícil"
    )


def test_indice_devolve_nivel_e_declara_a_fonte():
    r = AICore.calcular_indice_complexidade(
        "O deputado apresentou uma proposta simples. A casa votou hoje."
    )
    assert r["nivel"] in {"Fácil", "Médio", "Difícil", "Muito difícil", "N/A"}
    assert r.get("fonte"), "O resultado precisa citar a adaptação usada"


# ─────────────────────────────────────────────────────────────────────
# #2 — sentimento constante
# ─────────────────────────────────────────────────────────────────────

def test_sem_chave_de_api_nao_inventa_sentimento(monkeypatch):
    """Sem GOOGLE_API_KEY, todo deputado recebia 'Técnico (Análise Local)'.

    Uma constante ocupando o lugar de uma medição — e o .env é gitignored,
    então quem clona o repositório NUNCA tem chave. O dashboard exibia isso
    como se fosse análise individual.
    """
    import modules.tema_miner.ai_core as mod

    monkeypatch.setattr(mod, "GOOGLE_API_KEY", None)
    resultado = AICore.analisar_sentimento_llm.__wrapped__("Discurso qualquer", 123)

    assert resultado is None or "indispon" in str(resultado).lower(), (
        f"Sem chave, deve admitir indisponibilidade — devolveu {resultado!r}"
    )
    assert resultado != "Técnico (Análise Local)", (
        "Constante disfarçada de análise"
    )

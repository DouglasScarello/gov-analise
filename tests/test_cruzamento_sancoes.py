"""
Regressão do achado #1 da AUDITORIA_2026-12-01.md.

O cruzamento político↔sanção usava `sancionadoNome ILIKE '%<nome>%'`, que é
casamento por SUBSTRING. "ANA SILVA" é substring de "MARIANA SILVA", então a
API devolvia, no perfil de Ana, uma sanção que é de Mariana.

Numa ferramenta de transparência isso é o pior erro possível: o dano é a
reputação de um terceiro que não pediu para estar ali.

Estes testes DEVEM FALHAR no código anterior à correção. Teste que passa dos
dois lados não prova conserto nenhum.
"""


def _nomes_das_sancoes(payload) -> list[str]:
    chave = "sancoesVinculadas" if "sancoesVinculadas" in payload else "sancoesPossiveis"
    return [s["sancionadoNome"] for s in payload.get(chave, [])]


def test_nao_atribui_sancao_de_homonimo_parcial(cliente):
    """ANA SILVA não pode receber a sanção de MARIANA SILVA."""
    r = cliente.get("/cargos/politicos/federal/ana-silva")
    assert r.status_code == 200, r.text

    nomes = _nomes_das_sancoes(r.json())
    assert "MARIANA SILVA" not in nomes, (
        "Sanção de MARIANA SILVA foi atribuída a ANA SILVA — casamento por "
        "substring. Deve casar por nome normalizado exato."
    )


def test_ainda_encontra_a_sancao_correta(cliente):
    """A correção não pode ser 'nunca casar nada' — o vínculo certo continua."""
    r = cliente.get("/cargos/politicos/federal/ana-silva")
    assert r.status_code == 200, r.text

    nomes = _nomes_das_sancoes(r.json())
    assert "ANA SILVA" in nomes, (
        "A sanção da própria ANA SILVA sumiu — a correção foi longe demais."
    )


def test_resposta_declara_que_o_vinculo_e_por_nome(cliente):
    """Vínculo por nome, sem documento, não pode ser afirmado sem ressalva.

    Norma de record linkage: em vínculo consequente, apresenta-se candidato
    com grau de confiança, não se afirma o match.
    """
    r = cliente.get("/cargos/politicos/federal/ana-silva")
    assert r.status_code == 200, r.text
    corpo = r.json()

    assert "sancoesVinculadas" not in corpo, (
        "O campo 'sancoesVinculadas' afirma um vínculo que o dado não sustenta. "
        "Renomear para algo que indique possibilidade."
    )
    assert "sancoesPossiveis" in corpo
    assert corpo.get("sancoesCriterio"), (
        "A resposta precisa declarar por qual critério o cruzamento foi feito."
    )

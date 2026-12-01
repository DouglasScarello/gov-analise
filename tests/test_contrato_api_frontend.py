"""
Teste de contrato entre a API (Python) e os tipos do frontend (TypeScript).

POR QUE ESTE ARQUIVO EXISTE
Em 2026-12-01 renomeei campos da resposta da API (`sancoesVinculadas` ->
`sancoesPossiveis`) e o frontend continuou lendo os nomes antigos. Nada
acusou:

- `npm run build` passou, porque o TypeScript confere o CÓDIGO contra a
  interface declarada em `web/src/lib/api.ts` — não contra o que o servidor
  devolve de verdade;
- os 26 testes de Python passaram, porque nenhum olhava o frontend.

O erro só apareceu subindo API + Next e buscando a página no navegador. Ou
seja: as duas suítes estavam verdes com a aplicação quebrada. Este teste
fecha essa fresta — lê os tipos do TypeScript como texto e exige que a
resposta real da API traga os campos obrigatórios declarados lá.

Não substitui teste de ponta a ponta; pega a classe específica de erro que
custou caro: campo renomeado de um lado e não do outro.
"""

import re
from pathlib import Path

import pytest

API_TS = Path(__file__).parent.parent / "web" / "src" / "lib" / "api.ts"


def _campos_do_tipo(nome_tipo: str) -> set[str]:
    """Extrai os campos OBRIGATÓRIOS (sem `?`) de um `export type X = {...}`.

    Parser deliberadamente simples: regex sobre o texto, sem dependência de
    toolchain de TypeScript. Se o formato do arquivo mudar muito, o teste
    falha barulhento em vez de passar vazio — ver test_parser_nao_silencia.
    """
    fonte = API_TS.read_text(encoding="utf-8")
    m = re.search(rf"export type {nome_tipo} = [^{{]*\{{(.*?)^\}};", fonte, re.S | re.M)
    if not m:
        raise AssertionError(f"tipo '{nome_tipo}' não encontrado em {API_TS.name}")

    corpo = re.sub(r"//[^\n]*", "", m.group(1))  # tira comentários de linha
    return {
        campo.group(1)
        for campo in re.finditer(r"^\s{2}(\w+)\s*:", corpo, re.M)
        if not re.search(rf"^\s{{2}}{campo.group(1)}\?\s*:", corpo, re.M)
    }


def test_parser_nao_silencia():
    """Trava sobre o próprio parser: campo zero significaria teste inútil."""
    campos = _campos_do_tipo("PessoaDetalhe")
    assert len(campos) >= 8, f"parser extraiu só {campos} — formato do api.ts mudou?"
    assert "sancoesPossiveis" in campos


def test_pessoa_detalhe_bate_com_o_tipo_do_frontend(cliente):
    """A resposta de /pessoas/{slug} traz todo campo obrigatório de PessoaDetalhe.

    Este é exatamente o teste que teria pego o rename de hoje em segundos,
    em vez de exigir subir dois servidores.
    """
    declarados = _campos_do_tipo("PessoaDetalhe") | _campos_do_tipo("Pessoa")

    r = cliente.get("/pessoas/ana-silva")
    assert r.status_code == 200, r.text
    recebidos = set(r.json().keys())

    faltando = declarados - recebidos
    assert not faltando, (
        f"O frontend declara campos que a API não devolve: {sorted(faltando)}. "
        f"Ou a API foi renomeada sem atualizar web/src/lib/api.ts, ou o "
        f"contrário."
    )


def test_politico_cargo_detalhe_bate_com_o_tipo_do_frontend(cliente):
    declarados = _campos_do_tipo("PoliticoCargoDetalhe")

    r = cliente.get("/cargos/politicos/federal/ana-silva")
    assert r.status_code == 200, r.text
    recebidos = set(r.json().keys())

    faltando = declarados - recebidos
    assert not faltando, f"campos declarados e não devolvidos: {sorted(faltando)}"


@pytest.mark.parametrize("campo", ["sancoesCriterio", "contratosCriterio"])
def test_ressalva_do_cruzamento_chega_ao_frontend(cliente, campo):
    """O critério não é enfeite: é o que impede a UI de afirmar vínculo.

    101 candidatos do TSE 2024 se chamam "JOSE CARLOS DA SILVA". Sem o campo
    de critério na resposta, o frontend não tem como exibir a ressalva.
    """
    r = cliente.get("/pessoas/ana-silva")
    assert r.status_code == 200
    assert r.json().get(campo), f"'{campo}' ausente ou vazio na resposta"
    assert campo in _campos_do_tipo("PessoaDetalhe"), (
        f"API devolve '{campo}' mas o frontend não declara — ninguém vai exibir"
    )


def test_frontend_nao_usa_mais_os_nomes_antigos_onde_foram_renomeados():
    """`sancoesVinculadas` ainda é legítimo em OrgaoDetalhe, e só lá.

    /orgaos casa em `orgaoSancionador` — o órgão que APLICOU a sanção. É
    semântica diferente de "sanções atribuídas a esta pessoa", e por isso
    aquele endpoint nunca foi renomeado.
    """
    paginas = (API_TS.parent.parent / "app").rglob("*.tsx")
    ofensores = []
    for p in paginas:
        if "orgaos" in p.parts:
            continue  # legítimo: consome /orgaos
        texto = p.read_text(encoding="utf-8")
        if "sancoesVinculadas" in texto or "contratosVinculados" in texto:
            ofensores.append(str(p.relative_to(API_TS.parent.parent.parent)))

    assert not ofensores, (
        f"Páginas que não consomem /orgaos ainda usam o nome antigo: {ofensores}"
    )

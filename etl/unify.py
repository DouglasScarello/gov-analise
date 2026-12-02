"""
Tabelas unificadas: cruzam registros de fontes diferentes que representam
a mesma entidade do mundo real (pessoa, empresa, contrato).

O cruzamento usa nome normalizado (câmara/senado) ou documento (CPF/CNPJ,
apenas dígitos) quando disponível — não há um ID único global entre as
fontes do governo brasileiro, então essa é a melhor chave possível hoje.
"""

import pandas as pd

from .utils import normalizar_nome


def _coluna_texto_vazia(ref: pd.DataFrame) -> pd.Series:
    """Coluna toda nula, mas tipada como texto.

    Coluna nula sem tipo é inferida como INTEGER pelo DuckDB, e comparar
    INTEGER com texto estoura ConversionException em tempo de query.
    """
    return pd.Series(pd.NA, index=ref.index, dtype="string")


def unificar_pessoas_politicas(deputados: pd.DataFrame, senadores: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por político (câmara e/ou senado), casando por nome normalizado."""
    dep = pd.DataFrame()
    if not deputados.empty:
        dep = pd.DataFrame({
            "nome_normalizado": deputados["nome_normalizado"],
            "nome": deputados["nome"],
            "camaraId": deputados["id"],
            "camaraPartido": deputados["siglaPartido"],
            "camaraUf": deputados["siglaUf"],
            "camaraFoto": deputados["urlFoto"],
        })

    sen = pd.DataFrame()
    if not senadores.empty:
        sen = pd.DataFrame({
            "nome_normalizado": senadores["nome_normalizado"],
            "nome": senadores["nome"],
            "senadoId": senadores["id"],
            "senadoPartido": senadores["siglaPartido"],
            "senadoUf": senadores["siglaUf"],
            "senadoFoto": senadores["urlFoto"],
        })

    if dep.empty and sen.empty:
        return pd.DataFrame()
    if dep.empty:
        out = sen.copy()
    elif sen.empty:
        out = dep.copy()
    else:
        out = pd.merge(dep, sen, on="nome_normalizado", how="outer", suffixes=("", "_sen"))
        out["nome"] = out["nome"].fillna(out.pop("nome_sen"))

    # Mesma armadilha já corrigida em unificar_contratos_publicos: com só uma
    # das casas coletada, a tabela saía SEM as colunas da outra, e
    # `api/routers/pessoas.py` seleciona senadoId/senadoPartido/senadoUf/
    # senadoFoto por nome — virava 500 em warehouse parcial, que é o estado
    # normal de quem acabou de clonar.
    #
    # O tipo importa tanto quanto a presença: coluna totalmente nula sem tipo
    # é inferida como INTEGER pelo DuckDB, e comparar com texto estoura
    # ConversionException em tempo de query.
    for coluna, tipo in [
        ("camaraId", "Int64"), ("camaraPartido", "string"),
        ("camaraUf", "string"), ("camaraFoto", "string"),
        ("senadoId", "string"), ("senadoPartido", "string"),
        ("senadoUf", "string"), ("senadoFoto", "string"),
    ]:
        if coluna not in out.columns:
            out[coluna] = pd.Series(pd.NA, index=out.index, dtype=tipo)

    out["casa"] = out.apply(
        lambda r: "Câmara e Senado" if pd.notna(r.get("camaraId")) and pd.notna(r.get("senadoId"))
        else ("Câmara" if pd.notna(r.get("camaraId")) else "Senado"),
        axis=1,
    )
    # Slug: dois políticos com o mesmo nome normalizado gerariam a mesma URL, e
    # `/pessoas/{slug}` devolve só a primeira linha — o homônimo ficaria
    # inalcançável pela API, calado. Em caso de colisão, desempata com o id da
    # casa. Ver AUDITORIA_2026-12-01.md #5.
    base = out["nome_normalizado"].str.lower().str.replace(" ", "-", regex=False)
    colisao = base.duplicated(keep=False)
    desempate = (
        out.get("camaraId", pd.Series(index=out.index, dtype="object"))
        .fillna(out.get("senadoId", pd.Series(index=out.index, dtype="object")))
        .astype("object")
    )
    out["slug"] = base.where(
        ~colisao,
        base + "-" + desempate.map(lambda v: "" if pd.isna(v) else str(int(float(v)))),
    )
    return out.reset_index(drop=True)


def unificar_entidades_sancionadas(ceis: pd.DataFrame, cnep: pd.DataFrame) -> pd.DataFrame:
    """União de CEIS + CNEP, cada linha é uma sanção (uma entidade pode aparecer várias vezes)."""
    partes = []
    if not ceis.empty:
        c = ceis.copy()
        c["origemSancao"] = "CEIS"
        partes.append(c)
    if not cnep.empty:
        c = cnep.copy()
        c["origemSancao"] = "CNEP"
        partes.append(c)
    if not partes:
        return pd.DataFrame()
    return pd.concat(partes, ignore_index=True)


def unificar_tse_candidatos_geral(anos: list[pd.DataFrame]) -> pd.DataFrame:
    """Concatena os candidatos de várias eleições gerais (presidente/governador/
    senador/deputado) em uma única tabela, com ANO_ELEICAO como coluna de
    partição — permite filtrar por ano ou olhar o histórico completo."""
    partes = [df for df in anos if not df.empty]
    if not partes:
        return pd.DataFrame()
    return pd.concat(partes, ignore_index=True)


def unificar_contratos_publicos(compras: pd.DataFrame, transparencia: pd.DataFrame) -> pd.DataFrame:
    """União de contratações do Compras.gov.br (PNCP) + contratos do Portal da Transparência,
    com colunas padronizadas para consulta única."""
    partes = []

    if not compras.empty:
        partes.append(pd.DataFrame({
            "fonte": "compras.gov.br",
            "orgaoNome": compras["orgaoEntidadeRazaoSocial"],
            "orgaoDocumento": compras["orgaoEntidadeCnpjDigitos"],
            "uf": compras["unidadeOrgaoUfSigla"],
            "objeto": compras["objetoCompra"],
            "modalidade": compras["modalidadeNome"],
            "valor": compras["valorTotalHomologado"].fillna(compras["valorTotalEstimado"]),
            "data": compras["dataPublicacaoPncp"],
            "situacao": compras["situacaoCompraNomePncp"],
            # O PNCP não traz fornecedor na listagem de contratações, mas as
            # colunas precisam existir: os dois ramos desta união TÊM que
            # declarar o mesmo conjunto. Senão o schema de contratos_publicos
            # muda conforme quais fontes foram coletadas, e uma query que
            # funciona num ambiente estoura "Binder Error: Referenced column
            # not found" em outro. Aconteceu de verdade em 2026-12-01, com só
            # o compras coletado.
            #
            # dtype="string" é obrigatório, não estilo: coluna totalmente nula
            # criada com None puro (ou dtype=object) é inferida pelo DuckDB
            # como INTEGER, e aí comparar com texto dá
            # "Conversion Error: Could not convert string ... to INT32".
            # Medido: None->INTEGER, object->INTEGER, string->VARCHAR.
            "fornecedorNome": _coluna_texto_vazia(compras),
            "fornecedorDocumento": _coluna_texto_vazia(compras),
            "fornecedorNomeNormalizado": _coluna_texto_vazia(compras),
        }))

    if not transparencia.empty:
        partes.append(pd.DataFrame({
            "fonte": "portaldatransparencia.gov.br",
            "orgaoNome": transparencia["orgaoNome"],
            "orgaoDocumento": None,
            "uf": None,
            "objeto": transparencia["objeto"],
            "modalidade": None,
            "valor": transparencia["valorFinalCompra"].fillna(transparencia["valorInicialCompra"]),
            "data": transparencia["dataAssinatura"],
            "situacao": transparencia["situacaoContrato"],
            "fornecedorNome": transparencia["fornecedorNome"],
            "fornecedorDocumento": transparencia["fornecedorDocumentoDigitos"],
            # Mesma razão da chave em entidades_sancionadas: sem ela, ligar
            # contrato a pessoa vira ILIKE '%nome%' e atribui o contrato de
            # "MARIANA SILVA" a "ANA SILVA". Ver AUDITORIA_2026-12-01.md #1.
            "fornecedorNomeNormalizado": transparencia["fornecedorNome"].map(normalizar_nome),
        }))

    if not partes:
        return pd.DataFrame()
    return pd.concat(partes, ignore_index=True)


def unificar_proposicoes(camara: pd.DataFrame, senado: pd.DataFrame) -> pd.DataFrame:
    """União das proposições de autoria da Câmara + matérias de autoria do
    Senado — já saem do `clean` com o mesmo esquema de colunas
    (casa, autorId, tipoSigla, numero, ano, ementa, dataApresentacao, url)."""
    partes = [df for df in (camara, senado) if not df.empty]
    if not partes:
        return pd.DataFrame()
    return pd.concat(partes, ignore_index=True)


def unificar_indicadores_economicos(bacen: pd.DataFrame, ibge_pib: pd.DataFrame) -> pd.DataFrame:
    """União das séries econômicas do Bacen (SGS) com a série de PIB do IBGE (Contas Nacionais).

    Ambas adotam o mesmo schema (data, valor, serie, codigoSgs), usada pelo endpoint /economia/series.
    Bacen séries são indexadas por código SGS; PIB do IBGE tem codigoSgs=None.
    """
    partes = [df for df in (bacen, ibge_pib) if not df.empty]
    if not partes:
        return pd.DataFrame()
    return pd.concat(partes, ignore_index=True)

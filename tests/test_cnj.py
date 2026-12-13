import pytest

from odisseu_jud_mcp.cnj import parse_numero_cnj, validar_numero_cnj

# Números públicos de exemplo da documentação oficial.
TRF1 = "0000832-35.2018.4.01.3202"
TRE_PB = "0600001-04.2025.6.15.0043"


def test_parse_com_e_sem_mascara():
    assert parse_numero_cnj(TRF1).digitos == "00008323520184013202"
    assert parse_numero_cnj("00008323520184013202").formatado == TRF1


def test_digito_verificador():
    assert parse_numero_cnj(TRF1).digito_verificador_valido
    assert parse_numero_cnj(TRE_PB).digito_verificador_valido
    assert not parse_numero_cnj("0000832-36.2018.4.01.3202") \
        .digito_verificador_valido


@pytest.mark.parametrize("numero,alias", [
    (TRF1, "trf1"),
    (TRE_PB, "tre-pb"),
    ("0000001-74.2026.8.26.0001", "tjsp"),
])
def test_alias_derivado_do_numero(numero, alias):
    assert parse_numero_cnj(numero).alias_datajud == alias


def test_numero_invalido():
    with pytest.raises(ValueError):
        parse_numero_cnj("123")
    resultado = validar_numero_cnj("123")
    assert resultado["valido"] is False
    assert "20 dígitos" in resultado["erro"]


def test_validar_retorna_resumo():
    resultado = validar_numero_cnj(TRF1)
    assert resultado["valido"] is True
    assert resultado["alias_datajud"] == "trf1"
    assert resultado["ano"] == 2018


def test_explicar_numero_revela_ano_ramo_e_tribunal():
    from odisseu_jud_mcp.cnj import explicar_numero_cnj

    resultado = explicar_numero_cnj(TRF1)
    assert resultado["valido"] is True
    assert resultado["ano_ajuizamento"] == 2018
    assert resultado["ramo_justica"] == "Justiça Federal"
    assert "TRF1" in resultado["tribunal"]
    assert resultado["codigo_unidade_origem"] == "3202"
    assert len(resultado["segmentos"]) == 6
    assert "partes e advogados" in resultado["nao_revela"]


def test_explicar_justica_estadual_e_eleitoral():
    from odisseu_jud_mcp.cnj import explicar_numero_cnj

    estadual = explicar_numero_cnj("0000001-74.2026.8.26.0001")
    assert estadual["ramo_justica"] == "Justiça Estadual"
    assert "São Paulo" in estadual["tribunal"]

    eleitoral = explicar_numero_cnj(TRE_PB)
    assert eleitoral["ramo_justica"] == "Justiça Eleitoral"
    assert "Paraíba" in eleitoral["tribunal"]

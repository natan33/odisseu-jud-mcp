import json

from odisseu_jud_mcp.analise import linha_do_tempo
from odisseu_jud_mcp.djen import DjenClient

NUMERO = "0000832-35.2018.4.01.3202"

RESPOSTA = {
    "items": [{
        "id": 123,
        "dataDisponibilizacao": "2024-07-04",
        "tipoComunicacao": "Intimação",
        "siglaTribunal": "TRF1",
        "nomeOrgao": "1ª Vara Federal",
        "nomeClasse": "Procedimento Comum Cível",
        "numeroProcesso": "00008323520184013202",
        "texto": "Ficam as partes intimadas...",
        "link": "https://comunica.pje.jus.br/exemplo",
        "destinatarios": [{"nome": "Parte Exemplo"}],
        "destinatarioAdvogados": [{"nome": "Advogado Exemplo"}],
    }]
}


def transporte(status=200, payload=None, texto=None):
    chamadas = []

    def _t(url, headers, body, timeout):
        chamadas.append(url)
        return status, texto if texto is not None else json.dumps(
            payload if payload is not None else RESPOSTA)

    _t.chamadas = chamadas
    return _t


def test_publicacoes_normalizadas():
    t = transporte()
    resultado = DjenClient(transporte=t).consultar_publicacoes(NUMERO)
    assert resultado["ok"] is True
    assert "numeroProcesso=00008323520184013202" in t.chamadas[0]
    pub = resultado["publicacoes"][0]
    assert pub["tipo_comunicacao"] == "Intimação"
    assert pub["tribunal"] == "TRF1"
    assert pub["destinatarios"][0]["nome"] == "Parte Exemplo"


def test_formatos_alternativos():
    for payload in (RESPOSTA["items"], {"itens": RESPOSTA["items"]},
                    {"comunicacoes": RESPOSTA["items"]}):
        resultado = DjenClient(transporte=transporte(payload=payload)) \
            .consultar_publicacoes(NUMERO)
        assert resultado["total_publicacoes"] == 1


def test_403_geografico_explicado():
    resultado = DjenClient(transporte=transporte(
        status=403, texto="blocked")).consultar_publicacoes(NUMERO)
    assert resultado["ok"] is False
    assert "fora do Brasil" in resultado["erro"]
    assert "não" in resultado["erro"]  # não significa ausência


def test_linha_do_tempo_unifica_e_avisa_falha():
    datajud = {"ok": True, "numero_formatado": NUMERO, "avisos": [],
               "processos": [{"movimentacoes": [
                   {"nome": "Distribuição", "codigo": 26,
                    "data_hora": "2018-10-29T10:00:00Z"}]}]}
    djen_ok = DjenClient(transporte=transporte()).consultar_publicacoes(NUMERO)
    linha = linha_do_tempo(datajud, djen_ok)
    assert [e["tipo"] for e in linha["eventos"]] == \
        ["movimentacao", "publicacao"]

    djen_falha = DjenClient(transporte=transporte(status=403, texto="x")) \
        .consultar_publicacoes(NUMERO)
    linha = linha_do_tempo(datajud, djen_falha)
    assert linha["total_eventos"] == 1
    assert any("DJEN indisponível" in a for a in linha["avisos"])

from odisseu_jud_mcp.lexml import LexmlClient

XML_GRAVADO = """<?xml version="1.0" encoding="UTF-8"?>
<searchRetrieveResponse xmlns="http://www.loc.gov/zing/srw/">
  <numberOfRecords>42</numberOfRecords>
  <records>
    <record>
      <recordData>
        <dc xmlns:dc="http://purl.org/dc/elements/1.1/">
          <dc:title>Lei nº 8.078, de 11 de setembro de 1990</dc:title>
          <dc:creator>Brasil. Presidência da República</dc:creator>
          <dc:date>1990-09-11</dc:date>
          <dc:type>Legislação</dc:type>
          <dc:description>Código de Defesa do Consumidor.</dc:description>
          <dc:subject>Consumidor</dc:subject>
          <dc:identifier>urn:lex:br:federal:lei:1990-09-11;8078</dc:identifier>
          <dc:identifier>https://www.lexml.gov.br/urn/urn:lex:br:federal:lei:1990-09-11;8078</dc:identifier>
        </dc>
      </recordData>
    </record>
  </records>
</searchRetrieveResponse>
"""


def transporte(status=200, texto=XML_GRAVADO):
    chamadas = []

    def _t(url, headers, body, timeout):
        chamadas.append(url)
        return status, texto

    _t.chamadas = chamadas
    return _t


def test_pesquisa_parseia_xml():
    t = transporte()
    resultado = LexmlClient(transporte=t).pesquisar(
        "código de defesa do consumidor", limite=5)
    assert resultado["ok"] is True
    assert resultado["total_registros"] == 42
    item = resultado["resultados"][0]
    assert "8.078" in item["titulo"]
    assert item["urn"].startswith("urn:lex:")
    assert item["link"].startswith("https://www.lexml.gov.br/")
    assert "maximumRecords=5" in t.chamadas[0]


def test_limite_e_erros():
    cliente = LexmlClient(transporte=transporte())
    assert cliente.pesquisar("")["ok"] is False
    assert LexmlClient(transporte=transporte(status=500, texto="erro")) \
        .pesquisar("lei")["ok"] is False
    assert LexmlClient(transporte=transporte(texto="<xml quebrado")) \
        .pesquisar("lei")["ok"] is False


def test_pagina_de_verificacao_de_seguranca_e_explicada():
    cliente = LexmlClient(transporte=lambda *a: (
        200, "<html><title>Verificação de segurança — Senado Federal"
             "</title></html>"))
    resultado = cliente.pesquisar("consumidor")
    assert resultado["ok"] is False
    assert "verificação de segurança" in resultado["erro"]
    assert "não significa que não haja resultados" in resultado["erro"]

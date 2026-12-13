import json

from odisseu_jud_mcp.analise import consultar_lote, gerar_relatorio, links_oficiais
from odisseu_jud_mcp.client import DataJudClient
from test_analise import CONSULTA
from test_client import transporte_falso

NUMERO = "0000832-35.2018.4.01.3202"


def test_cache_evita_segunda_chamada():
    transporte = transporte_falso()
    cliente = DataJudClient(api_key="x", transporte=transporte)
    primeira = cliente.consultar_processo(NUMERO)
    segunda = cliente.consultar_processo(NUMERO)
    assert primeira["cache"] is False
    assert segunda["cache"] is True
    assert len(transporte.chamadas) == 1


def test_cache_desligado():
    transporte = transporte_falso()
    cliente = DataJudClient(api_key="x", transporte=transporte,
                            cache_ttl_s=0)
    cliente.consultar_processo(NUMERO)
    cliente.consultar_processo(NUMERO)
    assert len(transporte.chamadas) == 2


def test_lote_limite_e_erro_isolado():
    cliente = DataJudClient(api_key="x", transporte=transporte_falso())
    lote = consultar_lote(cliente, [NUMERO, "123"], intervalo_s=0)
    assert lote["ok"] is True
    assert lote["total"] == 2
    assert any(r["ok"] is False for r in lote["resultados"])
    grande = consultar_lote(cliente, [NUMERO] * 11, intervalo_s=0)
    assert grande["ok"] is False


def test_relatorio_markdown():
    relatorio = gerar_relatorio(CONSULTA)
    assert relatorio["ok"] is True
    assert "# Processo 0000832-35.2018.4.01.3202" in relatorio["markdown"]
    assert "Últimas movimentações" in relatorio["markdown"]


def test_links_oficiais_sem_inventar():
    links = links_oficiais(NUMERO)
    urls = [link["url"] for link in links["links"]]
    assert "https://comunica.pje.jus.br/" in urls
    assert links["alias_datajud"] == "trf1"
    assert all("tjba" not in url for url in urls)
    assert json.dumps(links)  # serializável

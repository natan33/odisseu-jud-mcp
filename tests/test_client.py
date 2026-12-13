import json
from datetime import datetime, timezone

from odisseu_jud_mcp.client import DataJudClient, normalizar_data, resumir_andamento

RESPOSTA_GRAVADA = {
    "hits": {
        "total": {"value": 1},
        "hits": [{
            "_source": {
                "numeroProcesso": "00008323520184013202",
                "tribunal": "TRF1",
                "grau": "G1",
                "classe": {"codigo": 7, "nome": "Procedimento Comum Cível"},
                "assuntos": [],
                "orgaoJulgador": {"codigo": 1, "nome": "1ª Vara Federal"},
                "dataAjuizamento": "20181029000000",
                "dataHoraUltimaAtualizacao": "2026-06-08T00:00:00.000Z",
                "nivelSigilo": 0,
                "movimentos": [
                    {"codigo": 26, "nome": "Distribuição",
                     "dataHora": "2018-10-29T10:00:00.000Z"},
                    {"codigo": 11010, "nome": "Ato ordinatório",
                     "dataHora": "2024-07-03T10:00:00.000Z"},
                ],
            }
        }],
    }
}


def transporte_falso(status=200, payload=None):
    chamadas = []

    def transporte(url, headers, body, timeout):
        chamadas.append({"url": url, "headers": headers, "body": body})
        return status, json.dumps(payload if payload is not None
                                  else RESPOSTA_GRAVADA)

    transporte.chamadas = chamadas
    return transporte


def test_consulta_normaliza_e_ordena():
    transporte = transporte_falso()
    cliente = DataJudClient(api_key="chave-de-teste", transporte=transporte)
    resultado = cliente.consultar_processo("0000832-35.2018.4.01.3202")

    assert resultado["ok"] is True
    assert resultado["alias"] == "trf1"
    assert transporte.chamadas[0]["url"].endswith("/api_publica_trf1/_search")
    assert "chave-de-teste" not in json.dumps(resultado)

    processo = resultado["processos"][0]
    assert processo["data_ajuizamento"] == "2018-10-29T00:00:00-03:00"
    assert processo["total_movimentacoes"] == 2
    assert processo["ultima_movimentacao"]["nome"] == "Ato ordinatório"


def test_zero_hits_explica_sem_provar_inexistencia():
    cliente = DataJudClient(
        api_key="x",
        transporte=transporte_falso(payload={"hits": {"total": {"value": 0},
                                                     "hits": []}}))
    resultado = cliente.consultar_processo("0000832-35.2018.4.01.3202")
    assert resultado["ok"] is True
    assert any("não prova inexistência" in aviso
               for aviso in resultado["avisos"])


def test_digito_invalido_nao_chama_api():
    transporte = transporte_falso()
    cliente = DataJudClient(api_key="x", transporte=transporte)
    resultado = cliente.consultar_processo("0000832-36.2018.4.01.3202")
    assert resultado["ok"] is False
    assert transporte.chamadas == []


def test_resumo_deterministico():
    cliente = DataJudClient(api_key="x", transporte=transporte_falso())
    consulta = cliente.consultar_processo("0000832-35.2018.4.01.3202")
    resumo = resumir_andamento(
        consulta, agora=datetime(2024, 7, 13, tzinfo=timezone.utc))
    assert resumo["encontrado"] is True
    assert resumo["classe"] == "Procedimento Comum Cível"
    assert resumo["orgao_julgador"] == "1ª Vara Federal"
    assert resumo["dias_desde_ultima_movimentacao"] == 9


def test_normalizar_data():
    assert normalizar_data("20181029000000") == "2018-10-29T00:00:00-03:00"
    assert normalizar_data(None) is None
    assert normalizar_data("2024-07-03T10:00:00.000Z") == \
        "2024-07-03T10:00:00.000Z"

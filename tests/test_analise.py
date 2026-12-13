from datetime import date, datetime, timezone

from odisseu_jud_mcp.analise import (dias_uteis_entre, estatisticas_processo,
                                 feriados_nacionais, verificar_novidades)
from odisseu_jud_mcp.glossario import explicar_movimentacao

CONSULTA = {
    "ok": True,
    "numero_formatado": "0000832-35.2018.4.01.3202",
    "avisos": [],
    "processos": [{
        "data_ajuizamento": "2018-10-29T00:00:00-03:00",
        "movimentacoes": [
            {"nome": "Distribuição", "data_hora": "2018-10-29T10:00:00Z"},
            {"nome": "Conclusão", "data_hora": "2019-10-29T10:00:00Z"},
            {"nome": "Ato ordinatório", "data_hora": "2024-07-03T10:00:00Z"},
        ],
    }],
}


def test_glossario_categorias_e_relevancia():
    conclusao = explicar_movimentacao("Conclusão")
    assert conclusao["categoria"] == "aguardando juiz"
    intimacao = explicar_movimentacao("Intimação eletrônica")
    assert intimacao["relevancia"] == "alta"
    assert "aconselhamento jurídico" in intimacao["aviso"]
    desconhecida = explicar_movimentacao("Movimento XYZ")
    assert desconhecida["categoria"] == "não classificada"
    assert explicar_movimentacao(None, codigo=26)["ok"] is False


def test_novidades_desde_data():
    resultado = verificar_novidades(CONSULTA, "2024-01-01")
    assert resultado["tem_novidade"] is True
    assert resultado["total_novas"] == 1
    assert verificar_novidades(CONSULTA, "2025-01-01")["tem_novidade"] \
        is False
    assert verificar_novidades(CONSULTA, "data-errada")["ok"] is False


def test_feriados_moveis_e_dias_uteis():
    feriados = feriados_nacionais(2026)
    assert date(2026, 12, 25) in feriados
    assert date(2026, 4, 3) in feriados  # Sexta-feira Santa 2026
    # Sex 2026-12-25 (feriado) -> seg 2026-12-28: 1 dia útil
    assert dias_uteis_entre(date(2026, 12, 24), date(2026, 12, 28)) == 1


def test_estatisticas():
    stats = estatisticas_processo(
        CONSULTA, agora=datetime(2024, 7, 13, tzinfo=timezone.utc))
    assert stats["total_movimentacoes"] == 3
    assert stats["movimentacoes_por_ano"] == {"2018": 1, "2019": 1,
                                              "2024": 1}
    assert stats["maior_periodo_parado"]["de"] == "2019-10-29"
    assert stats["dias_corridos_desde_ultima"] == 9
    assert any("recesso forense" in a for a in stats["avisos"])

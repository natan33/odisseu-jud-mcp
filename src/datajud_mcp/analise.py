"""Análises determinísticas sobre DataJud + DJEN (sem LLM)."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime, timedelta, timezone


def linha_do_tempo(consulta_datajud: dict, consulta_djen: dict) -> dict:
    """Une movimentações (DataJud) e publicações (DJEN) numa cronologia.

    Se uma fonte falhar, devolve a outra com o aviso da falha — nunca
    apresenta uma cronologia parcial como se fosse completa.
    """
    eventos = []
    avisos = []
    if consulta_datajud.get("ok"):
        for processo in consulta_datajud.get("processos") or []:
            for mov in processo.get("movimentacoes") or []:
                eventos.append({
                    "data_hora": mov.get("data_hora"),
                    "tipo": "movimentacao",
                    "fonte": "DataJud",
                    "titulo": mov.get("nome"),
                    "codigo": mov.get("codigo"),
                })
        avisos.extend(consulta_datajud.get("avisos") or [])
    else:
        avisos.append("DataJud indisponível nesta consulta: "
                      + str(consulta_datajud.get("erro")))
    if consulta_djen.get("ok"):
        for pub in consulta_djen.get("publicacoes") or []:
            eventos.append({
                "data_hora": pub.get("data_disponibilizacao"),
                "tipo": "publicacao",
                "fonte": "DJEN",
                "titulo": pub.get("tipo_comunicacao") or "Publicação",
                "id": pub.get("id"),
                "link": pub.get("link"),
            })
        avisos.extend(consulta_djen.get("avisos") or [])
    else:
        avisos.append("DJEN indisponível nesta consulta: "
                      + str(consulta_djen.get("erro")))
    eventos.sort(key=lambda e: str(e["data_hora"]))
    return {
        "ok": bool(eventos) or consulta_datajud.get("ok")
        or consulta_djen.get("ok"),
        "numero_formatado": consulta_datajud.get("numero_formatado")
        or consulta_djen.get("numero_formatado"),
        "total_eventos": len(eventos),
        "eventos": eventos,
        "avisos": avisos,
    }



def _parse_data(valor) -> datetime | None:
    if not valor:
        return None
    texto = str(valor).replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(texto)
    except ValueError:
        try:
            dt = datetime.combine(date.fromisoformat(texto[:10]),
                                  datetime.min.time())
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def verificar_novidades(consulta: dict, desde: str) -> dict:
    """Movimentações posteriores à data informada (ISO)."""
    limite = _parse_data(desde)
    if limite is None:
        return {"ok": False,
                "erro": "Data inválida; use ISO, ex.: 2026-12-01 ou "
                        "2026-12-01T10:00:00-03:00."}
    if not consulta.get("ok"):
        return {"ok": False, "erro": consulta.get("erro")}
    novas = []
    for processo in consulta.get("processos") or []:
        for mov in processo.get("movimentacoes") or []:
            data = _parse_data(mov.get("data_hora"))
            if data and data > limite:
                novas.append(mov)
    novas.sort(key=lambda m: str(m.get("data_hora")))
    return {
        "ok": True,
        "numero_formatado": consulta.get("numero_formatado"),
        "desde": desde,
        "tem_novidade": bool(novas),
        "total_novas": len(novas),
        "movimentacoes_novas": novas,
        "avisos": consulta.get("avisos") or [],
    }


def _pascoa(ano: int) -> date:
    """Domingo de Páscoa pelo algoritmo de Computus (Gregoriano)."""
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return date(ano, mes, dia)


def feriados_nacionais(ano: int) -> set[date]:
    """Feriados nacionais fixos + móveis, calculados localmente.

    Não inclui feriados estaduais/municipais, pontos facultativos
    nem recesso forense; para prazos reais, confira o calendário
    do tribunal. (A BrasilAPI gratuita também lista feriados, mas
    aqui nada depende de rede.)
    """
    pascoa = _pascoa(ano)
    fixos = [(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2),
             (11, 15), (11, 20), (12, 25)]
    feriados = {date(ano, mes, dia) for mes, dia in fixos}
    feriados |= {
        pascoa - timedelta(days=48),  # segunda de Carnaval
        pascoa - timedelta(days=47),  # terça de Carnaval
        pascoa - timedelta(days=2),   # Sexta-feira Santa
        pascoa + timedelta(days=60),  # Corpus Christi
    }
    return feriados


def dias_uteis_entre(inicio: date, fim: date) -> int:
    """Dias úteis (seg–sex, sem feriados nacionais) em (inicio, fim]."""
    if fim <= inicio:
        return 0
    feriados = set()
    for ano in range(inicio.year, fim.year + 1):
        feriados |= feriados_nacionais(ano)
    total, atual = 0, inicio
    while atual < fim:
        atual += timedelta(days=1)
        if atual.weekday() < 5 and atual not in feriados:
            total += 1
    return total


def estatisticas_processo(consulta: dict,
                          agora: datetime | None = None) -> dict:
    """Tempo total, ritmo e maior período parado, só do DataJud."""
    if not consulta.get("ok"):
        return {"ok": False, "erro": consulta.get("erro")}
    processos = consulta.get("processos") or []
    if not processos:
        return {"ok": True, "encontrado": False,
                "avisos": consulta.get("avisos") or []}
    processo = processos[0]
    datas = sorted(d for d in (_parse_data(m.get("data_hora"))
                               for m in processo.get("movimentacoes") or [])
                   if d)
    referencia = agora or datetime.now(timezone.utc)
    por_ano = Counter(str(d.year) for d in datas)
    maior_parado = None
    for anterior, seguinte in zip(datas, datas[1:]):
        dias = (seguinte - anterior).days
        if maior_parado is None or dias > maior_parado["dias"]:
            maior_parado = {
                "dias": dias,
                "de": anterior.date().isoformat(),
                "ate": seguinte.date().isoformat(),
            }
    ultima = datas[-1] if datas else None
    primeira = datas[0] if datas else None
    ajuizamento = _parse_data(processo.get("data_ajuizamento"))
    inicio = ajuizamento or primeira
    return {
        "ok": True,
        "encontrado": True,
        "numero_formatado": consulta.get("numero_formatado"),
        "total_movimentacoes": len(datas),
        "data_ajuizamento": processo.get("data_ajuizamento"),
        "primeira_movimentacao": primeira.date().isoformat()
        if primeira else None,
        "ultima_movimentacao": ultima.date().isoformat() if ultima else None,
        "tempo_total_dias": (referencia - inicio).days if inicio else None,
        "movimentacoes_por_ano": dict(sorted(por_ano.items())),
        "maior_periodo_parado": maior_parado,
        "dias_corridos_desde_ultima": (referencia - ultima).days
        if ultima else None,
        "dias_uteis_desde_ultima_estimativa": dias_uteis_entre(
            ultima.date(), referencia.date()) if ultima else None,
        "avisos": (consulta.get("avisos") or []) + [
            "Dias úteis são estimativa nacional (seg–sex sem feriados "
            "nacionais calculados localmente); não incluem feriados "
            "locais, pontos facultativos nem recesso forense."],
    }

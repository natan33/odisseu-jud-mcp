"""Análises determinísticas sobre DataJud + DJEN (sem LLM)."""

from __future__ import annotations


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

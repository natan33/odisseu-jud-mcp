"""Cliente do DJEN (Diário de Justiça Eletrônico Nacional / PJe Comunica).

API pública, sem autenticação. Traz o que o DataJud não tem: texto da
comunicação, partes e advogados. Limitação conhecida: redes fora do
Brasil recebem HTTP 403 (bloqueio geográfico); isso é explicado na
resposta, nunca convertido em "não há publicação".
"""

from __future__ import annotations

import json
import re
import time
import urllib.parse

from .client import USER_AGENT, Transporte, _transporte_urllib, normalizar_data
from .cnj import NumeroCNJ, parse_numero_cnj

DJEN_BASE = "https://comunicaapi.pje.jus.br/api/v1/comunicacao"


class DjenClient:
    def __init__(self, timeout: float = 60.0,
                 transporte: Transporte | None = None):
        self.timeout = timeout
        self.transporte = transporte or _transporte_urllib

    def consultar_publicacoes(self, numero: str | NumeroCNJ) -> dict:
        if isinstance(numero, str):
            numero = parse_numero_cnj(numero)
        base = {"fonte": "DJEN (PJe Comunica)",
                "numero_formatado": numero.formatado}
        if not numero.digito_verificador_valido:
            return {**base, "ok": False,
                    "erro": "Dígito verificador (módulo 97) não confere."}
        query = urllib.parse.urlencode({"numeroProcesso": numero.digitos})
        url = f"{DJEN_BASE}?{query}"
        headers = {"Accept": "application/json", "User-Agent": USER_AGENT}
        inicio = time.monotonic()
        try:
            status, texto = self.transporte(url, headers, None, self.timeout)
        except Exception as exc:  # rede indisponível etc.
            return {**base, "ok": False, "erro": f"Falha de rede: {exc}"}
        tempo_ms = round((time.monotonic() - inicio) * 1000)
        if status == 403:
            return {**base, "ok": False, "status": status,
                    "tempo_ms": tempo_ms, "erro": (
                        "DJEN retornou HTTP 403. A API pública do PJe "
                        "Comunica bloqueia redes fora do Brasil (bloqueio "
                        "geográfico); rode o servidor de uma rede no "
                        "Brasil para consultar publicações. Isso não "
                        "significa que não há publicações.")}
        if status != 200:
            return {**base, "ok": False, "status": status,
                    "tempo_ms": tempo_ms,
                    "erro": re.sub(r"\s+", " ", texto)[:500]}
        try:
            payload = json.loads(texto)
        except json.JSONDecodeError:
            return {**base, "ok": False, "status": status,
                    "tempo_ms": tempo_ms,
                    "erro": "Resposta do DJEN não é JSON válido."}
        publicacoes = [self._normalizar(item)
                       for item in self._extrair_lista(payload)]
        publicacoes.sort(key=lambda p: str(p["data_disponibilizacao"]))
        avisos = []
        if not publicacoes:
            avisos.append(
                "Nenhuma publicação encontrada no DJEN para este número. "
                "O DJEN só tem o que foi publicado no diário; ausência "
                "não prova que o processo não existe nem que não houve "
                "intimação por outro meio.")
        return {**base, "ok": True, "status": status, "tempo_ms": tempo_ms,
                "total_publicacoes": len(publicacoes),
                "publicacoes": publicacoes, "avisos": avisos}

    @staticmethod
    def _extrair_lista(payload) -> list:
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict):
            for chave in ("items", "itens", "comunicacoes", "resultado",
                          "data"):
                valor = payload.get(chave)
                if isinstance(valor, list):
                    return valor
            if payload.get("id") or payload.get("numeroProcesso"):
                return [payload]
        return []

    @staticmethod
    def _normalizar(item: dict) -> dict:
        if not isinstance(item, dict):
            return {"bruto": item}
        destinatarios = item.get("destinatarios") or item.get("partes") or []
        advogados = item.get("destinatarioAdvogados") or \
            item.get("advogados") or []
        return {
            "id": item.get("id"),
            "data_disponibilizacao": normalizar_data(
                item.get("dataDisponibilizacao")
                or item.get("data_disponibilizacao")
                or item.get("dataPublicacao")),
            "tipo_comunicacao": item.get("tipoComunicacao")
            or item.get("tipo_comunicacao"),
            "tribunal": item.get("siglaTribunal") or item.get("tribunal"),
            "orgao": item.get("nomeOrgao") or item.get("orgao"),
            "classe": item.get("nomeClasse") or item.get("classe"),
            "numero_processo": item.get("numeroProcesso")
            or item.get("numero_processo"),
            "texto": item.get("texto"),
            "link": item.get("link") or item.get("url"),
            "hash": item.get("hash"),
            "destinatarios": destinatarios,
            "advogados": advogados,
        }

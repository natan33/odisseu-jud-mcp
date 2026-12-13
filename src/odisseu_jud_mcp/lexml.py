"""Pesquisa no acervo público do LexML (legislação e jurisprudência).

Interface SRU/XML pública, sem chave. Escopo separado da consulta
processual: aqui é pesquisa jurídica por termo, sempre com link para
a fonte oficial quando o registro traz um.
"""

from __future__ import annotations

import re
import urllib.parse
import xml.etree.ElementTree as ET

from .client import USER_AGENT, Transporte, _transporte_urllib

LEXML_SRU = "https://www.lexml.gov.br/busca/SRU"
LIMITE_MAXIMO = 20


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _texto(elemento) -> str:
    return re.sub(r"\s+", " ", "".join(elemento.itertext())).strip()


class LexmlClient:
    def __init__(self, timeout: float = 60.0,
                 transporte: Transporte | None = None):
        self.timeout = timeout
        self.transporte = transporte or _transporte_urllib

    def pesquisar(self, termo: str, limite: int = 5) -> dict:
        termo = (termo or "").strip()
        if not termo:
            return {"ok": False, "erro": "Informe um termo de pesquisa."}
        limite = max(1, min(limite, LIMITE_MAXIMO))
        query = urllib.parse.urlencode({
            "operation": "searchRetrieve",
            "query": termo,
            "maximumRecords": limite,
        })
        url = f"{LEXML_SRU}?{query}"
        headers = {"Accept": "application/xml", "User-Agent": USER_AGENT}
        try:
            status, texto = self.transporte(url, headers, None, self.timeout)
        except Exception as exc:
            return {"ok": False, "erro": f"Falha de rede: {exc}"}
        if status != 200:
            return {"ok": False, "status": status,
                    "erro": re.sub(r"\s+", " ", texto)[:500]}
        if "verificação de segurança" in texto.lower():
            return {"ok": False, "status": status, "erro": (
                "O LexML respondeu com uma página de verificação de "
                "segurança (proteção contra robôs) em vez do XML da "
                "busca. Tente de outra rede ou consulte direto em "
                "lexml.gov.br; isso não significa que não haja "
                "resultados.")}
        try:
            raiz = ET.fromstring(texto)
        except ET.ParseError:
            return {"ok": False, "status": status,
                    "erro": "Resposta do LexML não é XML válido."}
        resultados = []
        total = None
        for elemento in raiz.iter():
            nome = _local(elemento.tag)
            if nome == "numberofrecords":
                total = _texto(elemento)
            elif nome == "record":
                resultados.append(self._normalizar_registro(elemento))
        return {
            "ok": True,
            "fonte": "LexML (acervo público)",
            "termo": termo,
            "total_registros": int(total) if total and total.isdigit()
            else None,
            "resultados": resultados[:limite],
            "avisos": ["Confira o inteiro teor na fonte oficial antes de "
                       "citar; metadado de busca não substitui o texto "
                       "da norma/decisão."],
        }

    @staticmethod
    def _normalizar_registro(registro) -> dict:
        campos: dict[str, list[str]] = {}
        for elemento in registro.iter():
            nome = _local(elemento.tag)
            if nome in ("title", "creator", "date", "identifier",
                        "description", "type", "subject", "publisher"):
                valor = _texto(elemento)
                if valor:
                    campos.setdefault(nome, []).append(valor)
        identificadores = campos.get("identifier") or []
        link = next((i for i in identificadores
                     if i.startswith("http")), None)
        urn = next((i for i in identificadores
                    if i.startswith("urn:")), None)
        return {
            "titulo": (campos.get("title") or [None])[0],
            "autor_orgao": (campos.get("creator")
                            or campos.get("publisher") or [None])[0],
            "data": (campos.get("date") or [None])[0],
            "tipo": (campos.get("type") or [None])[0],
            "descricao": (campos.get("description") or [None])[0],
            "assuntos": campos.get("subject") or [],
            "urn": urn,
            "link": link,
        }

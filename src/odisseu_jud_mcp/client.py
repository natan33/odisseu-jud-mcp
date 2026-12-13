"""Cliente da API pública do DataJud (CNJ), só com biblioteca padrão.

Cuidados incorporados:
- A chave pública vem de DATAJUD_API_KEY ou da wiki oficial do CNJ e
  nunca aparece na saída.
- Timeout generoso (a latência da API é instável) e no máximo uma
  repetição em erro transitório, respeitando o limite de requisições.
- O resultado deixa explícito o que a fonte não entrega: sem partes,
  advogados ou teor de decisões, e a base pode estar atrasada em
  relação ao site do tribunal.
"""

from __future__ import annotations

import copy
import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Callable

from .cnj import NumeroCNJ, parse_numero_cnj

DATAJUD_BASE = "https://api-publica.datajud.cnj.jus.br"
DATAJUD_WIKI_ACESSO = "https://datajud-wiki.cnj.jus.br/api-publica/acesso/"
USER_AGENT = "odisseu-jud-mcp/0.3.0 (+https://github.com/natan33/odisseu-jud-mcp)"

# (url, headers, body_bytes|None, timeout_s) -> (status, texto)
Transporte = Callable[[str, dict, bytes | None, float], tuple[int, str]]


def _transporte_urllib(url: str, headers: dict, body: bytes | None,
                       timeout: float) -> tuple[int, str]:
    req = urllib.request.Request(url, data=body, headers=headers,
                                 method="POST" if body else "GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")


def normalizar_data(valor) -> str | None:
    """'20181029000000' (horário de Brasília) ou ISO -> ISO; senão, original."""
    if valor is None:
        return None
    texto = str(valor)
    m = re.fullmatch(r"(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})", texto)
    if m:
        ano, mes, dia, hora, minuto, seg = m.groups()
        return f"{ano}-{mes}-{dia}T{hora}:{minuto}:{seg}-03:00"
    return texto


class DataJudClient:
    def __init__(self, api_key: str | None = None, timeout: float = 60.0,
                 transporte: Transporte | None = None,
                 buscar_chave_na_wiki: bool = True,
                 cache_ttl_s: float = 300.0):
        self.api_key = api_key or os.environ.get("DATAJUD_API_KEY")
        self.timeout = timeout
        self.transporte = transporte or _transporte_urllib
        self.buscar_chave_na_wiki = buscar_chave_na_wiki
        self._chave_origem = "ambiente" if self.api_key else None
        self.cache_ttl_s = cache_ttl_s
        self._cache: dict[tuple[str, str], tuple[float, dict]] = {}

    def _obter_chave(self) -> str | None:
        if self.api_key:
            return self.api_key
        if not self.buscar_chave_na_wiki:
            return None
        status, texto = self.transporte(
            DATAJUD_WIKI_ACESSO, {"User-Agent": USER_AGENT}, None,
            self.timeout)
        if status != 200:
            return None
        limpo = re.sub(r"<[^>]+>", " ", texto)
        limpo = limpo.replace("&quot;", '"').replace("&amp;", "&")
        limpo = re.sub(r"\s+", " ", limpo)
        m = re.search(
            r"APIKey atual\s*:\s*Authorization:\s*APIKey\s+([A-Za-z0-9+/=_-]{20,})",
            limpo, re.IGNORECASE)
        if m:
            self.api_key = m.group(1)
            self._chave_origem = "wiki oficial do CNJ"
            return self.api_key
        return None

    def consultar_processo(self, numero: str | NumeroCNJ,
                           alias: str | None = None) -> dict:
        """Capa + movimentações em ordem cronológica, ou erro explicado."""
        if isinstance(numero, str):
            numero = parse_numero_cnj(numero)
        alias = alias or numero.alias_datajud
        base = {"fonte": "DataJud (CNJ)", "alias": alias,
                "numero_formatado": numero.formatado}
        if not numero.digito_verificador_valido:
            return {**base, "ok": False,
                    "erro": "Dígito verificador (módulo 97) não confere."}
        if not alias:
            return {**base, "ok": False, "erro": (
                "Tribunal sem índice conhecido na API pública do DataJud "
                "(ex.: STF/CNJ). Informe o alias manualmente se souber.")}
        chave_cache = (numero.digitos, alias)
        if self.cache_ttl_s > 0:
            guardado = self._cache.get(chave_cache)
            if guardado and time.monotonic() - guardado[0] < self.cache_ttl_s:
                resultado = copy.deepcopy(guardado[1])
                resultado["cache"] = True
                return resultado
        chave = self._obter_chave()
        if not chave:
            return {**base, "ok": False, "erro": (
                "DATAJUD_API_KEY não definida e não foi possível obter a "
                "chave pública na wiki oficial do CNJ.")}
        url = f"{DATAJUD_BASE}/api_publica_{alias}/_search"
        headers = {
            "Authorization": f"APIKey {chave}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        }
        body = json.dumps(
            {"query": {"match": {"numeroProcesso": numero.digitos}}}
        ).encode()
        inicio = time.monotonic()
        status, texto = self.transporte(url, headers, body, self.timeout)
        if status >= 500:  # uma única repetição em erro transitório
            status, texto = self.transporte(url, headers, body, self.timeout)
        tempo_ms = round((time.monotonic() - inicio) * 1000)
        if status != 200:
            return {**base, "ok": False, "status": status,
                    "tempo_ms": tempo_ms,
                    "erro": re.sub(r"\s+", " ", texto)[:500]}
        try:
            payload = json.loads(texto)
        except json.JSONDecodeError:
            return {**base, "ok": False, "status": status,
                    "tempo_ms": tempo_ms,
                    "erro": "Resposta do DataJud não é JSON válido."}
        processos = [self._normalizar_processo(hit.get("_source") or {})
                     for hit in (payload.get("hits") or {}).get("hits") or []]
        avisos = []
        if not processos:
            avisos.append(
                "DataJud não encontrou o processo neste tribunal: pode ser "
                "sigiloso, de outro tribunal/alias ou ainda não carregado "
                "na base nacional. Zero resultados não prova inexistência.")
        avisos.append(
            "A base do DataJud pode estar atrasada em relação ao site do "
            "tribunal; confira a data da última movimentação antes de "
            "concluir o andamento.")
        resultado = {
            **base, "ok": True, "status": status, "tempo_ms": tempo_ms,
            "chave_origem": self._chave_origem,
            "total_hits": ((payload.get("hits") or {}).get("total") or {})
            .get("value", len(processos)),
            "processos": processos,
            "avisos": avisos,
            "cache": False,
        }
        if self.cache_ttl_s > 0:
            self._cache[chave_cache] = (time.monotonic(),
                                        copy.deepcopy(resultado))
        return resultado

    @staticmethod
    def _normalizar_processo(fonte: dict) -> dict:
        movimentacoes = sorted(
            ({
                "codigo": mov.get("codigo"),
                "nome": mov.get("nome"),
                "data_hora": normalizar_data(mov.get("dataHora")),
                "orgao_julgador": mov.get("orgaoJulgador"),
                "complementos_tabelados":
                    mov.get("complementosTabelados") or [],
            } for mov in fonte.get("movimentos") or []),
            key=lambda mov: str(mov["data_hora"]),
        )
        return {
            "numero_processo": fonte.get("numeroProcesso"),
            "tribunal": fonte.get("tribunal"),
            "grau": fonte.get("grau"),
            "classe": fonte.get("classe"),
            "assuntos": fonte.get("assuntos") or [],
            "orgao_julgador": fonte.get("orgaoJulgador"),
            "data_ajuizamento": normalizar_data(fonte.get("dataAjuizamento")),
            "data_hora_ultima_atualizacao_base":
                normalizar_data(fonte.get("dataHoraUltimaAtualizacao")),
            "nivel_sigilo": fonte.get("nivelSigilo"),
            "formato": fonte.get("formato"),
            "sistema": fonte.get("sistema"),
            "total_movimentacoes": len(movimentacoes),
            "ultima_movimentacao":
                movimentacoes[-1] if movimentacoes else None,
            "movimentacoes": movimentacoes,
        }


def resumir_andamento(consulta: dict, agora: datetime | None = None) -> dict:
    """Resumo determinístico (sem LLM) a partir de consultar_processo()."""
    if not consulta.get("ok"):
        return {"ok": False, "erro": consulta.get("erro")}
    processos = consulta.get("processos") or []
    if not processos:
        return {"ok": True, "encontrado": False,
                "avisos": consulta.get("avisos") or []}
    processo = processos[0]
    ultima = processo.get("ultima_movimentacao")
    dias_parado = None
    if ultima and ultima.get("data_hora"):
        try:
            data_ultima = datetime.fromisoformat(ultima["data_hora"])
            referencia = agora or datetime.now(timezone.utc)
            if data_ultima.tzinfo is None:
                data_ultima = data_ultima.replace(tzinfo=timezone.utc)
            dias_parado = max(0, (referencia - data_ultima).days)
        except ValueError:
            dias_parado = None
    orgao = processo.get("orgao_julgador") or {}
    classe = processo.get("classe") or {}
    return {
        "ok": True,
        "encontrado": True,
        "numero_formatado": consulta.get("numero_formatado"),
        "tribunal": processo.get("tribunal"),
        "grau": processo.get("grau"),
        "classe": classe.get("nome") if isinstance(classe, dict) else classe,
        "orgao_julgador": orgao.get("nome") if isinstance(orgao, dict) else orgao,
        "data_ajuizamento": processo.get("data_ajuizamento"),
        "total_movimentacoes": processo.get("total_movimentacoes"),
        "ultima_movimentacao": ultima,
        "dias_desde_ultima_movimentacao": dias_parado,
        "avisos": consulta.get("avisos") or [],
    }

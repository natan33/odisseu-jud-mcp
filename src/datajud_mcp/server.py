"""Servidor MCP (stdio) de consulta processual via DataJud.

Uso: `datajud-mcp` ou `python -m datajud_mcp.server`.
A chave pública do DataJud vem de DATAJUD_API_KEY ou da wiki oficial
do CNJ; ela nunca é devolvida nas respostas das tools.
"""

from __future__ import annotations

try:  # SDK MCP 2.x
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # SDK MCP 1.x
    from mcp.server.fastmcp import FastMCP

from .client import DataJudClient, resumir_andamento
from .cnj import explicar_numero_cnj as _explicar
from .cnj import validar_numero_cnj as _validar

mcp = FastMCP("datajud-mcp")
_client = DataJudClient()


@mcp.tool()
def validar_numero_cnj(numero: str) -> dict:
    """Valida formato e dígito verificador (módulo 97) de um número CNJ.

    Aceita com ou sem máscara. Não chama API nenhuma e informa o alias
    do tribunal no DataJud derivado do próprio número.
    """
    return _validar(numero)


@mcp.tool()
def explicar_numero_cnj(numero: str) -> dict:
    """Decodifica o que o próprio número CNJ já revela, sem chamar API.

    Ano de distribuição, ramo da Justiça, tribunal e código da unidade
    de origem, segmento a segmento — e o que o número não revela
    (partes, classe, vara exata, andamento).
    """
    return _explicar(numero)


@mcp.tool()
def consultar_processo(numero: str, alias: str | None = None) -> dict:
    """Consulta capa e movimentações de um processo público no DataJud.

    O tribunal é derivado do número CNJ; `alias` só é necessário para
    forçar outro índice. A fonte não traz partes, advogados nem teor de
    decisões, e a base pode estar atrasada em relação ao tribunal.
    """
    return _client.consultar_processo(numero, alias=alias)


@mcp.tool()
def ultimas_movimentacoes(numero: str, quantidade: int = 5,
                          alias: str | None = None) -> dict:
    """Devolve só as N movimentações mais recentes do processo."""
    quantidade = max(1, min(quantidade, 50))
    consulta = _client.consultar_processo(numero, alias=alias)
    if not consulta.get("ok") or not consulta.get("processos"):
        return consulta
    processo = consulta["processos"][0]
    return {
        "ok": True,
        "numero_formatado": consulta["numero_formatado"],
        "alias": consulta["alias"],
        "total_movimentacoes": processo["total_movimentacoes"],
        "movimentacoes": processo["movimentacoes"][-quantidade:],
        "avisos": consulta["avisos"],
    }


@mcp.tool()
def resumir_andamento_processo(numero: str, alias: str | None = None) -> dict:
    """Resumo determinístico do andamento: onde está, última movimentação
    e há quantos dias não se move na base do DataJud."""
    return resumir_andamento(_client.consultar_processo(numero, alias=alias))


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()

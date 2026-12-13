"""Servidor MCP (stdio) de consulta processual via DataJud.

Uso: `odisseu-jud-mcp` ou `python -m odisseu_jud_mcp.server`.
A chave pública do DataJud vem de DATAJUD_API_KEY ou da wiki oficial
do CNJ; ela nunca é devolvida nas respostas das tools.
"""

from __future__ import annotations

try:  # SDK MCP 2.x
    from mcp.server.mcpserver import MCPServer as FastMCP
except ImportError:  # SDK MCP 1.x
    from mcp.server.fastmcp import FastMCP

from .analise import consultar_lote as _lote
from .analise import estatisticas_processo as _estatisticas
from .analise import gerar_relatorio as _relatorio
from .analise import links_oficiais as _links
from .analise import linha_do_tempo as _linha_do_tempo
from .analise import verificar_novidades as _novidades
from .client import DataJudClient, resumir_andamento
from .djen import DjenClient
from .glossario import explicar_movimentacao as _explicar_mov
from .lexml import LexmlClient
from .peticoes import analisar_modelo_peticao as _analisar_peticao
from .peticoes import gerar_peticoes_massa as _gerar_peticoes
from .cnj import explicar_numero_cnj as _explicar
from .cnj import validar_numero_cnj as _validar

mcp = FastMCP("odisseu-jud-mcp")
_client = DataJudClient()
_djen = DjenClient()
_lexml = LexmlClient()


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


@mcp.tool()
def consultar_publicacoes(numero: str) -> dict:
    """Publicações/intimações do processo no DJEN (PJe Comunica).

    Fonte pública sem autenticação; traz texto, partes e advogados.
    Redes fora do Brasil recebem HTTP 403 geográfico, explicado na
    resposta. Ausência de publicação não prova inexistência.
    """
    return _djen.consultar_publicacoes(numero)


@mcp.tool()
def linha_do_tempo(numero: str, alias: str | None = None) -> dict:
    """Cronologia unificada: movimentações do DataJud + publicações
    do DJEN, ordenadas. Se uma fonte falhar, devolve a outra com aviso."""
    return _linha_do_tempo(_client.consultar_processo(numero, alias=alias),
                           _djen.consultar_publicacoes(numero))


@mcp.tool()
def explicar_movimentacao(nome: str, codigo: int | None = None) -> dict:
    """Explica uma movimentação em linguagem simples, com categoria
    e relevância. Explicação geral, não é aconselhamento jurídico."""
    return _explicar_mov(nome, codigo)


@mcp.tool()
def verificar_novidades(numero: str, desde: str,
                        alias: str | None = None) -> dict:
    """Movimentações posteriores à data ISO informada (ex.: 2026-12-01).
    Serve para monitoramento: mudou algo desde a última consulta?"""
    return _novidades(_client.consultar_processo(numero, alias=alias), desde)


@mcp.tool()
def estatisticas_processo(numero: str, alias: str | None = None) -> dict:
    """Tempo total, movimentações por ano, maior período parado e dias
    corridos/úteis (estimativa nacional) desde a última movimentação."""
    return _estatisticas(_client.consultar_processo(numero, alias=alias))


@mcp.tool()
def consultar_lote(numeros: list[str]) -> dict:
    """Consulta até 10 processos de uma vez (resumo de cada um),
    espaçando as chamadas e ordenando por quem está parado há mais
    tempo. Erro num número não derruba os demais."""
    return _lote(_client, numeros)


@mcp.tool()
def gerar_relatorio(numero: str, alias: str | None = None) -> dict:
    """Relatório em Markdown: capa, resumo, últimas movimentações e
    avisos, pronto para colar num e-mail ou conversa."""
    return _relatorio(_client.consultar_processo(numero, alias=alias))


@mcp.tool()
def links_oficiais(numero: str) -> dict:
    """Links oficiais verificados (DJEN, DataJud e, quando conhecido,
    consulta pública do tribunal) a partir do número CNJ."""
    return _links(numero)


@mcp.tool()
def pesquisar_lexml(termo: str, limite: int = 5) -> dict:
    """Pesquisa legislação/jurisprudência no acervo público do LexML
    por termo, com link para a fonte oficial quando houver."""
    return _lexml.pesquisar(termo, limite=limite)


@mcp.tool()
def analisar_modelo_peticao(planilha: str, modelo: str) -> dict:
    """Confere planilha (.xlsx/.csv) × modelo Word (.docx) de petição
    sem gerar arquivo: colunas, campos {{campo}} e {{imagem:campo}}
    pedidos pelo modelo, campos faltantes, linhas com vazios e prévia
    da primeira linha. Requer o extra [peticoes]."""
    return _analisar_peticao(planilha, modelo)


@mcp.tool()
def gerar_peticoes_massa(planilha: str, modelo: str, pasta_saida: str,
                         gerar_pdf: bool = True,
                         padrao_nome: str = "peticao-{{linha}}",
                         largura_imagem_cm: float = 12,
                         sobrescrever: bool = False) -> dict:
    """Gera uma petição por linha da planilha a partir do modelo Word,
    convertendo em PDF em lote via LibreOffice headless. Tudo local;
    confira cada petição antes de protocolar. Requer o extra
    [peticoes] e, para PDF, o LibreOffice instalado."""
    return _gerar_peticoes(planilha, modelo, pasta_saida,
                           gerar_pdf=gerar_pdf, padrao_nome=padrao_nome,
                           largura_imagem_cm=largura_imagem_cm,
                           sobrescrever=sobrescrever)


@mcp.prompt()
def resumir_para_leigo(numero: str) -> str:
    """Resume o andamento de um processo em linguagem simples."""
    return (
        f"Consulte o processo {numero} com resumir_andamento_processo e "
        "ultimas_movimentacoes, explique cada movimentação recente com "
        "explicar_movimentacao e resuma em linguagem simples: onde o "
        "processo está, o que aconteceu por último e o que normalmente "
        "vem depois. Avise que a base do DataJud pode estar atrasada e "
        "que isso não é aconselhamento jurídico.")


@mcp.prompt()
def perguntas_para_advogado(numero: str) -> str:
    """Prepara perguntas para levar ao advogado sobre um processo."""
    return (
        f"Consulte o processo {numero} com gerar_relatorio, "
        "estatisticas_processo e consultar_publicacoes. A partir só do "
        "que as fontes mostrarem, monte uma lista de perguntas objetivas "
        "para o advogado: prazos abertos, próxima etapa esperada, "
        "documentos pendentes e o que a última movimentação significa "
        "na prática. Não invente fatos que não estejam nas fontes.")


@mcp.prompt()
def o_que_mudou(numero: str, desde: str) -> str:
    """Explica o que mudou num processo desde uma data."""
    return (
        f"Use verificar_novidades para o processo {numero} desde "
        f"{desde} e consultar_publicacoes para publicações recentes. "
        "Explique o que mudou, em ordem cronológica, separando ato de "
        "secretaria de decisão/prazo/audiência. Se nada mudou na base, "
        "diga isso e lembre que o DataJud pode estar atrasado em "
        "relação ao tribunal.")


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()

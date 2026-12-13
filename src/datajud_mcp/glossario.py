"""Glossário em linguagem simples das movimentações mais comuns.

Match por nome normalizado (sem acento/caixa), sem inventar códigos
TPU. Explicação geral do que o ato costuma significar — não é
aconselhamento jurídico nem substitui o texto da decisão/publicação.
"""

from __future__ import annotations

import unicodedata

AVISO = ("Explicação geral em linguagem simples; não é aconselhamento "
         "jurídico. O significado concreto depende do texto da "
         "decisão/publicação e do contexto do processo.")

# (palavras-chave no nome normalizado, categoria, relevância, explicação)
_ENTRADAS = [
    (("distribuicao", "autuacao"), "início", "média",
     "O processo foi registrado e encaminhado para a vara/órgão que "
     "vai cuidar dele. É o ponto de partida formal."),
    (("conclusao", "conclusos"), "aguardando juiz", "média",
     "Os autos foram enviados ao juiz para análise/decisão. Enquanto "
     "está concluso, normalmente se aguarda um pronunciamento."),
    (("juntada",), "documento", "baixa",
     "Um documento ou petição foi anexado ao processo. Sozinha, não "
     "diz se o pedido foi aceito."),
    (("intimacao", "intimado", "notificacao"), "comunicação", "alta",
     "Alguém foi oficialmente comunicado de um ato do processo. "
     "Intimação costuma abrir prazo para responder — confira a data "
     "e o texto da publicação."),
    (("citacao", "citado"), "comunicação", "alta",
     "O réu foi oficialmente chamado ao processo para se defender. "
     "Costuma marcar o início do prazo de contestação."),
    (("audiencia",), "audiência", "alta",
     "Houve ou foi marcada uma audiência (conciliação, instrução, "
     "julgamento etc.). Confira data, local/link e quem deve comparecer."),
    (("sentenca",), "decisão", "alta",
     "O juiz decidiu o mérito (ou encerrou) naquela instância. "
     "Normalmente cabe recurso dentro de um prazo."),
    (("acordao",), "decisão", "alta",
     "Decisão colegiada de um tribunal (turma/câmara) sobre um recurso."),
    (("decisao", "despacho", "ato ordinatorio"), "decisão", "média",
     "Pronunciamento do juiz ou ato de secretaria que impulsiona o "
     "processo. O conteúdo só aparece no texto da decisão/publicação."),
    (("recurso", "apelacao", "agravo", "embargos"), "recurso", "alta",
     "Uma das partes pediu revisão de uma decisão a uma instância "
     "superior (ou ao próprio juiz, no caso de embargos)."),
    (("transito em julgado", "transitado"), "encerramento", "alta",
     "A decisão se tornou definitiva: não cabe mais recurso. A partir "
     "daí pode começar o cumprimento/execução."),
    (("arquivamento", "arquivado", "baixa"), "encerramento", "alta",
     "O processo foi arquivado/baixado. Pode ser encerramento "
     "definitivo ou provisório, conforme o motivo registrado."),
    (("remessa", "remetidos", "encaminhado"), "movimentação interna",
     "baixa",
     "Os autos foram enviados para outro órgão/setor (outra vara, "
     "tribunal, CEJUSC, Ministério Público etc.)."),
    (("recebidos", "recebimento"), "movimentação interna", "baixa",
     "O órgão registrou o recebimento dos autos vindos de outro setor."),
    (("expedicao", "expedido", "mandado", "oficio", "carta"), "expedição",
     "média",
     "Foi emitido um documento de comunicação/cumprimento (mandado, "
     "ofício, carta de intimação etc.)."),
    (("decurso de prazo", "decorrido o prazo", "prazo"), "prazo", "média",
     "Registro ligado a prazo processual — por exemplo, que o prazo "
     "de uma parte terminou. Confira de quem era o prazo."),
    (("suspensao", "suspenso", "sobrestado", "sobrestamento"),
     "suspensão", "média",
     "O andamento foi pausado por algum motivo (aguardando outra "
     "decisão, acordo, pagamento etc.)."),
    (("acordo", "conciliacao", "mediacao", "cejusc"), "acordo", "alta",
     "Movimentação ligada a tentativa ou realização de acordo entre "
     "as partes, muitas vezes via CEJUSC/mediação."),
    (("peticao",), "documento", "baixa",
     "Uma petição (pedido escrito de uma parte) entrou no processo."),
    (("certidao", "certificado"), "documento", "baixa",
     "A secretaria certificou um fato do andamento (ex.: que algo "
     "foi publicado ou que um prazo passou)."),
    (("publicacao", "publicado", "disponibilizado"), "comunicação",
     "alta",
     "Um ato foi publicado no diário oficial eletrônico; a publicação "
     "costuma ser o marco inicial de prazos."),
]


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(c for c in sem_acento
                         if not unicodedata.combining(c))
    return sem_acento.lower().strip()


def explicar_movimentacao(nome: str | None = None,
                          codigo: int | str | None = None) -> dict:
    """Explica uma movimentação pelo nome (código TPU não é inventado)."""
    if not nome:
        return {
            "ok": False,
            "erro": ("Informe o nome da movimentação. Este glossário não "
                     "mapeia códigos TPU isolados para não inventar "
                     "significado; a consulta ao processo traz o nome "
                     "junto do código."),
            "aviso": AVISO,
        }
    alvo = _normalizar(nome)
    for chaves, categoria, relevancia, explicacao in _ENTRADAS:
        if any(chave in alvo for chave in chaves):
            return {
                "ok": True,
                "movimentacao": nome,
                "codigo": codigo,
                "categoria": categoria,
                "relevancia": relevancia,
                "explicacao": explicacao,
                "aviso": AVISO,
            }
    return {
        "ok": True,
        "movimentacao": nome,
        "codigo": codigo,
        "categoria": "não classificada",
        "relevancia": "média",
        "explicacao": ("Movimentação fora do glossário resumido. Leia o "
                       "nome completo e, se houver, o texto da "
                       "publicação correspondente no DJEN."),
        "aviso": AVISO,
    }

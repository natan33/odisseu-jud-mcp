"""Validação e interpretação do número único de processo (padrão CNJ).

Formato: NNNNNNN-DD.AAAA.J.TR.OOOO (20 dígitos).
Sem chamadas de rede: tudo aqui é determinístico e testável offline.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# TR (01-27) na Justiça Estadual/Eleitoral: ordem alfabética das UFs,
# com SE=25 e SP=26 (Resolução CNJ 65/2008, anexos).
UF_POR_TR = {
    "01": "ac", "02": "al", "03": "ap", "04": "am", "05": "ba",
    "06": "ce", "07": "df", "08": "es", "09": "go", "10": "ma",
    "11": "mt", "12": "ms", "13": "mg", "14": "pa", "15": "pb",
    "16": "pr", "17": "pe", "18": "pi", "19": "rj", "20": "rn",
    "21": "rs", "22": "ro", "23": "rr", "24": "sc", "25": "se",
    "26": "sp", "27": "to",
}


@dataclass(frozen=True)
class NumeroCNJ:
    digitos: str

    @property
    def formatado(self) -> str:
        d = self.digitos
        return f"{d[:7]}-{d[7:9]}.{d[9:13]}.{d[13]}.{d[14:16]}.{d[16:20]}"

    @property
    def ano(self) -> int:
        return int(self.digitos[9:13])

    @property
    def justica(self) -> str:
        return self.digitos[13]

    @property
    def tribunal_codigo(self) -> str:
        return self.digitos[14:16]

    @property
    def digito_verificador_valido(self) -> bool:
        # DD = 98 - ((NNNNNNN AAAA J TR OOOO * 100) mod 97)
        base = self.digitos[:7] + self.digitos[9:20]
        esperado = 98 - ((int(base) * 100) % 97)
        return esperado == int(self.digitos[7:9])

    @property
    def alias_datajud(self) -> str | None:
        """Alias do índice do tribunal na API pública do DataJud.

        Retorna None quando não há índice conhecido (ex.: STF/CNJ);
        nesses casos o chamador pode informar o alias manualmente.
        """
        j, tr = self.justica, self.tribunal_codigo
        tr_num = int(tr)
        if j == "3":
            return "stj" if tr == "00" else None
        if j == "4":
            return f"trf{tr_num}" if 1 <= tr_num <= 6 else None
        if j == "5":
            if tr == "00":
                return "tst"
            return f"trt{tr_num}" if 1 <= tr_num <= 24 else None
        if j == "6":
            if tr == "00":
                return "tse"
            uf = UF_POR_TR.get(tr)
            return f"tre-{uf}" if uf else None
        if j == "7":
            return "stm"
        if j == "8":
            uf = UF_POR_TR.get(tr)
            if not uf:
                return None
            return "tjdft" if uf == "df" else f"tj{uf}"
        if j == "9":
            return {"13": "tjmmg", "21": "tjmrs", "26": "tjmsp"}.get(tr)
        return None


def parse_numero_cnj(valor: str) -> NumeroCNJ:
    """Aceita o número com ou sem máscara; exige exatamente 20 dígitos."""
    digitos = re.sub(r"\D", "", valor or "")
    if len(digitos) != 20:
        raise ValueError(
            f"Número CNJ deve ter 20 dígitos; recebi {len(digitos)}."
        )
    return NumeroCNJ(digitos)


def validar_numero_cnj(valor: str) -> dict:
    """Resultado amigável para a tool MCP, sem chamar API nenhuma."""
    try:
        numero = parse_numero_cnj(valor)
    except ValueError as exc:
        return {"valido": False, "erro": str(exc)}
    return {
        "valido": numero.digito_verificador_valido,
        "numero_formatado": numero.formatado,
        "numero_digitos": numero.digitos,
        "ano": numero.ano,
        "alias_datajud": numero.alias_datajud,
        "erro": None
        if numero.digito_verificador_valido
        else "Dígito verificador (módulo 97) não confere.",
    }


RAMO_POR_J = {
    "1": "Supremo Tribunal Federal (STF)",
    "2": "Conselho Nacional de Justiça (CNJ)",
    "3": "Superior Tribunal de Justiça (STJ)",
    "4": "Justiça Federal",
    "5": "Justiça do Trabalho",
    "6": "Justiça Eleitoral",
    "7": "Justiça Militar da União",
    "8": "Justiça Estadual",
    "9": "Justiça Militar Estadual",
}

NOME_UF = {
    "ac": "Acre", "al": "Alagoas", "ap": "Amapá", "am": "Amazonas",
    "ba": "Bahia", "ce": "Ceará", "df": "Distrito Federal",
    "es": "Espírito Santo", "go": "Goiás", "ma": "Maranhão",
    "mt": "Mato Grosso", "ms": "Mato Grosso do Sul", "mg": "Minas Gerais",
    "pa": "Pará", "pb": "Paraíba", "pr": "Paraná", "pe": "Pernambuco",
    "pi": "Piauí", "rj": "Rio de Janeiro", "rn": "Rio Grande do Norte",
    "rs": "Rio Grande do Sul", "ro": "Rondônia", "rr": "Roraima",
    "sc": "Santa Catarina", "se": "Sergipe", "sp": "São Paulo",
    "to": "Tocantins",
}


ARTIGO_UF = {
    "ac": "do", "al": "de", "ap": "do", "am": "do", "ba": "da",
    "ce": "do", "df": "do", "es": "do", "go": "de", "ma": "do",
    "mt": "de", "ms": "de", "mg": "de", "pa": "do", "pb": "da",
    "pr": "do", "pe": "de", "pi": "do", "rj": "do", "rn": "do",
    "rs": "do", "ro": "de", "rr": "de", "sc": "de", "se": "de",
    "sp": "de", "to": "do",
}


def _nome_tribunal(numero: NumeroCNJ) -> str | None:
    j, tr = numero.justica, numero.tribunal_codigo
    alias = numero.alias_datajud
    if j in ("1", "2", "3"):
        return RAMO_POR_J[j]
    if j == "4" and alias:
        return f"Tribunal Regional Federal da {int(tr)}ª Região ({alias.upper()})"
    if j == "5":
        return "Tribunal Superior do Trabalho (TST)" if tr == "00" else \
            f"Tribunal Regional do Trabalho da {int(tr)}ª Região (TRT{int(tr)})"
    if j == "6":
        if tr == "00":
            return "Tribunal Superior Eleitoral (TSE)"
        uf = UF_POR_TR.get(tr)
        return f"Tribunal Regional Eleitoral {ARTIGO_UF[uf]} {NOME_UF[uf]} (TRE-{uf.upper()})" \
            if uf else None
    if j == "7":
        return "Superior Tribunal Militar (STM)"
    if j == "8":
        uf = UF_POR_TR.get(tr)
        if not uf:
            return None
        if uf == "df":
            return "Tribunal de Justiça do Distrito Federal e dos Territórios (TJDFT)"
        return f"Tribunal de Justiça {ARTIGO_UF[uf]} {NOME_UF[uf]} (TJ{uf.upper()})"
    if j == "9" and alias:
        return f"Tribunal de Justiça Militar ({alias.upper()})"
    return None


def explicar_numero_cnj(valor: str) -> dict:
    """Decodifica o que o próprio número já revela, sem chamar API.

    O número CNJ carrega ano de ajuizamento/distribuição, ramo da
    Justiça, tribunal e código da unidade de origem. O que ele NÃO
    revela: partes, classe, assunto, vara exata nem andamento — isso
    só vem da consulta ao tribunal/DataJud.
    """
    try:
        numero = parse_numero_cnj(valor)
    except ValueError as exc:
        return {"valido": False, "erro": str(exc)}
    d = numero.digitos
    unidade_origem = d[16:20]
    tribunal = _nome_tribunal(numero)
    ramo = RAMO_POR_J.get(numero.justica, "Ramo não identificado")
    segmentos = [
        {"trecho": d[:7], "significado":
            "Número sequencial do processo na unidade de origem, "
            "reiniciado a cada ano."},
        {"trecho": d[7:9], "significado":
            "Dígito verificador (módulo 97), calculado dos demais dígitos."},
        {"trecho": d[9:13], "significado":
            f"Ano de ajuizamento/distribuição: {numero.ano}."},
        {"trecho": numero.justica, "significado": f"Ramo da Justiça: {ramo}."},
        {"trecho": numero.tribunal_codigo, "significado":
            f"Tribunal: {tribunal}." if tribunal else
            "Código do tribunal dentro do ramo."},
        {"trecho": unidade_origem, "significado":
            "Código interno da unidade de origem (comarca/vara/seção) "
            "definido pelo tribunal; o número sozinho não diz o nome da "
            "vara." + (" 0000 geralmente indica processo originário do "
                       "próprio tribunal." if unidade_origem == "0000" else "")},
    ]
    resumo = (
        f"Processo distribuído em {numero.ano}, na {ramo}"
        + (f", no {tribunal}" if tribunal else "")
        + f", unidade de origem código {unidade_origem}."
    )
    return {
        "valido": numero.digito_verificador_valido,
        "numero_formatado": numero.formatado,
        "resumo": resumo,
        "ano_ajuizamento": numero.ano,
        "ramo_justica": ramo,
        "tribunal": tribunal,
        "alias_datajud": numero.alias_datajud,
        "codigo_unidade_origem": unidade_origem,
        "segmentos": segmentos,
        "nao_revela": [
            "partes e advogados",
            "classe e assunto do processo",
            "nome exato da vara/comarca (só o código interno)",
            "andamento e última movimentação",
        ],
        "erro": None if numero.digito_verificador_valido else
        "Dígito verificador (módulo 97) não confere; confira a digitação.",
    }

"""Geração de petições em massa: planilha + modelo Word -> PDFs.

Mala direta documental, 100% local: o usuário monta a base numa
planilha (Excel/CSV, ex.: no LibreOffice Calc) com o cabeçalho igual
aos campos do modelo, escreve a petição-modelo em Word (.docx) com
placeholders e gera um documento por linha, convertido em PDF pelo
LibreOffice headless em lote.

Placeholders no modelo:
- ``{{campo}}`` — texto, substituído pelo valor da coluna ``campo``.
- ``{{imagem:campo}}`` — em parágrafo próprio; o valor da célula é o
  caminho da imagem (relativo à pasta da planilha, se não absoluto).

Limitação de formatação: a substituição é feita no nível do parágrafo,
mantendo o estilo do primeiro trecho (run). Negrito/itálico no meio de
um parágrafo com placeholder pode se perder; para trechos formatados,
prefira placeholders em parágrafos próprios ou uniformes.

Nada é enviado a servidor nenhum: planilha, modelo, imagens e PDFs
ficam na máquina do usuário. Confira cada petição antes de protocolar.
"""

from __future__ import annotations

import csv
import io
import re
import shutil
import subprocess
import tempfile
import time
import unicodedata
from datetime import date, datetime
from pathlib import Path

_PLACEHOLDER = re.compile(r"\{\{\s*(imagem\s*:\s*)?([^{}]+?)\s*\}\}")
_IMAGEM_SOLO = re.compile(r"^\s*\{\{\s*imagem\s*:\s*([^{}]+?)\s*\}\}\s*$")

_ERRO_DEPENDENCIA = (
    "Dependências de petições não instaladas. Instale com: "
    'pip install "odisseu-jud-mcp[peticoes]" (python-docx e openpyxl). '
    "Para gerar PDF também é preciso o LibreOffice (soffice) no PATH."
)


def _importar():
    try:
        import docx
        import openpyxl
    except ImportError as exc:
        raise RuntimeError(_ERRO_DEPENDENCIA) from exc
    return docx, openpyxl


# ---------------------------------------------------------------- planilha

def _formatar_valor(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, (datetime, date)):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, bool):
        return "Sim" if valor else "Não"
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip()


def ler_planilha(caminho: str | Path, aba: str | None = None):
    """Retorna (colunas, linhas) com cabeçalho na 1ª linha.

    Aceita .xlsx (primeira aba ou `aba` nomeada) e .csv (delimitador
    , ou ; detectado). Linhas totalmente vazias são ignoradas.
    """
    caminho = Path(caminho)
    if not caminho.exists():
        raise FileNotFoundError(f"Planilha não encontrada: {caminho}")
    sufixo = caminho.suffix.lower()
    if sufixo == ".csv":
        texto = caminho.read_bytes().decode("utf-8-sig", "replace")
        primeira = texto.splitlines()[0] if texto.splitlines() else ""
        try:
            delimitador = csv.Sniffer().sniff(
                primeira, delimiters=",;\t").delimiter
        except csv.Error:
            delimitador = ";" if primeira.count(";") > primeira.count(",") \
                else ","
        registros = list(csv.reader(io.StringIO(texto),
                                    delimiter=delimitador))
    elif sufixo in (".xlsx", ".xlsm"):
        _, openpyxl = _importar()
        wb = openpyxl.load_workbook(caminho, data_only=True, read_only=True)
        ws = wb[aba] if aba else wb[wb.sheetnames[0]]
        registros = [list(linha) for linha in ws.iter_rows(values_only=True)]
        wb.close()
    else:
        raise ValueError(
            f"Formato de planilha não suportado: {sufixo}. Use .xlsx ou .csv.")
    if not registros:
        return [], []
    colunas = [_formatar_valor(c) for c in registros[0]]
    linhas = []
    for registro in registros[1:]:
        valores = [_formatar_valor(v) for v in registro]
        if not any(valores):
            continue
        valores += [""] * (len(colunas) - len(valores))
        linhas.append(dict(zip(colunas, valores)))
    return colunas, linhas


# ------------------------------------------------------------------ modelo

def _paragrafos_tabela(tabela):
    for linha in tabela.rows:
        for celula in linha.cells:
            yield from celula.paragraphs
            for sub in celula.tables:
                yield from _paragrafos_tabela(sub)


def _todos_paragrafos(doc):
    yield from doc.paragraphs
    for tabela in doc.tables:
        yield from _paragrafos_tabela(tabela)
    for secao in doc.sections:
        for parte in (secao.header, secao.footer):
            yield from parte.paragraphs
            for tabela in parte.tables:
                yield from _paragrafos_tabela(tabela)


def campos_do_modelo(caminho_modelo: str | Path) -> dict:
    """Campos pedidos pelo modelo: {'texto': [...], 'imagem': [...]}."""
    docx, _ = _importar()
    caminho_modelo = Path(caminho_modelo)
    if not caminho_modelo.exists():
        raise FileNotFoundError(f"Modelo não encontrado: {caminho_modelo}")
    doc = docx.Document(str(caminho_modelo))
    texto, imagem = [], []
    for paragrafo in _todos_paragrafos(doc):
        for eh_imagem, campo in _PLACEHOLDER.findall(paragrafo.text):
            destino = imagem if eh_imagem else texto
            campo = campo.strip()
            if campo not in destino:
                destino.append(campo)
    return {"texto": texto, "imagem": imagem}


def analisar_modelo_peticao(planilha: str, modelo: str,
                            aba: str | None = None) -> dict:
    """Confere planilha × modelo sem gerar arquivo nenhum."""
    try:
        colunas, linhas = ler_planilha(planilha, aba=aba)
        campos = campos_do_modelo(modelo)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        return {"ok": False, "erro": str(exc)}
    usados = campos["texto"] + campos["imagem"]
    faltantes = [c for c in usados if c not in colunas]
    vazios = []
    for indice, linha in enumerate(linhas, start=1):
        campos_vazios = [c for c in usados
                         if c in colunas and not linha.get(c)]
        if campos_vazios:
            vazios.append({"linha": indice, "campos_vazios": campos_vazios})
    previa = {c: linhas[0].get(c, "") for c in usados} if linhas else {}
    return {
        "ok": not faltantes,
        "colunas_planilha": colunas,
        "campos_texto": campos["texto"],
        "campos_imagem": campos["imagem"],
        "campos_faltantes": faltantes,
        "total_linhas": len(linhas),
        "linhas_com_vazios": vazios,
        "previa_primeira_linha": previa,
        "erro": (f"Campos do modelo sem coluna na planilha: "
                 f"{', '.join(faltantes)}") if faltantes else None,
    }


# ----------------------------------------------------------------- geração

def _sanitizar_nome(nome: str) -> str:
    nome = unicodedata.normalize("NFKD", nome)
    nome = "".join(c for c in nome if not unicodedata.combining(c))
    nome = re.sub(r"[^\w\- ]+", "", nome, flags=re.UNICODE)
    nome = re.sub(r"[\s_]+", "-", nome).strip("-.")
    return nome[:120] or "peticao"


def _nome_unico(pasta: Path, base: str, extensao: str,
                sobrescrever: bool) -> Path:
    destino = pasta / f"{base}{extensao}"
    if sobrescrever or not destino.exists():
        return destino
    contador = 2
    while (pasta / f"{base}-{contador}{extensao}").exists():
        contador += 1
    return pasta / f"{base}-{contador}{extensao}"


def _preencher(doc, linha: dict, pasta_planilha: Path,
               largura_imagem_cm: float) -> list[str]:
    """Substitui placeholders; devolve avisos. Erro de imagem levanta."""
    from docx.shared import Cm

    avisos = []
    for paragrafo in _todos_paragrafos(doc):
        solo = _IMAGEM_SOLO.match(paragrafo.text)
        if solo:
            campo = solo.group(1).strip()
            valor = (linha.get(campo) or "").strip()
            for run in paragrafo.runs:
                run.text = ""
            if not valor:
                avisos.append(f"Imagem '{campo}' vazia nesta linha.")
                continue
            caminho = Path(valor)
            if not caminho.is_absolute():
                caminho = pasta_planilha / caminho
            if not caminho.exists():
                raise FileNotFoundError(
                    f"Imagem do campo '{campo}' não encontrada: {caminho}")
            run = paragrafo.runs[0] if paragrafo.runs \
                else paragrafo.add_run()
            run.add_picture(str(caminho), width=Cm(largura_imagem_cm))
            continue
        if "{{" not in paragrafo.text:
            continue

        def trocar(m):
            if m.group(1):
                avisos.append(
                    "{{imagem:...}} fora de parágrafo próprio foi removido; "
                    "coloque-o sozinho num parágrafo.")
                return ""
            return linha.get(m.group(2).strip(), "")

        novo = _PLACEHOLDER.sub(trocar, paragrafo.text)
        if novo != paragrafo.text:
            if paragrafo.runs:
                paragrafo.runs[0].text = novo
                for run in paragrafo.runs[1:]:
                    run.text = ""
            else:
                paragrafo.add_run(novo)
    return avisos


def _converter_pdf(arquivos_docx: list[Path], pasta_saida: Path) -> dict:
    """Uma invocação em lote do LibreOffice headless."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return {"pdfs": [], "erro": None, "aviso": (
            "LibreOffice (soffice) não encontrado no PATH: gerei só os "
            ".docx. Instale o LibreOffice para converter em PDF em lote.")}
    with tempfile.TemporaryDirectory(prefix="odisseu-jud-mcp-lo-") as perfil:
        comando = [
            soffice,
            f"-env:UserInstallation={Path(perfil).as_uri()}",
            "--headless", "--convert-to", "pdf",
            "--outdir", str(pasta_saida),
            *[str(a) for a in arquivos_docx],
        ]
        timeout = max(180, 15 * len(arquivos_docx))
        try:
            resultado = subprocess.run(comando, capture_output=True,
                                       text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"pdfs": [], "aviso": None,
                    "erro": f"LibreOffice excedeu {timeout}s na conversão."}
    pdfs = [str(a.with_suffix(".pdf")) for a in arquivos_docx
            if a.with_suffix(".pdf").exists()]
    erro = None
    if len(pdfs) < len(arquivos_docx):
        detalhe = (resultado.stderr or resultado.stdout or "").strip()
        erro = (f"LibreOffice converteu {len(pdfs)} de "
                f"{len(arquivos_docx)} arquivos. {detalhe[:300]}")
    return {"pdfs": pdfs, "erro": erro, "aviso": None}


def gerar_peticoes_massa(planilha: str, modelo: str, pasta_saida: str,
                         gerar_pdf: bool = True,
                         padrao_nome: str = "peticao-{{linha}}",
                         largura_imagem_cm: float = 12,
                         sobrescrever: bool = False,
                         aba: str | None = None) -> dict:
    """Um .docx (e .pdf) por linha da planilha, a partir do modelo.

    `padrao_nome` aceita {{campo}} e {{linha}}. Campo do modelo sem
    coluna na planilha aborta antes de gerar qualquer arquivo. Erro
    numa linha (ex.: imagem ausente) não derruba o lote.
    """
    inicio = time.monotonic()
    analise = analisar_modelo_peticao(planilha, modelo, aba=aba)
    if analise.get("campos_faltantes") or not analise.get("ok"):
        return {"ok": False, "erro": analise.get("erro"),
                "analise": analise, "gerados_docx": [], "gerados_pdf": []}
    docx, _ = _importar()
    _, linhas = ler_planilha(planilha, aba=aba)
    pasta = Path(pasta_saida)
    pasta.mkdir(parents=True, exist_ok=True)
    pasta_planilha = Path(planilha).resolve().parent

    gerados, erros, avisos = [], [], []
    for indice, linha in enumerate(linhas, start=1):
        try:
            nome = _PLACEHOLDER.sub(
                lambda m: str(indice) if m.group(2).strip() == "linha"
                else linha.get(m.group(2).strip(), ""), padrao_nome)
            destino = _nome_unico(pasta, _sanitizar_nome(nome), ".docx",
                                  sobrescrever)
            doc = docx.Document(str(modelo))
            avisos_linha = _preencher(doc, linha, pasta_planilha,
                                      largura_imagem_cm)
            doc.save(str(destino))
            gerados.append(str(destino))
            avisos += [f"Linha {indice}: {a}" for a in avisos_linha]
        except Exception as exc:  # erro isolado não derruba o lote
            erros.append({"linha": indice, "erro": str(exc)})

    pdfs = []
    if gerar_pdf and gerados:
        conversao = _converter_pdf([Path(g) for g in gerados], pasta)
        pdfs = conversao["pdfs"]
        if conversao.get("aviso"):
            avisos.append(conversao["aviso"])
        if conversao.get("erro"):
            erros.append({"linha": None, "erro": conversao["erro"]})
    return {
        "ok": not erros,
        "total_linhas": len(linhas),
        "gerados_docx": gerados,
        "gerados_pdf": pdfs,
        "erros": erros,
        "avisos": avisos,
        "pasta_saida": str(pasta),
        "tempo_segundos": round(time.monotonic() - inicio, 2),
    }

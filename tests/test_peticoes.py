import base64
import shutil
from datetime import date

import pytest

docx = pytest.importorskip("docx")
openpyxl = pytest.importorskip("openpyxl")

from odisseu_jud_mcp.peticoes import (analisar_modelo_peticao,
                                  gerar_peticoes_massa, ler_planilha)

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8Xw8AAwMCAO+ip1sAAAAASUVORK5CYII=")


def criar_modelo(pasta, com_imagem=True):
    doc = docx.Document()
    doc.sections[0].header.paragraphs[0].text = "Processo {{processo}}"
    doc.add_paragraph("Excelentíssimo Juízo, {{nome}} vem requerer.")
    doc.add_paragraph("Valor da causa: R$ {{valor}} em {{data}}.")
    tabela = doc.add_table(rows=1, cols=2)
    tabela.rows[0].cells[0].text = "CPF"
    tabela.rows[0].cells[1].text = "{{cpf}}"
    if com_imagem:
        doc.add_paragraph("{{imagem:comprovante}}")
    caminho = pasta / "modelo.docx"
    doc.save(str(caminho))
    return caminho


def criar_csv(pasta, linhas_extra=""):
    (pasta / "comprovante.png").write_bytes(PNG_1X1)
    csv_path = pasta / "clientes.csv"
    csv_path.write_text(
        "nome;cpf;processo;valor;data;comprovante\n"
        "Maria Exemplo;111.111.111-11;0000001-74.2026.8.26.0001;1500;"
        "13/12/2026;comprovante.png\n"
        "João Fictício;222.222.222-22;0000832-35.2018.4.01.3202;2000;"
        "14/12/2026;comprovante.png\n" + linhas_extra,
        encoding="utf-8")
    return csv_path


def texto_docx(caminho):
    doc = docx.Document(str(caminho))
    partes = [p.text for p in doc.paragraphs]
    partes += [c.text for t in doc.tables for r in t.rows for c in r.cells]
    partes += [p.text for s in doc.sections for p in s.header.paragraphs]
    return "\n".join(partes), doc


def test_ler_csv_ponto_e_virgula(tmp_path):
    colunas, linhas = ler_planilha(criar_csv(tmp_path))
    assert colunas[0] == "nome"
    assert len(linhas) == 2
    assert linhas[0]["nome"] == "Maria Exemplo"


def test_ler_xlsx_formatando_data_e_numero(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["nome", "valor", "data"])
    ws.append(["Ana Exemplo", 1500.0, date(2026, 12, 13)])
    caminho = tmp_path / "base.xlsx"
    wb.save(str(caminho))
    _, linhas = ler_planilha(caminho)
    assert linhas[0] == {"nome": "Ana Exemplo", "valor": "1500",
                         "data": "13/12/2026"}


def test_analise_campo_faltante_e_vazios(tmp_path):
    modelo = criar_modelo(tmp_path)
    csv_path = tmp_path / "incompleta.csv"
    csv_path.write_text("nome;cpf\nMaria;\n", encoding="utf-8")
    resultado = analisar_modelo_peticao(str(csv_path), str(modelo))
    assert resultado["ok"] is False
    assert set(resultado["campos_faltantes"]) == {
        "processo", "valor", "data", "comprovante"}
    assert resultado["linhas_com_vazios"] == [
        {"linha": 1, "campos_vazios": ["cpf"]}]


def test_gerar_docx_substitui_tudo_e_insere_imagem(tmp_path):
    modelo = criar_modelo(tmp_path)
    csv_path = criar_csv(tmp_path)
    saida = tmp_path / "saida"
    resultado = gerar_peticoes_massa(
        str(csv_path), str(modelo), str(saida), gerar_pdf=False,
        padrao_nome="peticao-{{nome}}")
    assert resultado["ok"] is True
    assert len(resultado["gerados_docx"]) == 2
    primeiro = resultado["gerados_docx"][0]
    assert primeiro.endswith("peticao-Maria-Exemplo.docx")
    texto, doc = texto_docx(primeiro)
    assert "Maria Exemplo vem requerer" in texto
    assert "111.111.111-11" in texto          # tabela
    assert "Processo 0000001-74.2026.8.26.0001" in texto  # cabeçalho
    assert "{{" not in texto
    assert len(doc.inline_shapes) == 1        # imagem inserida


def test_campo_faltante_nao_gera_nada(tmp_path):
    modelo = criar_modelo(tmp_path)
    csv_path = tmp_path / "incompleta.csv"
    csv_path.write_text("nome\nMaria\n", encoding="utf-8")
    saida = tmp_path / "saida"
    resultado = gerar_peticoes_massa(str(csv_path), str(modelo), str(saida),
                                     gerar_pdf=False)
    assert resultado["ok"] is False
    assert not saida.exists() or not list(saida.glob("*.docx"))


def test_nao_sobrescreve_e_erro_isolado(tmp_path):
    modelo = criar_modelo(tmp_path)
    csv_path = criar_csv(
        tmp_path,
        linhas_extra="Sem Foto;333.333.333-33;0600001-04.2025.6.15.0043;"
                     "10;15/12/2026;nao-existe.png\n")
    saida = tmp_path / "saida"
    r1 = gerar_peticoes_massa(str(csv_path), str(modelo), str(saida),
                              gerar_pdf=False)
    assert len(r1["gerados_docx"]) == 2
    assert r1["erros"] and r1["erros"][0]["linha"] == 3
    r2 = gerar_peticoes_massa(str(csv_path), str(modelo), str(saida),
                              gerar_pdf=False)
    assert all("-2.docx" in g for g in r2["gerados_docx"])


@pytest.mark.skipif(not shutil.which("soffice"),
                    reason="LibreOffice não instalado")
def test_conversao_pdf_real_em_lote(tmp_path):
    modelo = criar_modelo(tmp_path)
    csv_path = criar_csv(tmp_path)
    saida = tmp_path / "saida"
    resultado = gerar_peticoes_massa(str(csv_path), str(modelo), str(saida),
                                     gerar_pdf=True)
    assert resultado["ok"] is True, resultado
    assert len(resultado["gerados_pdf"]) == 2
    for pdf in resultado["gerados_pdf"]:
        with open(pdf, "rb") as fh:
            assert fh.read(4) == b"%PDF"

"""Gera modelo-exemplo.docx e comprovante-exemplo.png (dados fictícios).

Uso: pip install "odisseu-jud-mcp[peticoes]" && python gerar_modelo_exemplo.py
Depois, peça ao agente: analisar_modelo_peticao e gerar_peticoes_massa
com clientes-exemplo.csv, modelo-exemplo.docx e uma pasta de saída.
"""

import struct
import zlib
from pathlib import Path

import docx

AQUI = Path(__file__).parent


def png_solido(largura=400, altura=200, rgb=(180, 200, 220)) -> bytes:
    def bloco(tipo, dados):
        return (struct.pack(">I", len(dados)) + tipo + dados
                + struct.pack(">I", zlib.crc32(tipo + dados) & 0xFFFFFFFF))

    linhas = b"".join(b"\x00" + bytes(rgb) * largura for _ in range(altura))
    return (b"\x89PNG\r\n\x1a\n"
            + bloco(b"IHDR", struct.pack(">IIBBBBB", largura, altura,
                                         8, 2, 0, 0, 0))
            + bloco(b"IDAT", zlib.compress(linhas))
            + bloco(b"IEND", b""))


def main():
    (AQUI / "comprovante-exemplo.png").write_bytes(png_solido())
    doc = docx.Document()
    doc.sections[0].header.paragraphs[0].text = "Processo {{processo}}"
    doc.add_heading("Petição inicial — exemplo fictício", level=1)
    doc.add_paragraph(
        "Excelentíssimo Juízo, {{nome}}, CPF {{cpf}}, vem respeitosamente "
        "requerer o pagamento de R$ {{valor}}, conforme comprovante abaixo.")
    doc.add_paragraph("{{imagem:comprovante}}")
    doc.add_paragraph("Salvador, {{data}}.")
    doc.add_paragraph("Assinatura: ______________________")
    doc.save(str(AQUI / "modelo-exemplo.docx"))
    print("Gerados: modelo-exemplo.docx e comprovante-exemplo.png")


if __name__ == "__main__":
    main()

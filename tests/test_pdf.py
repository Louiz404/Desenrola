import subprocess
import threading
import time
import zipfile

import pymupdf
import pytest
from PIL import Image

from desenrola.contexto import Cancelada, Contexto, ErroTarefa
from desenrola.tools import pdf


def criar(caminho, paginas=3, texto="Página {} com ação e coração"):
    doc = pymupdf.open()
    for n in range(1, paginas + 1):
        doc.new_page().insert_text((72, 100), texto.format(n), fontsize=16)
    doc.save(caminho)
    return caminho


def digitalizar(caminho, texto="Declaração de São Paulo: R$ 3.487,90", giro=0):
    """PDF que é só uma foto do texto, como o de um scanner."""
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_text((72, 120), texto, fontsize=18)
    foto = p.get_pixmap(dpi=300).tobytes("png")
    saida = pymupdf.open()
    q = saida.new_page()
    q.insert_image(q.rect, stream=foto)
    q.set_rotation(giro)
    saida.save(caminho)
    return caminho


def rodar(funcao, entrada, tmp_path, **op):
    r = funcao(entrada, tmp_path, op, Contexto())
    return tmp_path / r["arquivo"], r


def textos(caminho):
    with pymupdf.open(caminho) as d:
        return [p.get_text().strip() for p in d]


def test_junta_pdfs_e_imagens_na_ordem(tmp_path):
    pasta = tmp_path / "entrada"
    pasta.mkdir()
    primeiro = criar(pasta / "0000-b.pdf", 2, "B{}")
    Image.new("RGB", (400, 200), "red").save(pasta / "0001-foto.png")
    criar(pasta / "0002-a.pdf", 1, "A{}")
    saida, r = rodar(pdf.juntar, primeiro, tmp_path, pagina="a4")
    assert textos(saida) == ["B1", "B2", "", "A1"] and r["nome"] == "b (junto).pdf"
    with pymupdf.open(saida) as d:
        assert [x[1:] for x in d.get_toc()] == [["b", 1], ["foto", 3], ["a", 4]]
        assert d[2].rect.width > d[2].rect.height  # imagem deitada, página deitada


def test_foto_girada_de_celular_entra_em_pe(tmp_path):
    pasta = tmp_path / "entrada"
    pasta.mkdir()
    exif = Image.Exif()
    exif[0x0112] = 6
    Image.new("RGB", (400, 200), "red").save(pasta / "0000-f.jpg", exif=exif)
    saida, _ = rodar(pdf.juntar, pasta / "0000-f.jpg", tmp_path, pagina="imagem")
    with pymupdf.open(saida) as d:
        assert d[0].rect.height == pytest.approx(d[0].rect.width * 2, rel=0.01)


def test_comprime_digitalizado(tmp_path):
    e = digitalizar(tmp_path / "a.pdf")
    saida, _ = rodar(pdf.comprimir, e, tmp_path, nivel="equilibrada")
    assert saida.stat().st_size < e.stat().st_size * 0.3


def test_comprimir_nunca_aumenta(tmp_path):
    e = criar(tmp_path / "a.pdf")
    primeira, _ = rodar(pdf.comprimir, e, tmp_path, nivel="maxima")
    enxuto = primeira.rename(tmp_path / "enxuto.pdf")
    saida, _ = rodar(pdf.comprimir, enxuto, tmp_path, nivel="maxima")
    assert saida.stat().st_size <= enxuto.stat().st_size


def test_organiza(tmp_path):
    saida, _ = rodar(pdf.organizar, criar(tmp_path / "a.pdf", 4, "P{}"), tmp_path, paginas=[{"n": 3, "giro": 90}, {"n": 1, "giro": 0}])
    assert textos(saida) == ["P3", "P1"]
    with pymupdf.open(saida) as d:
        assert [p.rotation for p in d] == [90, 0]
    with pytest.raises(ErroTarefa, match="não existe"):
        rodar(pdf.organizar, tmp_path / "a.pdf", tmp_path, paginas=[{"n": 9, "giro": 0}])


def test_divide(tmp_path):
    saida, r = rodar(pdf.dividir, criar(tmp_path / "a.pdf", 5), tmp_path, cada=2)
    z = zipfile.ZipFile(saida)
    assert z.namelist() == ["a - 01.pdf", "a - 02.pdf", "a - 03.pdf"] and r["nome"] == "a (dividido).zip"
    assert [len(pymupdf.open(stream=z.read(n))) for n in z.namelist()] == [2, 2, 1]


@pytest.mark.parametrize("paginas,ext", [(1, "jpg"), (3, "zip")])
def test_vira_imagens(tmp_path, paginas, ext):
    saida, _ = rodar(pdf.imagens, criar(tmp_path / "a.pdf", paginas), tmp_path, formato="jpg", dpi=100)
    assert saida.suffix == f".{ext}"


def test_vira_word(tmp_path):
    from docx import Document

    saida, r = rodar(pdf.word, criar(tmp_path / "a.pdf"), tmp_path)
    assert "Página 2 com ação e coração" in "\n".join(p.text for p in Document(saida).paragraphs)
    assert r["info"]["nota"] is None
    _, r = rodar(pdf.word, digitalizar(tmp_path / "b.pdf"), tmp_path)
    assert "digitalizado" in r["info"]["nota"]


@pytest.mark.parametrize("giro", [0, 90])
def test_reconhece_texto_no_lugar_certo(tmp_path, giro):
    e = digitalizar(tmp_path / "a.pdf", giro=giro)
    assert textos(e) == [""]
    if giro:  # a foto em pé dentro da página girada: gira o conteúdo de volta para ficar legível
        with pymupdf.open(e) as d:
            d[0].set_rotation(0)
            d.save(tmp_path / "reto.pdf")
        e = tmp_path / "reto.pdf"
    saida, _ = rodar(pdf.ocr, e, tmp_path)
    assert "Declaração de São Paulo" in textos(saida)[0] and "3.487,90" in textos(saida)[0]
    with pymupdf.open(saida) as d:
        [achado] = d[0].search_for("Declaração")
    assert achado.x0 == pytest.approx(72, abs=4) and 95 < achado.y0 < 125


def test_ocr_nao_mexe_em_pdf_com_texto(tmp_path):
    saida, r = rodar(pdf.ocr, criar(tmp_path / "a.pdf"), tmp_path)
    assert "já tinha texto" in r["info"]["nota"] and textos(saida) == textos(tmp_path / "a.pdf")


def test_senha(tmp_path):
    e = criar(tmp_path / "a.pdf")
    saida, _ = rodar(pdf.senha, e, tmp_path, acao="proteger", senha="çã1")
    trancado = saida.rename(tmp_path / "trancado.pdf")
    with pymupdf.open(trancado) as d:
        assert d.needs_pass
    with pytest.raises(ErroTarefa, match="tem senha"):
        rodar(pdf.comprimir, trancado, tmp_path, nivel="forte")
    with pytest.raises(ErroTarefa, match="não confere"):
        rodar(pdf.senha, trancado, tmp_path, acao="remover", senha="x")
    saida, _ = rodar(pdf.senha, trancado, tmp_path, acao="remover", senha="çã1")
    assert textos(saida) == textos(e)


def test_corrompido_explica(tmp_path):
    (tmp_path / "a.pdf").write_bytes(b"nada")
    with pytest.raises(ErroTarefa, match="corrompido"):
        rodar(pdf.comprimir, tmp_path / "a.pdf", tmp_path, nivel="forte")


def test_cancela_no_meio(tmp_path):
    e = criar(tmp_path / "a.pdf", 400)
    ctx = Contexto()
    threading.Timer(2, ctx.cancelar).start()
    inicio = time.monotonic()
    with pytest.raises(Cancelada):
        pdf.imagens(e, tmp_path, {"formato": "png", "dpi": 300}, ctx)
    assert time.monotonic() - inicio < 5


def _automacoes():
    r = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "(Get-CimInstance Win32_Process | Where-Object { $_.Name -in 'WINWORD.EXE','EXCEL.EXE','POWERPNT.EXE'"
         " -and $_.CommandLine -match '-Embedding' }).ProcessId"],
        capture_output=True, text=True,
    )  # fmt: skip
    return set(r.stdout.split())


@pytest.mark.office
def test_documentos_viram_pdf(tmp_path):
    from docx import Document

    antes = _automacoes()
    d = Document()
    d.add_paragraph("Olá, São Paulo")
    d.save(tmp_path / "a.docx")
    saida, r = rodar(pdf.documento, tmp_path / "a.docx", tmp_path)
    assert "Olá, São Paulo" in textos(saida)[0] and r["nome"] == "a.pdf"

    (tmp_path / "b.csv").write_text("item;valor\ncafé;10\n", encoding="utf-8-sig")
    saida, _ = rodar(pdf.documento, tmp_path / "b.csv", tmp_path)
    assert "café" in textos(saida)[0]

    (tmp_path / "c.docx").write_bytes(b"PK quebrado")
    with pytest.raises(ErroTarefa):
        rodar(pdf.documento, tmp_path / "c.docx", tmp_path)

    ctx = Contexto()
    threading.Timer(2.5, ctx.cancelar).start()
    try:
        pdf.documento(tmp_path / "a.docx", tmp_path, {}, ctx)
    except Cancelada:
        pass
    time.sleep(2)
    assert _automacoes() <= antes  # nenhum Office esquecido aberto

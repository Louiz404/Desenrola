"""Operações de PDF. Só é importado pelo processo filho: o PyMuPDF não aceita várias threads."""

from __future__ import annotations

import io
import logging
import zipfile
from pathlib import Path

import pymupdf

from ..contexto import ErroTarefa

_SALVAR = {"garbage": 4, "deflate": True, "use_objstms": 1}
# (só mexe acima de, reduz para, qualidade JPEG)
_NIVEIS = {"maxima": (230, 200, 85), "equilibrada": (165, 150, 75), "forte": (115, 100, 55)}
A4 = (595, 842)


def _abrir(caminho: str) -> pymupdf.Document:
    try:
        doc = pymupdf.open(caminho, filetype="pdf")
    except Exception as e:
        raise ErroTarefa("Não deu para ler este PDF. Ele pode estar corrompido.") from e
    if doc.needs_pass:
        raise ErroTarefa("Este PDF tem senha. Use a opção Senha para tirá-la primeiro.")
    if not len(doc):
        raise ErroTarefa("Este PDF não tem nenhuma página.")
    return doc


def _info(doc_paginas: int, formato: str = "pdf", nota: str | None = None) -> dict:
    return {"de": None, "para": None, "formato": formato, "paginas": doc_paginas, "nota": nota}


def _varios(partes, total: int, pasta: str, base: str, ext: str, dizer) -> str:
    """Um arquivo só sai solto; vários saem em ZIP. Devolve o nome do resultado."""
    if total == 1:
        nome = f"resultado.{ext}"
        Path(pasta, nome).write_bytes(next(iter(partes)))
        return nome
    casas = max(2, len(str(total)))
    with zipfile.ZipFile(Path(pasta, "resultado.zip"), "w", zipfile.ZIP_STORED) as z:
        for i, dados in enumerate(partes, 1):
            z.writestr(f"{base} - {i:0{casas}}.{ext}", dados)
            dizer(progresso=i / total)
    return "resultado.zip"


def juntar(dizer, entradas: list[str], pasta: str, pagina: str) -> dict:
    saida, sumario = pymupdf.open(), []
    for i, caminho in enumerate(entradas):
        nome = Path(caminho).name.split("-", 1)[1]  # tira a numeração de ordem do envio
        inicio = len(saida) + 1
        if caminho.lower().endswith(".pdf"):
            try:
                with _abrir(caminho) as doc:
                    saida.insert_pdf(doc)
            except ErroTarefa as e:
                raise ErroTarefa(f"{nome}: {e}") from e
        else:
            _pagina_de_imagem(saida, Path(caminho), pagina)
        sumario.append([1, Path(nome).stem, inicio])
        dizer(progresso=(i + 1) / len(entradas) * 0.9)
    saida.set_toc(sumario)
    saida.save(Path(pasta, "resultado.pdf"), **_SALVAR)
    return {"arquivo": "resultado.pdf", "info": _info(len(saida))}


def _pagina_de_imagem(doc: pymupdf.Document, caminho: Path, pagina: str) -> None:
    from . import imagem

    img = imagem.abrir(caminho)
    girada = "orientation" in img.get_fields() and img.get("orientation") != 1
    if caminho.suffix.lower() in {".jpg", ".jpeg", ".jfif"} and not girada and img.interpretation == "srgb":
        dados = caminho.read_bytes()  # JPEG entra como está, sem perder qualidade
    else:
        img = imagem._normalizar(img)
        sem_perda = img.hasalpha() or caminho.suffix.lower() in {".png", ".gif", ".bmp"}
        dados = img.pngsave_buffer(keep="none") if sem_perda else img.jpegsave_buffer(Q=92, keep="none")
    w, h = img.width, img.height
    if pagina == "a4":
        pw, ph = A4 if h >= w else A4[::-1]
        area = pymupdf.Rect(28, 28, pw - 28, ph - 28)  # margem de 1 cm
    else:
        escala = 842 / max(w, h)
        pw, ph = w * escala, h * escala
        area = pymupdf.Rect(0, 0, pw, ph)
    doc.new_page(width=pw, height=ph).insert_image(area, stream=dados, keep_proportion=True)


def comprimir(dizer, entrada: str, pasta: str, nivel: str) -> dict:
    doc = _abrir(entrada)
    acima, alvo, qualidade = _NIVEIS[nivel]
    dizer(progresso=0.1)
    doc.rewrite_images(dpi_threshold=acima, dpi_target=alvo, quality=qualidade)
    dizer(progresso=0.7)
    try:
        doc.subset_fonts()
    except Exception:
        logging.exception("fontes mantidas inteiras")
    saida = Path(pasta, "resultado.pdf")
    doc.save(saida, **_SALVAR)
    nota = None
    if saida.stat().st_size >= Path(entrada).stat().st_size:
        saida.write_bytes(Path(entrada).read_bytes())
        nota = "Já estava bem comprimido: foi mantido como era."
    return {"arquivo": saida.name, "info": _info(len(doc), nota=nota)}


def organizar(dizer, entrada: str, pasta: str, paginas: list[dict]) -> dict:
    doc = _abrir(entrada)
    if any(p["n"] > len(doc) for p in paginas):
        raise ErroTarefa("Uma das páginas escolhidas não existe neste PDF.")
    doc.select([p["n"] - 1 for p in paginas])
    for i, p in enumerate(paginas):
        if p["giro"]:
            doc[i].set_rotation((doc[i].rotation + p["giro"]) % 360)
    doc.save(Path(pasta, "resultado.pdf"), **_SALVAR)
    return {"arquivo": "resultado.pdf", "info": _info(len(doc))}


def dividir(dizer, entrada: str, pasta: str, base: str, cada: int) -> dict:
    doc = _abrir(entrada)
    total = -(-len(doc) // cada)

    def partes():
        for i in range(0, len(doc), cada):
            parte = pymupdf.open()
            parte.insert_pdf(doc, from_page=i, to_page=min(i + cada, len(doc)) - 1)
            yield parte.tobytes(**_SALVAR)

    nome = _varios(partes(), total, pasta, base, "pdf", dizer)
    nota = "O PDF cabe em uma parte só." if total == 1 else f"{total} arquivos no ZIP."
    return {"arquivo": nome, "info": _info(len(doc), Path(nome).suffix[1:], nota)}


def imagens(dizer, entrada: str, pasta: str, base: str, formato: str, dpi: int) -> dict:
    doc = _abrir(entrada)

    def partes():
        for p in doc:
            # Páginas gigantes (plantas, banners) estourariam a memória na resolução pedida.
            escala = min(dpi, 12_000 * 72 / max(p.rect.width, p.rect.height))
            pix = p.get_pixmap(dpi=int(escala), alpha=False)
            yield pix.tobytes("png") if formato == "png" else pix.tobytes("jpg", jpg_quality=90)

    nome = _varios(partes(), len(doc), pasta, base, formato, dizer)
    return {"arquivo": nome, "info": _info(len(doc), Path(nome).suffix[1:])}


def word(dizer, entrada: str, pasta: str) -> dict:
    doc = _abrir(entrada)
    total = len(doc)
    sem_texto = sum(len(p.get_text().strip()) < 10 and bool(p.get_images()) for p in doc)
    doc.close()
    logging.disable(logging.INFO)
    from pdf2docx import Converter

    c = Converter(entrada)
    try:
        c.convert(str(Path(pasta, "resultado.docx")))
    finally:
        c.close()
    nota = None
    if sem_texto:
        quais = "Este PDF é digitalizado" if sem_texto == total else f"{sem_texto} páginas são digitalizadas"
        nota = f"{quais}: entrou no Word como imagem, sem texto editável."
    return {"arquivo": "resultado.docx", "info": _info(total, "docx", nota)}


def ocr(dizer, entrada: str, pasta: str) -> dict:
    import asyncio

    from PIL import Image
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter

    motor = OcrEngine.try_create_from_language(Language("pt-BR")) or OcrEngine.try_create_from_user_profile_languages()
    if not motor:
        raise ErroTarefa("O Windows está sem reconhecimento de texto. Instale o idioma Português em Configurações, Hora e idioma.")
    doc = _abrir(entrada)
    fonte = pymupdf.Font("helv")
    lidas = palavras = 0

    async def ler(pix):
        r, g, b = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).split()
        w = DataWriter()
        w.write_bytes(Image.merge("RGBA", (b, g, r, Image.new("L", r.size, 255))).tobytes())
        bmp = SoftwareBitmap.create_copy_from_buffer(w.detach_buffer(), BitmapPixelFormat.BGRA8, pix.width, pix.height)
        return await motor.recognize_async(bmp)

    for i, pagina in enumerate(doc):
        if len(pagina.get_text().strip()) < 20:  # páginas que já têm texto ficam como estão
            pagina.remove_rotation()
            dpi = min(300, int(OcrEngine.max_image_dimension * 72 / max(pagina.rect.width, pagina.rect.height)))
            resultado = asyncio.run(ler(pagina.get_pixmap(dpi=dpi, alpha=False)))
            k = 72 / dpi
            camada = pymupdf.TextWriter(pagina.rect)
            escreveu = False
            for linha in resultado.lines:
                for p in linha.words:
                    c = p.bounding_rect
                    largura = fonte.text_length(p.text, 1)
                    if largura <= 0:
                        continue
                    # O tamanho da letra faz a palavra invisível cobrir a palavra da foto.
                    camada.append((c.x * k, (c.y + c.height * 0.85) * k), p.text + " ", font=fonte, fontsize=c.width * k / largura)
                    escreveu, palavras = True, palavras + 1
            if escreveu:
                camada.write_text(pagina, render_mode=3)
            lidas += 1
        dizer(progresso=(i + 1) / len(doc) * 0.95)
    doc.save(Path(pasta, "resultado.pdf"), **_SALVAR)
    if not lidas:
        nota = "Este PDF já tinha texto; nada mudou."
    elif not palavras:
        nota = "Nenhum texto foi encontrado nas páginas."
    else:
        nota = "Agora dá para buscar, selecionar e copiar o texto."
    return {"arquivo": "resultado.pdf", "info": _info(len(doc), nota=nota)}


def senha(dizer, entrada: str, pasta: str, acao: str, senha: str) -> dict:
    saida = Path(pasta, "resultado.pdf")
    if acao == "proteger":
        doc = _abrir(entrada)
        doc.save(saida, encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=senha, owner_pw=senha, **_SALVAR)
        return {"arquivo": saida.name, "info": _info(len(doc), nota="Guarde a senha: sem ela não dá para abrir.")}
    try:
        doc = pymupdf.open(entrada, filetype="pdf")
    except Exception as e:
        raise ErroTarefa("Não deu para ler este PDF. Ele pode estar corrompido.") from e
    if not doc.needs_pass and not doc.is_encrypted and not doc.metadata.get("encryption"):
        raise ErroTarefa("Este PDF não tem senha.")
    if doc.needs_pass and not doc.authenticate(senha):
        raise ErroTarefa("A senha não confere.")
    doc.save(saida, encryption=pymupdf.PDF_ENCRYPT_NONE, **_SALVAR)
    return {"arquivo": saida.name, "info": _info(len(doc), nota="Agora abre sem senha.")}


def previa(dizer, entrada: str, saida: str, lado: int) -> None:
    p = _abrir(entrada)[0]
    escala = lado / max(p.rect.width, p.rect.height)
    buffer = io.BytesIO()
    p.get_pixmap(matrix=pymupdf.Matrix(escala, escala), alpha=False).pil_image().save(buffer, "WEBP", quality=88)
    Path(saida).write_bytes(buffer.getvalue())

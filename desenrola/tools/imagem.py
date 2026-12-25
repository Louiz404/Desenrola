"""Compressão e conversão de imagens com libvips (MozJPEG, libimagequant, WebP, AVIF)."""

from __future__ import annotations

import io
import shutil
from pathlib import Path
from typing import Literal

import pyvips
from pydantic import BaseModel, Field

from ..contexto import Contexto

# Cada tarefa é única; guardar operações em cache só gastaria memória.
pyvips.cache_set_max(0)
# O conteúdo manda, não a extensão: um SVG chamado foto.png não pode chegar a um leitor frágil.
pyvips.voperation.block_untrusted_set(True)

EXTENSOES = {
    ".jpg", ".jpeg", ".jfif", ".png", ".webp", ".avif", ".gif",
    ".tif", ".tiff", ".bmp", ".heic", ".heif",
}  # fmt: skip

# Formatos que o libvips embutido não abre: passam antes pelo Pillow.
_VIA_PILLOW = {".heic", ".heif", ".bmp"}
_CANONICO = {
    ".jpg": "jpg", ".jpeg": "jpg", ".jfif": "jpg", ".png": "png",
    ".webp": "webp", ".avif": "avif", ".gif": "gif",
}  # fmt: skip

_QUALIDADE = {
    "maxima": {"jpg": 90, "webp": 90, "avif": 75, "png": None},
    "equilibrada": {"jpg": 78, "webp": 78, "avif": 55, "png": 85},
    "forte": {"jpg": 60, "webp": 58, "avif": 40, "png": 60},
}


class Opcoes(BaseModel):
    formato: Literal["manter", "jpg", "png", "webp", "avif"] = "manter"
    nivel: Literal["maxima", "equilibrada", "forte"] = "equilibrada"
    lado_max: int | None = Field(default=None, ge=16, le=16000)
    manter_metadados: bool = False


def abrir(caminho: Path, animada: bool = False) -> pyvips.Image:
    if caminho.suffix.lower() in _VIA_PILLOW:
        return _abrir_pillow(caminho)
    # Sempre pela memória: aberto por caminho, o libvips segura o arquivo e o
    # Windows não deixa apagá-lo nem sobrescrevê-lo.
    dados = caminho.read_bytes()
    return pyvips.Image.new_from_buffer(dados, "", n=-1) if animada else pyvips.Image.new_from_buffer(dados, "")


def _abrir_pillow(caminho: Path) -> pyvips.Image:
    import pillow_heif
    from PIL import Image

    pillow_heif.register_heif_opener()
    with Image.open(caminho) as im:
        alfa = "A" in im.getbands() or "transparency" in im.info
        convertida = im.convert("RGBA" if alfa else "RGB")
        # PNG sem compressão serve de ponte e leva junto perfil de cor e EXIF.
        ponte = io.BytesIO()
        extras = {k: im.info[k] for k in ("icc_profile", "exif") if im.info.get(k)}
        convertida.save(ponte, "PNG", compress_level=0, **extras)
    return pyvips.Image.new_from_buffer(ponte.getvalue(), "")


def _normalizar(img: pyvips.Image) -> pyvips.Image:
    """Aplica a rotação do EXIF e leva tudo para sRGB de 8 bits."""
    img = img.autorot()
    if "icc-profile-data" in img.get_fields():
        try:
            img = img.icc_transform("srgb", embedded=True, intent="perceptual").copy_memory()
        except pyvips.Error:
            pass  # perfil corrompido: segue com a conversão genérica
    if img.interpretation != "srgb":
        img = img.colourspace("srgb")
    if img.format != "uchar":
        img = img.cast("uchar")
    return img


def _paginas(caminho: Path) -> int:
    if caminho.suffix.lower() not in {".gif", ".webp"}:
        return 1
    img = abrir(caminho)
    return img.get("n-pages") if "n-pages" in img.get_fields() else 1


def _codificar(img: pyvips.Image, formato: str, nivel: str, manter: bool) -> bytes:
    q = _QUALIDADE[nivel].get(formato)
    keep = "all" if manter else "none"
    if formato == "jpg":
        if img.hasalpha():
            img = img.flatten(background=[255, 255, 255])
        return img.jpegsave_buffer(
            Q=q, keep=keep, optimize_coding=True, interlace=True, trellis_quant=True,
            overshoot_deringing=True, optimize_scans=True, quant_table=3,
        )  # fmt: skip
    if formato == "png":
        if q is None:
            return img.pngsave_buffer(keep=keep, compression=9, filter="all")
        # Acima de 4 fica ~8x mais lento para ganhar ~17%: só compensa em imagem pequena.
        esforco = 7 if img.width * img.height <= 500_000 else 4
        return img.pngsave_buffer(keep=keep, compression=9, palette=True, Q=q, dither=1.0, effort=esforco)
    if formato == "webp":
        return img.webpsave_buffer(Q=q, keep=keep, effort=5, smart_subsample=True)
    if formato == "avif":
        return img.heifsave_buffer(compression="av1", Q=q, keep=keep, effort=4)
    if formato == "gif":
        erro = {"maxima": 0, "equilibrada": 4, "forte": 12}[nivel]
        return img.gifsave_buffer(keep=keep, effort=8, interframe_maxerror=erro)
    raise ValueError(f"Formato desconhecido: {formato}")


def _tem_metadados(img: pyvips.Image) -> bool:
    campos = set(img.get_fields())
    return bool(campos & {"exif-data", "xmp-data", "iptc-data"}) or any(
        c.startswith("png-comment") for c in campos
    )


def limpar_metadados(dados: bytes, formato: str) -> bytes | None:
    """Remove metadados sem recomprimir. None quando não dá para fazer com segurança."""
    try:
        if formato == "jpg":
            return _limpar_jpeg(dados)
        if formato == "png":
            return _limpar_png(dados)
    except (IndexError, ValueError):
        pass
    return None


def _limpar_jpeg(d: bytes) -> bytes:
    if d[:2] != b"\xff\xd8":
        raise ValueError("não é JPEG")
    saida, i = bytearray(d[:2]), 2
    while True:
        if d[i] != 0xFF:
            raise ValueError("marcador inválido")
        while d[i + 1] == 0xFF:
            i += 1
        marca = d[i + 1]
        if marca == 0xD9:  # fim; ignora o que vier depois (miniaturas, mapas HDR)
            return bytes(saida + b"\xff\xd9")
        fim = i + 2 + int.from_bytes(d[i + 2 : i + 4], "big")
        corpo = d[i + 4 : fim]
        # Fica com JFIF (APP0), perfil ICC (APP2) e Adobe (APP14), que afetam as cores.
        manter = (
            not (0xE0 <= marca <= 0xEF or marca == 0xFE)
            or marca in (0xE0, 0xEE)
            or (marca == 0xE2 and corpo.startswith(b"ICC_PROFILE"))
        )
        if marca == 0xDA:  # dados comprimidos: vão até o próximo marcador real
            while not (d[fim] == 0xFF and d[fim + 1] != 0 and not 0xD0 <= d[fim + 1] <= 0xD7):
                fim += 1
        if manter:
            saida += d[i:fim]
        i = fim


def _limpar_png(d: bytes) -> bytes:
    if d[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("não é PNG")
    saida, i = bytearray(d[:8]), 8
    while True:
        fim = i + 12 + int.from_bytes(d[i : i + 4], "big")
        tipo = d[i + 4 : i + 8]
        if len(tipo) < 4 or fim > len(d):
            raise ValueError("PNG truncado")
        if tipo not in {b"eXIf", b"tEXt", b"iTXt", b"zTXt", b"tIME"}:
            saida += d[i:fim]
        i = fim
        if tipo == b"IEND":
            return bytes(saida)


def processar(entrada: Path, pasta: Path, bruto: dict, _ctx: Contexto | None = None) -> dict:
    op = Opcoes.model_validate(bruto)
    origem = _CANONICO.get(entrada.suffix.lower())
    paginas = _paginas(entrada)

    original = abrir(entrada)
    if op.formato != "manter":
        formato = op.formato
    else:
        formato = origem or ("png" if original.hasalpha() else "jpg")

    animada = paginas > 1 and formato in {"gif", "webp"}
    img = abrir(entrada, animada=True) if animada else original
    nota = "Só o primeiro quadro da animação foi usado." if paginas > 1 and not animada else None

    girada = "orientation" in img.get_fields() and img.get("orientation") != 1
    tinha_metadados = _tem_metadados(img)
    if not animada:
        img = _normalizar(img)
    largura, altura = img.width, img.get_page_height() if animada else img.height

    redimensionou = bool(op.lado_max and max(largura, altura) > op.lado_max)
    if redimensionou:
        if animada:
            img = _redimensionar_animada(entrada, op.lado_max)
        else:
            img = img.thumbnail_image(op.lado_max, height=op.lado_max, size="down")

    dados = _codificar(img, formato, op.nivel, op.manter_metadados)

    # Nunca devolver um arquivo maior que o original no mesmo formato.
    if formato == origem and not redimensionou and len(dados) >= entrada.stat().st_size:
        alternativa: bytes | None = entrada.read_bytes()
        if tinha_metadados and not op.manter_metadados:
            alternativa = None if girada else limpar_metadados(alternativa, formato)
        if alternativa is not None and len(alternativa) <= len(dados):
            dados = alternativa
            nota = "Já estava otimizada: a imagem foi mantida sem recompressão."

    saida = pasta / f"resultado.{formato}"
    saida.write_bytes(dados)
    final = pyvips.Image.new_from_buffer(dados, "")
    return {
        "arquivo": saida.name,
        "nome": f"{Path(entrada.name).stem}.{formato}",
        "info": {
            "de": [largura, altura],
            "para": [final.width, final.height],
            "formato": formato,
            "nota": nota,
        },
    }


def _redimensionar_animada(entrada: Path, lado: int) -> pyvips.Image:
    # O thumbnail do libvips trata cada quadro separadamente quando recebe n=-1.
    return pyvips.Image.thumbnail_buffer(
        entrada.read_bytes(), lado, height=lado, size="down", option_string="n=-1"
    )


def previa(entrada: Path, saida: Path, lado: int) -> None:
    """Versão WebP para exibir no navegador (inclusive HEIC e TIFF)."""
    img = _normalizar(abrir(entrada))
    img = img.thumbnail_image(lado, height=lado, size="down")
    parcial = saida.with_suffix(".parcial")
    parcial.write_bytes(img.webpsave_buffer(Q=88, keep="none", effort=2))
    shutil.move(parcial, saida)

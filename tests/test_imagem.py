import io
import random

import pytest
import pyvips
from PIL import Image, ImageFilter

from desenrola.tools.imagem import limpar_metadados, processar


def foto(w=640, h=480, modo="RGB"):
    """Ruído suavizado: se comporta como foto na compressão."""
    r = random.Random(1)
    pequena = Image.frombytes("RGB", (w // 8, h // 8), r.randbytes((w // 8) * (h // 8) * 3))
    return pequena.resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(1)).convert(modo)


def exif_gps(orientacao=1):
    e = Image.Exif()
    e[0x0112] = orientacao
    e[0x010F] = "MarcaSecreta"
    return e


def rodar(tmp_path, im, nome, opcoes=None, **salvar):
    if nome.endswith((".heic",)):
        import pillow_heif

        pillow_heif.register_heif_opener()
    entrada = tmp_path / nome
    im.save(entrada, **salvar)
    r = processar(entrada, tmp_path, opcoes or {})
    caminho = tmp_path / r["arquivo"]
    saida = Image.open(caminho)
    saida.load()
    return entrada, caminho, saida, r


@pytest.mark.parametrize("nome", ["a.jpg", "a.png", "a.webp"])
@pytest.mark.parametrize("nivel", ["equilibrada", "forte"])
def test_reduz_mantendo_formato(tmp_path, nome, nivel):
    extra = {} if nome.endswith("png") else {"quality": 96}
    entrada, saida, im, r = rodar(tmp_path, foto(), nome, {"nivel": nivel}, **extra)
    assert saida.stat().st_size < entrada.stat().st_size * 0.8
    assert im.size == (640, 480)
    assert r["nome"] == nome


@pytest.mark.parametrize("formato,pil", [("jpg", "JPEG"), ("png", "PNG"), ("webp", "WEBP"), ("avif", "AVIF")])
def test_converte(tmp_path, formato, pil):
    _, _, im, r = rodar(tmp_path, foto(), "a.bmp", {"formato": formato})
    assert im.format == pil and r["nome"] == f"a.{formato}"


@pytest.mark.parametrize("nome", ["a.heic", "a.tiff", "a.bmp"])
def test_formatos_sem_saida_propria_viram_jpg(tmp_path, nome):
    _, _, im, _ = rodar(tmp_path, foto(), nome)
    assert im.format == "JPEG"


def test_png_maxima_e_sem_perda(tmp_path):
    original = foto()
    _, _, im, _ = rodar(tmp_path, original, "a.png", {"nivel": "maxima"})
    assert im.convert("RGB").tobytes() == original.tobytes()


def test_transparencia(tmp_path):
    im = foto(modo="RGBA")
    im.putalpha(Image.new("L", im.size, 0))
    _, _, png, _ = rodar(tmp_path, im, "a.png")
    assert png.convert("RGBA").getpixel((5, 5))[3] == 0
    _, _, jpg, _ = rodar(tmp_path, im, "b.png", {"formato": "jpg"})
    assert min(jpg.getpixel((5, 5))) > 250  # fundo branco, não preto


def test_redimensiona_sem_ampliar(tmp_path):
    _, _, im, _ = rodar(tmp_path, foto(), "a.jpg", {"lado_max": 320})
    assert im.size == (320, 240)
    _, _, im, _ = rodar(tmp_path, foto(), "b.jpg", {"lado_max": 5000})
    assert im.size == (640, 480)


def test_aplica_rotacao_do_exif(tmp_path):
    _, _, im, _ = rodar(tmp_path, foto(), "a.jpg", exif=exif_gps(6), quality=96)
    assert im.size == (480, 640)
    assert im.getexif().get(0x0112, 1) == 1


@pytest.mark.parametrize("nome", ["a.jpg", "a.png", "a.webp", "a.heic"])
def test_metadados(tmp_path, nome):
    _, saida, _, _ = rodar(tmp_path, foto(), nome, exif=exif_gps())
    assert b"MarcaSecreta" not in saida.read_bytes()
    _, saida, _, _ = rodar(tmp_path, foto(), nome, {"manter_metadados": True}, exif=exif_gps())
    assert b"MarcaSecreta" in saida.read_bytes()


def test_nunca_aumenta_e_ainda_limpa_metadados(tmp_path):
    entrada, saida, im, r = rodar(
        tmp_path, foto(), "a.jpg", {"nivel": "maxima"}, quality=20, exif=exif_gps(), progressive=True
    )
    assert saida.stat().st_size <= entrada.stat().st_size
    assert "otimizada" in r["info"]["nota"]
    assert b"MarcaSecreta" not in saida.read_bytes()
    assert im.tobytes() == Image.open(entrada).tobytes()  # mesmos pixels


def test_limpar_jpeg_descarta_dados_apos_o_fim():
    b = io.BytesIO()
    foto(64, 64).save(b, "JPEG")
    assert limpar_metadados(b.getvalue() + b"LIXO", "jpg") == b.getvalue()
    assert limpar_metadados(b.getvalue()[:200], "jpg") is None


def animacao(tmp_path):
    quadros = [Image.new("RGB", (200, 100), c) for c in ("red", "green", "blue")]
    return quadros[0], {"save_all": True, "append_images": quadros[1:], "duration": 100, "loop": 0}


@pytest.mark.parametrize("formato", ["manter", "webp"])
def test_animacao_continua_animada(tmp_path, formato):
    im, salvar = animacao(tmp_path)
    _, _, saida, r = rodar(tmp_path, im, "a.gif", {"formato": formato, "lado_max": 100}, **salvar)
    assert saida.n_frames == 3
    assert saida.size == (100, 50)
    assert r["info"]["para"] == [100, 50]


def test_animacao_para_formato_parado_avisa(tmp_path):
    im, salvar = animacao(tmp_path)
    _, _, _, r = rodar(tmp_path, im, "a.gif", {"formato": "jpg"}, **salvar)
    assert "primeiro quadro" in r["info"]["nota"]


def test_cmyk(tmp_path):
    _, _, im, _ = rodar(tmp_path, foto(modo="CMYK"), "a.jpg", quality=96)
    assert im.mode == "RGB"


def test_svg_disfarcado_e_recusado(tmp_path):
    e = tmp_path / "a.png"
    e.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="9" height="9"><rect width="9" height="9"/></svg>')
    with pytest.raises(pyvips.Error):
        processar(e, tmp_path, {})

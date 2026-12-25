import threading
import time

import cv2
import numpy as np
import pytest
from PIL import Image

from desenrola.contexto import Cancelada, Contexto, ErroTarefa
from desenrola.tools import fundo

pytestmark = pytest.mark.skipif(not fundo._modelo().exists(), reason="modelo não baixado")


@pytest.fixture(scope="module", autouse=True)
def encerra():
    yield
    fundo.motor.fechar()


def cena(lado=1400):
    """Boneco vermelho com cabelo fino sobre fundo verde. Devolve a imagem e o recorte verdadeiro."""
    k = 2
    n = lado * k
    a = np.zeros((n, n), np.uint8)
    c = n // 2
    cv2.ellipse(a, (c, int(n * 0.95)), (int(n * 0.28), int(n * 0.32)), 0, 0, 360, 255, -1)
    cv2.circle(a, (c, int(n * 0.42)), int(n * 0.15), 255, -1)
    rng = np.random.default_rng(3)
    for g in rng.uniform(200, 340, 90):
        r, t = n * rng.uniform(0.17, 0.21), np.deg2rad(g)
        cv2.line(a, (c, int(n * 0.42)), (int(c + r * np.cos(t)), int(n * 0.42 + r * np.sin(t))), 255, 5, cv2.LINE_AA)
    a = cv2.resize(a, (lado, lado), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    y, x = np.mgrid[0:lado, 0:lado] / lado
    tras = np.dstack([40 + 30 * x, 150 + 60 * y, 60 + 30 * x])
    frente = np.dstack([200 - 40 * y, 50 + 20 * x, 40 + 0 * x])
    return (frente * a[..., None] + tras * (1 - a[..., None])).round().astype(np.uint8), a


def rodar(tmp_path, entrada, **op):
    r = fundo.remover(entrada, tmp_path, fundo.Opcoes(**op).model_dump(), Contexto())
    return Image.open(tmp_path / r["arquivo"]), r


def test_recorta_com_precisao_e_sem_halo(tmp_path):
    img, verdade = cena()
    Image.fromarray(img).save(tmp_path / "a.png")
    saida, r = rodar(tmp_path, tmp_path / "a.png")
    rgba = np.asarray(saida)
    alfa = rgba[..., 3] / 255
    assert saida.size == (1400, 1400) and r["nome"] == "a (sem fundo).png"
    assert np.abs(alfa - verdade).mean() < 0.02
    borda = (alfa > 0.2) & (alfa < 0.8) & (verdade > 0)
    verde = lambda p: (p[..., 1].astype(int) - p[..., 0])[borda].mean()  # noqa: E731
    assert verde(rgba) < verde(img) - 20  # a borda perde a cor do fundo antigo


def test_fundos_formatos_e_corte(tmp_path):
    img, _ = cena(900)
    Image.fromarray(img).save(tmp_path / "a.jpg", quality=95)
    saida, r = rodar(tmp_path, tmp_path / "a.jpg", fundo="branco", formato="jpg")
    assert saida.format == "JPEG" and min(saida.getpixel((5, 5))) > 250
    saida, _ = rodar(tmp_path, tmp_path / "a.jpg", fundo="desfocado", formato="webp")
    assert saida.format == "WEBP" and saida.getpixel((5, 5))[1] > 120
    saida, r = rodar(tmp_path, tmp_path / "a.jpg", aparar=True)
    assert saida.width < 700 and r["info"]["de"] == [900, 900]
    assert fundo.Opcoes(formato="jpg").formato == "png"


def test_foto_girada_e_transparencia_existente(tmp_path):
    img, _ = cena(900)
    exif = Image.Exif()
    exif[0x0112] = 6
    Image.fromarray(np.rot90(img)[:, :800].copy()).save(tmp_path / "a.jpg", exif=exif)
    saida, _ = rodar(tmp_path, tmp_path / "a.jpg")
    assert saida.size == (900, 800)
    rgba = np.dstack([img, np.full((900, 900), 255, np.uint8)])
    rgba[:, 450:, 3] = 0
    Image.fromarray(rgba).save(tmp_path / "b.png")
    saida, _ = rodar(tmp_path, tmp_path / "b.png")
    assert np.asarray(saida)[:, 455:, 3].max() == 0


def test_erros_nao_derrubam_o_motor(tmp_path):
    Image.new("RGB", (600, 600), "gray").save(tmp_path / "a.png")
    with pytest.raises(ErroTarefa, match="destaque"):
        rodar(tmp_path, tmp_path / "a.png")
    (tmp_path / "b.png").write_bytes(b"nada")
    with pytest.raises(RuntimeError):
        rodar(tmp_path, tmp_path / "b.png")
    assert fundo.motor._processo is not None  # o modelo continua carregado
    img, _ = cena(600)
    Image.fromarray(img).save(tmp_path / "c.png")
    ctx = Contexto()
    threading.Timer(0.3, ctx.cancelar).start()
    inicio = time.monotonic()
    with pytest.raises(Cancelada):
        fundo.remover(tmp_path / "c.png", tmp_path, fundo.Opcoes().model_dump(), ctx)
    assert time.monotonic() - inicio < 4 and fundo.motor._processo is None


def test_devolve_a_memoria_depois_de_parado(tmp_path, monkeypatch):
    monkeypatch.setattr(fundo, "OCIOSO", 0.5)
    img, _ = cena(600)
    Image.fromarray(img).save(tmp_path / "a.png")
    rodar(tmp_path, tmp_path / "a.png")
    time.sleep(1.5)
    assert fundo.motor._processo is None

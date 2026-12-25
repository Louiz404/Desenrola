import io
import subprocess
import time
import uuid
import zipfile

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from desenrola.app import criar_app, nome_seguro


@pytest.fixture
def api(tmp_path):
    with TestClient(criar_app(tmp_path)) as c:
        yield c


def png(cor="red"):
    b = io.BytesIO()
    Image.new("RGB", (300, 200), cor).save(b, "PNG")
    return b.getvalue()


def enviar(api, *arquivos, nome="a.png", lote=None, opcoes=None, ferramenta="imagem", **kw):
    """Manda um ou mais arquivos e inicia. Devolve a primeira resposta que falhar, ou a do início."""
    envio = uuid.uuid4()
    for i, dados in enumerate(arquivos):
        r = api.put(f"/api/envios/{envio}/{i}", content=dados, params={"nome": nome}, **kw)
        if r.status_code != 201:
            return r
    corpo = {"ferramenta": ferramenta, "lote": lote or str(uuid.uuid4()), "opcoes": opcoes or {}}
    return api.post(f"/api/envios/{envio}/iniciar", json=corpo, **kw)


def esperar(api):
    for _ in range(200):
        ts = api.get("/api/tarefas").json()
        if all(t["estado"] in ("pronta", "erro", "cancelada") for t in ts):
            return ts
        time.sleep(0.05)
    raise AssertionError("tarefas não terminaram")


def test_fluxo_completo(api, tmp_path):
    lote = str(uuid.uuid4())
    for cor in ("red", "blue"):
        assert enviar(api, png(cor), nome="férias.png", lote=lote, opcoes={"formato": "webp"}).status_code == 201
    ts = esperar(api)
    assert [t["estado"] for t in ts] == ["pronta"] * 2

    r = api.get(f"/api/tarefas/{ts[0]['id']}/resultado?baixar=true")
    assert Image.open(io.BytesIO(r.content)).format == "WEBP"
    assert "attachment" in r.headers["content-disposition"]
    assert api.get(f"/api/tarefas/{ts[0]['id']}/previa").status_code == 200

    z = zipfile.ZipFile(io.BytesIO(api.get(f"/api/lotes/{lote}/zip").content))
    assert z.namelist() == ["férias.webp", "férias (2).webp"]

    assert api.delete(f"/api/lotes/{lote}").json() == {"apagadas": 2}
    assert api.get("/api/tarefas").json() == []
    assert list((tmp_path / "arquivos").iterdir()) == []


def test_arquivo_corrompido_vira_erro(api):
    enviar(api, b"isto nao e uma imagem")
    [t] = esperar(api)
    assert t["estado"] == "erro" and "corrompido" in t["erro"]


def test_recusas(api):
    assert enviar(api, b"x", nome="a.exe").status_code == 415
    assert enviar(api, png(), opcoes={"lado_max": -1}).status_code == 422
    assert enviar(api, png(), headers={"Origin": "https://malicioso.com"}).status_code == 403
    assert enviar(api, png(), headers={"Host": "malicioso.com"}).status_code == 400
    assert enviar(api, png(), headers={"Origin": "http://localhost:8420"}).status_code == 201


def test_recusa_limpa_o_disco(api, tmp_path):
    assert enviar(api, png(), ferramenta="video").status_code == 415
    assert enviar(api, png(), png()).status_code == 400  # imagem não junta vários
    assert not list((tmp_path / "arquivos").iterdir())


def test_senha_nao_fica_no_historico(api, tmp_path):
    import pymupdf

    doc = pymupdf.open()
    doc.new_page()
    enviar(api, doc.tobytes(), nome="a.pdf", ferramenta="pdf_senha", opcoes={"acao": "proteger", "senha": "segredo-123"})
    [t] = esperar(api)
    assert t["estado"] == "pronta" and "senha" not in t["opcoes"]
    assert not any(b"segredo-123" in f.read_bytes() for f in tmp_path.glob("historico.db*"))


def test_junta_varios_na_ordem(api):
    enviar(api, png("red"), png("blue"), png("green"), nome="foto.png", ferramenta="pdf_juntar")
    [t] = esperar(api)
    assert t["nome"] == "foto.png e mais 2" and t["info"]["paginas"] == 3
    assert api.get(f"/api/tarefas/{t['id']}/previa").status_code == 200


def video_longo(tmp_path):
    from desenrola.tools.ffmpeg import _programa

    v = tmp_path / "longo.mp4"
    subprocess.run(
        [_programa("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1920x1080:r=60:d=40",
         "-c:v", "libx264", "-preset", "ultrafast", str(v)], check=True,
    )  # fmt: skip
    return v.read_bytes()


def esperar_progresso(api):
    for _ in range(200):
        [t] = api.get("/api/tarefas").json()
        if t["progresso"]:
            return t
        time.sleep(0.05)
    raise AssertionError("sem progresso")


def test_progresso_cancelamento_e_exclusao(tmp_path):
    dados = video_longo(tmp_path)
    with TestClient(criar_app(tmp_path / "d")) as api:
        enviar(api, dados, nome="v.mp4", ferramenta="video")
        t = esperar_progresso(api)
        assert t["estado"] == "rodando" and 0 < t["progresso"] < 1
        api.post(f"/api/tarefas/{t['id']}/cancelar")
        assert esperar(api)[0]["estado"] == "cancelada"
        assert not list((tmp_path / "d/arquivos" / t["id"]).glob("resultado*"))
        api.delete(f"/api/lotes/{t['lote']}")

        # Apagar enquanto roda também para o FFmpeg e limpa o disco.
        enviar(api, dados, nome="v.mp4", ferramenta="video")
        t = esperar_progresso(api)
        api.delete(f"/api/lotes/{t['lote']}")
        for _ in range(100):
            if not list((tmp_path / "d/arquivos").iterdir()):
                break
            time.sleep(0.05)
        assert not list((tmp_path / "d/arquivos").iterdir())

        # Fechar no meio não perde a tarefa.
        enviar(api, dados, nome="v.mp4", ferramenta="video", opcoes={"fim": 1})
        enviar(api, dados, nome="v.mp4", ferramenta="video", opcoes={"fim": 1})
    with TestClient(criar_app(tmp_path / "d")) as api:
        assert [t["estado"] for t in esperar(api)] == ["pronta"] * 2


def test_retoma_fila_apos_reinicio(tmp_path):
    with TestClient(criar_app(tmp_path)) as c:
        enviar(c, png())
        esperar(c)
    import sqlite3

    db = sqlite3.connect(tmp_path / "historico.db")
    with db:
        db.execute("UPDATE tarefas SET estado='rodando'")
    db.close()
    with TestClient(criar_app(tmp_path)) as c:
        assert esperar(c)[0]["estado"] == "pronta"


@pytest.mark.parametrize(
    "entrada,saida",
    [
        ("../../x.png", "x.png"),
        ("C:\\a\\b.png", "b.png"),
        ("con.png", "_con.png"),
        ('a:b"c.png', "a_b_c.png"),
        ("a" * 300 + ".jpeg", "a" * 120 + ".jpeg"),
    ],
)
def test_nome_seguro(entrada, saida):
    assert nome_seguro(entrada) == saida


def test_transcricao_so_existe_quando_pronta(api):
    enviar(api, png())
    [t] = esperar(api)
    assert api.get(f"/api/tarefas/{t['id']}/transcricao").status_code == 409
    assert api.get(f"/api/tarefas/{t['id']}/transcricao/pdf").status_code == 422

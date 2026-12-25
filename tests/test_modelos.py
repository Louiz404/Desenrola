import hashlib
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi.testclient import TestClient

from desenrola import modelos
from desenrola.app import criar_app

CONTEUDO = bytes(range(256)) * 8000


@pytest.fixture
def loja(tmp_path, monkeypatch):
    """Um site de mentira, que atende pedidos parciais, e um modelo que mora nele."""
    pedidos = []

    class Site(BaseHTTPRequestHandler):
        corpo, corte = CONTEUDO, None

        def do_GET(self):
            faixa = self.headers.get("Range")
            pedidos.append(faixa)
            de = int(faixa[6:-1]) if faixa else 0
            self.send_response(206 if faixa else 200)
            self.send_header("Content-Length", str(len(Site.corpo) - de))
            self.end_headers()
            self.wfile.write(Site.corpo[de : Site.corte])

        def log_message(self, *a):
            pass

    s = HTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(modelos, "MODELOS", tmp_path)
    m = modelos.Modelo(
        [modelos.Arquivo("m.bin", f"http://127.0.0.1:{s.server_port}/", len(CONTEUDO), hashlib.sha256(CONTEUDO).hexdigest())],
        (tmp_path / "m.bin").exists,
    )
    monkeypatch.setitem(modelos.MODELOS_IA, "fundo", m)
    yield Site, m, pedidos, tmp_path
    s.shutdown()


def baixar():
    modelos.baixar("fundo")
    for _ in range(200):
        if not modelos.baixando():
            return modelos.situacao()["fundo"]
        time.sleep(0.02)
    raise AssertionError("não terminou")


def test_baixa_e_confere(loja):
    assert modelos.situacao()["fundo"]["estado"] == "falta"
    assert baixar()["estado"] == "pronto"
    assert (loja[3] / "m.bin").read_bytes() == CONTEUDO
    assert baixar()["estado"] == "pronto" and len(loja[2]) == 1  # não baixa de novo


def test_continua_de_onde_parou(loja):
    site, _, pedidos, pasta = loja
    site.corte = 700_000
    r = baixar()
    assert r["estado"] == "falta" and "conexão" in r["erro"]
    site.corte = None
    r = baixar()
    assert r["estado"] == "pronto" and r["erro"] is None
    assert pedidos == [None, "bytes=700000-"]
    assert (pasta / "m.bin").read_bytes() == CONTEUDO


def test_arquivo_trocado_e_descartado(loja):
    site, _, _, pasta = loja
    site.corpo = CONTEUDO[:-1] + b"x"
    r = baixar()
    assert r["estado"] == "falta" and "diferente" in r["erro"]
    assert not list(pasta.iterdir())


def test_api(loja, tmp_path):
    with TestClient(criar_app(tmp_path / "dados"), base_url="http://localhost") as c:
        assert c.get("/api/models").json()["fundo"]["estado"] == "falta"
        assert c.post("/api/models/outro/download").status_code == 422
        assert c.post("/api/models/fundo/download", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
        assert c.post("/api/window").status_code in (404, 405)  # só existe no programa instalado

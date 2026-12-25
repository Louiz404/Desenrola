"""O programa instalado: servidor escondido e uma janela própria. Quando a janela fecha, tudo encerra."""

from __future__ import annotations

import logging
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

from . import modelos
from .app import criar_app
from .pastas import CASA

log = logging.getLogger("desenrola")
PORTA = 8430  # diferente da usada pelo código-fonte, para os dois conviverem


def _navegador() -> Path | None:
    """O Edge já vem no Windows; o Chrome é o plano B."""
    for programa in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe"):
        for base in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
            if (p := Path(os.environ.get(base, "C:\\"), programa)).exists():
                return p
    return None


def _abrir(url: str) -> subprocess.Popen | None:
    """Com perfil próprio, o processo dura enquanto houver janela do Desenrola aberta."""
    if not (navegador := _navegador()):
        webbrowser.open(url)
        return None
    return subprocess.Popen([
        str(navegador), f"--app={url}", f"--user-data-dir={CASA / 'janela'}", "--window-size=1320,900",
        "--no-first-run", "--no-default-browser-check", "--disable-background-mode", "--disable-sync",
        "--disable-features=msImplicitSignin",
    ])  # fmt: skip


def _pedir_janela(porta: int) -> bool:
    """Se o Desenrola já está rodando, pede que ele mesmo abra a janela."""
    try:
        with urllib.request.urlopen(
            urllib.request.Request(f"http://127.0.0.1:{porta}/api/window", method="POST"), timeout=3
        ) as r:
            return r.read() == b'{"desenrola":true}'
    except (urllib.error.URLError, OSError):
        return False


def _livre(porta: int) -> int:
    for tentativa in (porta, 0):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", tentativa))
                return s.getsockname()[1]
            except OSError:
                continue
    raise OSError("nenhuma porta livre")


def main(dados: Path) -> None:
    CASA.mkdir(parents=True, exist_ok=True)
    if _pedir_janela(PORTA):
        return
    # Sem terminal não há onde escrever: os avisos vão para um arquivo, recomeçado a cada abertura.
    sys.stdout = sys.stderr = (CASA / "desenrola.log").open("w", encoding="utf-8", buffering=1)
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")

    porta = _livre(PORTA)
    pedida = threading.Event()
    app = criar_app(dados, abrir_janela=pedida.set)
    servidor = uvicorn.Server(uvicorn.Config(
        app, host="127.0.0.1", port=porta, log_level="warning", timeout_graceful_shutdown=3,
    ))  # fmt: skip
    fio = threading.Thread(target=servidor.run)
    fio.start()
    try:
        while not servidor.started:
            if not fio.is_alive():
                raise RuntimeError("o servidor não abriu")
            time.sleep(0.05)
        url = f"http://localhost:{porta}"
        janela = _abrir(url)
        while fio.is_alive():
            if pedida.wait(0.3):
                pedida.clear()
                nova = _abrir(url)
                if janela is None or janela.poll() is not None:
                    janela = nova
            # Sem janela, ainda termina o que estava fazendo.
            elif janela and janela.poll() is not None and not app.state.fila.ocupada() and not modelos.baixando():
                break
    finally:
        servidor.should_exit = True
        fio.join()

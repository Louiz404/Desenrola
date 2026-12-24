"""Inicia o servidor e abre o navegador: python -m desenrola"""

import argparse
import socket
import threading
import webbrowser
from pathlib import Path

import uvicorn

from .app import RAIZ, criar_app

PORTA = 8420


def main() -> None:
    p = argparse.ArgumentParser(prog="desenrola")
    p.add_argument("--porta", type=int, default=PORTA)
    p.add_argument("--sem-navegador", action="store_true")
    p.add_argument("--dados", type=Path, default=RAIZ / "dados", help="onde guardar arquivos e histórico")
    args = p.parse_args()
    url = f"http://localhost:{args.porta}"

    with socket.socket() as s:
        s.settimeout(0.5)
        ja_aberto = s.connect_ex(("127.0.0.1", args.porta)) == 0
    if ja_aberto:
        print(f"A porta {args.porta} já está em uso. Se for o Desenrola, ele está em {url}")
        if not args.sem_navegador:
            webbrowser.open(url)
        return

    if not args.sem_navegador:
        threading.Timer(1.2, webbrowser.open, [url]).start()
    print(f"Desenrola em {url}  (feche esta janela para encerrar)")
    uvicorn.run(criar_app(args.dados), host="127.0.0.1", port=args.porta, log_level="warning")


if __name__ == "__main__":
    main()

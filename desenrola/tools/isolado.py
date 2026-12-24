"""Chama uma função no processo filho, com progresso, cancelamento e tempo limite."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from ..contexto import Contexto, ErroTarefa

_RAIZ = Path(__file__).resolve().parents[2]
_DISCRETO = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)


def chamar(funcao: str, ctx: Contexto | None = None, limite: float | None = None, **args):
    ctx = ctx or Contexto()
    ctx.checar()
    args = {k: str(v) if isinstance(v, Path) else v for k, v in args.items()}
    ajudantes: list[int] = []  # processos do Office abertos pelo filho
    with tempfile.TemporaryFile() as erros:
        p = subprocess.Popen(
            [sys.executable, "-m", "desenrola.filho"], cwd=_RAIZ, encoding="utf-8",
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=erros,
            env={**os.environ, "PYTHONUTF8": "1", "PYTHONWARNINGS": "ignore"}, creationflags=_DISCRETO,
        )  # fmt: skip
        linhas: queue.Queue[str | None] = queue.Queue()

        def ler() -> None:
            for linha in p.stdout:
                linhas.put(linha)
            linhas.put(None)

        leitor = threading.Thread(target=ler, daemon=True)
        leitor.start()
        terminou = False
        inicio = time.monotonic()
        try:
            p.stdin.write(json.dumps({"funcao": funcao, "args": args}) + "\n")
            p.stdin.close()
            while True:
                ctx.checar()
                if limite and time.monotonic() - inicio > limite:
                    raise ErroTarefa("Demorou demais e foi interrompido. O arquivo pode ter senha ou estar corrompido.")
                try:
                    linha = linhas.get(timeout=0.2)
                except queue.Empty:
                    continue
                if linha is None:
                    p.wait()
                    erros.seek(0)
                    raise RuntimeError(erros.read().decode("utf-8", "replace")[-3000:] or f"código {p.returncode}")
                m = json.loads(linha)
                if "progresso" in m:
                    ctx.progresso(m["progresso"])
                elif "ajudante" in m:
                    ajudantes.append(m["ajudante"])
                elif "erro" in m:
                    terminou = True
                    raise ErroTarefa(m["erro"])
                elif "resultado" in m:
                    terminou = True
                    return m["resultado"]
        finally:
            if terminou:
                try:
                    p.wait(10)
                except subprocess.TimeoutExpired:
                    terminou = False
            if not terminou:
                # Cancelado enquanto o Office abria: espera ele se identificar, senão ficaria esquecido.
                prazo = time.monotonic() + 20
                while funcao == "office" and not ajudantes and time.monotonic() < prazo:
                    try:
                        linha = linhas.get(timeout=0.2)
                    except queue.Empty:
                        continue
                    if linha is None:
                        break
                    if "ajudante" in (m := json.loads(linha)):
                        ajudantes.append(m["ajudante"])
                if p.poll() is None:
                    p.kill()
                    p.wait()
                for pid in ajudantes:
                    subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True, creationflags=_DISCRETO)
            leitor.join(2)
            p.stdout.close()

"""Remoção de fundo. O modelo mora em um processo à parte (fundo_filho), reaproveitado durante o lote."""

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
from typing import Literal

from pydantic import BaseModel, model_validator

from ..contexto import Contexto, ErroTarefa
from ..pastas import MODELOS, RAIZ
from .isolado import _DISCRETO

MODELO = MODELOS / "birefnet.onnx"
MODELO_LEVE = MODELOS / "birefnet-leve.onnx"  # feito por otimizar_fundo: mesmo recorte, 5x mais rápido
OCIOSO = 15  # segundos até devolver a memória da placa de vídeo
LIMITE = 240


class Opcoes(BaseModel):
    fundo: Literal["transparente", "branco", "preto", "desfocado"] = "transparente"
    formato: Literal["png", "webp", "jpg"] = "png"
    aparar: bool = False

    @model_validator(mode="after")
    def _jpg_nao_tem_transparencia(self):
        if self.fundo == "transparente" and self.formato == "jpg":
            self.formato = "png"
        return self


def _modelo() -> Path:
    return MODELO_LEVE if MODELO_LEVE.exists() else MODELO


def pronto() -> bool:
    return _modelo().exists()


class _Falha(RuntimeError):
    """O arquivo não pôde ser processado, mas o processo do modelo continua bom."""


class _Motor:
    def __init__(self):
        self._trava = threading.Lock()
        self._processo: subprocess.Popen | None = None
        self._linhas: queue.Queue[str | None] = queue.Queue()
        self._erros = None
        self._relogio: threading.Timer | None = None

    def _abrir(self) -> None:
        self._erros = tempfile.TemporaryFile()
        self._linhas = linhas = queue.Queue()
        self._processo = p = subprocess.Popen(
            [sys.executable, "-m", "desenrola.tools.fundo_filho", str(_modelo())], cwd=RAIZ, encoding="utf-8",
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self._erros,
            env={**os.environ, "PYTHONUTF8": "1"}, creationflags=_DISCRETO,
        )  # fmt: skip

        def ler() -> None:
            with p.stdout:
                for linha in p.stdout:
                    linhas.put(linha)
            linhas.put(None)

        threading.Thread(target=ler, daemon=True).start()

    def _fechar(self) -> None:
        if p := self._processo:
            self._processo = None
            p.kill()
            p.wait()
            p.stdin.close()
            self._erros.close()

    def fechar(self) -> None:
        with self._trava:
            self._fechar()

    def pedir(self, ctx: Contexto, **pedido) -> dict:
        with self._trava:
            if self._relogio:
                self._relogio.cancel()
            try:
                resultado = self._pedir(ctx, pedido)
            except (ErroTarefa, _Falha):
                raise
            except BaseException:  # cancelada ou quebrada: não dá para confiar no estado do processo
                self._fechar()
                raise
            finally:
                if self._processo:
                    self._relogio = threading.Timer(OCIOSO, self.fechar)
                    self._relogio.daemon = True
                    self._relogio.start()
            return resultado

    def _pedir(self, ctx: Contexto, pedido: dict) -> dict:
        ctx.checar()
        if self._processo and self._processo.poll() is not None:
            self._fechar()
        if not self._processo:
            self._abrir()
        self._processo.stdin.write(json.dumps(pedido) + "\n")
        self._processo.stdin.flush()
        inicio = time.monotonic()
        while True:
            ctx.checar()
            if time.monotonic() - inicio > LIMITE:
                raise RuntimeError("tempo esgotado")
            try:
                linha = self._linhas.get(timeout=0.1)
            except queue.Empty:
                continue
            if linha is None:
                self._erros.seek(0)
                raise RuntimeError(self._erros.read().decode("utf-8", "replace")[-3000:])
            m = json.loads(linha)
            if "progresso" in m:
                ctx.progresso(m["progresso"])
            elif "erro" in m:
                raise ErroTarefa(m["erro"])
            elif "falha" in m:
                raise _Falha(m["falha"])
            else:
                return m["resultado"]


motor = _Motor()


def remover(entrada: Path, pasta: Path, op: dict, ctx: Contexto) -> dict:
    if not pronto():
        raise ErroTarefa("Falta baixar o modelo desta ferramenta. Abra a tela dela e toque em Baixar.")
    r = motor.pedir(ctx, entrada=str(entrada), pasta=str(pasta), **op)
    return {**r, "nome": f"{entrada.stem} (sem fundo){Path(r['arquivo']).suffix}"}

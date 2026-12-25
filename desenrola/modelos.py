"""Baixa os modelos de IA quando a pessoa pede, continua de onde parou e confere cada arquivo."""

from __future__ import annotations

import hashlib
import logging
import os
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field

from .pastas import MODELOS, RAIZ
from .tools import fundo, transcricao
from .tools.isolado import _DISCRETO

log = logging.getLogger("desenrola")
_HF = "https://huggingface.co"
_FOLGA = 1024**3


@dataclass(frozen=True)
class Arquivo:
    nome: str
    url: str
    tamanho: int
    sha256: str


@dataclass
class Modelo:
    arquivos: list[Arquivo]
    pronto: Callable[[], bool]
    preparar: Callable[[], None] = lambda: None
    fase: str | None = None  # "baixando", "conferindo" ou "preparando"
    baixado: int = 0
    erro: str | None = None
    parar: threading.Event = field(default_factory=threading.Event)

    @property
    def tamanho(self) -> int:
        return sum(a.tamanho for a in self.arquivos)


class _Parado(Exception):
    pass


class _Problema(Exception):
    """A mensagem é para a pessoa."""


def _acelerar_fundo() -> None:
    """Reescreve o modelo para gastar menos. Sem isso ele funciona do mesmo jeito, só que mais devagar."""
    r = subprocess.run(
        [sys.executable, "-m", "desenrola.tools.otimizar_fundo"], cwd=RAIZ, capture_output=True, encoding="utf-8",
        errors="replace", env={**os.environ, "PYTHONUTF8": "1"}, creationflags=_DISCRETO,
    )  # fmt: skip
    if r.returncode:
        log.warning("Não deu para otimizar o modelo de fundo: %s", r.stderr[-2000:])
    else:
        fundo.MODELO.unlink(missing_ok=True)  # a versão otimizada basta


MODELOS_IA = {
    "fundo": Modelo(
        [Arquivo(
            "birefnet.onnx",
            f"{_HF}/onnx-community/BiRefNet-ONNX/resolve/534d3c82d3bb8b2f0867db6dfbc3a525b8e42f67/onnx/model_fp16.onnx",
            489_666_272, "3654c741eb80bd926ada8fed1713b506ccf8d30eb1f6487e87eb9f234f33df09",
        )],
        fundo.pronto, _acelerar_fundo,
    ),
    "transcrever": Modelo(
        [
            Arquivo(
                "silero-vad.bin",
                f"{_HF}/ggml-org/whisper-vad/resolve/9ffd54a1e1ee413ddf265af9913beaf518d1639b/ggml-silero-v6.2.0.bin",
                885_098, "2aa269b785eeb53a82983a20501ddf7c1d9c48e33ab63a41391ac6c9f7fb6987",
            ),
            Arquivo(
                "whisper-large-v3.bin",
                f"{_HF}/ggerganov/whisper.cpp/resolve/5359861c739e955e79d9a303bcbc70fb988958b1/ggml-large-v3-q5_0.bin",
                1_081_140_203, "d75795ecff3f83b5faa89d1900604ad8c780abd5739fae406de19f23ecd98ad1",
            ),
        ],
        transcricao.pronto,
    ),
}  # fmt: skip

_trava = threading.Lock()


def situacao() -> dict[str, dict]:
    return {
        id: {
            "estado": m.fase or ("pronto" if m.pronto() else "falta"),
            "tamanho": m.tamanho, "baixado": m.baixado, "erro": m.erro,
        }
        for id, m in MODELOS_IA.items()
    }  # fmt: skip


def baixando() -> bool:
    return any(m.fase for m in MODELOS_IA.values())


def baixar(id: str) -> None:
    m = MODELOS_IA[id]
    with _trava:
        if m.fase or m.pronto():
            return
        m.fase, m.erro, m.baixado = "baixando", None, 0
        m.parar.clear()
    threading.Thread(target=_trabalhar, args=(m,), daemon=True).start()


def parar(id: str) -> None:
    MODELOS_IA[id].parar.set()


def _trabalhar(m: Modelo) -> None:
    try:
        MODELOS.mkdir(parents=True, exist_ok=True)
        for a in m.arquivos:
            _obter(a, m)
        m.fase = "preparando"
        m.preparar()
    except _Parado:
        pass  # o que já veio fica guardado para continuar depois
    except _Problema as e:
        m.erro = str(e)
    except (urllib.error.URLError, OSError) as e:
        log.warning("Download interrompido: %r", e)
        m.erro = "A conexão caiu. Tente de novo: ele continua de onde parou."
    except Exception:
        log.exception("Download falhou")
        m.erro = "Não deu para baixar. Tente de novo."
    finally:
        m.fase = None


def _obter(a: Arquivo, m: Modelo) -> None:
    destino, parte = MODELOS / a.nome, MODELOS / f"{a.nome}.parte"
    antes = m.baixado
    if destino.exists():
        m.baixado += a.tamanho
        return
    resumo = hashlib.sha256()
    tem = 0
    if parte.exists():
        m.fase = "conferindo"
        with parte.open("rb") as f:
            while bloco := f.read(1 << 22):
                if m.parar.is_set():
                    raise _Parado
                resumo.update(bloco)
                tem += len(bloco)
        m.fase = "baixando"
    if shutil.disk_usage(MODELOS).free < a.tamanho * 2 - tem + _FOLGA:
        raise _Problema("Não há espaço em disco suficiente.")
    m.baixado = antes + tem
    if tem < a.tamanho:
        pedido = urllib.request.Request(a.url, headers={"User-Agent": "Desenrola", **({"Range": f"bytes={tem}-"} if tem else {})})
        with urllib.request.urlopen(pedido, timeout=30) as r:
            if tem and r.status != 206:  # o servidor recomeçou do zero
                resumo, tem = hashlib.sha256(), 0
                m.baixado = antes
            with parte.open("ab" if tem else "wb") as f:
                while bloco := r.read(1 << 18):
                    if m.parar.is_set():
                        raise _Parado
                    f.write(bloco)
                    resumo.update(bloco)
                    tem += len(bloco)
                    m.baixado = antes + tem
                    if tem > a.tamanho:
                        break
    if tem < a.tamanho:
        raise OSError(f"{a.nome}: vieram {tem} de {a.tamanho} bytes")
    if tem != a.tamanho or resumo.hexdigest() != a.sha256:
        parte.unlink(missing_ok=True)
        raise _Problema("O arquivo chegou diferente do original e foi descartado. Tente de novo.")
    parte.replace(destino)

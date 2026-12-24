"""O que uma ferramenta usa para conversar com a fila enquanto trabalha."""

from __future__ import annotations

import threading
import time


class ErroTarefa(Exception):
    """Erro com mensagem escrita para a pessoa ler."""


class Cancelada(Exception):
    pass


class Contexto:
    def __init__(self) -> None:
        self._inicio = time.monotonic()
        self._cancelar = threading.Event()
        self.fracao: float | None = None

    def progresso(self, fracao: float) -> None:
        self.fracao = min(1.0, max(0.0, fracao))

    def cancelar(self) -> None:
        self._cancelar.set()

    def checar(self) -> None:
        if self._cancelar.is_set():
            raise Cancelada

    @property
    def restante(self) -> float | None:
        """Segundos que faltam, quando já dá para estimar."""
        gasto = time.monotonic() - self._inicio
        if not self.fracao or self.fracao < 0.02 or gasto < 1.5:
            return None
        return gasto * (1 - self.fracao) / self.fracao

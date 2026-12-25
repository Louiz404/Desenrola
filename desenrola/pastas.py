"""Onde ficam o programa, os arquivos da pessoa e os modelos de IA."""

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _casa() -> Path:
    """Fica tudo na pasta do programa, para caber no disco que a pessoa escolheu e sair junto com ele."""
    if (RAIZ / "instalado").exists():  # criado pelo instalador
        antiga = Path(os.environ["LOCALAPPDATA"], "Desenrola")  # onde a versão 0.1.0 guardava
        if (antiga / "dados").exists():
            return antiga
    return RAIZ


CASA = _casa()
DADOS = CASA / "dados"
MODELOS = CASA / "modelos"

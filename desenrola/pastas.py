"""Onde ficam o programa, os arquivos da pessoa e os modelos de IA."""

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
# O instalador cria este arquivo. Instalado, o programa fica em uma pasta e os dados em outra, que sobrevive às atualizações.
INSTALADO = (RAIZ / "instalado").exists()
CASA = Path(os.environ["LOCALAPPDATA"], "Desenrola") if INSTALADO else RAIZ
DADOS = CASA / "dados"
MODELOS = CASA / "modelos"

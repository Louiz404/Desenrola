"""Ferramentas de PDF e documentos. O trabalho pesado fica em pdf_filho e office_filho."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from ..contexto import Contexto
from .isolado import chamar

EXT_PDF = {".pdf"}
EXT_DOCUMENTO = {
    ".docx", ".doc", ".rtf", ".odt", ".xlsx", ".xls", ".ods", ".csv", ".pptx", ".ppt", ".odp",
}  # fmt: skip


class OpcoesJuntar(BaseModel):
    pagina: Literal["imagem", "a4"] = "imagem"


class OpcoesComprimir(BaseModel):
    nivel: Literal["maxima", "equilibrada", "forte"] = "equilibrada"


class Pagina(BaseModel):
    n: int = Field(ge=1)
    giro: Literal[0, 90, 180, 270] = 0


class OpcoesOrganizar(BaseModel):
    paginas: Annotated[list[Pagina], Field(min_length=1, max_length=10_000)]


class OpcoesDividir(BaseModel):
    cada: int = Field(default=1, ge=1, le=10_000)


class OpcoesImagens(BaseModel):
    formato: Literal["jpg", "png"] = "jpg"
    dpi: Literal[100, 150, 300] = 150


class OpcoesSenha(BaseModel):
    acao: Literal["proteger", "remover"] = "proteger"
    senha: str = Field(min_length=1, max_length=127)


class SemOpcoes(BaseModel):
    pass


def _nomear(r: dict, base: str) -> dict:
    return {**r, "nome": base + Path(r["arquivo"]).suffix}


def juntar(entrada: Path, pasta: Path, op: dict, ctx: Contexto) -> dict:
    # Os arquivos chegam numerados ("0001-contrato.pdf") na ordem escolhida.
    entradas = sorted(str(f) for f in entrada.parent.iterdir())
    r = chamar("juntar", ctx, entradas=entradas, pasta=pasta, **op)
    primeiro = entrada.stem.split("-", 1)[1]
    return _nomear(r, primeiro if len(entradas) == 1 else f"{primeiro} (junto)")


def comprimir(entrada: Path, pasta: Path, op: dict, ctx: Contexto) -> dict:
    return _nomear(chamar("comprimir", ctx, entrada=entrada, pasta=pasta, **op), entrada.stem)


def organizar(entrada: Path, pasta: Path, op: dict, ctx: Contexto) -> dict:
    return _nomear(chamar("organizar", ctx, entrada=entrada, pasta=pasta, **op), f"{entrada.stem} (organizado)")


def dividir(entrada: Path, pasta: Path, op: dict, ctx: Contexto) -> dict:
    return _nomear(chamar("dividir", ctx, entrada=entrada, pasta=pasta, base=entrada.stem, **op), f"{entrada.stem} (dividido)")


def imagens(entrada: Path, pasta: Path, op: dict, ctx: Contexto) -> dict:
    return _nomear(chamar("imagens", ctx, entrada=entrada, pasta=pasta, base=entrada.stem, **op), entrada.stem)


def word(entrada: Path, pasta: Path, op: dict, ctx: Contexto) -> dict:
    return _nomear(chamar("word", ctx, entrada=entrada, pasta=pasta), entrada.stem)


def ocr(entrada: Path, pasta: Path, op: dict, ctx: Contexto) -> dict:
    return _nomear(chamar("ocr", ctx, entrada=entrada, pasta=pasta), entrada.stem)


def senha(entrada: Path, pasta: Path, op: dict, ctx: Contexto) -> dict:
    r = chamar("senha", ctx, entrada=entrada, pasta=pasta, **op)
    return _nomear(r, f"{entrada.stem} ({'com' if op['acao'] == 'proteger' else 'sem'} senha)")


def documento(entrada: Path, pasta: Path, op: dict, ctx: Contexto) -> dict:
    return _nomear(chamar("office", ctx, limite=300, entrada=entrada, pasta=pasta), entrada.stem)


def previa(entrada: Path, saida: Path, lado: int) -> None:
    chamar("previa", limite=30, entrada=entrada, saida=saida, lado=lado)

"""Registro de ferramentas. Cada etapa nova do projeto acrescenta entradas aqui."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel

from ..contexto import Contexto
from . import ffmpeg, fundo, imagem, midia, pdf, transcricao


@dataclass(frozen=True)
class Ferramenta:
    id: str
    nome: str
    extensoes: frozenset[str]
    opcoes: type[BaseModel]
    # (arquivo de entrada, pasta da tarefa, opções, contexto) -> {"arquivo", "nome", "info"}
    executar: Callable[[Path, Path, dict, Contexto], dict]
    # (arquivo de entrada, saída WebP, lado máximo)
    previa: Callable[[Path, Path, int], None]
    # "leve" roda várias em paralelo; "pesada" (vídeo, modelos de IA) e "office" rodam uma por vez.
    faixa: str = "leve"
    # Junta vários arquivos numa tarefa só. Aí `executar` recebe o primeiro e lê os demais da pasta dele.
    varios: bool = False


_VIDEO, _AUDIO = frozenset(midia.EXT_VIDEO), frozenset(midia.EXT_AUDIO)
_PDF = frozenset(pdf.EXT_PDF)

FERRAMENTAS = {
    f.id: f
    for f in [
        Ferramenta("imagem", "Comprimir e converter", frozenset(imagem.EXTENSOES), imagem.Opcoes,
                   imagem.processar, imagem.previa),
        Ferramenta("video", "Comprimir e converter", _VIDEO, midia.OpcoesVideo,
                   midia.converter_video, ffmpeg.miniatura, "pesada"),
        Ferramenta("audio", "Extrair ou converter áudio", _VIDEO | _AUDIO, midia.OpcoesAudio,
                   midia.converter_audio, ffmpeg.miniatura),
        Ferramenta("gif", "Criar GIF", _VIDEO, midia.OpcoesGif,
                   midia.criar_gif, ffmpeg.miniatura, "pesada"),
        Ferramenta("transcrever", "Transcrever", _VIDEO | _AUDIO, transcricao.Opcoes,
                   transcricao.transcrever, ffmpeg.miniatura, "pesada"),
        Ferramenta("fundo", "Remover fundo", frozenset(imagem.EXTENSOES), fundo.Opcoes, fundo.remover,
                   imagem.previa, "pesada"),
        Ferramenta("pdf_comprimir", "Comprimir PDF", _PDF, pdf.OpcoesComprimir, pdf.comprimir, pdf.previa),
        Ferramenta("pdf_juntar", "Juntar em um PDF", _PDF | frozenset(imagem.EXTENSOES), pdf.OpcoesJuntar,
                   pdf.juntar, pdf.previa, varios=True),
        Ferramenta("pdf_organizar", "Organizar páginas", _PDF, pdf.OpcoesOrganizar, pdf.organizar, pdf.previa),
        Ferramenta("pdf_dividir", "Dividir PDF", _PDF, pdf.OpcoesDividir, pdf.dividir, pdf.previa),
        Ferramenta("pdf_imagens", "PDF em imagens", _PDF, pdf.OpcoesImagens, pdf.imagens, pdf.previa),
        Ferramenta("pdf_word", "PDF em Word", _PDF, pdf.SemOpcoes, pdf.word, pdf.previa),
        Ferramenta("pdf_ocr", "Reconhecer texto", _PDF, pdf.SemOpcoes, pdf.ocr, pdf.previa),
        Ferramenta("pdf_senha", "Senha do PDF", _PDF, pdf.OpcoesSenha, pdf.senha, pdf.previa),
        Ferramenta("documento", "Documento em PDF", frozenset(pdf.EXT_DOCUMENTO), pdf.SemOpcoes,
                   pdf.documento, pdf.previa, "office"),
    ]
}  # fmt: skip

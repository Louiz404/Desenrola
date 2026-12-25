"""Transcrição de áudio e vídeo com o whisper.cpp na placa de vídeo."""

from __future__ import annotations

import io
import json
import logging
import os
import queue
import re
import subprocess
import tempfile
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from ..contexto import Contexto, ErroTarefa
from ..pastas import MODELOS
from .ffmpeg import _DISCRETO, SEGURO, ErroFFmpeg, _programa, rodar
from .midia import Trecho, _abrir, _corte

log = logging.getLogger("desenrola")

MODELO = MODELOS / "whisper-large-v3.bin"
VAD = MODELOS / "silero-vad.bin"

IDIOMAS = {
    "pt": "português", "en": "inglês", "es": "espanhol", "fr": "francês", "it": "italiano", "de": "alemão",
    "ja": "japonês", "zh": "chinês", "ko": "coreano", "ru": "russo", "nl": "holandês", "gl": "galego",
}  # fmt: skip


# O modelo imita a pontuação do que veio antes. Sem um exemplo, às vezes emenda tudo com vírgulas.
_EXEMPLO = {
    "pt": "Olá, bom dia. Tudo bem? Hoje vamos conversar sobre o projeto. Primeiro, os prazos. Depois, o restante.",
    "en": "Hello, good morning. How are you? Today we will talk about the project. First, the deadlines. Then, the rest.",
    "es": "Hola, buenos días. ¿Qué tal? Hoy vamos a hablar del proyecto. Primero, los plazos. Después, el resto.",
    "fr": "Bonjour à tous. Ça va ? Aujourd'hui, nous allons parler du projet. D'abord, les délais. Ensuite, le reste.",
    "it": "Ciao, buongiorno. Come va? Oggi parliamo del progetto. Prima, le scadenze. Poi, il resto.",
    "de": "Hallo, guten Morgen. Wie geht's? Heute sprechen wir über das Projekt. Zuerst die Fristen. Dann der Rest.",
}


class Opcoes(Trecho):
    idioma: Literal["auto", "pt", "en", "es", "fr", "it", "de", "ja"] = "auto"
    formato: Literal["txt", "docx", "srt", "vtt"] = "docx"
    traduzir: bool = False


def pronto() -> bool:
    return MODELO.exists() and VAD.exists()


def _perto(modelo: Path, pasta: Path) -> str:
    """Caminho a partir da pasta de trabalho: o whisper tropeça em nomes de usuário com certas letras."""
    try:
        return os.path.relpath(modelo, pasta)
    except ValueError:  # outro disco
        return str(modelo)


def transcrever(entrada: Path, pasta: Path, bruto: dict, ctx: Contexto) -> dict:
    op = Opcoes.model_validate(bruto)
    if not pronto():
        raise ErroTarefa("Falta baixar o modelo desta ferramenta. Abra a tela dela e toque em Baixar.")
    m = _abrir(entrada)
    if not m.audios:
        raise ErroTarefa("Este vídeo não tem som.")
    antes, depois, duracao = _corte(m, op)
    with tempfile.TemporaryDirectory(dir=pasta, ignore_cleanup_errors=True) as t:
        temp = Path(t)
        try:
            rodar(
                [*antes, *SEGURO, "-i", str(entrada), *depois, "-map", f"0:{m.audios[0]['index']}", "-ac", "1", "-ar", "16000",
                 "-c:a", "pcm_s16le", str(temp / "audio.wav")],
                ctx, duracao, lambda f: ctx.progresso(f * 0.05),
            )  # fmt: skip
        except ErroFFmpeg as e:
            raise ErroTarefa("Não deu para ler o som deste arquivo.") from e
        progresso = lambda f: ctx.progresso(0.08 + f * 0.91)  # noqa: E731
        try:
            registro = _reconhecer(temp, op, ctx, progresso, [])
        except RuntimeError as e:
            log.warning("Whisper falhou na placa de vídeo, tentando no processador: %s", e)
            registro = _reconhecer(temp, op, ctx, progresso, ["-ng"])
        # Uma letra acentuada pode vir partida entre dois pedaços; em latin-1 os bytes sobrevivem até serem unidos.
        dados = json.loads((temp / "saida.json").read_bytes().decode("latin-1"))

    palavras = _palavras(dados, _trechos(registro), op.inicio or 0)
    if not palavras:
        raise ErroTarefa("Não encontrei nenhuma fala neste arquivo.")
    idioma = dados["result"]["language"]
    transcricao = {"idioma": idioma, "titulo": entrada.stem, "palavras": palavras, "paragrafos": _paragrafos(palavras)}
    (pasta / "resultado.json").write_text(json.dumps(transcricao, ensure_ascii=False), encoding="utf-8")
    arquivo = f"resultado.{op.formato}"
    (pasta / arquivo).write_bytes(exportar(transcricao, op.formato))
    nota = f"{len(palavras)} palavras em {IDIOMAS.get(idioma, idioma)}"
    if op.traduzir and idioma != "en":
        nota += ", traduzidas para inglês"
    return {
        "arquivo": arquivo,
        "nome": f"{entrada.stem}.{op.formato}",
        "info": {"de": None, "para": None, "formato": op.formato, "duracao": duracao, "nota": nota + "."},
    }


def _reconhecer(pasta: Path, op: Opcoes, ctx: Contexto, progresso: Callable[[float], None], extra: list[str]) -> str:
    idioma = _detectar(pasta, ctx, extra) if op.idioma == "auto" else op.idioma
    exemplo = _EXEMPLO.get("en" if op.traduzir else idioma)
    registro = _whisper(
        # -dtw: tempos por palavra com erro de ~0,1 s (os comuns erram segundos); ele não funciona com flash attention.
        # -mc 40: o modelo só "lembra" do exemplo. Com o texto anterior, às vezes entra em repetição.
        ["-f", "audio.wav", "-l", idioma, "--vad", "-vm", _perto(VAD, pasta), "-sns", "-ojf", "-of", "saida", "-pp",
         "-dtw", "large.v3", "-nfa", "-mc", "40" if exemplo else "0",
         *(["--prompt", exemplo, "--carry-initial-prompt"] if exemplo else []), *(["-tr"] if op.traduzir else []), *extra],
        pasta, ctx, progresso,
    )  # fmt: skip
    if not (pasta / "saida.json").exists():
        raise RuntimeError("o whisper terminou sem gravar o resultado")
    return registro


def _detectar(pasta: Path, ctx: Contexto, extra: list[str]) -> str:
    """Idioma dos primeiros 30 segundos com som. "auto" quando não dá para ter certeza."""
    corte = ["-af", "silenceremove=start_periods=1:start_threshold=-40dB", "-t", "30"]
    rodar(["-i", str(pasta / "audio.wav"), *corte, str(pasta / "comeco.wav")], ctx, None, lambda _: None)
    if (pasta / "comeco.wav").stat().st_size < 20_000:  # menos de meio segundo: quase tudo é silêncio
        return "auto"
    saida = _whisper(["-f", "comeco.wav", "-l", "auto", "-dl", *extra], pasta, ctx, lambda _: None)
    achado = re.search(r"auto-detected language: (\w+) \(p = ([\d.]+)\)", saida)
    return achado[1] if achado and float(achado[2]) > 0.6 else "auto"


def _whisper(args: list[str], pasta: Path, ctx: Contexto, progresso: Callable[[float], None]) -> str:
    """Roda o whisper-cli e devolve o que ele registrou."""
    comando = [_programa("whisper-cli"), "-m", _perto(MODELO, pasta), *args]
    p = subprocess.Popen(
        comando, cwd=pasta, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        encoding="utf-8", errors="replace", creationflags=_DISCRETO,
    )  # fmt: skip
    linhas: queue.Queue[str | None] = queue.Queue()

    def ler() -> None:
        with p.stderr:
            for linha in p.stderr:
                linhas.put(linha)
        linhas.put(None)

    threading.Thread(target=ler, daemon=True).start()
    registro: list[str] = []
    try:
        while True:
            ctx.checar()
            try:
                linha = linhas.get(timeout=0.2)
            except queue.Empty:
                continue
            if linha is None:
                break
            if "progress =" in linha:
                progresso(min(100, int(linha.split("=")[1].strip(" %\n"))) / 100)
            else:
                registro.append(linha)
        p.wait()
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
    if p.returncode:
        raise RuntimeError(f"código {p.returncode}: {''.join(registro[-30:])}")
    return "".join(registro)


def _trechos(registro: str) -> list[tuple[float, float, float]]:
    """Onde há fala: começo e fim no áudio original, e começo na versão sem silêncios que o modelo ouve."""
    padrao = r"vad_segment_info: orig_start: ([\d.]+), orig_end: ([\d.]+), vad_start: ([\d.]+)"
    return [tuple(map(float, m)) for m in re.findall(padrao, registro)]


def _palavras(dados: dict, trechos: list[tuple[float, float, float]], inicio: float) -> list[list]:
    """[texto, começo, fim] de cada palavra, em segundos do arquivo original."""
    cruas: list[list] = []  # texto e momento sem os silêncios (alinhamento DTW, em centésimos)
    for parte in dados["transcription"]:
        nova = True
        for pedaco in parte["tokens"]:
            texto = pedaco["text"]
            if texto.startswith("[_") or not texto:
                continue
            if nova or texto[0] == " " or not cruas:
                cruas.append([texto, pedaco["t_dtw"] / 100])
            else:
                cruas[-1][0] += texto
            nova = False

    palavras: list[list] = []
    k = 0
    for texto, t in cruas:
        texto = texto.encode("latin-1").decode("utf-8", "replace").strip()
        if not texto or not trechos:
            continue
        while k + 1 < len(trechos) and t > trechos[k][2] + trechos[k][1] - trechos[k][0]:
            k += 1
        de, ate, sem_silencio = trechos[k]
        momento = de + min(max(t - sem_silencio, 0), ate - de)
        if palavras:
            momento = max(momento, palavras[-1][1] - inicio)
            # A palavra anterior termina quando esta começa, ou antes, se houve pausa.
            palavras[-1][2] = min(palavras[-1][2], momento + inicio)
        palavras.append([texto, momento + inicio, ate + inicio])
    return [[t, round(a, 2), round(b, 2)] for t, a, b in palavras]


def _paragrafos(palavras: list[list]) -> list[list[dict]]:
    """Parágrafos feitos de frases. Quebra em pausas longas, ou quando o parágrafo já está grande."""
    paragrafos: list[list[dict]] = []
    frase: dict | None = None
    for i, (texto, de, ate) in enumerate(palavras):
        if frase is None:
            pausa = i and de - palavras[i - 1][2] > 1.5
            if not paragrafos or pausa or sum(len(f["texto"]) for f in paragrafos[-1]) > 450:
                paragrafos.append([])
            frase = {"de": de, "ate": ate, "texto": texto}
            paragrafos[-1].append(frase)
        else:
            frase["texto"] += " " + texto
            frase["ate"] = ate
        silencio = i + 1 < len(palavras) and palavras[i + 1][1] - ate > 1.5
        if texto[-1] in ".?!…。？！" or silencio or len(frase["texto"]) > 400:
            frase = None
    return paragrafos


def _legendas(palavras: list[list]) -> list[tuple[float, float, str]]:
    """Legendas de até duas linhas de 42 letras, no ritmo da fala."""
    grupos: list[list[list]] = []
    for p in palavras:
        g = grupos[-1] if grupos else None
        letras = sum(len(x[0]) + 1 for x in g) if g else 0
        if (
            not g or letras + len(p[0]) > 80 or p[2] - g[0][1] > 6 or p[1] - g[-1][2] > 0.8
            or (g[-1][0][-1] in ".?!…" and letras > 25)
        ):  # fmt: skip
            grupos.append([p])
        else:
            g.append(p)
    saida = []
    for i, g in enumerate(grupos):
        # Fica na tela o bastante para ler, sem entrar na próxima.
        fim = max(g[-1][2], g[0][1] + 1)
        if i + 1 < len(grupos):
            fim = min(fim, max(grupos[i + 1][0][1], g[0][1] + 0.1))
        saida.append((g[0][1], fim, _duas_linhas([x[0] for x in g])))
    return saida


def _duas_linhas(palavras: list[str]) -> str:
    texto = " ".join(palavras)
    if len(texto) <= 42 or len(palavras) == 1:
        return texto
    corte = min(range(1, len(palavras)), key=lambda i: abs(len(" ".join(palavras[:i])) - len(" ".join(palavras[i:]))))
    return " ".join(palavras[:corte]) + "\n" + " ".join(palavras[corte:])


def _tempo(s: float, virgula: str) -> str:
    ms = round(s * 1000)
    return f"{ms // 3_600_000:02}:{ms // 60_000 % 60:02}:{ms // 1000 % 60:02}{virgula}{ms % 1000:03}"


def _relogio(s: float) -> str:
    h, resto = divmod(int(s), 3600)
    return f"{h}:{resto // 60:02}:{resto % 60:02}" if h else f"{resto // 60}:{resto % 60:02}"


def exportar(t: dict, formato: str) -> bytes:
    if formato == "srt":
        blocos = (
            f"{i}\n{_tempo(de, ',')} --> {_tempo(ate, ',')}\n{texto}\n"
            for i, (de, ate, texto) in enumerate(_legendas(t["palavras"]), 1)
        )
        return "\n".join(blocos).encode("utf-8")
    if formato == "vtt":
        blocos = (f"{_tempo(de, '.')} --> {_tempo(ate, '.')}\n{x}\n" for de, ate, x in _legendas(t["palavras"]))
        return ("WEBVTT\n\n" + "\n".join(blocos)).encode("utf-8")
    paragrafos = [(p[0]["de"], " ".join(f["texto"] for f in p)) for p in t["paragrafos"]]
    if formato == "txt":
        return ("\n\n".join(texto for _, texto in paragrafos) + "\n").encode("utf-8-sig")

    from docx import Document
    from docx.shared import Pt, RGBColor

    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading(t["titulo"], 1)
    for de, texto in paragrafos:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(10)
        hora = p.add_run(_relogio(de) + "  ")
        hora.font.size, hora.font.color.rgb = Pt(9), RGBColor(0x80, 0x86, 0x90)
        p.add_run(texto)
    saida = io.BytesIO()
    doc.save(saida)
    return saida.getvalue()

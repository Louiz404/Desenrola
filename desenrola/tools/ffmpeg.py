"""Execução do FFmpeg/ffprobe com progresso e cancelamento."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

from ..contexto import Contexto, ErroTarefa

_BIN = Path(__file__).resolve().parents[2] / "bin"
_SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# Prioridade baixa: o PC continua usável durante uma conversão longa.
_DISCRETO = _SEM_JANELA | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)

# Um "vídeo" pode ser uma lista (HLS, concat) apontando para a internet ou para outros arquivos daqui.
# Só valem formatos que carregam o próprio conteúdo, lidos do disco.
FORMATOS = "mov,matroska,webm,avi,asf,flv,live_flv,mpeg,mpegts,mpegvideo,h264,hevc,m4v,mp3,aac,loas,wav,w64,flac,ogg,aiff,ac3,eac3"
SEGURO = ["-protocol_whitelist", "file,pipe", "-format_whitelist", FORMATOS]


class ErroFFmpeg(Exception):
    pass


def _programa(nome: str) -> str:
    local = _BIN / f"{nome}.exe"
    achado = str(local) if local.exists() else shutil.which(nome)
    if not achado:
        raise ErroTarefa(f"O {nome} não foi encontrado na pasta bin do projeto.")
    return achado


@dataclass(frozen=True)
class Midia:
    duracao: float | None
    video: dict | None
    audios: list[dict]
    legendas: int
    capa: bool
    bitrate: int | None
    # Dimensões como aparecem na tela (com rotação e pixel não quadrado aplicados).
    largura: int = 0
    altura: int = 0

    @property
    def hdr(self) -> bool:
        return bool(self.video) and self.video.get("color_transfer") in {"smpte2084", "arib-std-b67"}

    @property
    def entrelacado(self) -> bool:
        return bool(self.video) and self.video.get("field_order") in {"tt", "bb", "tb", "bt"}


def _duracao_pelos_pacotes(caminho: Path) -> float | None:
    """Gravações do navegador (MediaRecorder) não trazem a duração: lê o arquivo até o fim."""
    with subprocess.Popen(
        [_programa("ffprobe"), "-v", "error", *SEGURO, "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(caminho)],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8", creationflags=_SEM_JANELA,
    ) as p:  # fmt: skip
        maior = 0.0
        for linha in p.stdout:
            try:
                maior = max(maior, float(linha.strip().strip(",")))
            except ValueError:
                pass  # pacote sem tempo (N/A)
    return maior or None


def sondar(caminho: Path) -> Midia:
    r = subprocess.run(
        [_programa("ffprobe"), "-v", "error", *SEGURO, "-show_format", "-show_streams", "-of", "json", str(caminho)],
        capture_output=True, encoding="utf-8", errors="replace", creationflags=_SEM_JANELA, timeout=60,
    )  # fmt: skip
    if r.returncode:
        raise ErroFFmpeg(r.stderr.strip() or "ffprobe falhou")
    d = json.loads(r.stdout)
    faixas, formato = d.get("streams", []), d.get("format", {})
    videos = [s for s in faixas if s["codec_type"] == "video"]
    eh_capa = lambda s: bool(s.get("disposition", {}).get("attached_pic"))  # noqa: E731
    video = next((s for s in videos if not eh_capa(s)), None)
    duracao = float(formato.get("duration") or (video or {}).get("duration") or 0) or None
    if not duracao and faixas:
        duracao = _duracao_pelos_pacotes(caminho)

    largura = altura = 0
    if video:
        sar = Fraction(1)
        try:
            sar = Fraction(video.get("sample_aspect_ratio", "1:1").replace(":", "/")) or Fraction(1)
        except (ValueError, ZeroDivisionError):
            pass
        largura, altura = round(video["width"] * sar), video["height"]
        giro = next((x["rotation"] for x in video.get("side_data_list", []) if "rotation" in x), 0)
        if round(abs(float(giro))) % 180 == 90:
            largura, altura = altura, largura
    return Midia(
        duracao=duracao,
        video=video,
        audios=[s for s in faixas if s["codec_type"] == "audio"],
        legendas=sum(s["codec_type"] == "subtitle" for s in faixas),
        capa=any(map(eh_capa, videos)),
        bitrate=int(formato["bit_rate"]) if formato.get("bit_rate") else None,
        largura=largura,
        altura=altura,
    )


def rodar(args: list[str], ctx: Contexto, duracao: float | None, progresso: Callable[[float], None]) -> None:
    ctx.checar()
    comando = [
        _programa("ffmpeg"), "-hide_banner", "-v", "error", "-nostdin", "-y",
        "-progress", "pipe:1", "-stats_period", "0.3", *args,
    ]  # fmt: skip
    # stderr vai para arquivo: se fosse pipe, um arquivo com muitos avisos travaria tudo.
    with tempfile.TemporaryFile() as erros:
        p = subprocess.Popen(
            comando, stdout=subprocess.PIPE, stderr=erros, encoding="utf-8", creationflags=_DISCRETO
        )
        try:
            for linha in p.stdout:
                ctx.checar()
                chave, _, valor = linha.strip().partition("=")
                if chave == "out_time_us" and duracao and valor.lstrip("-").isdigit():
                    progresso(min(1.0, max(0, int(valor)) / 1e6 / duracao))
            p.wait()
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            p.stdout.close()
        if p.returncode:
            erros.seek(0)
            raise ErroFFmpeg(erros.read().decode("utf-8", "replace")[-2000:].strip() or f"código {p.returncode}")


def miniatura(entrada: Path, saida: Path, lado: int) -> None:
    m = sondar(entrada)
    if not m.video:
        raise ErroFFmpeg("sem imagem")
    parcial = saida.with_name(f"parcial-{saida.name}")
    r = subprocess.run(
        [_programa("ffmpeg"), "-v", "error", "-nostdin", "-y", "-ss", str((m.duracao or 0) * 0.1),
         *SEGURO, "-i", str(entrada), "-map", f"0:{m.video['index']}", "-frames:v", "1",
         "-vf", f"scale={lado}:{lado}:force_original_aspect_ratio=decrease", str(parcial)],
        capture_output=True, creationflags=_SEM_JANELA, timeout=60,
    )  # fmt: skip
    if r.returncode or not parcial.exists():
        raise ErroFFmpeg("não deu para extrair um quadro")
    parcial.replace(saida)

"""Vídeo, áudio e GIF com FFmpeg."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from ..contexto import Contexto, ErroTarefa
from .ffmpeg import ErroFFmpeg, Midia, rodar, sondar

log = logging.getLogger("desenrola")

EXT_VIDEO = {
    ".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi", ".wmv", ".flv",
    ".mpg", ".mpeg", ".ts", ".mts", ".m2ts", ".3gp",
}  # fmt: skip
EXT_AUDIO = {
    ".mp3", ".m4a", ".m4b", ".aac", ".wav", ".flac", ".ogg", ".opus", ".wma", ".aif", ".aiff",
}  # fmt: skip

GIF_MAX_SEGUNDOS = 60

# Níveis calibrados com VMAF: nos três, H.264 e AV1 dão notas parecidas entre si.
_CRF_H264 = {"maxima": 18, "equilibrada": 23, "forte": 28}
_QP_AV1 = {"maxima": 70, "equilibrada": 110, "forte": 150}
_CRF_VP9 = {"maxima": 24, "equilibrada": 32, "forte": 40}

# O que cada contêiner aceita sem recomprimir e que toca nos aparelhos comuns.
_COPIA_VIDEO = {
    "mp4": {"h264", "hevc", "av1"},
    "mov": {"h264", "hevc", "prores"},
    "webm": {"vp8", "vp9", "av1"},
}
_COPIA_AUDIO = {
    "mp4": {"aac", "mp3", "ac3", "eac3", "alac"},
    "mov": {"aac", "mp3", "alac", "pcm_s16le"},
    "webm": {"opus", "vorbis"},
}


class Trecho(BaseModel):
    inicio: float | None = Field(default=None, ge=0)
    fim: float | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def _ordem(self):
        if self.fim is not None and self.fim <= (self.inicio or 0):
            raise ValueError("o fim precisa vir depois do início")
        return self


class OpcoesVideo(Trecho):
    formato: Literal["mp4", "mkv", "webm", "mov"] = "mp4"
    nivel: Literal["copiar", "maxima", "equilibrada", "forte"] = "equilibrada"
    codec: Literal["h264", "av1"] = "h264"
    tamanho_mb: float | None = Field(default=None, ge=1, le=100_000)
    lado_menor: Literal[2160, 1440, 1080, 720, 480] | None = None
    sem_audio: bool = False


class OpcoesAudio(Trecho):
    formato: Literal["mp3", "m4a", "opus", "wav", "flac"] = "mp3"
    nivel: Literal["maxima", "equilibrada", "forte"] = "equilibrada"


class OpcoesGif(Trecho):
    largura: Literal[320, 480, 640, 800] = 480
    fps: Literal[10, 15, 24] = 15


def _abrir(entrada: Path) -> Midia:
    try:
        return sondar(entrada)
    except ErroFFmpeg as e:
        raise ErroTarefa("Não deu para ler este arquivo. Ele pode estar corrompido ou incompleto.") from e


def _corte(m: Midia, op: Trecho) -> tuple[list[str], list[str], float | None]:
    """Argumentos antes do -i, depois do -i, e a duração resultante."""
    inicio = op.inicio or 0
    if m.duracao and inicio >= m.duracao:
        raise ErroTarefa("O início do corte passa do fim do arquivo.")
    fim = op.fim if op.fim and not (m.duracao and op.fim >= m.duracao) else None
    antes = ["-ss", f"{inicio:.3f}"] if inicio else []
    depois = ["-t", f"{fim - inicio:.3f}"] if fim else []
    total = fim - inicio if fim else (m.duracao - inicio if m.duracao else None)
    return antes, depois, total


def _par(n: float) -> int:
    return max(2, round(n / 2) * 2)


def _dimensoes(m: Midia, lado_menor: int | None) -> tuple[int, int]:
    escala = min(1.0, lado_menor / min(m.largura, m.altura)) if lado_menor else 1.0
    return _par(m.largura * escala), _par(m.altura * escala)


def _filtros(m: Midia, largura: int, altura: int) -> list[str]:
    f = []
    if m.entrelacado:
        f.append("bwdif")
    if m.hdr:  # sem isto, vídeo HDR de celular sai lavado em telas comuns
        f += [
            f"zscale=tin={m.video['color_transfer']}:pin=bt2020:min=bt2020nc:t=linear:npl=100",
            "format=gbrpf32le",
            "zscale=p=bt709",
            "tonemap=hable:desat=0",
            "zscale=t=bt709:m=bt709:r=tv",
        ]
    return [*f, f"scale={largura}:{altura}:flags=lanczos", "setsar=1"]


def _info(m: Midia, para: tuple[int, int] | None, formato: str, duracao: float | None, notas: list[str]) -> dict:
    return {
        "de": [m.largura, m.altura] if para else None,
        "para": list(para) if para else None,
        "formato": formato,
        "duracao": duracao,
        "nota": " ".join(notas) or None,
    }


def _copiavel(m: Midia, op: OpcoesVideo) -> bool:
    if op.formato == "mkv":
        return True
    return m.video["codec_name"] in _COPIA_VIDEO[op.formato] and (
        op.sem_audio or all(a["codec_name"] in _COPIA_AUDIO[op.formato] for a in m.audios)
    )


def converter_video(entrada: Path, pasta: Path, bruto: dict, ctx: Contexto) -> dict:
    op = OpcoesVideo.model_validate(bruto)
    m = _abrir(entrada)
    if not m.video:
        raise ErroTarefa("Este arquivo não tem vídeo, só áudio.")
    antes, depois, duracao = _corte(m, op)
    saida = pasta / f"resultado.{op.formato}"
    notas: list[str] = []

    legendas = m.legendas > 0 and op.formato == "mkv" and entrada.suffix.lower() == ".mkv"
    if m.legendas and not legendas:
        notas.append("As legendas embutidas não foram levadas.")

    mapa = ["-map", f"0:{m.video['index']}"]
    if not op.sem_audio:
        # Com tamanho limitado, só a faixa principal: cada faixa a mais tira qualidade da imagem.
        mapa += ["-map", "0:a:0?" if op.tamanho_mb else "0:a?"]
    if legendas:
        mapa += ["-map", "0:s?", "-c:s", "copy"]
    entrada_args = [*antes, "-protocol_whitelist", "file,pipe", "-i", str(entrada), *depois, *mapa]
    # Tira localização e dados do aparelho; faststart faz o vídeo abrir antes de carregar inteiro.
    final = ["-map_metadata", "-1"]
    if op.formato in {"mp4", "mov"}:
        final += ["-movflags", "+faststart"]

    def copiar() -> None:
        marca = ["-tag:v", "hvc1"] if m.video["codec_name"] == "hevc" and op.formato in {"mp4", "mov"} else []
        rodar([*entrada_args, "-c", "copy", *marca, *final, str(saida)], ctx, duracao, ctx.progresso)

    cortou = bool(antes or depois)
    if op.nivel == "copiar" and not op.tamanho_mb:
        if not cortou and not op.lado_menor and _copiavel(m, op):
            try:
                copiar()
                return _resultado(entrada, saida, _info(m, (m.largura, m.altura), op.formato, duracao, notas))
            except ErroFFmpeg:
                log.warning("Cópia direta falhou; recomprimindo", exc_info=True)
        notas.append("Foi preciso recomprimir para atender a essas opções.")
    nivel = "maxima" if op.nivel == "copiar" else op.nivel

    if op.tamanho_mb:
        dim = _por_tamanho(m, op, entrada_args, final, saida, duracao, ctx, notas)
        return _resultado(entrada, saida, _info(m, dim, op.formato, duracao, notas))

    dim = _dimensoes(m, op.lado_menor)
    vf = ["-vf", ",".join([*_filtros(m, *dim), "format=yuv420p"])]
    audio = _audio_do_video(op, nivel)
    h264 = ["-c:v", "libx264", "-preset", "medium", "-crf", str(_CRF_H264[nivel])]
    qp = str(_QP_AV1[nivel])
    av1 = ["-c:v", "av1_amf", "-quality", "quality", "-rc", "cqp", "-qp_i", qp, "-qp_p", qp]
    vp9 = ["-c:v", "libvpx-vp9", "-crf", str(_CRF_VP9[nivel]), "-b:v", "0", "-row-mt", "1",
           "-deadline", "good", "-cpu-used", "4"]  # fmt: skip

    if op.formato == "webm" or op.codec == "av1":
        try:
            rodar([*entrada_args, *vf, *av1, *audio, *final, str(saida)], ctx, duracao, ctx.progresso)
        except ErroFFmpeg:
            log.warning("AV1 na placa de vídeo falhou; usando a CPU", exc_info=True)
            reserva, nome = (vp9, "VP9") if op.formato == "webm" else (h264, "H.264")
            notas.append(f"A placa de vídeo não aceitou este vídeo; foi feito em {nome} na CPU.")
            rodar([*entrada_args, *vf, *reserva, *audio, *final, str(saida)], ctx, duracao, ctx.progresso)
    else:
        rodar([*entrada_args, *vf, *h264, *audio, *final, str(saida)], ctx, duracao, ctx.progresso)

    # Recomprimir um vídeo já enxuto pode aumentá-lo. Nesse caso o original, só reembalado, é melhor.
    mesmo_uso = m.video["codec_name"] == "h264" or op.codec == "av1" or op.formato == "webm"
    if (
        saida.stat().st_size >= entrada.stat().st_size
        and not (cortou or m.hdr or m.entrelacado)
        and dim == _dimensoes(m, None)
        and mesmo_uso
        and _copiavel(m, op)
    ):
        try:
            copiar()
            notas.append("Já estava bem comprimido: a imagem foi mantida como era.")
        except ErroFFmpeg:
            log.warning("Cópia direta falhou; ficando com o recomprimido", exc_info=True)
            rodar([*entrada_args, *vf, *h264, *audio, *final, str(saida)], ctx, duracao, ctx.progresso)
    return _resultado(entrada, saida, _info(m, dim, op.formato, duracao, notas))


def _audio_do_video(op: OpcoesVideo, nivel: str) -> list[str]:
    kbps = {"maxima": 192, "equilibrada": 160, "forte": 96}[nivel]
    codec = "libopus" if op.formato == "webm" else "aac"
    return ["-c:a", codec, "-b:a", f"{kbps}k", "-ac", "2"]


def _por_tamanho(
    m: Midia, op: OpcoesVideo, entrada_args: list[str], final: list[str],
    saida: Path, duracao: float | None, ctx: Contexto, notas: list[str],
) -> tuple[int, int]:  # fmt: skip
    if not duracao:
        raise ErroTarefa("Não deu para descobrir a duração deste vídeo, então não dá para mirar um tamanho.")
    alvo = op.tamanho_mb * 1_000_000
    total = alvo * 8 * 0.97 / duracao  # bits por segundo, com folga para o contêiner
    tem_audio = bool(m.audios) and not op.sem_audio
    audio_bps = 0 if not tem_audio else 128_000 if total > 900_000 else 64_000 if total > 250_000 else 32_000
    video_bps = total - audio_bps
    if video_bps < 40_000:
        minimo = (40_000 + (32_000 if tem_audio else 0)) * duracao / 8 / 0.97 / 1_000_000
        raise ErroTarefa(f"{op.tamanho_mb:g} MB é pouco para esta duração. O mínimo é cerca de {minimo:.0f} MB.")
    if m.bitrate:  # não infla um vídeo que já cabe
        video_bps = min(video_bps, m.bitrate)

    # Reduz a resolução quando faltariam bits: menor e nítido é melhor que grande e quadriculado.
    try:
        n, d = m.video.get("avg_frame_rate", "30/1").split("/")
        fps = min(60.0, float(n) / float(d))
    except (ValueError, ZeroDivisionError):
        fps = 30.0
    lado = min(op.lado_menor or 10_000, m.largura, m.altura)
    for candidato in (lado, 1080, 720, 480, 360, 240):
        if candidato > lado:
            continue
        dim = _dimensoes(m, candidato)
        if video_bps / (dim[0] * dim[1] * fps) >= 0.035:
            break
    if dim != _dimensoes(m, op.lado_menor):
        notas.append("A resolução foi reduzida para manter a imagem nítida nesse tamanho.")

    vf = ["-vf", ",".join([*_filtros(m, *dim), "format=yuv420p"])]
    webm = op.formato == "webm"
    audio = ["-c:a", "libopus" if webm else "aac", "-b:a", str(audio_bps), "-ac", "2"] if audio_bps else ["-an"]
    registro = saida.with_name("passagem")

    def codificar(taxa: int, gpu: bool) -> None:
        comum = [*entrada_args, *vf]
        if gpu:
            rodar(
                [*comum, "-c:v", "av1_amf", "-quality", "quality", "-rc", "vbr_peak", "-b:v", str(taxa),
                 "-maxrate", str(int(taxa * 1.5)), "-bufsize", str(taxa * 2), *audio, *final, str(saida)],
                ctx, duracao, ctx.progresso,
            )  # fmt: skip
            return
        codec = ["-c:v", "libvpx-vp9", "-row-mt", "1", "-cpu-used", "4"] if webm else ["-c:v", "libx264", "-preset", "medium"]
        # Sem limite de pico, o x264 estoura o alvo em várias vezes quando há muito granulado.
        limite = ["-maxrate", str(int(taxa * 1.5)), "-bufsize", str(taxa * 2)]
        passagem = [*comum, *codec, "-b:v", str(taxa), *limite, "-passlogfile", str(registro)]
        rodar([*passagem, "-pass", "1", "-an", "-sn", "-f", "null", "-"], ctx, duracao, lambda f: ctx.progresso(f * 0.4))
        rodar([*passagem, "-pass", "2", *audio, *final, str(saida)], ctx, duracao, lambda f: ctx.progresso(0.4 + f * 0.6))

    gpu = webm or op.codec == "av1"
    taxa = int(video_bps)
    try:
        for _ in range(5):
            try:
                codificar(taxa, gpu)
            except ErroFFmpeg:
                if not gpu:
                    raise
                log.warning("AV1 na placa de vídeo falhou; usando a CPU", exc_info=True)
                gpu = False
                notas.append(f"A placa de vídeo não aceitou este vídeo; foi feito em {'VP9' if webm else 'H.264'} na CPU.")
                codificar(taxa, gpu)
            tamanho = saida.stat().st_size
            if tamanho <= alvo:
                return dim
            # Passou: corrige a taxa na mesma proporção, contando só a parte da imagem.
            do_audio = audio_bps * duracao / 8
            taxa = max(10_000, int(taxa * max(0.1, (alvo - do_audio) / (tamanho - do_audio)) * 0.95))
        raise ErroTarefa(f"Não deu para chegar a {op.tamanho_mb:g} MB. Tente um tamanho maior ou um trecho mais curto.")
    finally:
        for resto in saida.parent.glob("passagem*"):
            resto.unlink(missing_ok=True)


def converter_audio(entrada: Path, pasta: Path, bruto: dict, ctx: Contexto) -> dict:
    op = OpcoesAudio.model_validate(bruto)
    m = _abrir(entrada)
    if not m.audios:
        raise ErroTarefa("Este vídeo não tem áudio.")
    antes, depois, duracao = _corte(m, op)
    codec = {
        "mp3": ["-c:a", "libmp3lame", "-q:a", {"maxima": "0", "equilibrada": "2", "forte": "5"}[op.nivel]],
        "m4a": ["-c:a", "aac", "-b:a", {"maxima": "256k", "equilibrada": "160k", "forte": "96k"}[op.nivel]],
        "opus": ["-c:a", "libopus", "-b:a", {"maxima": "160k", "equilibrada": "96k", "forte": "48k"}[op.nivel]],
        "wav": ["-c:a", "pcm_s16le"],
        "flac": ["-c:a", "flac"],
    }[op.formato]
    if op.formato in {"mp3", "m4a", "opus"} and int(m.audios[0].get("channels", 2)) > 2:
        codec += ["-ac", "2"]
    capa = []
    if m.capa and not (antes or depois) and op.formato in {"mp3", "m4a", "flac"}:
        capa = ["-map", "0:v:disp:attached_pic?", "-c:v", "copy", "-disposition:v", "attached_pic"]
    # Em música, título/artista/capa são úteis; de vídeo, viria a localização da gravação.
    metadados = ["-map_metadata", "-1"] if m.video else []
    saida = pasta / f"resultado.{op.formato}"
    rodar(
        [*antes, "-protocol_whitelist", "file,pipe", "-i", str(entrada), *depois,
         "-map", "0:a:0", *codec, *capa, *metadados, str(saida)],
        ctx, duracao, ctx.progresso,
    )  # fmt: skip
    return _resultado(entrada, saida, _info(m, None, op.formato, duracao, []))


def criar_gif(entrada: Path, pasta: Path, bruto: dict, ctx: Contexto) -> dict:
    op = OpcoesGif.model_validate(bruto)
    m = _abrir(entrada)
    if not m.video:
        raise ErroTarefa("Este arquivo não tem vídeo.")
    antes, depois, duracao = _corte(m, op)
    if not duracao or duracao > GIF_MAX_SEGUNDOS + 0.5:
        raise ErroTarefa(f"GIF fica enorme em vídeos longos. Escolha um trecho de até {GIF_MAX_SEGUNDOS} segundos.")
    escala = min(1.0, op.largura / m.largura)
    dim = _par(m.largura * escala), _par(m.altura * escala)
    filtros = ",".join([f"fps={op.fps}", *_filtros(m, *dim)])
    origem = [*antes, "-protocol_whitelist", "file,pipe", "-i", str(entrada)]
    v = f"0:{m.video['index']}"
    # Duas passagens: uma paleta de 256 cores feita sob medida evita o aspecto lavado.
    paleta, saida = pasta / "paleta.png", pasta / "resultado.gif"
    try:
        rodar(
            [*origem, *depois, "-map", v, "-vf", f"{filtros},palettegen=stats_mode=diff",
             "-frames:v", "1", "-update", "1", str(paleta)],
            ctx, duracao, lambda f: ctx.progresso(f * 0.4),
        )  # fmt: skip
        rodar(
            [*origem, "-i", str(paleta), *depois, "-lavfi",
             f"[{v}]{filtros}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", str(saida)],
            ctx, duracao, lambda f: ctx.progresso(0.4 + f * 0.6),
        )  # fmt: skip
    finally:
        paleta.unlink(missing_ok=True)
    return _resultado(entrada, saida, _info(m, dim, "gif", duracao, []))


def _resultado(entrada: Path, saida: Path, info: dict) -> dict:
    return {"arquivo": saida.name, "nome": f"{entrada.stem}{saida.suffix}", "info": info}

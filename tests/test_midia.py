import subprocess

import pytest
from PIL import Image

from desenrola.contexto import Contexto, ErroTarefa
from desenrola.tools.ffmpeg import _programa, miniatura, sondar
from desenrola.tools.midia import converter_audio, converter_video, criar_gif


def gerar(caminho, *extra, tam="640x360", seg=3, audio=True, fonte=None):
    args = ["-f", "lavfi", "-i", fonte or f"testsrc2=s={tam}:r=30:d={seg}"]
    if audio:
        args += ["-f", "lavfi", "-i", f"sine=f=440:d={seg}"]
    r = subprocess.run([_programa("ffmpeg"), "-v", "error", "-y", *args, *extra, str(caminho)], capture_output=True)
    assert r.returncode == 0, r.stderr.decode()
    return caminho


def quadro(caminho, tmp_path):
    """Dimensões do quadro realmente decodificado, não do cabeçalho."""
    png = tmp_path / "q.png"
    subprocess.run([_programa("ffmpeg"), "-v", "error", "-y", "-i", caminho, "-frames:v", "1", png], check=True)
    return Image.open(png).convert("RGB")


def video(entrada, tmp_path, **op):
    r = converter_video(entrada, tmp_path, op, Contexto())
    saida = tmp_path / r["arquivo"]
    return saida, sondar(saida), r["info"]


@pytest.mark.parametrize(
    "formato,codec,esperado,audio",
    [("mp4", "h264", "h264", "aac"), ("mkv", "h264", "h264", "aac"), ("mov", "h264", "h264", "aac"),
     ("mp4", "av1", "av1", "aac"), ("webm", "h264", "av1", "opus")],
)  # fmt: skip
def test_converte(tmp_path, formato, codec, esperado, audio):
    _, m, info = video(gerar(tmp_path / "a.avi"), tmp_path, formato=formato, codec=codec)
    assert m.video["codec_name"] == esperado or info["nota"]  # sem placa AMD, cai para a CPU
    assert m.audios[0]["codec_name"] == audio
    assert m.duracao == pytest.approx(3, abs=0.15)


@pytest.mark.parametrize("tam", ["1920x1080", "854x480", "1080x1920", "1366x768"])
def test_av1_mantem_dimensoes(tmp_path, tam):
    e = gerar(tmp_path / "a.mp4", tam=tam, seg=1, audio=False)
    saida, _, info = video(e, tmp_path, formato="webm", nivel="maxima")
    im = quadro(saida, tmp_path)
    assert im.size == tuple(map(int, tam.split("x"))) == tuple(info["para"])


def test_reduz_resolucao_pelo_lado_menor(tmp_path):
    e = gerar(tmp_path / "a.mp4", tam="1080x1920", seg=1)
    _, m, _ = video(e, tmp_path, lado_menor=720)
    assert (m.largura, m.altura) == (720, 1280)


def test_dimensoes_impares(tmp_path):
    e = gerar(tmp_path / "a.mkv", "-c:v", "ffv1", "-pix_fmt", "yuv444p", tam="641x361", seg=1)
    _, m, _ = video(e, tmp_path)
    assert m.largura % 2 == m.altura % 2 == 0


def test_rotacao_de_celular(tmp_path):
    base = gerar(tmp_path / "b.mp4", seg=1)
    e = tmp_path / "a.mp4"
    subprocess.run([_programa("ffmpeg"), "-v", "error", "-display_rotation", "90", "-i", base, "-c", "copy", e], check=True)
    assert (sondar(e).largura, sondar(e).altura) == (360, 640)
    saida, _, _ = video(e, tmp_path)
    assert quadro(saida, tmp_path).size == (360, 640)


@pytest.mark.parametrize("formato", ["mp4", "webm"])
def test_cabe_no_tamanho(tmp_path, formato):
    ruido = "testsrc2=s=1280x720:r=30:d=6,noise=alls=40:allf=t"
    e = gerar(tmp_path / "a.mp4", "-preset", "ultrafast", "-crf", "20", fonte=ruido, seg=6)
    assert e.stat().st_size > 3_000_000
    saida, m, _ = video(e, tmp_path, formato=formato, tamanho_mb=1)
    assert 600_000 < saida.stat().st_size <= 1_000_000
    assert m.audios and not list(tmp_path.glob("passagem*"))


def test_arquivo_sem_duracao(tmp_path):
    # -live grava como o MediaRecorder do navegador: sem duração no cabeçalho.
    e = gerar(tmp_path / "a.webm", "-c:v", "libvpx", "-deadline", "realtime", "-c:a", "libopus", "-live", "1")
    assert sondar(e).duracao == pytest.approx(3, abs=0.1)
    saida, _, _ = video(e, tmp_path, tamanho_mb=1)
    assert saida.stat().st_size <= 1_000_000


def test_tamanho_impossivel_explica(tmp_path):
    e = gerar(tmp_path / "a.mp4", "-c:v", "libx264", "-preset", "ultrafast", fonte="color=s=64x64:r=1:d=900", seg=900, audio=False)
    with pytest.raises(ErroTarefa, match="mínimo"):
        video(e, tmp_path, tamanho_mb=1)


def test_corte(tmp_path):
    e = gerar(tmp_path / "a.mp4", seg=5)
    _, m, info = video(e, tmp_path, inicio=1, fim=2.5)
    assert m.duracao == pytest.approx(1.5, abs=0.1) and info["duracao"] == 1.5
    with pytest.raises(ErroTarefa, match="passa do fim"):
        video(e, tmp_path, inicio=30)


def test_copiar_nao_recomprime(tmp_path):
    e = gerar(tmp_path / "a.mkv", "-c:v", "libx264", "-c:a", "aac")
    _, m, info = video(e, tmp_path, formato="mp4", nivel="copiar")
    assert info["nota"] is None and m.video["nb_frames"] == "90"
    e = gerar(tmp_path / "b.avi")  # mpeg4 + mp3: não serve para copiar
    _, m, info = video(e, tmp_path, formato="mp4", nivel="copiar")
    assert "recomprimir" in info["nota"] and m.video["codec_name"] == "h264"


def test_nao_aumenta_video_ja_enxuto(tmp_path):
    e = gerar(tmp_path / "a.mp4", "-c:v", "libx264", "-crf", "45", "-c:a", "aac", "-b:a", "32k")
    saida, _, info = video(e, tmp_path, nivel="maxima")
    assert "bem comprimido" in info["nota"]
    assert saida.stat().st_size < e.stat().st_size * 1.05


def test_hdr_vira_sdr(tmp_path):
    e = gerar(
        tmp_path / "a.mp4", "-c:v", "libx265", "-pix_fmt", "yuv420p10le", "-x265-params",
        "log-level=error:colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc", seg=1,
    )  # fmt: skip
    assert sondar(e).hdr
    _, m, _ = video(e, tmp_path)
    assert not m.hdr and m.video["pix_fmt"] == "yuv420p" and m.video.get("color_transfer") == "bt709"


def test_remove_localizacao(tmp_path):
    e = gerar(tmp_path / "a.mp4", "-metadata", "location=-23.5505-046.6333/", seg=1)
    assert b"loci" in e.read_bytes()
    saida, _, _ = video(e, tmp_path)
    assert b"loci" not in saida.read_bytes()


def test_sem_audio(tmp_path):
    _, m, _ = video(gerar(tmp_path / "a.mp4", seg=1), tmp_path, sem_audio=True)
    assert not m.audios


@pytest.mark.parametrize("formato,codec", [("mp3", "mp3"), ("m4a", "aac"), ("opus", "opus"), ("wav", "pcm_s16le"), ("flac", "flac")])
def test_extrai_audio(tmp_path, formato, codec):
    r = converter_audio(gerar(tmp_path / "a.mp4"), tmp_path, {"formato": formato}, Contexto())
    m = sondar(tmp_path / r["arquivo"])
    assert m.audios[0]["codec_name"] == codec and not m.video
    assert m.duracao == pytest.approx(3, abs=0.1)


def test_musica_mantem_titulo_e_capa(tmp_path):
    capa = tmp_path / "capa.png"
    Image.new("RGB", (100, 100), "red").save(capa)
    e = tmp_path / "a.flac"
    subprocess.run(
        [_programa("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "sine=d=2", "-i", capa, "-map", "0", "-map", "1",
         "-c:v", "copy", "-disposition:v", "attached_pic", "-metadata", "title=Aquarela", e], check=True,
    )  # fmt: skip
    r = converter_audio(e, tmp_path, {"formato": "mp3"}, Contexto())
    saida = tmp_path / r["arquivo"]
    assert sondar(saida).capa and not sondar(saida).video
    assert "Aquarela" in saida.read_bytes().decode("utf-16-le", "ignore") or b"Aquarela" in saida.read_bytes()


def test_video_mudo_explica(tmp_path):
    with pytest.raises(ErroTarefa, match="não tem áudio"):
        converter_audio(gerar(tmp_path / "a.mp4", audio=False, seg=1), tmp_path, {}, Contexto())


def test_gif(tmp_path):
    e = gerar(tmp_path / "a.mp4")
    r = criar_gif(e, tmp_path, {"largura": 320, "fps": 10, "inicio": 1, "fim": 2}, Contexto())
    im = Image.open(tmp_path / r["arquivo"])
    assert im.size == (320, 180) and 9 <= im.n_frames <= 11
    assert not (tmp_path / "paleta.png").exists()


def test_gif_longo_explica(tmp_path):
    e = gerar(tmp_path / "a.mp4", "-preset", "ultrafast", fonte="color=s=64x64:r=5:d=90", seg=90, audio=False)
    with pytest.raises(ErroTarefa, match="60 segundos"):
        criar_gif(e, tmp_path, {}, Contexto())


def test_miniatura(tmp_path):
    miniatura(gerar(tmp_path / "a.mp4", seg=1), tmp_path / "m.webp", 160)
    assert Image.open(tmp_path / "m.webp").size == (160, 90)


@pytest.mark.parametrize("lista", [
    "#EXTM3U\n#EXT-X-TARGETDURATION:3\n#EXTINF:3,\nsegredo.ts\n#EXT-X-ENDLIST\n",
    "ffconcat version 1.0\nfile segredo.ts\n",
])  # fmt: skip
def test_lista_disfarcada_nao_puxa_outros_arquivos(tmp_path, lista):
    gerar(tmp_path / "segredo.ts", seg=1)
    e = tmp_path / "a.ts"
    e.write_text(lista)
    with pytest.raises(ErroTarefa):
        converter_video(e, tmp_path, {}, Contexto())

import json
import subprocess
import sys
import threading
import time

import pytest

from desenrola.contexto import Cancelada, Contexto, ErroTarefa
from desenrola.tools import transcricao as tr
from desenrola.tools.ffmpeg import _BIN, _programa


def pedaco(texto, t):
    return {"text": texto.encode().decode("latin-1"), "t_dtw": t}


def test_junta_pedacos_e_letras_partidas():
    a, b = " ação".encode()[:3].decode("latin-1"), " ação".encode()[3:].decode("latin-1")
    dados = {"transcription": [{"tokens": [
        {"text": "[_BEG_]", "t_dtw": -1},
        {"text": a, "t_dtw": 10}, {"text": b, "t_dtw": 30},
        pedaco(".", 50), pedaco(" Fim", 130),
    ]}]}  # fmt: skip
    # Fala de 2 a 3 s e de 20 a 22 s: sem o silêncio, a segunda começa em 1,2 s.
    registro = "x: vad_segment_info: orig_start: 2.00, orig_end: 3.00, vad_start: 0.00, vad_end: 1.00\n"
    registro += "x: vad_segment_info: orig_start: 20.00, orig_end: 22.00, vad_start: 1.20, vad_end: 3.20\n"
    assert tr._palavras(dados, tr._trechos(registro), 10) == [["ação.", 12.1, 13.0], ["Fim", 30.1, 32.0]]


def fala(n, passo=0.4):
    """Frases de 8 palavras com uma pausa longa no meio."""
    pausa = lambda i: 5 if i >= n // 2 else 0  # noqa: E731
    return [[f"palavra{'.' if i % 8 == 7 else ''}", i * passo + pausa(i), i * passo + pausa(i) + 0.35] for i in range(n)]


def test_paragrafos_quebram_na_pausa():
    p = tr._paragrafos(fala(32))
    assert [len(x) for x in p] == [2, 2] and p[1][0]["de"] == pytest.approx(11.4)


def test_legendas_cabem_na_tela_e_nao_se_sobrepoem():
    legendas = tr._legendas(fala(200))
    for (de, ate, texto), prox in zip(legendas, [*legendas[1:], (1e9, 0, "")]):
        linhas = texto.split("\n")
        assert len(linhas) <= 2 and max(map(len, linhas)) <= 48
        assert de < ate <= prox[0] and ate - de <= 7


def test_exporta_todos_os_formatos():
    t = {"titulo": "Reunião", "palavras": fala(32), "paragrafos": tr._paragrafos(fala(32))}
    assert tr.exportar(t, "srt").startswith(b"1\n00:00:00,000 --> ")
    assert tr.exportar(t, "vtt").startswith(b"WEBVTT\n\n00:00:00.000 --> ")
    assert tr.exportar(t, "txt").decode("utf-8-sig").count("\n\n") == 1
    assert tr.exportar(t, "docx")[:2] == b"PK"
    assert tr._tempo(3661.5, ",") == "01:01:01,500"


# Daqui em diante usa o modelo de verdade, com uma voz do Windows.
precisa = pytest.mark.skipif(
    sys.platform != "win32" or not tr.MODELO.exists() or not (_BIN / "whisper-cli.exe").exists(),
    reason="whisper não instalado",
)
FRASES = ["Bom dia a todos. A Conceição já conversou com o financeiro e não há pendências.",
          "O João viajou para São Paulo e volta na próxima terça-feira."]  # fmt: skip


@pytest.fixture(scope="module")
def gravacao(tmp_path_factory):
    pasta = tmp_path_factory.mktemp("voz")
    roteiro = pasta / "fala.ps1"
    roteiro.write_text(
        "param($pasta,$a,$b); Add-Type -AssemblyName System.Speech\n"
        "$v = New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
        "$v.SelectVoiceByHints(0, 0, 0, [Globalization.CultureInfo]'pt-BR')\n"
        "$v.SetOutputToWaveFile(\"$pasta\\a.wav\"); $v.Speak($a)\n"
        "$v.SetOutputToWaveFile(\"$pasta\\b.wav\"); $v.Speak($b); $v.Dispose()",
        encoding="utf-8-sig",
    )
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", roteiro, pasta, *FRASES], check=True)
    # Três segundos de silêncio, a primeira frase, doze de silêncio e a segunda.
    subprocess.run(
        [_programa("ffmpeg"), "-v", "error", "-y", "-i", pasta / "a.wav", "-i", pasta / "b.wav", "-filter_complex",
         "[0]adelay=3000,apad=pad_dur=12[c];[c][1]concat=n=2:v=0:a=1", pasta / "reunião.mp3"],
        check=True,
    )  # fmt: skip
    return pasta / "reunião.mp3"


@precisa
def test_transcreve_portugues_com_tempos_certos(tmp_path, gravacao):
    r = tr.transcrever(gravacao, tmp_path, {"formato": "srt"}, Contexto())
    t = json.loads((tmp_path / "resultado.json").read_text(encoding="utf-8"))
    texto = " ".join(p[0] for p in t["palavras"])
    assert t["idioma"] == "pt" and "Conceição já conversou" in texto and "João viajou para São Paulo" in texto
    assert len(t["paragrafos"]) == 2 and 2.5 < t["paragrafos"][0][0]["de"] < 3.8
    assert t["paragrafos"][1][0]["de"] - t["paragrafos"][0][-1]["ate"] > 9
    assert r["nome"] == "reunião.srt" and "português" in r["info"]["nota"]
    assert sorted(f.name for f in tmp_path.iterdir()) == ["resultado.json", "resultado.srt"]


@precisa
def test_corte_mantem_os_tempos_do_original(tmp_path, gravacao):
    tr.transcrever(gravacao, tmp_path, {"inicio": 12, "idioma": "pt"}, Contexto())
    t = json.loads((tmp_path / "resultado.json").read_text(encoding="utf-8"))
    assert len(t["paragrafos"]) == 1 and t["palavras"][0][1] > 18


@precisa
def test_silencio_e_cancelamento(tmp_path, gravacao):
    subprocess.run([_programa("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "anoisesrc=a=0.01:c=pink:d=20", tmp_path / "s.mp3"], check=True)
    with pytest.raises(ErroTarefa, match="fala"):
        tr.transcrever(tmp_path / "s.mp3", tmp_path, {}, Contexto())
    ctx = Contexto()
    threading.Timer(1, ctx.cancelar).start()
    inicio = time.monotonic()
    with pytest.raises(Cancelada):
        tr.transcrever(gravacao, tmp_path, {}, ctx)
    assert time.monotonic() - inicio < 3

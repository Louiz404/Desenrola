"""Processo que remove fundos com o BiRefNet. Fica aberto entre uma imagem e outra: carregar leva ~5 s.

Uma linha JSON por pedido no stdin, uma ou mais mensagens JSON por linha no stdout. Termina quando o stdin fecha.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
import pyvips

from ..contexto import ErroTarefa
from . import imagem

LADO = 1024  # entrada fixa do modelo
_MEDIA = np.array([0.485, 0.456, 0.406], np.float32)
_DESVIO = np.array([0.229, 0.224, 0.225], np.float32)


class Modelo:
    def __init__(self, caminho: str):
        self.caminho = caminho
        placa = "DmlExecutionProvider" in ort.get_available_providers()
        try:
            self._abrir(placa)
        except Exception:
            if not placa:
                raise
            self._abrir(placa=False)  # PC sem placa compatível com DirectX 12

    def _abrir(self, placa: bool) -> None:
        op = ort.SessionOptions()
        op.log_severity_level = 3
        if placa:
            op.enable_mem_pattern = False
            # Fundido num bloco só, o grafo pede mais memória de vídeo e transborda para a RAM.
            op.add_session_config_entry("ep.dml.disable_graph_fusion", "1")
        else:
            op.intra_op_num_threads = min(10, os.cpu_count() or 4)
        self.placa = placa
        self.sessao = ort.InferenceSession(
            self.caminho, op, providers=["DmlExecutionProvider" if placa else "CPUExecutionProvider"]
        )

    def mascara(self, rgb: np.ndarray) -> np.ndarray:
        x = cv2.resize(rgb, (LADO, LADO), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
        x = ((x - _MEDIA) / _DESVIO).transpose(2, 0, 1)[None]
        try:
            y = self.sessao.run(None, {"input_image": x})[0]
        except Exception:
            if not self.placa:
                raise
            self._abrir(placa=False)  # placa ocupada ou sem memória: o processador dá conta, só que mais devagar
            y = self.sessao.run(None, {"input_image": x})[0]
        return 1 / (1 + np.exp(-y[0, 0].astype(np.float32)))


def _descontaminar(rgb: np.ndarray, alfa: np.ndarray) -> np.ndarray:
    """Tira das bordas a cor do fundo antigo, que apareceria como um halo sobre o fundo novo."""
    h, w = alfa.shape
    k = min(1.0, 2048 / max(h, w))
    menor = (max(1, round(w * k)), max(1, round(h * k)))
    i = cv2.resize(rgb, menor, interpolation=cv2.INTER_AREA).astype(np.float32)
    a = cv2.resize(alfa, menor, interpolation=cv2.INTER_AREA)[..., None]

    def separar(frente: np.ndarray, tras: np.ndarray, raio: int):
        def media(m):
            m = cv2.blur(m, (raio, raio))
            return m if m.ndim == 3 else m[..., None]

        f = media(frente * a) / (media(a) + 1e-5)
        b = media(tras * (1 - a)) / (media(1 - a) + 1e-5)
        return f, b

    f, b = separar(i, i, 91)
    f = np.clip(f + a * (i - a * f - (1 - a) * b), 0, 255)
    f, b = separar(f, b, 7)

    saida = rgb.copy()
    mapa_x = (np.arange(w, dtype=np.float32) + 0.5) * menor[0] / w - 0.5
    # Em blocos: poupa memória em fotos de 50 MP e pula onde não há borda para limpar.
    for y, x in ((y, x) for y in range(0, h, 256) for x in range(0, w, 256)):
        bloco = np.s_[y : min(h, y + 256), x : min(w, x + 256)]
        aa = alfa[bloco][..., None]
        if not ((aa > 0) & (aa <= 0.995)).any():
            continue
        mapa_y = (np.arange(y, bloco[0].stop, dtype=np.float32) + 0.5) * menor[1] / h - 0.5
        mx, my = np.meshgrid(mapa_x[bloco[1]], mapa_y)
        ff = cv2.remap(f, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        bb = cv2.remap(b, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        limpa = np.clip(ff + aa * (rgb[bloco] - aa * ff - (1 - aa) * bb), 0, 255)
        saida[bloco] = np.where(aa > 0.995, rgb[bloco], np.rint(limpa).astype(np.uint8))
    return saida


def _compor(rgb: np.ndarray, alfa: np.ndarray, fundo: str, original: np.ndarray) -> np.ndarray:
    if fundo == "desfocado":
        h, w = alfa.shape
        k = min(1.0, 1024 / max(h, w))
        pequena = cv2.resize(original, (max(1, round(w * k)), max(1, round(h * k))), interpolation=cv2.INTER_AREA)
        a = 1 - cv2.resize(alfa, pequena.shape[1::-1], interpolation=cv2.INTER_AREA)
        # O desfoque ignora o objeto, para ele não vazar como uma sombra em volta de si mesmo.
        sigma = max(pequena.shape) / 45
        peso = cv2.GaussianBlur(a, (0, 0), sigma)[..., None]
        borrada = cv2.GaussianBlur(pequena.astype(np.float32) * a[..., None], (0, 0), sigma) / (peso + 1e-3)
        tras = cv2.resize(np.clip(borrada, 0, 255).astype(np.uint8), (w, h), interpolation=cv2.INTER_CUBIC)
    else:
        tras = np.full_like(rgb, 255 if fundo == "branco" else 0)
    saida = np.empty_like(rgb)
    for y in range(0, len(rgb), 512):
        a = alfa[y : y + 512, :, None]
        saida[y : y + 512] = np.rint(rgb[y : y + 512] * a + tras[y : y + 512] * (1 - a))
    return saida


def remover(modelo: Modelo, dizer, entrada: str, pasta: str, fundo: str, formato: str, aparar: bool) -> dict:
    img = imagem._normalizar(imagem.abrir(Path(entrada)))
    alfa_antiga = img[-1].numpy() if img.hasalpha() else None
    if img.hasalpha():
        img = img.flatten(background=[255, 255, 255])
    original = img[:3].numpy()
    h, w = original.shape[:2]

    m = modelo.mascara(original)
    dizer(progresso=0.8)
    if (m > 0.5).mean() < 0.0005:
        raise ErroTarefa("Não encontrei um objeto em destaque nesta imagem.")
    alfa = cv2.resize(m, (w, h), interpolation=cv2.INTER_CUBIC if max(h, w) > LADO else cv2.INTER_AREA)
    alfa = np.clip((alfa - 0.02) / 0.96, 0, 1)  # some com a névoa quase invisível que o modelo deixa no fundo
    if alfa_antiga is not None:
        alfa *= alfa_antiga.astype(np.float32) / 255
    rgb = _descontaminar(original, alfa)

    if aparar:
        ys, xs = np.where(alfa.max(1) > 0.05)[0], np.where(alfa.max(0) > 0.05)[0]
        if len(ys) and len(xs):
            folga = round(max(ys[-1] - ys[0], xs[-1] - xs[0]) * 0.02)
            corte = np.s_[max(0, ys[0] - folga) : ys[-1] + 1 + folga, max(0, xs[0] - folga) : xs[-1] + 1 + folga]
            rgb, alfa, original = rgb[corte].copy(), alfa[corte].copy(), original[corte].copy()

    if fundo == "transparente":
        final = np.dstack([rgb, np.rint(alfa * 255).astype(np.uint8)])
        final[final[..., 3] == 0] = 0  # cor invisível só deixaria o arquivo maior
    else:
        final = _compor(rgb, alfa, fundo, original)
    v = pyvips.Image.new_from_array(final, interpretation="srgb")
    if formato == "png":
        dados = v.pngsave_buffer(compression=7, filter="all", keep="none")
    elif formato == "webp":
        dados = v.webpsave_buffer(Q=90, alpha_q=100, effort=4, smart_subsample=True, keep="none")
    else:
        dados = v.jpegsave_buffer(Q=92, optimize_coding=True, interlace=True, keep="none")
    Path(pasta, f"resultado.{formato}").write_bytes(dados)
    return {
        "arquivo": f"resultado.{formato}",
        "info": {
            "de": [w, h], "para": [v.width, v.height], "formato": formato,
            "nota": None if modelo.placa else "Feito pelo processador: a placa de vídeo não estava disponível.",
        },
    }  # fmt: skip


def main() -> None:
    canal, sys.stdout = sys.stdout, sys.stderr

    def dizer(**mensagem) -> None:
        print(json.dumps(mensagem), file=canal, flush=True)

    modelo = Modelo(sys.argv[1])
    dizer(progresso=0.5)
    for linha in sys.stdin:
        try:
            dizer(resultado=remover(modelo, dizer, **json.loads(linha)))
        except ErroTarefa as e:
            dizer(erro=str(e))
        except Exception as e:
            dizer(falha=repr(e))


if __name__ == "__main__":
    main()

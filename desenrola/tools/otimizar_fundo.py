"""Prepara o BiRefNet para a placa de vídeo: `python -m desenrola.tools.otimizar_fundo`. Roda uma vez, após o download.

O arquivo publicado imita a convolução deformável com quatro GatherND e dezenas de blocos de 411 MB. Aqui ela vira
GridSample, com a mesma conta. Na RX 7600: de 2,2 s e 7,1 GB para 0,4 s e 4,3 GB por imagem, com o mesmo recorte.
"""

from __future__ import annotations

import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
from onnx import TensorProto, helper, numpy_helper

from .fundo import MODELO, MODELO_LEVE

_FORMA = ("Transpose", "Reshape", "Unsqueeze", "Cast")
_FAIXAS = 16  # as convoluções maiores são calculadas em faixas, para caberem em pouca memória


def _simplificar(origem: Path, destino: Path, provedor: str) -> onnx.ModelProto:
    op = ort.SessionOptions()
    op.log_severity_level = 3
    op.enable_mem_pattern = False
    op.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    op.add_session_config_entry("ep.dml.disable_graph_fusion", "1")
    op.optimized_model_filepath = str(destino)
    ort.InferenceSession(str(origem), op, providers=[provedor])
    return onnx.load(destino)


def _formas(modelo: onnx.ModelProto) -> dict[str, list[int]]:
    inferido = onnx.shape_inference.infer_shapes(modelo, data_prop=True)
    return {
        v.name.replace("InsertedPrecisionFreeCast_", ""): [d.dim_value for d in v.type.tensor_type.shape.dim]
        for v in inferido.graph.value_info
    }


def _deformavel(g: onnx.GraphProto, prefixo: str, produtor: dict, formas: dict) -> tuple[str, list[onnx.NodeProto]]:
    """Nós que substituem uma convolução deformável, e o nome da convolução que eles aposentam."""

    def subir(x: str) -> str:
        while x in produtor and produtor[x].op_type in _FORMA:
            x = produtor[x].input[0]
        return x

    nos = [n for n in g.node if n.name.startswith(prefixo + "/")]
    dados = subir(next(n for n in nos if n.op_type == "GatherND").input[0])
    coord = next(n for n in nos if n.op_type == "Floor").input[0]
    conv = next(n for n in nos if n.op_type == "Conv" and "modulator" not in n.name and "offset" not in n.name)
    produto = produtor[subir(conv.input[0])]
    [mascara] = [subir(i) for i in produto.input if produtor[subir(i)].op_type != "Sum"]
    _, _, pontos, _, h, w = formas[coord]
    canais, h_dados, w_dados = formas[dados][1:]
    k = round(pontos**0.5)
    atributos = {a.name: helper.get_attribute_value(a) for a in conv.attribute}
    if list(atributos["strides"]) != [k, k] or any(atributos.get("pads", [])):
        raise ValueError(f"Convolução inesperada em {prefixo}")

    novos: list[onnx.NodeProto] = []
    base = prefixo + "/amostra"

    def const(nome: str, valor, tipo=np.int64) -> str:
        g.initializer.append(numpy_helper.from_array(np.array(valor, tipo), base + nome))
        return base + nome

    def no(tipo: str, entradas: list[str], nome: str, **attr) -> str:
        novos.append(helper.make_node(tipo, entradas, [base + nome], base + nome, **attr))
        return base + nome

    # Coordenadas (linha, coluna) de cada ponto viram uma grade (x, y) de -1 a 1, já na ordem que a convolução lê.
    c = no("Cast", [coord], "/c1", to=TensorProto.FLOAT)
    c = no("Reshape", [c, const("/f1", [k, k, 2, h, w])], "/c2")
    c = no("Transpose", [c], "/c3", perm=[3, 0, 4, 1, 2])
    c = no("Reshape", [c, const("/f2", [1, h * k, w * k, 2])], "/c4")
    c = no("Gather", [c, const("/xy", [1, 0])], "/c5", axis=3)
    c = no("Mul", [c, const("/escala", [2 / (w_dados - 1), 2 / (h_dados - 1)], np.float32)], "/c6")
    grade = no("Sub", [c, const("/um", 1, np.float32)], "/grade")
    m = no("Reshape", [mascara, const("/f3", [k, k, h, w])], "/m1")
    m = no("Transpose", [m], "/m2", perm=[2, 0, 3, 1])
    m = no("Reshape", [m, const("/f4", [1, 1, h * k, w * k])], "/mascara")
    # Em meia precisão o GridSample do DirectML devolve valores errados: só ele roda em precisão completa.
    dados = no("Cast", [dados], "/dados", to=TensorProto.FLOAT)

    faixas = _FAIXAS if canais * pontos * h * w > 4e7 else 1
    passo, partes = h // faixas * k, []
    for j in range(faixas):
        gj, mj = grade, m
        if faixas > 1:
            de, ate = const(f"/de{j}", [j * passo]), const(f"/ate{j}", [(j + 1) * passo])
            gj = no("Slice", [grade, de, ate, const(f"/eg{j}", [1])], f"/g{j}")
            mj = no("Slice", [m, de, ate, const(f"/em{j}", [2])], f"/mf{j}")
        a = no("GridSample", [dados, gj], f"/a{j}", mode="bilinear", padding_mode="border", align_corners=1)
        a = no("Cast", [a], f"/b{j}", to=TensorProto.FLOAT16)
        a = no("Mul", [a, mj], f"/p{j}")
        parte = onnx.NodeProto()
        parte.CopyFrom(conv)
        parte.name = f"{base}/conv{j}"
        parte.input[0] = a
        parte.output[0] = conv.output[0] if faixas == 1 else f"{base}/s{j}"
        novos.append(parte)
        partes.append(parte.output[0])
    if faixas > 1:
        novos.append(helper.make_node("Concat", partes, [conv.output[0]], base + "/junta", axis=2))
    return conv.name, novos


def _reescrever(modelo: onnx.ModelProto, formas: dict) -> None:
    g = modelo.graph
    produtor = {o: n for n in g.node for o in n.output}
    leitores = defaultdict(list)
    for n in g.node:
        for i in n.input:
            leitores[i].append(n)

    prefixos = sorted({n.name.rsplit("/", 1)[0] for n in g.node if n.op_type == "GatherND" and "atrous_conv" in n.name})
    if len(prefixos) != 20:
        raise ValueError(f"Modelo diferente do esperado: {len(prefixos)} convoluções deformáveis em vez de 20")
    novos = dict(_deformavel(g, p, produtor, formas) for p in prefixos)

    # Os redimensionamentos vinham cercados de conversões para precisão completa, com o dobro da memória.
    troca, sobrando = {}, set()
    for n in g.node:
        antes, depois = produtor.get(n.input[0]) if n.input else None, leitores[n.output[0]]
        if (
            n.op_type == "Resize" and antes and antes.op_type == "Cast" and depois
            and all(d.op_type == "Cast" and d.attribute[0].i == TensorProto.FLOAT16 for d in depois)
        ):  # fmt: skip
            n.input[0] = antes.input[0]
            for d in depois:
                troca[d.output[0]] = n.output[0]
                sobrando.add(d.name)

    nos = [x for n in g.node if n.name not in sobrando for x in novos.get(n.name, [n])]
    for n in nos:
        for i, x in enumerate(n.input):
            n.input[i] = troca.get(x, x)
    _ordenar(g, nos)


def _ordenar(g: onnx.GraphProto, nos: list[onnx.NodeProto]) -> None:
    """Põe os nós em ordem de execução e descarta o que ficou sem uso."""
    produtor = {o: n for n in nos for o in n.output}
    ordem, vistos = [], set()
    pilha = [(produtor[s.name], iter(produtor[s.name].input)) for s in g.output]
    vistos.update(id(n) for n, _ in pilha)
    while pilha:
        atual, entradas = pilha[-1]
        for i in entradas:
            if (n := produtor.get(i)) is not None and id(n) not in vistos:
                vistos.add(id(n))
                pilha.append((n, iter(n.input)))
                break
        else:
            pilha.pop()
            ordem.append(atual)
    usados = {i for n in ordem for i in n.input}
    pesos = [p for p in g.initializer if p.name in usados]
    del g.node[:], g.initializer[:], g.value_info[:]
    g.node.extend(ordem)
    g.initializer.extend(pesos)


def main() -> None:
    with tempfile.TemporaryDirectory(dir=MODELO.parent) as pasta:
        rascunho = Path(pasta, "a.onnx")
        formas = _formas(_simplificar(MODELO, rascunho, "CPUExecutionProvider"))
        modelo = onnx.load(MODELO)
        _reescrever(modelo, formas)
        onnx.save(modelo, rascunho)
        pronto = Path(pasta, "b.onnx")
        try:
            _simplificar(rascunho, pronto, "DmlExecutionProvider")
        except Exception:  # sem placa compatível
            _simplificar(rascunho, pronto, "CPUExecutionProvider")
        pronto.replace(MODELO_LEVE)
    print(f"Pronto: {MODELO_LEVE}")


if __name__ == "__main__":
    main()

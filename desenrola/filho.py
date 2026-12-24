"""Processo filho: executa uma função de PDF ou do Office isolada do servidor.

Recebe {"funcao", "args"} em JSON pelo stdin (senhas não aparecem na linha de comando) e responde
uma mensagem JSON por linha. Tudo o que bibliotecas imprimirem vai para o stderr.
"""

import importlib
import json
import sys

FUNCOES = {
    "juntar": "pdf_filho", "comprimir": "pdf_filho", "organizar": "pdf_filho", "dividir": "pdf_filho",
    "imagens": "pdf_filho", "word": "pdf_filho", "ocr": "pdf_filho", "senha": "pdf_filho", "previa": "pdf_filho",
    "office": "office_filho",
}  # fmt: skip


def main() -> None:
    canal, sys.stdout = sys.stdout, sys.stderr

    def dizer(**mensagem) -> None:
        print(json.dumps(mensagem), file=canal, flush=True)

    from .contexto import ErroTarefa

    pedido = json.loads(sys.stdin.readline())
    try:
        modulo = importlib.import_module(f".tools.{FUNCOES[pedido['funcao']]}", __package__)
        dizer(resultado=getattr(modulo, pedido["funcao"])(dizer, **pedido["args"]))
    except ErroTarefa as e:
        dizer(erro=str(e))


if __name__ == "__main__":
    main()

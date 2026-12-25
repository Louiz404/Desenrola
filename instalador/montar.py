"""Monta o programa e o instalador: `.venv\\Scripts\\python.exe instalador\\montar.py`

Precisa em build/baixados: o Python embutível (python.org) e o Inno Setup 6 (jrsoftware.org).
"""

from __future__ import annotations

import compileall
import getpass
import hashlib
import io
import os
import py_compile
import re
import shutil
import struct
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

from arte import desenhar

RAIZ = Path(__file__).resolve().parent.parent
BUILD = RAIZ / "build"
APP = BUILD / "app"
BAIXADOS = BUILD / "baixados"
PYTHON = BAIXADOS / "python-3.13.17-embed-amd64.zip"
PYTHON_SHA256 = "9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38"
INNO = BAIXADOS / "innosetup-6.7.3.exe"
INNO_SHA256 = "9c73c3bae7ed48d44112a0f48e66742c00090bdb5bef71d9d3c056c66e97b732"
SISTEMA = Path(os.environ["SystemRoot"], "System32")
# Podem faltar em um Windows recém-instalado, e as bibliotecas de IA precisam delas. A licença da Microsoft e a do Vulkan
# (Apache 2.0) permitem que acompanhem o programa.
DO_SISTEMA = {
    "python": ["msvcp140.dll", "msvcp140_1.dll", "vcruntime140.dll", "vcruntime140_1.dll"],
    "bin": ["vulkan-1.dll"],
}
# Vêm em qualquer Windows 11.
DO_WINDOWS = re.compile(
    r"(api-ms-|ext-ms-)|^(advapi32|avicap32|avrt|bcrypt|bcryptprimitives|cfgmgr32|combase|comctl32|comdlg32|crypt32|cryptbase|d2d1"
    r"|d3d11|d3d12|d3d9|dbghelp|dnsapi|dwmapi|dwrite|dxcore|dxgi|dxva2|gdi32|gdiplus|imm32|iphlpapi|kernel32|kernelbase|mf|mfplat"
    r"|mfreadwrite|mpr|msimg32|msvcrt|ncrypt|netapi32|normaliz|ntdll|ntdsapi|ole32|oleacc|oleaut32|oledlg|opengl32|pdh|powrprof|propsys"
    r"|psapi|rpcrt4|secur32|setupapi|shell32|shlwapi|ucrtbase|user32|userenv|usp10|uxtheme|version|wer|winhttp|wininet|winmm"
    r"|winspool|wintrust|wldap32|ws2_32|wsock32|wtsapi32|activeds|loadperf|msacm32|odbc32|rasapi32|dsprop|dssec|shfolder|credui|bcp47langs|wevtapi|urlmon|mswsock|sfc|lz32|ktmw32|aclui|dsound|query)\.(dll|drv)$", re.I,
)  # fmt: skip


def rodar(*args, **kw) -> None:
    subprocess.run([str(a) for a in args], check=True, **kw)


def conferir(arquivo: Path, sha256: str) -> None:
    if hashlib.sha256(arquivo.read_bytes()).hexdigest() != sha256:
        sys.exit(f"{arquivo.name} não é o arquivo esperado")


def importadas(programa: Path) -> list[str]:
    """DLLs que um executável exige para abrir (tabela de importação do cabeçalho PE)."""
    d = programa.read_bytes()
    pe = struct.unpack_from("<I", d, 60)[0]
    secoes, opcional = struct.unpack_from("<H", d, pe + 6)[0], struct.unpack_from("<H", d, pe + 20)[0]
    inicio = pe + 24
    mapa = [struct.unpack_from("<IIII", d, inicio + opcional + 40 * i + 8) for i in range(secoes)]

    def lugar(v: int) -> int:
        return next(v - a + onde for tam, a, bruto, onde in mapa if a <= v < a + max(tam, bruto))

    tabela = struct.unpack_from("<I", d, inicio + (112 if struct.unpack_from("<H", d, inicio)[0] == 0x20B else 96) + 8)[0]
    nomes = []
    q = lugar(tabela) if tabela else None
    while q and (nome := struct.unpack_from("<I", d, q + 12)[0]):
        s = lugar(nome)
        nomes.append(d[s : d.index(0, s)].decode())
        q += 20
    return nomes


def python() -> None:
    conferir(PYTHON, PYTHON_SHA256)
    destino = APP / "python"
    with zipfile.ZipFile(PYTHON) as z:
        z.extractall(destino)
    pacotes = destino / "Lib" / "site-packages"
    # --no-deps: a lista já tem tudo, e o pymupdf puxaria o onnxruntime comum, que apaga o da placa de vídeo.
    rodar(sys.executable, "-m", "pip", "install", "-q", "--no-deps", "--no-compile", "--only-binary", ":all:", "--no-binary", "pyvips",
          "--disable-pip-version-check", "--target", pacotes, "-r", RAIZ / "instalador" / "requirements.txt")  # fmt: skip
    # Só estes caminhos valem: nada do Python que a pessoa já tenha se mistura.
    next(destino.glob("python3*._pth")).write_text("python313.zip\n.\nLib\\site-packages\n..\nimport site\n")
    for sobra in ("bin", "pythonwin", "PyWin32.chm"):
        alvo = pacotes / sobra
        shutil.rmtree(alvo) if alvo.is_dir() else alvo.unlink(missing_ok=True)
    for testes in [*pacotes.rglob("tests"), *pacotes.rglob("test")]:
        if testes.is_dir() and testes.parent.name in {"sympy", "networkx", "numpy", "fontTools", "onnx", "tabulate", "mpmath"}:
            shutil.rmtree(testes)


def programa() -> None:
    shutil.copytree(RAIZ / "desenrola", APP / "desenrola", ignore=shutil.ignore_patterns("__pycache__"))
    rodar("npm.cmd", "run", "build", cwd=RAIZ / "web", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shutil.copytree(RAIZ / "web" / "dist", APP / "web" / "dist")
    shutil.copytree(RAIZ / "bin", APP / "bin")
    for pasta, nomes in DO_SISTEMA.items():
        for nome in nomes:
            shutil.copy2(SISTEMA / nome, APP / pasta / nome)
    for nome in ("LICENSE", "THIRD_PARTY_LICENSES.md"):
        shutil.copy2(RAIZ / nome, APP / nome)
    shutil.copy2(RAIZ / "instalador" / "COMPONENTES.md", APP / "COMPONENTES.md")
    (APP / "instalado").touch()

    # O compilador deixa no whisper-cli o caminho do código, com o nome de quem compilou.
    whisper = APP / "bin" / "whisper-cli.exe"
    eu = getpass.getuser().encode()
    whisper.write_bytes(re.sub(rb"(?i)(users[\\/])" + re.escape(eu), lambda m: m[1] + b"x" * len(eu), whisper.read_bytes()))


def icone() -> None:
    import pyvips
    from PIL import Image

    svg = (RAIZ / "web" / "public" / "icon.svg").read_bytes()
    grande = pyvips.Image.svgload_buffer(svg, scale=8)
    img = Image.open(io.BytesIO(grande.pngsave_buffer())).convert("RGBA")
    lado = max(img.size)
    quadro = Image.new("RGBA", (lado, lado))
    quadro.paste(img, ((lado - img.width) // 2, (lado - img.height) // 2))
    quadro.resize((256, 256), Image.LANCZOS).save(
        APP / "desenrola.ico", sizes=[(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 128, 256)]
    )


def verificar() -> None:
    """Recusa o pacote se faltar alguma DLL em um PC limpo, ou se algo daqui vazar junto."""
    binarios = [p for p in APP.rglob("*") if p.suffix.lower() in {".exe", ".dll", ".pyd"}]
    nossas = {p.name.lower() for p in binarios}
    faltam = {
        f"{p.relative_to(APP)} pede {dll}"
        for p in binarios
        for dll in importadas(p)
        if dll.lower() not in nossas and not DO_WINDOWS.search(dll)
    }
    eu = getpass.getuser().lower().encode()
    vazou = [str(p.relative_to(APP)) for p in APP.rglob("*") if p.is_file() and re.search(rb"users[\\/]+" + re.escape(eu), p.read_bytes().lower())]
    proibidos = [str(p) for n in ("dados", "modelos") if (p := APP / n).exists()]
    if faltam or vazou or proibidos:
        sys.exit("\n".join(["Pacote recusado:", *sorted(faltam), *(f"caminho pessoal em {v}" for v in vazou), *proibidos]))


def main() -> None:
    if APP.exists():
        shutil.rmtree(APP)
    APP.mkdir(parents=True)
    python()
    programa()
    icone()
    desenhar(BUILD / "arte")
    # Já compilado, abre mais rápido; -s tira daqui o caminho desta máquina.
    compileall.compile_dir(APP, quiet=2, workers=0, stripdir=str(APP), invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
    verificar()
    print(f"Programa: {sum(p.stat().st_size for p in APP.rglob('*') if p.is_file()) / 1e6:.0f} MB em {APP}")
    if "--sem-instalador" in sys.argv:
        return

    iscc = BUILD / "inno" / "ISCC.exe"
    if not iscc.exists():
        conferir(INNO, INNO_SHA256)
        rodar(INNO, "/PORTABLE=1", "/VERYSILENT", "/SUPPRESSMSGBOXES", "/CURRENTUSER", "/NOICONS", f"/DIR={iscc.parent}")
    versao = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    rodar(iscc, "/Q", f"/DVersao={versao}", RAIZ / "instalador" / "Desenrola.iss")
    pronto = BUILD / f"Desenrola-Setup-{versao}.exe"
    print(f"Instalador: {pronto.stat().st_size / 1e6:.0f} MB em {pronto}")
    print("SHA-256:", hashlib.sha256(pronto.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()

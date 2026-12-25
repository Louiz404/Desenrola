"""Desenha as imagens do instalador, com as fitas e as cores do app."""

from pathlib import Path

import pyvips

ICONE = Path(__file__).resolve().parent.parent / "web" / "public" / "icon.svg"
TEMAS = {
    "claro": ("#dfe2e8", "#ffffff", ("#12a66a", "#2f6bff", "#ff5a3c", "#ffb800")),
    "escuro": ("#17191f", "#fff3dc", ("#2bbd80", "#4a7dff", "#ff6a4d", "#ffc233")),
}
# Centro, raio, lado por onde a fita desce e largura dela.
ROLOS = ((52, 74, 20, -1, 8), (92, 126, 28, 1, 10), (54, 186, 35, -1, 12), (107, 249, 45, 1, 15))


def _rolo(cor: str, fundo: str, anel: str, x: int, y: int, r: int, lado: int, fita: int) -> str:
    borda = x + r - fita if lado > 0 else x - r
    voltas = "".join(
        f'<circle cx="{x}" cy="{y}" r="{r * k:.2f}" fill="none" stroke="#000" stroke-opacity=".13" stroke-width=".7"/>'
        for k in (0.64, 0.76, 0.88)
    )
    return (
        f'<rect x="{borda}" y="-2" width="{fita}" height="{y + 2}" fill="{cor}"/><circle cx="{x}" cy="{y}" r="{r}" fill="{cor}"/>'
        f'{voltas}<circle cx="{x}" cy="{y}" r="{r * 0.5}" fill="{anel}"/><circle cx="{x}" cy="{y}" r="{r * 0.41}" fill="{fundo}"/>'
    )


def _gravar(svg: str, escala: float, destino: Path) -> None:
    pyvips.Image.svgload_buffer(svg.encode(), scale=escala).pngsave(str(destino), compression=9)


def desenhar(pasta: Path) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    icone = ICONE.read_text(encoding="utf-8").replace("<svg ", '<svg width="50" height="50" x="4" y="4" ', 1)
    for tema, (fundo, anel, cores) in TEMAS.items():
        rolos = "".join(_rolo(c, fundo, anel, *r) for c, r in zip(cores, ROLOS, strict=True))
        lateral = f'<svg xmlns="http://www.w3.org/2000/svg" width="164" height="314"><rect width="164" height="314" fill="{fundo}"/>{rolos}</svg>'
        for e in (100, 125, 150, 200, 250):
            _gravar(lateral, e / 100, pasta / f"lateral-{tema}-{e}.png")
    canto = f'<svg xmlns="http://www.w3.org/2000/svg" width="58" height="58">{icone}</svg>'
    for e in (100, 125, 150, 200, 250):
        _gravar(canto, e / 100, pasta / f"canto-{e}.png")

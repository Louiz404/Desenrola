"""API HTTP do Desenrola. Só atende o próprio computador."""

from __future__ import annotations

import json
import mimetypes
import re
import shutil
import tempfile
import uuid
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import quote, urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi import Path as PathParam
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ValidationError
from starlette.background import BackgroundTask
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .fila import Fila
from .tools import FERRAMENTAS, transcricao

RAIZ = Path(__file__).resolve().parent.parent
FOLGA_DISCO = 2 * 1024**3
LOCAIS = ["localhost", "127.0.0.1"]
_RESERVADOS = {"con", "prn", "aux", "nul", *(f"{p}{n}" for p in ("com", "lpt") for n in range(1, 10))}


# O registro do Windows às vezes diz que JavaScript é texto puro, e o navegador se recusa a executar.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")


class Pedido(BaseModel):
    ferramenta: str
    lote: uuid.UUID
    opcoes: dict[str, Any] = {}


def nome_seguro(nome: str) -> str:
    """Nome de arquivo válido no Windows, sem caminho e com a extensão preservada."""
    nome = re.sub(r'[<>:"|?*\x00-\x1f]', "_", re.split(r"[\\/]", nome)[-1]).strip(" .")
    p = Path(nome or "arquivo")
    base = p.stem[:120].rstrip(" .") or "arquivo"
    if base.split(".")[0].lower() in _RESERVADOS:
        base = f"_{base}"
    return base + p.suffix[:12]


def criar_app(dados: Path = RAIZ / "dados") -> FastAPI:
    fila: Fila

    @asynccontextmanager
    async def vida(_: FastAPI):
        nonlocal fila
        fila = Fila(dados)
        yield
        fila.fechar()

    app = FastAPI(title="Desenrola", lifespan=vida)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[*LOCAIS, "testserver"])

    @app.middleware("http")
    async def so_da_propria_pagina(request: Request, call_next):
        # Impede que um site qualquer aberto no navegador use esta API.
        origem = request.headers.get("origin")
        if origem and request.method != "GET" and urlsplit(origem).hostname not in LOCAIS:
            return JSONResponse({"detail": "Origem não permitida"}, 403)
        resposta = await call_next(request)
        resposta.headers["X-Content-Type-Options"] = "nosniff"
        return resposta

    def tarefa(id: str) -> dict:
        t = fila.obter(id)
        if not t:
            raise HTTPException(404, "Tarefa não encontrada")
        return t

    @app.get("/api/ferramentas")
    def ferramentas():
        return [{"id": f.id, "nome": f.nome, "extensoes": sorted(f.extensoes)} for f in FERRAMENTAS.values()]

    @app.get("/api/tarefas")
    def listar():
        return fila.listar()

    # Um envio tem um ou mais arquivos, gravados direto na pasta da futura tarefa, e um pedido de início.

    @app.put("/api/envios/{envio}/{ordem}", status_code=201)
    async def receber(request: Request, envio: uuid.UUID, ordem: Annotated[int, PathParam(ge=0, le=9999)], nome: str):
        """O corpo é o arquivo puro: vídeos têm vários GB."""
        if fila.obter(envio.hex):
            raise HTTPException(409, "Este envio já começou")
        nome = nome_seguro(nome)
        if not any(Path(nome).suffix.lower() in f.extensoes for f in FERRAMENTAS.values()):
            raise HTTPException(415, "Esse tipo de arquivo ainda não é aceito")
        # Espaço para a cópia, para um resultado do mesmo tamanho e uma folga para o Windows.
        tamanho = int(request.headers.get("content-length") or 0)
        if tamanho * 2 + FOLGA_DISCO > shutil.disk_usage(dados).free:
            raise HTTPException(507, "Não há espaço em disco suficiente para este arquivo")
        destino = fila.pasta(envio.hex) / "entrada" / f"{ordem:04}-{nome}"
        destino.parent.mkdir(parents=True, exist_ok=True)
        try:
            with destino.open("wb") as f:
                async for pedaco in request.stream():
                    f.write(pedaco)
        except BaseException:  # inclusive envio cancelado no navegador
            destino.unlink(missing_ok=True)
            raise
        return {"ok": True}

    @app.delete("/api/envios/{envio}")
    def desistir(envio: uuid.UUID):
        if not fila.obter(envio.hex):
            shutil.rmtree(fila.pasta(envio.hex), ignore_errors=True)
        return {"ok": True}

    @app.post("/api/envios/{envio}/iniciar", status_code=201)
    def iniciar(envio: uuid.UUID, pedido: Pedido):
        id = envio.hex
        if fila.obter(id):
            raise HTTPException(409, "Este envio já começou")
        try:
            f = FERRAMENTAS.get(pedido.ferramenta)
            if not f:
                raise HTTPException(400, "Ferramenta desconhecida")
            pasta = fila.pasta(id) / "entrada"
            entradas = sorted(pasta.iterdir()) if pasta.is_dir() else []
            if not entradas or (len(entradas) > 1 and not f.varios):
                raise HTTPException(400, "Quantidade de arquivos inválida")
            if any(e.suffix.lower() not in f.extensoes for e in entradas):
                raise HTTPException(415, "Esse tipo de arquivo não serve para esta ferramenta")
            try:
                opcoes = f.opcoes.model_validate(pedido.opcoes).model_dump()
            except ValidationError as e:
                raise HTTPException(422, "Opções inválidas") from e
        except HTTPException:
            shutil.rmtree(fila.pasta(id), ignore_errors=True)
            raise
        nome = entradas[0].name.split("-", 1)[1]
        if not f.varios:
            entradas = [entradas[0].rename(pasta / nome)]
        elif len(entradas) > 1:
            nome = f"{nome} e mais {len(entradas) - 1}"
        return fila.adicionar(id, str(pedido.lote), f.id, opcoes, entradas, nome)

    @app.post("/api/tarefas/{id}/cancelar")
    def cancelar(id: str):
        tarefa(id)
        fila.cancelar(id)
        return {"ok": True}

    @app.get("/api/tarefas/{id}/resultado")
    def resultado(id: str, baixar: bool = False):
        t = tarefa(id)
        if t["estado"] != "pronta":
            raise HTTPException(409, "Ainda não está pronta")
        return FileResponse(
            fila.pasta(id) / t["saida"],
            filename=t["saida_nome"],
            content_disposition_type="attachment" if baixar else "inline",
        )

    def _transcricao(id: str) -> tuple[dict, dict]:
        t = tarefa(id)
        if t["estado"] != "pronta" or t["ferramenta"] != "transcrever":
            raise HTTPException(409, "Não há transcrição pronta aqui")
        return t, json.loads((fila.pasta(id) / "resultado.json").read_text(encoding="utf-8"))

    @app.get("/api/tarefas/{id}/transcricao")
    def ler_transcricao(id: str):
        dados = _transcricao(id)[1]
        return {"idioma": dados["idioma"], "paragrafos": dados["paragrafos"]}

    @app.get("/api/tarefas/{id}/transcricao/{formato}")
    def exportar_transcricao(id: str, formato: Literal["txt", "docx", "srt", "vtt"]):
        t, dados = _transcricao(id)
        nome = quote(f"{Path(t['nome']).stem}.{formato}")
        return Response(
            transcricao.exportar(dados, formato),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{nome}"},
        )

    @app.get("/api/tarefas/{id}/original")
    def original(id: str):
        t = tarefa(id)
        return FileResponse(fila.pasta(id) / "entrada" / t["entrada"])

    @app.get("/api/tarefas/{id}/previa")
    def previa(id: str, tamanho: int = 160):
        t = tarefa(id)
        if tamanho not in (160, 2400):
            raise HTTPException(400, "Tamanho inválido")
        saida = fila.pasta(id) / f"previa{tamanho}.webp"
        if not saida.exists():
            # Em PDF e em recorte, a miniatura do resultado diz mais que a do original.
            pronto = t["saida"] and (t["saida"].endswith(".pdf") or (t["ferramenta"] == "fundo" and tamanho == 160))
            origem = fila.pasta(id) / t["saida"] if pronto else fila.pasta(id) / "entrada" / t["entrada"]
            try:
                FERRAMENTAS[t["ferramenta"]].previa(origem, saida, tamanho)
            except Exception as e:
                raise HTTPException(422, "Sem prévia para este arquivo") from e
        return FileResponse(saida, headers={"Cache-Control": "private, max-age=86400"})

    @app.get("/api/lotes/{lote}/zip")
    def baixar_lote(lote: str):
        prontas = [t for t in fila.do_lote(lote) if t["estado"] == "pronta"]
        if not prontas:
            raise HTTPException(404, "Nada pronto neste lote")
        with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
            usados: set[str] = set()
            # Os arquivos já estão comprimidos; ZIP_STORED só empacota, sem gastar CPU.
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
                for t in prontas:
                    nome, n = t["saida_nome"], 2
                    while nome.lower() in usados:
                        p = Path(t["saida_nome"])
                        nome, n = f"{p.stem} ({n}){p.suffix}", n + 1
                    usados.add(nome.lower())
                    z.write(fila.pasta(t["id"]) / t["saida"], nome)
        caminho = Path(tmp.name)
        return FileResponse(caminho, filename="desenrola.zip", background=BackgroundTask(caminho.unlink))

    @app.delete("/api/lotes/{lote}")
    def apagar_lote(lote: str):
        return {"apagadas": fila.apagar_lote(lote)}

    web = RAIZ / "web" / "dist"
    if web.exists():
        app.mount("/", StaticFiles(directory=web, html=True))
    return app

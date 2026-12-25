"""Fila de tarefas com histórico em SQLite. Sobrevive a reinícios do app."""

from __future__ import annotations

import json
import logging
import shutil
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .contexto import Cancelada, Contexto, ErroTarefa
from .tools import FERRAMENTAS

log = logging.getLogger("desenrola")

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS tarefas (
    id TEXT PRIMARY KEY,
    lote TEXT NOT NULL,
    ferramenta TEXT NOT NULL,
    opcoes TEXT NOT NULL,
    nome TEXT NOT NULL,
    entrada TEXT NOT NULL,
    tamanho INTEGER NOT NULL,
    estado TEXT NOT NULL,
    erro TEXT,
    saida TEXT,
    saida_nome TEXT,
    saida_tamanho INTEGER,
    info TEXT,
    criada REAL NOT NULL
)
"""


class Fila:
    def __init__(self, dados: Path, paralelas: int = 4):
        self.arquivos = dados / "arquivos"
        self.arquivos.mkdir(parents=True, exist_ok=True)
        self._trava = threading.Lock()
        self._db = sqlite3.connect(dados / "historico.db", check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._sql("PRAGMA secure_delete=ON")  # senha apagada some mesmo do arquivo
        self._sql(_ESQUEMA)
        self._faixas = {
            "leve": ThreadPoolExecutor(paralelas, "leve"),
            "pesada": ThreadPoolExecutor(1, "pesada"),
            "office": ThreadPoolExecutor(1, "office"),
        }
        self._vivas: dict[str, Contexto] = {}
        self._fechando = False
        # Pastas sem registro são envios interrompidos por um encerramento.
        conhecidas = {t["id"] for t in self._sql("SELECT id FROM tarefas")}
        for sobra in self.arquivos.iterdir():
            if sobra.is_dir() and len(sobra.name) == 32 and sobra.name not in conhecidas:
                shutil.rmtree(sobra, ignore_errors=True)
        # O que ficou pela metade quando o app fechou volta para a fila.
        self._sql("UPDATE tarefas SET estado='fila' WHERE estado='rodando'")
        for t in self._sql("SELECT id, ferramenta FROM tarefas WHERE estado='fila' ORDER BY criada"):
            self._agendar(t["id"], t["ferramenta"])

    def _sql(self, comando: str, args: tuple = ()) -> list[sqlite3.Row]:
        with self._trava, self._db:
            return self._db.execute(comando, args).fetchall()

    def pasta(self, id: str) -> Path:
        return self.arquivos / id

    def adicionar(self, id: str, lote: str, ferramenta: str, opcoes: dict, entradas: list[Path], nome: str) -> dict:
        self._sql(
            "INSERT INTO tarefas (id, lote, ferramenta, opcoes, nome, entrada, tamanho, estado, criada)"
            " VALUES (?,?,?,?,?,?,?,'fila',?)",
            (id, lote, ferramenta, json.dumps(opcoes), nome, entradas[0].name,
             sum(e.stat().st_size for e in entradas), time.time()),
        )  # fmt: skip
        self._agendar(id, ferramenta)
        return self.obter(id)

    def _agendar(self, id: str, ferramenta: str) -> None:
        self._faixas[FERRAMENTAS[ferramenta].faixa].submit(self._executar, id)

    def _executar(self, id: str) -> None:
        if self._fechando:
            return
        ctx = self._vivas[id] = Contexto()
        try:
            self._trabalhar(id, ctx)
        finally:
            del self._vivas[id]

    def _trabalhar(self, id: str, ctx: Contexto) -> None:
        # O UPDATE condicional garante que uma tarefa apagada na fila não rode.
        if not self._sql("UPDATE tarefas SET estado='rodando' WHERE id=? AND estado='fila' RETURNING id", (id,)):
            return
        t = self.obter(id)
        opcoes = json.loads(self._sql("SELECT opcoes FROM tarefas WHERE id=?", (id,))[0]["opcoes"])
        pasta = self.pasta(id)
        try:
            r = FERRAMENTAS[t["ferramenta"]].executar(pasta / "entrada" / t["entrada"], pasta, opcoes, ctx)
            self._sql(
                "UPDATE tarefas SET estado='pronta', opcoes=json_remove(opcoes, '$.senha'), saida=?, saida_nome=?, saida_tamanho=?, info=? WHERE id=?",
                (r["arquivo"], r["nome"], (pasta / r["arquivo"]).stat().st_size, json.dumps(r["info"]), id),
            )
        except Cancelada:
            self._descartar_saida(pasta)
            if self._fechando:  # continua "rodando" no banco e recomeça na próxima abertura
                return
            self._sql("UPDATE tarefas SET estado='cancelada', opcoes=json_remove(opcoes, '$.senha') WHERE id=?", (id,))
        except Exception as e:
            self._descartar_saida(pasta)
            if isinstance(e, ErroTarefa):
                erro = str(e)
            else:
                log.exception("Tarefa %s falhou", id)
                erro = "Não deu para processar. O arquivo pode estar corrompido."
            self._sql("UPDATE tarefas SET estado='erro', opcoes=json_remove(opcoes, '$.senha'), erro=? WHERE id=?", (erro, id))
        if self.obter(id) is None:  # apagada enquanto rodava
            shutil.rmtree(pasta, ignore_errors=True)

    @staticmethod
    def _descartar_saida(pasta: Path) -> None:
        for f in pasta.glob("resultado.*"):
            f.unlink(missing_ok=True)

    def cancelar(self, id: str) -> None:
        self._sql(
            "UPDATE tarefas SET estado='cancelada', opcoes=json_remove(opcoes, '$.senha') WHERE id=? AND estado='fila'",
            (id,),
        )
        if ctx := self._vivas.get(id):
            ctx.cancelar()

    def _dict(self, linha: sqlite3.Row) -> dict:
        t = dict(linha)
        ctx = self._vivas.get(t["id"])
        t["progresso"] = ctx.fracao if ctx else None
        t["restante"] = ctx.restante if ctx else None
        t["opcoes"] = {k: v for k, v in json.loads(t["opcoes"]).items() if k != "senha"}
        t["info"] = json.loads(t["info"]) if t["info"] else None
        return t

    def obter(self, id: str) -> dict | None:
        linhas = self._sql("SELECT * FROM tarefas WHERE id=?", (id,))
        return self._dict(linhas[0]) if linhas else None

    def ocupada(self) -> bool:
        return bool(self._sql("SELECT 1 FROM tarefas WHERE estado IN ('fila', 'rodando') LIMIT 1"))

    def listar(self) -> list[dict]:
        return [self._dict(t) for t in self._sql("SELECT * FROM tarefas ORDER BY criada DESC")]

    def do_lote(self, lote: str) -> list[dict]:
        return [self._dict(t) for t in self._sql("SELECT * FROM tarefas WHERE lote=? ORDER BY criada", (lote,))]

    def apagar_lote(self, lote: str) -> int:
        apagadas = self._sql("DELETE FROM tarefas WHERE lote=? RETURNING id, estado", (lote,))
        for t in apagadas:
            if ctx := self._vivas.get(t["id"]):  # a que está rodando para e se limpa sozinha
                ctx.cancelar()
            else:
                shutil.rmtree(self.pasta(t["id"]), ignore_errors=True)
        return len(apagadas)

    def fechar(self) -> None:
        self._fechando = True
        for ctx in list(self._vivas.values()):
            ctx.cancelar()
        for faixa in self._faixas.values():
            faixa.shutdown(wait=True, cancel_futures=True)
        self._db.close()

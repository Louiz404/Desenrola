"""Converte documentos em PDF pelo Office instalado. Só é importado pelo processo filho."""

from __future__ import annotations

from pathlib import Path

import pythoncom
import win32com.client

from ..contexto import ErroTarefa

_PROGRAMAS = {
    "Word": ("WINWORD.EXE", {".docx", ".doc", ".rtf", ".odt"}),
    "Excel": ("EXCEL.EXE", {".xlsx", ".xls", ".ods", ".csv"}),
    "PowerPoint": ("POWERPNT.EXE", {".pptx", ".ppt", ".odp"}),
}
# Senha falsa: com ela, um arquivo protegido dá erro na hora em vez de esperar numa janela oculta.
_SENHA_FALSA = "\u200bdesenrola"


def _abertos(exe: str) -> set[int]:
    """Instâncias abertas por automação; as que a pessoa abriu não entram."""
    wmi = win32com.client.GetObject("winmgmts:")
    consulta = f"SELECT ProcessId, CommandLine FROM Win32_Process WHERE Name='{exe}'"
    return {p.ProcessId for p in wmi.ExecQuery(consulta) if "-embedding" in (p.CommandLine or "").lower()}


def office(dizer, entrada: str, pasta: str) -> dict:
    ext = Path(entrada).suffix.lower()
    nome, (exe, _) = next((n, d) for n, d in _PROGRAMAS.items() if ext in d[1])
    saida = str(Path(pasta, "resultado.pdf"))
    antes = _abertos(exe)
    try:
        app = win32com.client.DispatchEx(f"{nome}.Application")
    except pythoncom.com_error as e:
        raise ErroTarefa(f"Para converter este arquivo é preciso ter o {nome} instalado.") from e
    for pid in _abertos(exe) - antes:
        dizer(ajudante=pid)
    try:
        app.AutomationSecurity = 3  # nunca executa macros
        {"Word": _word, "Excel": _excel, "PowerPoint": _powerpoint}[nome](app, entrada, saida)
    except pythoncom.com_error as e:
        raise ErroTarefa(f"O {nome} não conseguiu abrir este arquivo. Ele pode ter senha ou estar corrompido.") from e
    finally:
        # O PowerPoint tem uma instância só: se a pessoa estiver usando, não pode ser fechado.
        if nome != "PowerPoint" or not app.Presentations.Count:
            app.Quit()
    return {"arquivo": "resultado.pdf", "info": {"de": None, "para": None, "formato": "pdf", "nota": None}}


def _word(app, entrada: str, saida: str) -> None:
    app.DisplayAlerts = 0
    doc = app.Documents.Open(
        entrada, ConfirmConversions=False, ReadOnly=True, AddToRecentFiles=False, PasswordDocument=_SENHA_FALSA
    )
    doc.ExportAsFixedFormat(saida, 17)
    doc.Close(0)


def _excel(app, entrada: str, saida: str) -> None:
    app.DisplayAlerts = False
    livro = app.Workbooks.Open(entrada, UpdateLinks=0, ReadOnly=True, Password=_SENHA_FALSA, AddToMru=False)
    livro.ExportAsFixedFormat(0, saida)
    livro.Close(False)


def _powerpoint(app, entrada: str, saida: str) -> None:
    app.DisplayAlerts = 1
    slides = app.Presentations.Open(entrada, ReadOnly=True, Untitled=False, WithWindow=False)
    try:
        slides.SaveAs(saida, 32)
    finally:
        slides.Close()

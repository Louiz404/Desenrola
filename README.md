# Desenrola

Central pessoal de ferramentas de arquivo. Roda inteira neste computador.

**Usar:** dois cliques em `Desenrola.bat` (abre em http://localhost:8420).

## Etapas

- [x] 1. Base (fila, histórico) e imagens
- [x] 2. Vídeo, áudio e GIF
- [x] 3. PDF e documentos
- [ ] 4. Remover fundo
- [ ] 5. Transcrição

## Instalar do zero

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --group dev fastapi uvicorn "pyvips[binary]" pillow pillow-heif pymupdf pdf2docx pywin32 winrt-runtime winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Globalization winrt-Windows.Graphics.Imaging winrt-Windows.Media.Ocr winrt-Windows.Storage.Streams
cd web; npm install; npm run build
```

Coloque `ffmpeg.exe` e `ffprobe.exe` em `bin/` (build "essentials" de https://github.com/GyanD/codexffmpeg/releases).
AV1 usa a placa AMD (`av1_amf`); sem ela, o app usa a CPU.
Documentos viram PDF pelo Word, Excel e PowerPoint instalados. O reconhecimento de texto é o do Windows (idioma Português).

## Desenvolver

- Testes: `.\.venv\Scripts\python.exe -m pytest -n 4`
- Interface com recarga automática: deixe o app aberto e rode `npm run dev` em `web/`
- Interface: React, Tailwind, [shadcn/ui](https://ui.shadcn.com) em `web/src/components/ui` e
  [Liquid Glass](https://liquidglass.onemorethink.dev) em `web/src/components/liquid-glass`. As telas ficam em
  `web/src/app`. Não edite os arquivos do Liquid Glass: ajuste por props e classes. Vidro só em controles
  principais; listas usam os botões do shadcn, para não pesar.
- PDF e Office rodam em um processo filho (`desenrola/filho.py`): o PyMuPDF não aceita várias threads, e assim dá para
  cancelar a qualquer momento. As funções ficam em `tools/pdf_filho.py` e `tools/office_filho.py`
- Ferramenta nova: crie o módulo em `desenrola/tools/` e registre em `desenrola/tools/__init__.py`

Os originais e resultados ficam em `dados/` até você apagar o lote no app.

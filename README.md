# Desenrola

Central pessoal de ferramentas de arquivo. Roda inteira neste computador.

**Usar:** dois cliques em `Desenrola.bat` (abre em http://localhost:8420).

## Etapas

- [x] 1. Base (fila, histórico) e imagens
- [x] 2. Vídeo, áudio e GIF
- [x] 3. PDF e documentos
- [x] 4. Remover fundo
- [x] 5. Transcrição

## Instalar do zero

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --group dev fastapi uvicorn "pyvips[binary]" pillow pillow-heif pymupdf pdf2docx pywin32 winrt-runtime winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Globalization winrt-Windows.Graphics.Imaging winrt-Windows.Media.Ocr winrt-Windows.Storage.Streams
# O pymupdf traz o onnxruntime comum, que ocupa a mesma pasta da versão que usa a placa de vídeo
.\.venv\Scripts\python.exe -m pip uninstall -y onnxruntime
.\.venv\Scripts\python.exe -m pip install onnxruntime-directml onnx
cd web; npm install; npm run build
```

Coloque `ffmpeg.exe` e `ffprobe.exe` em `bin/` (build "essentials" de https://github.com/GyanD/codexffmpeg/releases).
AV1 usa a placa AMD (`av1_amf`); sem ela, o app usa a CPU.
Remover fundo usa o BiRefNet (MIT, 490 MB): baixe
[`onnx/model_fp16.onnx`](https://huggingface.co/onnx-community/BiRefNet-ONNX/resolve/534d3c82d3bb8b2f0867db6dfbc3a525b8e42f67/onnx/model_fp16.onnx)
e salve como `modelos/birefnet.onnx`. SHA-256: `3654c741eb80bd926ada8fed1713b506ccf8d30eb1f6487e87eb9f234f33df09`.
Depois rode `.\.venv\Scripts\python.exe -m desenrola.tools.otimizar_fundo`: gera `modelos/birefnet-leve.onnx`, que faz
o mesmo recorte 5x mais rápido e com menos memória de vídeo. Sem ele, o app usa o original.
Transcrever usa o [whisper.cpp](https://github.com/ggml-org/whisper.cpp) (MIT) com Vulkan, que não tem versão pronta para
placas AMD no Windows. Com o [Vulkan SDK](https://vulkan.lunarg.com/sdk/home#windows) e o
[w64devkit](https://github.com/skeeto/w64devkit), compile a versão 1.9.6 e copie `whisper-cli.exe` para `bin/`:

```sh
cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DBUILD_SHARED_LIBS=OFF -DGGML_OPENMP=OFF -DCMAKE_EXE_LINKER_FLAGS=-static
cmake --build build --target whisper-cli
```

Os modelos vão em `modelos/`:
[`ggml-large-v3-q5_0.bin`](https://huggingface.co/ggerganov/whisper.cpp) como `whisper-large-v3.bin`
(SHA-256: `d75795ecff3f83b5faa89d1900604ad8c780abd5739fae406de19f23ecd98ad1`) e
[`ggml-silero-v6.2.0.bin`](https://huggingface.co/ggml-org/whisper-vad) como `silero-vad.bin`
(SHA-256: `2aa269b785eeb53a82983a20501ddf7c1d9c48e33ab63a41391ac6c9f7fb6987`).
Documentos viram PDF pelo Word, Excel e PowerPoint instalados. O reconhecimento de texto é o do Windows (idioma Português).

## Desenvolver

- Testes: `.\.venv\Scripts\python.exe -m pytest -n 4`
- Interface com recarga automática: deixe o app aberto e rode `npm run dev` em `web/`
- Interface: React, Tailwind, [shadcn/ui](https://ui.shadcn.com) em `web/src/components/ui` e
  [Liquid Glass](https://liquidglass.onemorethink.dev) em `web/src/components/liquid-glass`. As telas ficam em
  `web/src/app`: `Inicio` (escolher o que fazer), `Oficina` (a tela de cada ferramenta) e o histórico. Não edite os arquivos do Liquid Glass: ajuste por props e classes. Vidro só em controles
  principais; listas usam os botões do shadcn, para não pesar.
- PDF e Office rodam em um processo filho (`desenrola/filho.py`): o PyMuPDF não aceita várias threads, e assim dá para
  cancelar a qualquer momento. As funções ficam em `tools/pdf_filho.py` e `tools/office_filho.py`
- Ferramenta nova: crie o módulo em `desenrola/tools/` e registre em `desenrola/tools/__init__.py`. Na
  interface, os ajustes vão em `web/src/lib/receitas.ts` e a tela em `web/src/lib/telas.ts`
- Caminhos de telas e da API são sempre em inglês (`/merge-pdf`, `/api/tasks`)

## Segurança

- O servidor só escuta em `127.0.0.1`. Não o exponha na rede: ele não tem login.
- Pedidos vindos de outros sites, ou de outro servidor deste computador, são recusados, e a página só carrega o que é dela.
- O tipo do arquivo é conferido pelo conteúdo: vídeos que são listas para outros arquivos e imagens SVG disfarçadas não abrem.
- Senhas de PDF saem do banco assim que a tarefa termina.
- Documentos do Office são abertos pelo próprio Office, sem macros, mas ele ainda pode buscar na internet imagens ou
  modelos que o documento referencia. Não converta documentos de origem suspeita.

Os originais e resultados ficam em `dados/` até você apagar o lote no app.

## Licença

[AGPL-3.0](LICENSE): dá para usar, estudar e modificar, e quem distribuir ou publicar uma versão modificada precisa abrir o
código dela. O código de terceiros incluído aqui está em [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

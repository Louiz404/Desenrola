<div align="center">

<img src="web/public/icon.svg" alt="" width="96">

# Desenrola

**Solte o arquivo e desenrola.**<br>
Imagens, vídeo, áudio e PDF num app só, que roda inteiro no seu computador.

[Ferramentas](#ferramentas) · [Instalar](#instalar) · [Desenvolver](#desenvolver) · [Segurança](#segurança)

<br>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/home-dark.webp">
  <img src="docs/images/home-light.webp" alt="Tela principal do Desenrola, com as 17 ferramentas separadas por tipo de arquivo" width="880">
</picture>

</div>

<br>

- **Nada é enviado.** Sem conta, sem limite de tamanho e sem documento seu no servidor dos outros.
- **Usa a sua placa de vídeo.** Transcreve 14 minutos de áudio em 1min38 e recorta uma foto 4K em 3 a 4 segundos (RX 7600).
- **Um ou cem arquivos.** Solte tudo de uma vez, acompanhe a fila e baixe em ZIP.

## Como é

<table>
<tr>
<td width="50%" valign="top">
<h3>Remover fundo</h3>
<p>Compare arrastando a linha. Dá para trocar o fundo por branco, preto ou desfocado.</p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/remove-background-dark.webp">
  <img src="docs/images/remove-background-light.webp" alt="Caneca azul com metade do fundo removido, no comparador de antes e depois">
</picture>
</td>
<td width="50%" valign="top">
<h3>Transcrever</h3>
<p>Clique numa frase para ouvir dali. Sai em Word, texto ou legenda.</p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/transcribe-dark.webp">
  <img src="docs/images/transcribe-light.webp" alt="Transcrição ao lado do vídeo, com a frase que está tocando destacada">
</picture>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<h3>Organizar PDF</h3>
<p>Arraste as páginas para mudar a ordem, gire ou tire as que sobram.</p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/organize-pdf-dark.webp">
  <img src="docs/images/organize-pdf-light.webp" alt="Páginas de um relatório em miniatura, prontas para reordenar">
</picture>
</td>
<td width="50%" valign="top">
<h3>Comprimir imagens</h3>
<p>Escolha o formato e o quanto comprimir, para uma foto ou para a pasta toda.</p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/compress-image-dark.webp">
  <img src="docs/images/compress-image-light.webp" alt="Quatro imagens escolhidas ao lado das opções de formato e compressão">
</picture>
</td>
</tr>
</table>

<sub>As imagens, o relatório e a reunião dos exemplos são fictícios, gerados para estas fotos.</sub>

## Ferramentas

| Tipo | O que dá para fazer |
| :-- | :-- |
| **Imagens** | Comprimir e converter (JPG, PNG, WebP, AVIF)<br>Remover ou trocar o fundo<br>Juntar imagens em um PDF |
| **Vídeo e áudio** | Converter, cortar e diminuir vídeo<br>Transformar vídeo em GIF<br>Extrair e converter áudio<br>Transcrever, legendar e traduzir para inglês |
| **PDF e documentos** | Juntar, dividir e organizar páginas<br>Comprimir PDF<br>Transformar PDF em Word ou imagens<br>Transformar Word, Excel e PowerPoint em PDF<br>Reconhecer texto em digitalizações<br>Pôr e tirar senha |

Por dentro: [libvips](https://www.libvips.org), [FFmpeg](https://ffmpeg.org), [PyMuPDF](https://pymupdf.readthedocs.io),
[BiRefNet](https://github.com/ZhengPeng7/BiRefNet) e [whisper.cpp](https://github.com/ggml-org/whisper.cpp), com
[FastAPI](https://fastapi.tiangolo.com) e [React](https://react.dev).

## Instalar

Feito para **Windows 11**, com [Python](https://www.python.org) 3.12 ou mais novo e [Node.js](https://nodejs.org).
Testado em uma placa AMD RX 7600; sem placa compatível, o processador assume, bem mais devagar.

### 1. O app

```powershell
git clone https://github.com/Louiz404/Desenrola.git
cd Desenrola
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --group dev fastapi uvicorn "pyvips[binary]" pillow pillow-heif pymupdf pdf2docx pywin32 winrt-runtime winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Globalization winrt-Windows.Graphics.Imaging winrt-Windows.Media.Ocr winrt-Windows.Storage.Streams
# O pymupdf traz o onnxruntime comum, que ocupa a mesma pasta da versão que usa a placa de vídeo
.\.venv\Scripts\python.exe -m pip uninstall -y onnxruntime
.\.venv\Scripts\python.exe -m pip install onnxruntime-directml onnx
cd web; npm install; npm run build; cd ..
```

### 2. Vídeo e áudio

Coloque `ffmpeg.exe` e `ffprobe.exe` em `bin/`, do pacote "essentials" de
[codexffmpeg](https://github.com/GyanD/codexffmpeg/releases).

Só com isso, tudo já funciona, menos remover fundo e transcrever. Os dois passos seguintes são opcionais.

<details>
<summary><b>3. Remover fundo</b> (490 MB)</summary>

<br>

Baixe [`model_fp16.onnx`](https://huggingface.co/onnx-community/BiRefNet-ONNX/resolve/534d3c82d3bb8b2f0867db6dfbc3a525b8e42f67/onnx/model_fp16.onnx)
e salve como `modelos/birefnet.onnx`. Depois rode:

```powershell
.\.venv\Scripts\python.exe -m desenrola.tools.otimizar_fundo
```

Isso gera o `modelos/birefnet-leve.onnx`, que faz o mesmo recorte 5x mais rápido e com menos memória de vídeo.

SHA-256 do arquivo baixado: `3654c741eb80bd926ada8fed1713b506ccf8d30eb1f6487e87eb9f234f33df09`

</details>

<details>
<summary><b>4. Transcrever</b> (1,1 GB, exige compilar)</summary>

<br>

O whisper.cpp não tem versão pronta com Vulkan para Windows. Com o
[Vulkan SDK](https://vulkan.lunarg.com/sdk/home#windows), o [w64devkit](https://github.com/skeeto/w64devkit), o CMake e o
Ninja, compile a [versão 1.9.6](https://github.com/ggml-org/whisper.cpp/releases/tag/v1.9.6) e copie o `whisper-cli.exe` para `bin/`:

```sh
cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DBUILD_SHARED_LIBS=OFF -DGGML_OPENMP=OFF -DCMAKE_EXE_LINKER_FLAGS=-static
cmake --build build --target whisper-cli
```

Os modelos vão em `modelos/`:

| Baixar | Salvar como | SHA-256 |
| :-- | :-- | :-- |
| [`ggml-large-v3-q5_0.bin`](https://huggingface.co/ggerganov/whisper.cpp) | `whisper-large-v3.bin` | `d75795ecff3f83b5faa89d1900604ad8c780abd5739fae406de19f23ecd98ad1` |
| [`ggml-silero-v6.2.0.bin`](https://huggingface.co/ggml-org/whisper-vad) | `silero-vad.bin` | `2aa269b785eeb53a82983a20501ddf7c1d9c48e33ab63a41391ac6c9f7fb6987` |

</details>

### Abrir

Dois cliques em `Desenrola.bat`. Ele abre em http://localhost:8420.

Na primeira vez, os botões aparecem mais simples por cerca de 30 segundos, enquanto o navegador prepara o efeito de vidro.
Dá para usar tudo nesse meio-tempo.

Documento para PDF usa o Word, o Excel e o PowerPoint instalados. Reconhecer texto usa o do próprio Windows, com o idioma
Português. Os originais e resultados ficam em `dados/` até você apagar no histórico.

## Desenvolver

- Testes: `.\.venv\Scripts\python.exe -m pytest -n 4`
- Interface com recarga automática: deixe o app aberto e rode `npm run dev` em `web/`
- Interface: React, Tailwind, [shadcn/ui](https://ui.shadcn.com) em `web/src/components/ui` e
  [Liquid Glass](https://liquidglass.onemorethink.dev) em `web/src/components/liquid-glass`. As telas ficam em
  `web/src/app`: `Inicio` (escolher o que fazer), `Oficina` (a tela de cada ferramenta) e o histórico. Ajuste o Liquid Glass por props
  e classes. A única mudança nos arquivos dele é o preparo em segundo plano (`startEngine` em `engine.ts`): se atualizar o
  kit, refaça. Vidro só em controles principais; listas usam os botões do shadcn, para não pesar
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

## Licença

[AGPL-3.0](LICENSE): dá para usar, estudar e modificar, e quem distribuir ou publicar uma versão modificada precisa abrir o
código dela. O código de terceiros incluído aqui está em [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

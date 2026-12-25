<div align="center">

<img src="web/public/icon.svg" alt="" width="96">

# Desenrola

**Solte o arquivo e desenrola.**<br>
Imagens, vídeo, áudio e PDF num app só, que roda inteiro no seu computador.

**[Baixar para Windows](https://github.com/Louiz404/Desenrola/releases/latest)**

[Ferramentas](#ferramentas) · [Instalar](#instalar) · [Requisitos](#requisitos) · [Desenvolver](#desenvolver) · [Segurança](#segurança)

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

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/installer-dark.webp">
  <img src="docs/images/installer-light.webp" alt="Primeira tela do instalador, com as fitas coloridas do Desenrola" width="420" align="right">
</picture>

1. Baixe o `Desenrola-Setup` na [página da versão mais recente](https://github.com/Louiz404/Desenrola/releases/latest) (242 MB).
2. Abra e clique em Continuar. Não pede senha de administrador.
3. O Desenrola abre em uma janela própria e fica no menu Iniciar.

**O Windows avisou que protegeu o computador?** O instalador ainda não tem assinatura digital, que é paga. Clique em "Mais
informações" e em "Executar assim mesmo". Para conferir o arquivo antes, compare o SHA-256 publicado junto com a versão.

Remover fundo e Transcrever pedem para baixar um modelo de IA na primeira vez (490 MB e 1,1 GB). Dá para pausar e continuar.

Fica tudo na pasta que você escolher, que pode ser em outro disco. Para tirar, use Configurações > Aplicativos do Windows ou o
`unins000.exe` da própria pasta: ele pergunta se apaga também o histórico e os modelos.

Na primeira abertura, os botões aparecem mais simples por cerca de 30 segundos, enquanto o efeito de vidro é preparado. Dá
para usar tudo nesse meio-tempo.

<br clear="right">

## Requisitos

| Item | O que precisa |
| :-- | :-- |
| **Windows** | Windows 11 de 64 bits |
| **Processador** | Intel Core de 5ª geração ou AMD Ryzen, ou mais novos |
| **Espaço livre** | 1 GB para o programa, mais 0,5 GB para remover fundo e 1,1 GB para transcrever. Ao baixar um modelo, deixe também o dobro do tamanho dele e 1 GB de folga |
| **Placa de vídeo** | Opcional. Com DirectX 12 e Vulkan, remover fundo e transcrever ficam muito mais rápidos |
| **Internet** | Só para baixar os modelos |
| **Word, Excel e PowerPoint** | Só para transformar esses documentos em PDF |
| **Idioma Português no Windows** | Só para reconhecer texto em digitalizações |

### Onde foi testado

| Peça | Computador de teste |
| :-- | :-- |
| Sistema | Windows 11 Pro 24H2 (compilação 26100), tema escuro |
| Processador e memória | Intel Xeon E5-2680 v4, 16 GB |
| Placa de vídeo | AMD Radeon RX 7600, 8 GB |

Nesse PC, a versão 0.1.1 passou por instalação, uso de todas as ferramentas, atualização por cima e desinstalação. Também testei
em uma pasta de usuário com acento e espaço, e transcrever simulando um PC sem placa compatível: funciona, mas 25 segundos de
áudio levaram quase dois minutos.

**Ainda não foi testado** em Windows 10, em placas NVIDIA e Intel, nem em processadores ARM. Se você usar em um desses,
[conte como foi](https://github.com/Louiz404/Desenrola/issues).

## Desenvolver

<details>
<summary><b>Rodar a partir do código</b></summary>

<br>

Precisa de [Python](https://www.python.org) 3.12 ou mais novo e [Node.js](https://nodejs.org).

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

Coloque em `bin/` o `ffmpeg.exe` e o `ffprobe.exe`, do pacote "essentials" de
[codexffmpeg](https://github.com/GyanD/codexffmpeg/releases). Depois, dois cliques em `Desenrola.bat`: ele abre em
http://localhost:8420, com os arquivos em `dados/`. O modelo de remover fundo é baixado pela própria tela.

Transcrever precisa também do whisper.cpp com Vulkan, que não tem versão pronta para Windows. Com o
[Vulkan SDK](https://vulkan.lunarg.com/sdk/home#windows), o [w64devkit](https://github.com/skeeto/w64devkit), o CMake e o
Ninja, compile a [versão 1.9.6](https://github.com/ggml-org/whisper.cpp/releases/tag/v1.9.6) e copie o `whisper-cli.exe` para `bin/`:

```sh
cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DGGML_VULKAN=ON -DBUILD_SHARED_LIBS=OFF -DGGML_OPENMP=OFF -DCMAKE_EXE_LINKER_FLAGS=-static
cmake --build build --target whisper-cli
```

</details>

<details>
<summary><b>Gerar o instalador</b></summary>

<br>

Coloque em `build/baixados/` o [Python 3.13.17 embutível](https://www.python.org/ftp/python/3.13.17/python-3.13.17-embed-amd64.zip) e o
[Inno Setup 6.7.3](https://github.com/jrsoftware/issrc/releases/tag/is-6_7_3), e rode:

```powershell
.\.venv\Scripts\python.exe instalador\montar.py
```

O pacote é recusado se faltar alguma biblioteca que um Windows novo não tem, ou se algo pessoal for junto. As versões dos
pacotes ficam em `instalador/requirements.txt`, e os programas incluídos em [COMPONENTES.md](instalador/COMPONENTES.md).

</details>

- Testes: `.\.venv\Scripts\python.exe -m pytest -n 4`
- Interface com recarga automática: deixe o app aberto e rode `npm run dev` em `web/`
- Interface: React, Tailwind, [shadcn/ui](https://ui.shadcn.com) em `web/src/components/ui` e
  [Liquid Glass](https://liquidglass.onemorethink.dev) em `web/src/components/liquid-glass`. As telas ficam em
  `web/src/app`: `Inicio` (escolher o que fazer), `Oficina` (a tela de cada ferramenta) e o histórico. Ajuste o Liquid Glass por props
  e classes. A única mudança nos arquivos dele é o preparo em segundo plano (`startEngine` em `engine.ts`): se atualizar o
  kit, refaça. Vidro só em controles principais; listas usam os botões do shadcn, para não pesar
- Os modelos de IA são baixados por `desenrola/modelos.py`, que confere o SHA-256 de cada um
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
- O Desenrola só acessa a internet para baixar os modelos do Hugging Face, quando você pede, e confere cada arquivo. A janela
  usa o Microsoft Edge, que pode fazer conexões próprias, como a busca de atualizações dele.
- Documentos do Office são abertos pelo próprio Office, sem macros, mas ele ainda pode buscar na internet imagens ou
  modelos que o documento referencia. Não converta documentos de origem suspeita.

## Licença

[AGPL-3.0](LICENSE): dá para usar, estudar e modificar, e quem distribuir ou publicar uma versão modificada precisa abrir o
código dela. O código de terceiros incluído aqui está em [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

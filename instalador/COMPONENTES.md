# Programas que acompanham o Desenrola

O Desenrola é software livre (AGPL-3.0, em `LICENSE`). O código está em https://github.com/Louiz404/Desenrola

| Componente | Licença | Código-fonte |
| :-- | :-- | :-- |
| Python 3.13 (`python/`) | PSF | https://www.python.org/downloads/source/ |
| FFmpeg 9.1, build "essentials" de gyan.dev (`bin/ffmpeg.exe`, `bin/ffprobe.exe`) | GPL-3.0, em `bin/LICENSE` | https://github.com/FFmpeg/FFmpeg e https://github.com/GyanD/codexffmpeg |
| whisper.cpp 1.9.6 (`bin/whisper-cli.exe`) | MIT, em `bin/LICENSE-whisper.cpp` | https://github.com/ggml-org/whisper.cpp |
| Vulkan Loader (`bin/vulkan-1.dll`) | Apache-2.0 | https://github.com/KhronosGroup/Vulkan-Loader |
| Bibliotecas de execução do Visual C++ (`python/msvcp140*.dll`, `python/vcruntime140*.dll`) | Microsoft | |
| PyMuPDF | AGPL-3.0 | https://github.com/pymupdf/PyMuPDF |
| libvips e as bibliotecas dele | LGPL-3.0 e outras | https://github.com/libvips/libvips e https://github.com/kleisauke/libvips-packaging |
| libheif e x265 (com o pillow-heif) | LGPL-3.0 e GPL-2.0 | https://github.com/strukturag/libheif e https://bitbucket.org/multicoreware/x265_git |

Os demais pacotes de Python trazem a própria licença em `python/Lib/site-packages/*.dist-info`.
Os modelos BiRefNet, Whisper e Silero VAD (MIT) não acompanham o programa: são baixados do Hugging Face quando a pessoa pede.

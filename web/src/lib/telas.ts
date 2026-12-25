import {
  AudioLines, FileDown, FileStack, FileText, FileType, Film, ImageDown, ImagePlay, Images, LayoutGrid, LockKeyhole,
  type LucideIcon, Music, ScanText, Scissors, SquareDashed, TextQuote,
} from "lucide-react";
import type { IdFerramenta, Tipo } from "./api";

export type Tela = {
  /** Sempre em inglês. */
  caminho: `/${string}`;
  ferramenta: IdFerramenta;
  titulo: string;
  resumo: string;
  icone: LucideIcon;
  tipos: readonly Tipo[];
  /** Também aceita estes, mas não é sugerida por causa deles. */
  extras?: readonly Tipo[];
};

export const GRUPOS: readonly { titulo: string; cor: string; telas: readonly Tela[] }[] = [
  {
    titulo: "Imagens", cor: "var(--imagem)",
    telas: [
      { caminho: "/compress-image", ferramenta: "imagem", titulo: "Comprimir imagem", resumo: "Deixa mais leve ou troca o formato", icone: ImageDown, tipos: ["imagem"] },
      { caminho: "/remove-background", ferramenta: "fundo", titulo: "Remover fundo", resumo: "Recorta o objeto ou troca o fundo", icone: SquareDashed, tipos: ["imagem"] },
      { caminho: "/image-to-pdf", ferramenta: "pdf_juntar", titulo: "Imagem para PDF", resumo: "Uma ou várias fotos num PDF só", icone: Images, tipos: ["imagem"] },
    ],
  },
  {
    titulo: "Vídeo e áudio", cor: "var(--video)",
    telas: [
      { caminho: "/convert-video", ferramenta: "video", titulo: "Converter vídeo", resumo: "Troca o formato, corta e diminui", icone: Film, tipos: ["video"] },
      { caminho: "/video-to-gif", ferramenta: "gif", titulo: "Vídeo para GIF", resumo: "Transforma um trecho em GIF", icone: ImagePlay, tipos: ["video"] },
      { caminho: "/transcribe", ferramenta: "transcrever", titulo: "Transcrever", resumo: "Passa a fala para texto ou legenda", icone: TextQuote, tipos: ["audio", "video"] },
      { caminho: "/extract-audio", ferramenta: "audio", titulo: "Extrair áudio", resumo: "Tira só o som de um vídeo", icone: AudioLines, tipos: ["video"] },
      { caminho: "/convert-audio", ferramenta: "audio", titulo: "Converter áudio", resumo: "MP3, M4A, Opus, WAV ou FLAC", icone: Music, tipos: ["audio"] },
    ],
  },
  {
    titulo: "PDF e documentos", cor: "var(--pdf)",
    telas: [
      { caminho: "/merge-pdf", ferramenta: "pdf_juntar", titulo: "Juntar PDF", resumo: "Vários arquivos viram um só", icone: FileStack, tipos: ["pdf"], extras: ["imagem"] },
      { caminho: "/split-pdf", ferramenta: "pdf_dividir", titulo: "Dividir PDF", resumo: "Separa em partes iguais", icone: Scissors, tipos: ["pdf"] },
      { caminho: "/organize-pdf", ferramenta: "pdf_organizar", titulo: "Organizar páginas", resumo: "Muda a ordem, gira e tira páginas", icone: LayoutGrid, tipos: ["pdf"] },
      { caminho: "/compress-pdf", ferramenta: "pdf_comprimir", titulo: "Comprimir PDF", resumo: "Diminui para enviar por e-mail", icone: FileDown, tipos: ["pdf"] },
      { caminho: "/pdf-to-word", ferramenta: "pdf_word", titulo: "PDF para Word", resumo: "Vira um documento editável", icone: FileText, tipos: ["pdf"] },
      { caminho: "/pdf-to-image", ferramenta: "pdf_imagens", titulo: "PDF para imagens", resumo: "Cada página vira JPG ou PNG", icone: Images, tipos: ["pdf"] },
      { caminho: "/document-to-pdf", ferramenta: "documento", titulo: "Documento para PDF", resumo: "Word, Excel e PowerPoint", icone: FileType, tipos: ["documento"] },
      { caminho: "/ocr-pdf", ferramenta: "pdf_ocr", titulo: "Reconhecer texto", resumo: "Permite buscar em digitalizações", icone: ScanText, tipos: ["pdf"] },
      { caminho: "/pdf-password", ferramenta: "pdf_senha", titulo: "Senha do PDF", resumo: "Protege ou tira a proteção", icone: LockKeyhole, tipos: ["pdf"] },
    ],
  },
];

export const TELAS = GRUPOS.flatMap((g) => g.telas.map((t) => ({ ...t, cor: g.cor })));

export const aceita = (t: Tela, tipo: Tipo) => t.tipos.includes(tipo) || !!t.extras?.includes(tipo);

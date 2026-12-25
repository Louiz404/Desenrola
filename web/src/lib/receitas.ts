import {
  AudioLines, FileDown, FileStack, FileText, Film, ImageDown, ImagePlay, Images, LayoutGrid, LockKeyhole, type LucideIcon,
  ScanText, Scissors, SquareDashed, TextQuote,
} from "lucide-react";
import type { IdFerramenta, Opcoes, Tarefa, Tipo } from "./api";

export type Valor = string | number | boolean | null;
export type Campo = {
  chave: string;
  titulo: string;
  itens: readonly (readonly [Valor, string, string?])[];
  dica?: (o: Opcoes) => string | undefined;
  mostrar?: (o: Opcoes) => boolean;
};
export type Receita = {
  padrao: Opcoes;
  campos: Campo[];
  chave?: { id: string; rotulo: string; detalhe: string };
  corte: boolean;
  /** Explica a ação quando não há o que ajustar. */
  texto?: string;
  /** Todos os arquivos viram um só, na ordem mostrada. */
  junta?: boolean;
  /** Só trabalha com um arquivo por vez. */
  unico?: boolean;
};

const semPerda = (o: Opcoes) => o.formato === "wav" || o.formato === "flac";

export const RECEITAS: Record<IdFerramenta, Receita> = {
  imagem: {
    padrao: { formato: "manter", nivel: "equilibrada", lado_max: null, manter_metadados: false },
    corte: false,
    chave: { id: "manter_metadados", rotulo: "Manter dados da foto", detalhe: "Câmera, data e localização" },
    campos: [
      {
        chave: "formato", titulo: "Formato",
        itens: [["manter", "Manter"], ["jpg", "JPG"], ["png", "PNG"], ["webp", "WebP"], ["avif", "AVIF"]],
        dica: (o) => (o.formato === "manter" ? "HEIC, TIFF e BMP viram JPG, ou PNG se tiverem transparência." : undefined),
      },
      {
        chave: "nivel", titulo: "Compressão",
        itens: [
          ["maxima", "Máxima qualidade", "Para imprimir ou editar depois. PNG fica sem perda nenhuma."],
          ["equilibrada", "Equilibrada", "Bem menor, sem diferença visível na maioria das imagens."],
          ["forte", "Menor arquivo", "Para e-mail e WhatsApp. Pode aparecer alguma perda."],
        ],
      },
      {
        chave: "lado_max", titulo: "Lado maior",
        itens: [[null, "Original"], [3840, "3840"], [1920, "1920"], [1280, "1280"], [800, "800"]],
        dica: () => "Em pixels. Só reduz; imagens menores ficam como estão.",
      },
    ],
  },
  video: {
    padrao: { formato: "mp4", nivel: "equilibrada", codec: "h264", tamanho_mb: null, lado_menor: null, sem_audio: false },
    corte: true,
    chave: { id: "sem_audio", rotulo: "Tirar o som", detalhe: "O vídeo sai mudo" },
    campos: [
      {
        chave: "formato", titulo: "Formato",
        itens: [
          ["mp4", "MP4", "Abre em praticamente tudo."],
          ["mkv", "MKV", "Guarda legendas e várias faixas de áudio."],
          ["webm", "WebM", "Feito para sites. Usa AV1, que TVs e celulares antigos não abrem."],
          ["mov", "MOV", "Para editar em programas da Apple."],
        ],
      },
      {
        chave: "tamanho_mb", titulo: "Caber em",
        itens: [[null, "Livre"], [10, "10 MB"], [16, "16 MB"], [25, "25 MB"], [50, "50 MB"], [100, "100 MB"]],
        dica: (o) => (o.tamanho_mb ? "Reduz a resolução se for preciso para a imagem continuar nítida." : undefined),
      },
      {
        chave: "nivel", titulo: "Compressão",
        mostrar: (o) => !o.tamanho_mb,
        itens: [
          ["copiar", "Não recomprimir", "Só troca o formato: quase instantâneo e sem perda. Se não der, recomprime e avisa."],
          ["maxima", "Máxima qualidade", "Para guardar ou editar depois."],
          ["equilibrada", "Equilibrada", "Bem menor, com perda difícil de notar."],
          ["forte", "Menor arquivo", "Perda visível em cenas com muito movimento."],
        ],
      },
      {
        chave: "lado_menor", titulo: "Resolução",
        itens: [[null, "Original"], [2160, "4K"], [1080, "1080p"], [720, "720p"], [480, "480p"]],
        dica: () => "Só reduz; vídeos menores ficam como estão.",
      },
      {
        chave: "codec", titulo: "Compatibilidade",
        mostrar: (o) => o.formato !== "webm" && (o.nivel !== "copiar" || !!o.tamanho_mb),
        itens: [
          ["h264", "Abre em tudo", "H.264, feito na CPU."],
          ["av1", "Arquivo menor", "AV1, feito na placa de vídeo. Aparelhos de antes de 2020 podem não abrir."],
        ],
      },
    ],
  },
  audio: {
    padrao: { formato: "mp3", nivel: "equilibrada" },
    corte: true,
    campos: [
      {
        chave: "formato", titulo: "Formato",
        itens: [
          ["mp3", "MP3", "Toca em qualquer lugar."],
          ["m4a", "M4A", "Um pouco melhor que MP3 no mesmo tamanho."],
          ["opus", "Opus", "O menor de todos, ótimo para voz."],
          ["wav", "WAV", "Sem compressão, para editar."],
          ["flac", "FLAC", "Sem perda, ocupando menos que WAV."],
        ],
      },
      {
        chave: "nivel", titulo: "Qualidade",
        mostrar: (o) => !semPerda(o),
        itens: [["maxima", "Máxima"], ["equilibrada", "Equilibrada"], ["forte", "Menor arquivo"]],
      },
    ],
  },
  gif: {
    padrao: { largura: 480, fps: 15 },
    corte: true,
    campos: [
      {
        chave: "largura", titulo: "Largura",
        itens: [[320, "320 px"], [480, "480 px"], [640, "640 px"], [800, "800 px"]],
      },
      {
        chave: "fps", titulo: "Quadros por segundo",
        itens: [[10, "10"], [15, "15"], [24, "24"]],
        dica: () => "Até 60 segundos. Quanto maior e mais fluido, mais pesado.",
      },
    ],
  },
  transcrever: {
    padrao: { idioma: "auto", formato: "docx", traduzir: false },
    corte: true,
    chave: { id: "traduzir", rotulo: "Traduzir para inglês", detalhe: "O texto sai em inglês, seja qual for a fala" },
    campos: [
      {
        chave: "idioma", titulo: "Idioma da fala",
        itens: [
          ["auto", "Detectar"], ["pt", "Português"], ["en", "Inglês"], ["es", "Espanhol"], ["fr", "Francês"], ["it", "Italiano"],
          ["de", "Alemão"], ["ja", "Japonês"],
        ],
        dica: (o) => (o.idioma === "auto" ? "Se você já sabe o idioma, escolher aqui evita engano em áudios curtos." : undefined),
      },
      {
        chave: "formato", titulo: "Baixar como",
        itens: [
          ["docx", "Word", "Com a hora de cada parágrafo."],
          ["txt", "Texto", "Só o que foi dito, sem horários."],
          ["srt", "Legenda SRT", "Para vídeos, no YouTube ou no seu player."],
          ["vtt", "Legenda VTT", "Para vídeos em sites."],
        ],
      },
    ],
    texto: "Depois de pronta, dá para ler, buscar e ouvir cada trecho aqui mesmo, e baixar nos outros formatos.",
  },
  fundo: {
    padrao: { fundo: "transparente", formato: "png", aparar: false },
    corte: false,
    chave: { id: "aparar", rotulo: "Cortar as sobras", detalhe: "A imagem fica do tamanho do objeto" },
    campos: [
      {
        chave: "fundo", titulo: "Novo fundo",
        itens: [["transparente", "Transparente"], ["branco", "Branco"], ["preto", "Preto"], ["desfocado", "Desfocado", "O fundo original, fora de foco."]],
      },
      {
        chave: "formato", titulo: "Formato", mostrar: (o) => o.fundo === "transparente",
        itens: [["png", "PNG", "Sem perda, abre em qualquer lugar."], ["webp", "WebP", "Bem menor, ideal para sites."]],
      },
      {
        chave: "formato", titulo: "Formato", mostrar: (o) => o.fundo !== "transparente",
        itens: [["png", "PNG", "Sem perda."], ["webp", "WebP", "O menor, ideal para sites."], ["jpg", "JPG", "Menor que o PNG e abre em qualquer lugar."]],
      },
    ],
    texto: "A primeira imagem demora um pouco mais, enquanto o modelo é carregado.",
  },
  pdf_comprimir: {
    padrao: { nivel: "equilibrada" },
    corte: false,
    campos: [
      {
        chave: "nivel", titulo: "Compressão",
        itens: [
          ["maxima", "Máxima qualidade", "Imagens a 200 dpi, para imprimir."],
          ["equilibrada", "Equilibrada", "Imagens a 150 dpi. Boa na tela e no papel."],
          ["forte", "Menor arquivo", "Imagens a 100 dpi, para enviar por e-mail."],
        ],
        dica: () => undefined,
      },
    ],
    texto: "O texto continua nítido em todos os níveis; só as imagens perdem detalhe.",
  },
  pdf_juntar: {
    padrao: { pagina: "imagem" },
    corte: false,
    junta: true,
    campos: [
      {
        chave: "pagina", titulo: "Página das imagens",
        itens: [
          ["imagem", "Do tamanho da imagem", "Sem bordas brancas."],
          ["a4", "Folha A4", "Com margem, pronta para imprimir."],
        ],
      },
    ],
    texto: "Arraste os arquivos para mudar a ordem.",
  },
  pdf_organizar: {
    padrao: {}, corte: false, unico: true, campos: [],
    texto: "Arraste para reordenar. Gire ou tire páginas passando o mouse sobre elas.",
  },
  pdf_dividir: {
    padrao: { cada: 1 },
    corte: false,
    campos: [
      {
        chave: "cada", titulo: "Um arquivo a cada",
        itens: [[1, "1 página"], [2, "2 páginas"], [5, "5 páginas"], [10, "10 páginas"], [50, "50 páginas"]],
      },
    ],
    texto: "Os pedaços saem em um ZIP. Para tirar só algumas páginas, use Organizar páginas.",
  },
  pdf_imagens: {
    padrao: { formato: "jpg", dpi: 150 },
    corte: false,
    campos: [
      { chave: "formato", titulo: "Formato", itens: [["jpg", "JPG", "Menor."], ["png", "PNG", "Texto mais nítido, arquivo maior."]] },
      {
        chave: "dpi", titulo: "Resolução",
        itens: [[100, "100 dpi", "Para ver na tela."], [150, "150 dpi", "Serve para quase tudo."], [300, "300 dpi", "Para imprimir."]],
      },
    ],
  },
  pdf_word: {
    padrao: {}, corte: false, campos: [],
    texto: "Vira um documento editável, com colunas, listas e tabelas. Layouts muito elaborados podem sair do lugar, e páginas digitalizadas entram como imagem.",
  },
  pdf_ocr: {
    padrao: {}, corte: false, campos: [],
    texto: "Lê as páginas digitalizadas e põe o texto por trás da imagem. A aparência não muda, mas passa a dar para buscar, selecionar e copiar.",
  },
  pdf_senha: {
    padrao: { acao: "proteger" },
    corte: false,
    campos: [
      {
        chave: "acao", titulo: "O que fazer",
        itens: [
          ["proteger", "Pôr senha", "Só abre com a senha. Se ela se perder, não há como recuperar."],
          ["remover", "Tirar senha", "Digite a senha atual para o PDF abrir sem ela."],
        ],
      },
    ],
  },
  documento: {
    padrao: {}, corte: false, campos: [],
    texto: "Usa o Word, o Excel ou o PowerPoint deste computador, então sai igual ao que você vê neles. Macros nunca são executadas.",
  },
};

export type Acao = { value: IdFerramenta; label: string; icone: LucideIcon };

export const ACOES: Record<Tipo, readonly Acao[]> = {
  imagem: [
    { value: "imagem", label: "Comprimir", icone: ImageDown },
    { value: "fundo", label: "Remover fundo", icone: SquareDashed },
    { value: "pdf_juntar", label: "Virar PDF", icone: FileStack },
  ],
  video: [
    { value: "video", label: "Converter", icone: Film },
    { value: "audio", label: "Extrair áudio", icone: AudioLines },
    { value: "gif", label: "Criar GIF", icone: ImagePlay },
    { value: "transcrever", label: "Transcrever", icone: TextQuote },
  ],
  audio: [
    { value: "audio", label: "Converter", icone: AudioLines },
    { value: "transcrever", label: "Transcrever", icone: TextQuote },
  ],
  pdf: [
    { value: "pdf_comprimir", label: "Comprimir", icone: FileDown },
    { value: "pdf_juntar", label: "Juntar", icone: FileStack },
    { value: "pdf_organizar", label: "Organizar páginas", icone: LayoutGrid },
    { value: "pdf_dividir", label: "Dividir", icone: Scissors },
    { value: "pdf_word", label: "Virar Word", icone: FileText },
    { value: "pdf_imagens", label: "Virar imagens", icone: Images },
    { value: "pdf_ocr", label: "Reconhecer texto", icone: ScanText },
    { value: "pdf_senha", label: "Senha", icone: LockKeyhole },
  ],
  documento: [{ value: "documento", label: "Virar PDF", icone: FileText }],
};

export const NOMES: Record<Tipo, [string, string]> = {
  imagem: ["imagem", "imagens"],
  video: ["vídeo", "vídeos"],
  audio: ["áudio", "áudios"],
  pdf: ["PDF", "PDFs"],
  documento: ["documento", "documentos"],
};

export const COR: Record<Tipo, string> = {
  imagem: "var(--imagem)",
  video: "var(--video)",
  audio: "var(--audio)",
  pdf: "var(--pdf)",
  documento: "var(--pdf)",
};

export function opcoesSalvas(f: IdFerramenta): Opcoes {
  const { padrao, campos } = RECEITAS[f];
  try {
    const lidas = JSON.parse(localStorage.getItem(`desenrola.${f}`) ?? "{}");
    const certas = { ...padrao };
    for (const c of campos) if (c.itens.some(([v]) => v === lidas[c.chave])) certas[c.chave] = lidas[c.chave];
    return certas;
  } catch {
    return padrao;
  }
}

const EXT_AUDIO = /\.(mp3|m4[ab]|aac|wav|flac|ogg|opus|wma|aiff?)$/i;

export function tipoDaTarefa(t: Tarefa): Tipo {
  if (t.ferramenta === "documento") return "documento";
  if (t.ferramenta.startsWith("pdf_")) return "pdf";
  if (t.ferramenta === "imagem" || t.ferramenta === "fundo") return "imagem";
  return EXT_AUDIO.test(t.nome) ? "audio" : "video";
}

/** Antes e depois lado a lado: só quando os dois têm o mesmo enquadramento. */
export const sobrepoe = (t: Tarefa) => t.ferramenta === "imagem" || (t.ferramenta === "fundo" && !t.opcoes.aparar);

/** Só faz sentido comparar o peso quando entra e sai a mesma coisa: vídeo e o MP3 dele, não. */
export const comparavel = (t: Tarefa) =>
  ["imagem", "video", "pdf_comprimir"].includes(t.ferramenta) || (t.ferramenta === "audio" && EXT_AUDIO.test(t.nome));

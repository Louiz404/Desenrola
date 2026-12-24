import type { PDFDocumentProxy } from "pdfjs-dist";

const pastas = { wasmUrl: "/pdfjs/wasm/", cMapUrl: "/pdfjs/cmaps/", standardFontDataUrl: "/pdfjs/standard_fonts/" };

/** O leitor de PDF é grande: só é carregado quando aparece um PDF. */
export async function abrirPdf(url: string): Promise<PDFDocumentProxy> {
  const pdfjs = await import("pdfjs-dist");
  pdfjs.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url).href;
  return pdfjs.getDocument({ url, ...pastas }).promise;
}

/** Desenha uma página com a largura pedida. Devolve como cancelar. */
export function desenhar(doc: PDFDocumentProxy, n: number, canvas: HTMLCanvasElement, largura: number): () => void {
  let parar = false;
  let tarefa: { cancel: () => void } | undefined;
  (async () => {
    const pagina = await doc.getPage(n);
    if (parar) return;
    const base = pagina.getViewport({ scale: 1 });
    const viewport = pagina.getViewport({ scale: (largura * devicePixelRatio) / Math.max(base.width, base.height) });
    canvas.width = viewport.width;
    canvas.height = viewport.height;
    const t = pagina.render({ canvas, viewport });
    tarefa = t;
    await t.promise;
  })().catch(() => {}); // cancelada ou página defeituosa: o quadro fica em branco
  return () => {
    parar = true;
    tarefa?.cancel();
  };
}

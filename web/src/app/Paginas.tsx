import type { PDFDocumentProxy } from "pdfjs-dist";
import { LockKeyhole, RotateCw, Undo2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import type { Pagina } from "@/lib/api";
import { abrirPdf, desenhar } from "@/lib/pdf";
import { ARRASTAVEL, useOrdem } from "@/lib/useOrdem";
import { useUrl } from "@/lib/useUrl";
import { cn } from "@/lib/utils";

function usePdf(arquivo: File) {
  const url = useUrl(arquivo);
  const [doc, setDoc] = useState<PDFDocumentProxy | null>(null);
  const [falha, setFalha] = useState<"senha" | "leitura" | null>(null);
  useEffect(() => {
    if (!url) return;
    let vivo = true;
    let aberto: PDFDocumentProxy | undefined;
    abrirPdf(url).then(
      (d) => {
        aberto = d;
        if (vivo) setDoc(d);
        else d.loadingTask.destroy();
      },
      (e) => vivo && setFalha(e?.name === "PasswordException" ? "senha" : "leitura"),
    );
    return () => {
      vivo = false;
      aberto?.loadingTask.destroy();
    };
  }, [url]);
  return { doc, falha };
}

/** Desenha só quando chega perto da tela: um PDF pode ter centenas de páginas. */
function Folha({ doc, n, giro = 0 }: { doc: PDFDocumentProxy; n: number; giro?: number }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const c = canvas.current!;
    let cancelar: (() => void) | undefined;
    const olho = new IntersectionObserver(
      ([e]) => {
        if (!e.isIntersecting) return;
        olho.disconnect();
        cancelar = desenhar(doc, n, c, 180);
      },
      { rootMargin: "300px" },
    );
    olho.observe(c);
    return () => {
      olho.disconnect();
      cancelar?.();
    };
  }, [doc, n]);
  return (
    <span className="grid aspect-square w-full grid-cols-[minmax(0,1fr)] grid-rows-[minmax(0,1fr)] place-items-center overflow-hidden rounded-2xl bg-muted p-3">
      <canvas
        ref={canvas}
        className="max-h-full max-w-full rounded-[3px] bg-white shadow-[0_1px_4px_rgb(0_0_0/0.18)] transition-transform duration-300"
        style={{ rotate: `${giro}deg` }}
      />
    </span>
  );
}

const Aviso = ({ falha }: { falha: "senha" | "leitura" }) => (
  <p className="grid justify-items-center gap-3 rounded-2xl bg-muted px-6 py-14 text-center text-sm text-muted-foreground">
    <LockKeyhole className={cn("size-6", falha !== "senha" && "hidden")} strokeWidth={1.75} />
    {falha === "senha" ? "Este PDF tem senha. Escolha Senha ao lado para tirá-la." : "Não deu para mostrar este PDF. Ele pode estar corrompido."}
  </p>
);

/** Capa, para quando há vários PDFs na bandeja. */
export function Capa({ arquivo }: { arquivo: File }) {
  const { doc, falha } = usePdf(arquivo);
  if (doc) return <Folha doc={doc} n={1} />;
  return (
    <span className="grid aspect-square w-full place-items-center rounded-2xl bg-muted text-muted-foreground">
      {falha === "senha" && <LockKeyhole className="size-6" strokeWidth={1.75} />}
    </span>
  );
}

/** Todas as páginas. Com `mudar`, dá para reordenar, girar e tirar. */
export function Paginas(p: { arquivo: File; paginas: Pagina[] | null; mudar?: (p: Pagina[]) => void }) {
  const { doc, falha } = usePdf(p.arquivo);
  const todas: Pagina[] = doc ? Array.from({ length: doc.numPages }, (_, i) => ({ n: i + 1, giro: 0 })) : [];
  const atuais = (p.mudar && p.paginas) || todas;
  const mudar = p.mudar ?? (() => {});
  const ordem = useOrdem(atuais, mudar);

  if (falha) return <Aviso falha={falha} />;
  const girar = (x: Pagina): Pagina => ({ ...x, giro: ((x.giro + 90) % 360) as Pagina["giro"] });
  return (
    <div>
      {p.mudar && doc && (
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <p className="text-sm text-muted-foreground tabular-nums">
            {atuais.length === todas.length ? `${todas.length} páginas` : `${atuais.length} de ${todas.length} páginas`}
          </p>
          <Button variant="secondary" size="sm" className="ml-auto rounded-full" onClick={() => mudar(atuais.map(girar))}>
            <RotateCw data-icon="inline-start" />
            Girar todas
          </Button>
          <Button variant="secondary" size="sm" className="rounded-full" disabled={!p.paginas} onClick={() => mudar(todas)}>
            <Undo2 data-icon="inline-start" />
            Recomeçar
          </Button>
        </div>
      )}
      <ol className="grid max-h-[36rem] grid-cols-[repeat(auto-fill,minmax(8.5rem,1fr))] gap-3 overflow-y-auto p-1">
        {atuais.map((x, i) => (
          <li
            key={x.n}
            {...(p.mudar && { ...ordem(i), tabIndex: 0, "aria-label": `Página ${x.n}, posição ${i + 1}. Alt e setas movem.` })}
            className={cn("group relative", p.mudar && ARRASTAVEL)}
          >
            <Folha doc={doc!} n={x.n} giro={x.giro} />
            <p className="mt-1 text-center text-xs text-muted-foreground tabular-nums">{x.n}</p>
            {p.mudar && (
              <div className="absolute top-2 right-2 flex gap-1 opacity-0 group-focus-within:opacity-100 group-hover:opacity-100 pointer-coarse:opacity-100">
                <Button size="icon-sm" variant="secondary" className="rounded-full bg-card shadow-sm" aria-label={`Girar página ${x.n}`} onClick={() => mudar(atuais.map((y) => (y === x ? girar(y) : y)))}>
                  <RotateCw />
                </Button>
                {atuais.length > 1 && (
                  <Button size="icon-sm" variant="secondary" className="rounded-full bg-card shadow-sm" aria-label={`Tirar página ${x.n}`} onClick={() => mudar(atuais.filter((y) => y !== x))}>
                    <X />
                  </Button>
                )}
              </div>
            )}
          </li>
        ))}
      </ol>
    </div>
  );
}

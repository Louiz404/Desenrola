import { ChevronsLeftRight, Download, X } from "lucide-react";
import { useState } from "react";
import { GlassButton } from "@/components/liquid-glass/glass-button";
import { GlassTabs } from "@/components/liquid-glass/glass-tabs";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { type Tarefa, tamanho } from "@/lib/api";
import { sobrepoe } from "@/lib/receitas";
import { Leitura } from "./Leitura";
import { cn } from "@/lib/utils";

const NAVEGADOR_ABRE = /\.(jpe?g|jfif|png|webp|avif|gif)$/i;

const XADREZ =
  "bg-[repeating-conic-gradient(#b9bec8_0_25%,#cdd1d9_0_50%)] bg-size-[24px_24px] dark:bg-[repeating-conic-gradient(#23262e_0_25%,#2c3039_0_50%)]";

/** Tela cheia para comparar imagens, assistir vídeos e ouvir áudios prontos. */
export function Visor({ tarefa: t, fechar }: { tarefa: Tarefa; fechar: () => void }) {
  const [real, setReal] = useState("ajustar");
  const [falhou, setFalhou] = useState(false);
  const base = `/api/tarefas/${t.id}`;
  const imagem = sobrepoe(t);
  const ext = t.saida_nome!.split(".").pop()!;
  return (
    <Dialog open onOpenChange={(aberto) => !aberto && fechar()}>
      <DialogContent
        showCloseButton={false}
        className="grid h-[92dvh] w-[96vw] max-w-[96vw] grid-rows-[minmax(0,1fr)_auto] gap-0 overflow-hidden rounded-[28px] bg-card p-0 ring-0 sm:max-w-[96vw]"
      >
        <div className="relative isolate min-h-0">
          {t.ferramenta === "transcrever" ? (
            <Leitura t={t} />
          ) : imagem ? (
            <Comparador t={t} real={real === "real"} />
          ) : ext === "pdf" ? (
            <iframe src={`${base}/resultado`} title={t.saida_nome!} className="size-full" />
          ) : falhou ? (
            <p className="grid h-full place-items-center p-8 text-center text-muted-foreground">
              O navegador não toca este formato. Baixe e abra no seu player.
            </p>
          ) : (
            <div className={cn("grid h-full grid-cols-[minmax(0,1fr)] grid-rows-[minmax(0,1fr)] place-items-center", t.ferramenta === "fundo" ? XADREZ : "bg-black")}>
              {["gif", "jpg", "png", "webp"].includes(ext) ? (
                <img src={`${base}/resultado`} alt={t.saida_nome!} className="max-h-full max-w-full" />
              ) : (
                <video
                  src={`${base}/resultado`}
                  controls
                  autoPlay
                  onError={() => setFalhou(true)}
                  className={t.ferramenta === "audio" ? "h-14 w-[min(36rem,90%)]" : "size-full"}
                />
              )}
            </div>
          )}
          {/* No PDF, o canto é da barra do próprio leitor: ali o fechar fica no rodapé. */}
          {ext !== "pdf" && (
            <div className="absolute top-4 right-4 z-10">
              <GlassButton className="w-10 !px-0" aria-label="Fechar" icon={<X />} onClick={fechar} />
            </div>
          )}
          {imagem && (
            <div className="absolute inset-x-0 bottom-4 z-10 mx-auto w-fit">
              <GlassTabs
                aria-label="Zoom"
                size="lg"
                value={real}
                onValueChange={setReal}
                options={[{ value: "ajustar", label: "Ajustar" }, { value: "real", label: "Tamanho real" }]}
              />
            </div>
          )}
        </div>
        <footer className="flex flex-wrap items-center gap-x-6 gap-y-2 px-5 py-3.5">
          <DialogTitle className="min-w-0 truncate text-base font-semibold">{t.saida_nome}</DialogTitle>
          <p className="text-sm text-muted-foreground tabular-nums">
            {imagem ? `Antes ${tamanho(t.tamanho)}, depois ${tamanho(t.saida_tamanho!)}` : tamanho(t.saida_tamanho!)}
          </p>
          {ext === "pdf" && <Button variant="ghost" className="ml-auto h-10 rounded-full px-4" onClick={fechar}>Fechar</Button>}
          <GlassButton asChild material="tinted" className={cn("bg-primary text-primary-foreground", ext !== "pdf" && "ml-auto")} icon={<Download />} iconPosition="start">
            <a href={`${base}/resultado?baixar=true`}>Baixar</a>
          </GlassButton>
        </footer>
      </DialogContent>
    </Dialog>
  );
}

function Comparador({ t, real }: { t: Tarefa; real: boolean }) {
  const [corte, setCorte] = useState(50);
  const base = `/api/tarefas/${t.id}`;
  const original = NAVEGADOR_ABRE.test(t.nome) ? `${base}/original` : `${base}/previa?tamanho=2400`;
  const medida = real ? "max-w-none" : "max-h-[calc(92dvh-4.5rem)] max-w-full";
  return (
    <div className={cn("flex size-full overflow-auto", XADREZ)}>
      <div className={cn("relative m-auto shrink-0", !real && "max-w-full")}>
        <img src={`${base}/resultado`} alt="Depois" className={cn("block", medida)} />
        <img
          src={original}
          alt="Antes"
          className="absolute inset-0 size-full max-w-none"
          style={{ clipPath: `inset(0 ${100 - corte}% 0 0)` }}
        />
        <input
          type="range"
          min={0}
          max={100}
          step={0.1}
          value={corte}
          aria-label="Divisão entre antes e depois"
          onChange={(e) => setCorte(+e.target.value)}
          className="peer absolute inset-0 size-full cursor-ew-resize opacity-0"
        />
        <span
          className="pointer-events-none absolute inset-y-0 w-0.5 -translate-x-1/2 bg-white shadow-[0_0_0_1px_rgb(0_0_0/0.15)] peer-focus-visible:w-1"
          style={{ left: `${corte}%` }}
        >
          <span className="absolute top-1/2 left-1/2 grid size-11 -translate-1/2 place-items-center rounded-full bg-white text-neutral-900 shadow-lg">
            <ChevronsLeftRight className="size-5" />
          </span>
        </span>
        <span className="pointer-events-none absolute top-4 left-4 rounded-full bg-black/60 px-3 py-1 text-sm font-medium text-white">Antes</span>
      </div>
    </div>
  );
}

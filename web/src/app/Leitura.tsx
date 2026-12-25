import { Check, Copy, Search } from "lucide-react";
import { Fragment, type KeyboardEvent, type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { type Frase, lerTranscricao, relogio, type Tarefa, type Transcricao } from "@/lib/api";
import { tipoDaTarefa } from "@/lib/receitas";
import { cn } from "@/lib/utils";

const FORMATOS = [["docx", "Word"], ["txt", "Texto"], ["srt", "SRT"], ["vtt", "VTT"]] as const;

/** Sem acento e em minúsculas, letra por letra, para as posições baterem com o texto original. */
const simples = (s: string) =>
  Array.from(s, (c) => c.normalize("NFD")[0].toLowerCase().slice(0, 1).padEnd(c.length, " ")).join("");

function Marcado({ texto, busca }: { texto: string; busca: string }) {
  if (!busca) return texto;
  const partes: ReactNode[] = [];
  const onde = simples(texto);
  let fim = 0;
  for (let i = onde.indexOf(busca); i >= 0; i = onde.indexOf(busca, fim)) {
    partes.push(texto.slice(fim, i), <mark key={i} className="rounded-sm bg-audio text-neutral-950">{texto.slice(i, i + busca.length)}</mark>);
    fim = i + busca.length;
  }
  return [...partes, texto.slice(fim)];
}

/** Transcrição sincronizada com o áudio ou vídeo original: clicar numa frase toca a partir dela. */
export function Leitura({ t }: { t: Tarefa }) {
  const [dados, setDados] = useState<Transcricao | null>(null);
  const [erro, setErro] = useState(false);
  const [semPlayer, setSemPlayer] = useState(false);
  const [agora, setAgora] = useState(-1);
  const [texto, setTexto] = useState("");
  const [copiado, setCopiado] = useState(false);
  const player = useRef<HTMLVideoElement>(null);
  const atual = useRef<HTMLSpanElement>(null);
  const video = tipoDaTarefa(t) === "video";
  const base = `/api/tarefas/${t.id}`;
  const busca = simples(texto.trim());

  useEffect(() => {
    lerTranscricao(t.id).then(setDados, () => setErro(true));
  }, [t.id]);

  const paragrafos = useMemo(
    () => (dados?.paragrafos ?? []).filter((p) => !busca || p.some((f) => simples(f.texto).includes(busca))),
    [dados, busca],
  );
  const tocando = dados?.paragrafos.flat().findLast((f) => f.de <= agora + 0.05);

  useEffect(() => {
    if (!player.current?.paused) atual.current?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }, [tocando]);

  const tocar = (f: Frase) => {
    if (!player.current) return;
    player.current.currentTime = f.de;
    setAgora(f.de);
    player.current.play().catch(() => {});
  };
  const copiar = async () => {
    await navigator.clipboard.writeText(dados!.paragrafos.map((p) => p.map((f) => f.texto).join(" ")).join("\n\n"));
    setCopiado(true);
    setTimeout(() => setCopiado(false), 1800);
  };

  return (
    <div className={cn("grid h-full min-h-0", video && !semPlayer ? "grid-rows-[minmax(0,2fr)_minmax(0,3fr)] lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:grid-rows-1" : "grid-rows-[auto_minmax(0,1fr)]")}>
      {semPlayer ? (
        <p className="px-6 pt-6 text-sm text-muted-foreground">O navegador não toca este formato, mas o texto está completo.</p>
      ) : (
        <div className={cn("grid min-h-0 place-items-center", video ? "bg-black" : "px-6 pt-6 pr-18")}>
          <video
            ref={player}
            src={`${base}/original`}
            controls
            className={video ? "size-full min-h-0" : "h-12 w-full"}
            onError={() => setSemPlayer(true)}
            onTimeUpdate={(e) => setAgora(e.currentTarget.currentTime)}
          />
        </div>
      )}
      <div className="flex min-h-0 flex-col">
        <div className={cn("flex flex-wrap items-center gap-2 px-6 pt-5 pb-3", video && "lg:pr-18")}>
          <label className="relative min-w-40 flex-1">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Buscar no texto" aria-label="Buscar no texto" className="h-10 rounded-full pl-10" />
          </label>
          <Button variant="secondary" className="h-10 rounded-full px-4" disabled={!dados} onClick={copiar}>
            {copiado ? <Check data-icon="inline-start" /> : <Copy data-icon="inline-start" />}
            {copiado ? "Copiado" : "Copiar"}
          </Button>
          <div className="flex gap-1" role="group" aria-label="Baixar em outro formato">
            {FORMATOS.map(([id, nome]) => (
              <Button key={id} variant="ghost" className="h-10 rounded-full px-3" render={<a href={`${base}/transcricao/${id}`} aria-label={`Baixar ${nome}`} />} nativeButton={false}>
                {nome}
              </Button>
            ))}
          </div>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto px-6 pb-8">
          {erro && <p className="py-10 text-center text-muted-foreground">Não deu para abrir a transcrição.</p>}
          {dados && !paragrafos.length && <p className="py-10 text-center text-muted-foreground">Nada encontrado.</p>}
          <div className="mx-auto grid max-w-[68ch] gap-5">
            {paragrafos.map((p) => (
              <div key={p[0].de} className="grid grid-cols-[3.5rem_minmax(0,1fr)] gap-2">
                <span className="pt-0.5 text-sm text-muted-foreground tabular-nums">{relogio(p[0].de)}</span>
                <p className="leading-relaxed">
                  {/* span em vez de button: botão não quebra linha no meio, e o texto ficaria picado. */}
                  {p.map((f) => (
                    <Fragment key={f.de + f.texto}>
                      <span
                        ref={f === tocando ? atual : undefined}
                        {...(!semPlayer && {
                          role: "button",
                          tabIndex: 0,
                          onClick: () => !getSelection()?.toString() && tocar(f),
                          onKeyDown: (e: KeyboardEvent) => {
                            if (e.key !== "Enter" && e.key !== " ") return;
                            e.preventDefault();
                            tocar(f);
                          },
                        })}
                        className={cn(
                          "rounded-md box-decoration-clone transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring",
                          !semPlayer && "cursor-pointer hover:bg-muted",
                          f === tocando && "bg-audio/25",
                        )}
                      >
                        <Marcado texto={f.texto} busca={busca} />
                      </span>{" "}
                    </Fragment>
                  ))}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

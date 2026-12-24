import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { relogio, type Tipo } from "@/lib/api";
import { useUrl } from "@/lib/useUrl";
import { cn } from "@/lib/utils";

export type ValorCorte = { inicio: string; fim: string };

/** Prévia do arquivo com os pontos de corte. */
export function Corte(p: {
  arquivo: File; tipo: Tipo; cortar: boolean; valor: ValorCorte; mudar: (v: ValorCorte) => void; erro?: string;
}) {
  const midia = useRef<HTMLVideoElement>(null);
  const [toca, setToca] = useState(true);
  const url = useUrl(p.arquivo);

  const campo = (chave: keyof ValorCorte, rotulo: string, vazio: string) => (
    <div className="flex flex-1 items-center gap-2 rounded-xl bg-muted p-1.5 pl-3.5">
      <label className="flex flex-1 items-center gap-2 text-sm font-medium">
        {rotulo}
        <Input
          value={p.valor[chave]}
          placeholder={vazio}
          inputMode="decimal"
          aria-invalid={!!p.erro}
          className="h-8 min-w-20 flex-1 border-transparent bg-transparent tabular-nums shadow-none dark:bg-transparent"
          onChange={(e) => p.mudar({ ...p.valor, [chave]: e.target.value })}
        />
      </label>
      {toca && (
        <Button
          size="sm"
          variant="secondary"
          className="bg-card shadow-xs hover:bg-accent"
          onClick={() => p.mudar({ ...p.valor, [chave]: relogio(midia.current?.currentTime ?? 0, true) })}
        >
          Marcar aqui
        </Button>
      )}
    </div>
  );

  return (
    <div className="grid gap-3">
      {toca && url && (
        <video
          ref={midia}
          src={url}
          controls
          preload="metadata"
          onError={() => setToca(false)}
          className={cn("w-full rounded-2xl", p.tipo === "audio" ? "h-14" : "max-h-[26rem] bg-black")}
        />
      )}
      {!toca && (
        <p className="rounded-2xl bg-muted px-4 py-10 text-center text-sm text-muted-foreground">
          O navegador não toca este formato, mas o Desenrola converte normalmente.
        </p>
      )}
      {p.cortar && (
        <fieldset>
          <legend className="sr-only">Cortar um trecho</legend>
          <div className="flex flex-wrap gap-2">
            {campo("inicio", "Início", "0:00")}
            {campo("fim", "Fim", "até o final")}
          </div>
          <p className={cn("mt-2 text-sm", p.erro ? "text-destructive" : "text-muted-foreground")}>
            {p.erro ?? (toca ? "Para usar só um trecho, pause o vídeo ou áudio e marque os dois pontos." : "Para usar só um trecho, digite os tempos.")}
          </p>
        </fieldset>
      )}
    </div>
  );
}

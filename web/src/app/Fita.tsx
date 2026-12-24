import type { Tarefa } from "@/lib/api";
import { relogio } from "@/lib/api";
import { comparavel, COR, tipoDaTarefa } from "@/lib/receitas";

/** Trabalhando: a fita desenrola e o rolo encolhe. Pronta: o que sobrou do tamanho original. */
export function Fita({ t }: { t: Tarefa }) {
  const cor = COR[tipoDaTarefa(t)];

  if (t.estado === "fila") return <p className="text-sm text-muted-foreground">Na fila</p>;

  if (t.estado === "rodando") {
    const f = t.progresso;
    const pct = f === null ? null : Math.floor(f * 100);
    const rolo = 22 - 12 * (f ?? 0.4);
    return (
      <div className="flex items-center gap-3">
        <div
          role="progressbar"
          aria-label={t.nome}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={pct ?? undefined}
          className="relative h-6 flex-1"
        >
          <span className="absolute inset-x-0 bottom-0 h-1.5 rounded-full bg-muted" />
          {f === null ? (
            <span className="absolute bottom-0 h-1.5 w-[30%] animate-correr rounded-full" style={{ background: cor }} />
          ) : (
            <>
              <span
                className="absolute bottom-0 left-0 h-1.5 rounded-l-full transition-[width] duration-500 ease-linear"
                style={{ background: cor, width: `calc((100% - 22px) * ${f} + 11px)` }}
              />
              <span
                className="absolute bottom-0 -translate-x-1/2 rounded-full transition-all duration-500 ease-linear"
                style={{
                  width: rolo, height: rolo, left: `calc((100% - 22px) * ${f} + 11px)`,
                  background: `radial-gradient(circle, var(--card) 28%, ${cor} 31%)`,
                }}
              />
            </>
          )}
        </div>
        <p className="w-20 text-right text-sm leading-tight tabular-nums">
          {pct !== null && <span className="font-semibold">{pct}%</span>}
          <span className="block text-xs text-muted-foreground">
            {t.restante !== null ? `faltam ${relogio(Math.max(1, t.restante))}` : "calculando"}
          </span>
        </p>
      </div>
    );
  }

  if (t.estado !== "pronta" || !comparavel(t)) return null;
  const razao = t.saida_tamanho! / t.tamanho;
  const pct = Math.round((razao - 1) * 100);
  return (
    <div className="flex items-center gap-3" title="O que sobrou do tamanho original">
      <span className="relative h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
        <span
          className="absolute inset-y-0 left-0 rounded-full transition-[width] duration-700 ease-out starting:w-full"
          style={{ background: cor, width: `${Math.min(100, Math.max(3, razao * 100))}%` }}
        />
      </span>
      <span className="w-20 text-right text-sm font-semibold tabular-nums">
        {pct === 0 ? "igual" : pct < 0 ? `−${-pct}%` : `+${pct}%`}
      </span>
    </div>
  );
}

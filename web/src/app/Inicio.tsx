import { Button } from "@/components/ui/button";
import type { Tipo } from "@/lib/api";
import { contar } from "@/lib/receitas";
import { Elo } from "@/lib/rota";
import { GRUPOS } from "@/lib/telas";
import { Palco } from "./Palco";
import type { Pendente } from "./Preparar";

/** Tela principal: escolher o que fazer, ou soltar os arquivos primeiro e ver só o que serve para eles. */
export function Inicio(p: { pendentes: Pendente[]; arrastando: boolean; escolher: () => void; limpar: () => void }) {
  const tipos = new Set<Tipo>(p.pendentes.map((x) => x.tipo));
  const grupos = GRUPOS.map((g) => ({
    ...g,
    telas: tipos.size ? g.telas.filter((t) => t.tipos.some((x) => tipos.has(x))) : g.telas,
  })).filter((g) => g.telas.length);

  return (
    <>
      <Palco
        arrastando={p.arrastando}
        titulo="Solte e desenrola"
        resumo="Solte os arquivos ou escolha abaixo o que fazer. Nada sai deste computador."
        botao="Escolher arquivos"
        escolher={p.escolher}
      />
      {p.pendentes.length > 0 && (
        <div role="status" className="flex flex-wrap items-center gap-x-4 gap-y-1 px-1 pt-2">
          <h2 className="text-2xl font-semibold tracking-[-0.03em]">O que fazer com {contar(p.pendentes)}?</h2>
          <Button variant="ghost" className="rounded-full text-muted-foreground" onClick={p.limpar}>
            {p.pendentes.length === 1 ? "Tirar" : "Tirar todos"}
          </Button>
        </div>
      )}
      <nav aria-label="Ferramentas" className="divide-y rounded-[28px] bg-card px-3 sm:px-5">
        {grupos.map((g) => (
          <section key={g.titulo} className="grid gap-x-4 gap-y-1 py-5 lg:grid-cols-[11rem_minmax(0,1fr)]">
            <h2 className="flex items-center gap-2.5 px-3 pb-1 font-semibold tracking-tight lg:h-16 lg:pb-0">
              <span className="size-3 shrink-0 rounded-full" style={{ background: g.cor }} />
              {g.titulo}
            </h2>
            <ul className="grid gap-1 sm:grid-cols-2 xl:grid-cols-3">
              {g.telas.map(({ caminho, titulo, resumo, icone: Icone }) => (
                <li key={caminho}>
                  <Elo
                    href={caminho}
                    className="group flex min-h-16 items-center gap-3.5 rounded-2xl p-2.5 transition-colors outline-none hover:bg-muted focus-visible:ring-3 focus-visible:ring-ring"
                  >
                    <span
                      className="grid size-11 shrink-0 place-items-center rounded-xl transition-transform duration-300 ease-out group-hover:-rotate-6"
                      style={{ background: `color-mix(in oklab, ${g.cor} 16%, transparent)`, color: `color-mix(in oklab, ${g.cor} 78%, var(--foreground))` }}
                    >
                      <Icone className="size-5.5" strokeWidth={1.75} />
                    </span>
                    <span className="min-w-0 leading-snug">
                      <span className="block font-semibold tracking-tight">{titulo}</span>
                      <span className="block text-sm text-muted-foreground">{resumo}</span>
                    </span>
                  </Elo>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </nav>
    </>
  );
}

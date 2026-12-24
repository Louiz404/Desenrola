import { Plus } from "lucide-react";
import { GlassButton } from "@/components/liquid-glass/glass-button";
import { cn } from "@/lib/utils";

/* Cada fita sai da base do seu rolo e corre reta até a borda. As medidas garantem que
   nenhuma faixa passe por cima do rolo vizinho. */
const ROLOS = [
  { cor: "var(--pdf)", faixa: 258, raio: 60, x: 690 },
  { cor: "var(--imagem)", faixa: 296, raio: 80, x: 842 },
  { cor: "var(--video)", faixa: 334, raio: 102, x: 1036 },
  { cor: "var(--audio)", faixa: 372, raio: 122, x: 1272 },
];
const LARGURA = 33;

function Rolos() {
  return (
    <svg viewBox="0 0 1400 420" preserveAspectRatio="xMaxYMax slice" className="absolute inset-0 size-full" aria-hidden>
      {ROLOS.map(({ cor, faixa, raio, x }, i) => {
        const y = faixa - raio + LARGURA / 2;
        return (
          <g key={cor}>
            <path
              d={`M${x} ${faixa} H-40`}
              fill="none"
              stroke={cor}
              strokeWidth={LARGURA}
              pathLength={1}
              strokeDasharray="1"
              className="animate-desenrolar"
              style={{ animationDelay: `${i * 90}ms` }}
            />
            <circle cx={x} cy={y} r={raio} fill={cor} />
            {[0.9, 0.79, 0.68].map((k) => (
              <circle key={k} cx={x} cy={y} r={raio * k} fill="none" stroke="#000000" strokeOpacity={0.13} strokeWidth={1.5} />
            ))}
            <circle cx={x} cy={y} r={raio * 0.52} fill="#ffffff" fillOpacity={0.85} />
            <circle cx={x} cy={y} r={raio * 0.43} fill="var(--palco)" />
          </g>
        );
      })}
    </svg>
  );
}

export function Palco(p: { arrastando: boolean; compacto: boolean; escolher: () => void }) {
  return (
    <section
      className={cn(
        "relative isolate overflow-hidden rounded-[28px] bg-palco transition-[height] duration-500 ease-out",
        p.compacto ? "h-32" : "h-[26rem]",
      )}
    >
      {/* A chave refaz a animação: as fitas desenrolam de novo quando um arquivo entra na janela. */}
      <div className={cn("absolute inset-x-0 bottom-0 -z-10", p.compacto ? "h-32" : "h-52 sm:h-full")}>
        <Rolos key={String(p.arrastando)} />
      </div>

      {!p.compacto && (
        <div className="absolute top-8 left-6 max-w-80 sm:top-9 sm:left-11">
          <h1 className="text-5xl leading-[1.02] font-semibold tracking-[-0.045em] sm:text-6xl">
            {p.arrastando ? <>Pode<br />soltar</> : <>Solte e<br />desenrola</>}
          </h1>
          <p className="mt-2 text-[0.95rem] text-pretty text-muted-foreground sm:max-w-72">
            Fotos, vídeos, áudios e PDFs, sem sair deste computador.
          </p>
        </div>
      )}
      <div className={cn("absolute left-6 sm:left-11", p.compacto ? "bottom-10" : "bottom-[20px] sm:bottom-[73px]")}>
        {/* No meio das fitas, para o vidro dobrar todas. */}
        <GlassButton
          size={p.compacto ? "lg" : "xl"}
          surface="liquid"
          tint={p.compacto ? 0.45 : 0.3}
          className="text-neutral-950"
          icon={<Plus />} iconPosition="start" onClick={p.escolher}>
          {p.compacto ? "Adicionar mais" : "Escolher arquivos"}
        </GlassButton>
      </div>
    </section>
  );
}

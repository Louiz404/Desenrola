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

const SOZINHO = { faixa: 312, raio: 128, x: 1190 };

function Rolos({ cor }: { cor?: string }) {
  const rolos = cor ? [{ ...SOZINHO, cor }] : ROLOS;
  const largura = cor ? 74 : LARGURA;
  return (
    <svg viewBox="0 0 1400 420" preserveAspectRatio="xMaxYMax slice" className="absolute inset-0 size-full" aria-hidden>
      {rolos.map(({ cor, faixa, raio, x }, i) => {
        const y = faixa - raio + largura / 2;
        return (
          <g key={cor}>
            <path
              d={`M${x} ${faixa} H-40`}
              fill="none"
              stroke={cor}
              strokeWidth={largura}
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

/** Onde os arquivos caem. Na tela principal, as quatro fitas; na de uma ferramenta, só a da cor dela. */
export function Palco(p: {
  cor?: string; arrastando: boolean; titulo: string; resumo: string; botao: string; escolher: () => void;
}) {
  return (
    <section className={cn("relative isolate overflow-hidden rounded-[28px] bg-palco", p.cor ? "h-[26rem]" : "h-[21rem]")}>
      {/* A chave refaz a animação: as fitas desenrolam de novo quando um arquivo entra na janela. */}
      <div className="absolute inset-x-0 bottom-0 -z-10 h-52 sm:h-full">
        <Rolos key={String(p.arrastando)} cor={p.cor} />
      </div>
      <div className="absolute top-8 right-6 left-6 sm:top-9 sm:left-11">
        <h1 className="text-4xl leading-[1.05] font-semibold tracking-[-0.045em] sm:text-6xl">
          {p.arrastando ? "Pode soltar" : p.titulo}
        </h1>
        <p className="mt-2 max-w-96 text-[0.95rem] text-pretty text-muted-foreground">{p.resumo}</p>
      </div>
      <div className={cn("absolute left-6 sm:left-11", p.cor ? "bottom-[34px] sm:bottom-[75px]" : "bottom-[20px] sm:bottom-[59px]")}>
        {/* No meio das fitas, para o vidro dobrar todas. */}
        <GlassButton size="xl" surface="liquid" tint={0.3} className="text-neutral-950" icon={<Plus />} iconPosition="start" onClick={p.escolher}>
          {p.botao}
        </GlassButton>
      </div>
    </section>
  );
}

import { ArrowLeft, Plus } from "lucide-react";
import type { ReactNode } from "react";
import { GlassButton } from "@/components/liquid-glass/glass-button";
import type { IdFerramenta, Opcoes } from "@/lib/api";
import { NOMES } from "@/lib/receitas";
import { Elo } from "@/lib/rota";
import { aceita, type TELAS } from "@/lib/telas";
import { BaixarModelo, useModelo } from "./Modelo";
import { Palco } from "./Palco";
import { type Pendente, Preparar } from "./Preparar";

/** A tela de uma ferramenta: pede os arquivos, depois mostra os ajustes. */
export function Oficina(p: {
  tela: (typeof TELAS)[number];
  pendentes: Pendente[];
  arrastando: boolean;
  ocupado: boolean;
  escolher: () => void;
  tirar: (chaves: string[]) => void;
  ordenar: (itens: Pendente[]) => void;
  processar: (f: IdFerramenta, opcoes: Opcoes, itens: Pendente[]) => void;
  children: ReactNode;
}) {
  const { tela } = p;
  const modelo = useModelo(tela.ferramenta);
  const itens = p.pendentes.filter((x) => aceita(tela, x.tipo));
  const voltar = (
    <Elo href="/" className="flex w-fit items-center gap-1.5 rounded-lg px-1 text-sm font-medium text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring">
      <ArrowLeft className="size-4" />
      Todas as ferramentas
    </Elo>
  );
  return (
    <>
      {voltar}
      {itens.length ? (
        <>
          <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 px-1">
            <h1 className="text-3xl font-semibold tracking-[-0.035em] sm:text-4xl">{tela.titulo}</h1>
            <GlassButton icon={<Plus />} iconPosition="start" onClick={p.escolher}>Adicionar mais</GlassButton>
          </header>
          <BaixarModelo {...modelo} />
          <Preparar tela={tela} itens={itens} ocupado={p.ocupado} tirar={p.tirar} ordenar={p.ordenar} processar={p.processar} semModelo={modelo.falta} />
        </>
      ) : (
        <>
        <Palco
          cor={tela.cor}
          arrastando={p.arrastando}
          titulo={tela.titulo}
          resumo={`${tela.resumo}.`}
          botao={`Escolher ${tela.tipos.length > 1 ? "arquivos" : NOMES[tela.tipos[0]][1]}`}
          escolher={p.escolher}
        />
        <BaixarModelo {...modelo} />
        </>
      )}
      {p.children}
    </>
  );
}

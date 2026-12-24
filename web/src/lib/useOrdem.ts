import { type DragEvent, type KeyboardEvent, useState } from "react";

const TIPO = "application/x-desenrola";

/** Reordenar uma lista arrastando, ou com Alt e as setas do teclado. */
export function useOrdem<T>(itens: T[], mudar: (novos: T[]) => void) {
  const [de, setDe] = useState<number | null>(null);
  const [sobre, setSobre] = useState<number | null>(null);

  function mover(origem: number, destino: number) {
    if (origem === destino || destino < 0 || destino >= itens.length) return;
    const novos = [...itens];
    novos.splice(destino, 0, ...novos.splice(origem, 1));
    mudar(novos);
  }
  const fim = () => {
    setDe(null);
    setSobre(null);
  };

  return (i: number) => ({
    draggable: true,
    "data-arrastado": de === i || undefined,
    "data-alvo": (de !== null && sobre === i && de !== i) || undefined,
    onDragStart: (e: DragEvent) => {
      e.dataTransfer.setData(TIPO, String(i));
      e.dataTransfer.effectAllowed = "move";
      setDe(i);
    },
    onDragOver: (e: DragEvent) => {
      if (de === null) return;
      e.preventDefault();
      setSobre(i);
    },
    onDrop: (e: DragEvent) => {
      if (de === null) return;
      e.preventDefault();
      e.stopPropagation();
      mover(de, i);
      fim();
    },
    onDragEnd: fim,
    onKeyDown: (e: KeyboardEvent<HTMLElement>) => {
      const passo = e.altKey && { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[e.key];
      if (!passo) return;
      e.preventDefault();
      mover(i, i + passo);
    },
  });
}

export const ARRASTAVEL =
  "cursor-grab rounded-2xl transition-[opacity,box-shadow] active:cursor-grabbing data-arrastado:opacity-35 data-alvo:shadow-[0_0_0_3px_var(--ring)] focus-visible:shadow-[0_0_0_3px_var(--ring)] outline-none";

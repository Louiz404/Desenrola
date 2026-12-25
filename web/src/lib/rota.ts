import { type ComponentProps, createElement, type MouseEvent, useSyncExternalStore } from "react";

const MUDOU = "desenrola:rota";

function ouvir(avisar: () => void) {
  window.addEventListener("popstate", avisar);
  window.addEventListener(MUDOU, avisar);
  return () => {
    window.removeEventListener("popstate", avisar);
    window.removeEventListener(MUDOU, avisar);
  };
}

export const useRota = () => useSyncExternalStore(ouvir, () => location.pathname.replace(/(.)\/+$/, "$1"));

export function ir(caminho: string) {
  if (caminho === location.pathname) return;
  history.pushState(null, "", caminho);
  window.dispatchEvent(new Event(MUDOU));
  window.scrollTo(0, 0);
}

/** Link de verdade (dá para abrir em outra aba) que troca de tela sem recarregar nem perder os arquivos. */
export function Elo({ href, ...resto }: ComponentProps<"a"> & { href: string }) {
  return createElement("a", {
    ...resto,
    href,
    onClick: (e: MouseEvent) => {
      if (e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      ir(href);
    },
  });
}

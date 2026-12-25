import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { baixarModelo, type IdFerramenta, listarModelos, mensagem, type Modelo, pararModelo, tamanho } from "@/lib/api";

/** O modelo de IA que a ferramenta usa, ou null quando ela não usa nenhum. */
export function useModelo(ferramenta: IdFerramenta) {
  const usa = ferramenta === "fundo" || ferramenta === "transcrever" ? ferramenta : null;
  const [modelo, setModelo] = useState<Modelo | null>(null);
  const [falha, setFalha] = useState<string | null>(null);

  const agir = useCallback(
    async (acao: () => Promise<Record<string, Modelo>>) => {
      if (!usa) return;
      try {
        setModelo((await acao())[usa]);
        setFalha(null);
      } catch (e) {
        setFalha(mensagem(e));
      }
    },
    [usa],
  );

  useEffect(() => void agir(listarModelos), [agir]);
  const andando = !!modelo && modelo.estado !== "pronto" && modelo.estado !== "falta";
  useEffect(() => {
    if (!andando) return;
    const t = setInterval(() => agir(listarModelos), 700);
    return () => clearInterval(t);
  }, [andando, agir]);

  return {
    modelo,
    falta: !!modelo && modelo.estado !== "pronto",
    erro: falha ?? modelo?.erro ?? null,
    baixar: () => agir(() => baixarModelo(usa!)),
    parar: () => agir(() => pararModelo(usa!)),
  };
}

const FASE = { baixando: "Baixando o modelo", conferindo: "Conferindo o que já veio", preparando: "Preparando para a sua placa de vídeo" };

export function BaixarModelo({ modelo, erro, baixar, parar }: ReturnType<typeof useModelo>) {
  if (!modelo || modelo.estado === "pronto") return null;
  const { estado } = modelo;
  return (
    <section aria-label="Modelo de IA" className="flex flex-wrap items-center gap-x-8 gap-y-4 rounded-[28px] bg-card p-5 sm:p-7">
      {estado === "falta" ? (
        <>
          <div className="min-w-0 flex-1 basis-80">
            <h2 className="text-lg font-semibold tracking-tight">Baixe o modelo para usar esta ferramenta</h2>
            <p className="mt-1 text-pretty text-muted-foreground">
              São {tamanho(modelo.tamanho)}, uma vez só. Depois ela funciona até sem internet, e seus arquivos continuam neste computador.
            </p>
            {erro && <p role="alert" className="mt-2 text-sm text-destructive">{erro}</p>}
          </div>
          <Button className="h-11 rounded-full px-5" onClick={baixar}>
            {erro ? "Tentar de novo" : `Baixar ${tamanho(modelo.tamanho)}`}
          </Button>
        </>
      ) : (
        <>
          <div className="min-w-0 flex-1 basis-80">
            <p className="mb-2.5 flex justify-between gap-4 font-medium">
              {FASE[estado]}
              {estado === "baixando" && (
                <span className="text-muted-foreground tabular-nums">{tamanho(modelo.baixado)} de {tamanho(modelo.tamanho)}</span>
              )}
            </p>
            <Progress value={estado === "baixando" ? (modelo.baixado / modelo.tamanho) * 100 : null} aria-label={FASE[estado]} />
          </div>
          {estado !== "preparando" && (
            <Button variant="secondary" className="h-10 rounded-full px-4" onClick={parar}>Pausar</Button>
          )}
        </>
      )}
    </section>
  );
}

import { type ComponentProps, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  GlassDialog, GlassDialogClose, GlassDialogContent, GlassDialogDescription, GlassDialogFooter, GlassDialogTitle,
} from "@/components/liquid-glass/glass-dialog";
import { GlassToaster, toast } from "@/components/liquid-glass/glass-toast";
import { buttonVariants } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import {
  apagarLote, cancelar, enviar, type Ferramenta, type IdFerramenta, listarFerramentas, listarTarefas, mensagem,
  type Opcoes, type Tarefa, tamanho, type Tipo,
} from "@/lib/api";
import { comparavel, RECEITAS } from "@/lib/receitas";
import { Elo, ir, useRota } from "@/lib/rota";
import { aceita, TELAS } from "@/lib/telas";
import { cn } from "@/lib/utils";
import { Lote } from "./Historico";
import { Inicio } from "./Inicio";
import { Oficina } from "./Oficina";
import type { Pendente } from "./Preparar";
import { Tema } from "./Tema";
import { Visor } from "./Visor";

const RECENTES = 5;
/* A ordem importa: as ferramentas de áudio e de juntar também aceitam arquivos de outros tipos. */
const DONA: [Tipo, IdFerramenta][] = [
  ["imagem", "imagem"], ["video", "video"], ["audio", "audio"], ["pdf", "pdf_comprimir"], ["documento", "documento"],
];
const ativa = (t: Tarefa) => t.estado === "fila" || t.estado === "rodando";

export function App() {
  const rota = useRota();
  const tela = TELAS.find((t) => t.caminho === rota);
  const [ferramentas, setFerramentas] = useState<Ferramenta[]>([]);
  const [tarefas, setTarefas] = useState<Tarefa[]>([]);
  const [pendentes, setPendentes] = useState<Pendente[]>([]);
  const [envio, setEnvio] = useState<number | null>(null);
  const [semServidor, setSemServidor] = useState<string | null>(null);
  const [arrastando, setArrastando] = useState(false);
  const [vendo, setVendo] = useState<Tarefa | null>(null);
  const [apagando, setApagando] = useState<{ lote: string; itens: Tarefa[] } | null>(null);
  const [confirmar, setConfirmar] = useState(false);
  const seletor = useRef<HTMLInputElement>(null);

  const atualizar = useCallback(async () => {
    try {
      setTarefas(await listarTarefas());
      setSemServidor(null);
    } catch (e) {
      setSemServidor(mensagem(e));
    }
  }, []);

  useEffect(() => {
    listarFerramentas().then(setFerramentas, (e) => setSemServidor(mensagem(e)));
    atualizar();
  }, [atualizar]);

  // Consulta a fila só enquanto há algo acontecendo.
  const ocupado = envio !== null || tarefas.some(ativa);
  useEffect(() => {
    if (!ocupado) return;
    const t = setInterval(atualizar, 600);
    return () => clearInterval(t);
  }, [ocupado, atualizar]);

  const lotes = useMemo(() => [...Map.groupBy(tarefas, (t) => t.lote)], [tarefas]);

  // Avisa quando um lote que estava andando termina.
  const andando = useRef(new Set<string>());
  useEffect(() => {
    for (const [lote, itens] of lotes) {
      if (itens.some(ativa)) {
        andando.current.add(lote);
      } else if (envio === null && andando.current.delete(lote)) {
        const prontas = itens.filter((t) => t.estado === "pronta");
        const falhas = itens.filter((t) => t.estado === "erro").length;
        if (falhas) toast.error(falhas === 1 ? "Um arquivo falhou" : `${falhas} arquivos falharam`, { description: "O motivo está no histórico." });
        if (prontas.length) {
          const pesos = prontas.every(comparavel);
          const depois = prontas.reduce((s, t) => s + t.saida_tamanho!, 0);
          toast.success(prontas.length === 1 ? "Desenrolado" : `${prontas.length} arquivos desenrolados`, {
            description: pesos
              ? `${tamanho(prontas.reduce((s, t) => s + t.tamanho, 0))} → ${tamanho(depois)}`
              : prontas.length === 1 ? prontas[0].saida_nome! : undefined,
          });
        }
      }
    }
  }, [lotes, envio]);

  useEffect(() => {
    const nome = tela?.titulo ?? (rota === "/history" ? "Histórico" : null);
    document.title = nome ? `${nome} | Desenrola` : "Desenrola";
  }, [rota, tela]);

  const receber = useCallback(
    (lista: Iterable<File>) => {
      if (!ferramentas.length) return;
      const abre = (id: IdFerramenta, ext: string) => ferramentas.find((f) => f.id === id)?.extensoes.includes(ext);
      const novos: Pendente[] = [];
      const fora: string[] = [];
      for (const arquivo of lista) {
        const ext = arquivo.name.slice(arquivo.name.lastIndexOf(".")).toLowerCase();
        const tipo = DONA.find(([, id]) => abre(id, ext))?.[0];
        if (tipo && (!tela || aceita(tela, tipo))) novos.push({ chave: crypto.randomUUID(), arquivo, tipo });
        else fora.push(arquivo.name);
      }
      setPendentes((p) => [...p, ...novos]);
      if (novos.length && !tela) ir("/");
      if (fora.length) {
        toast.warning(tela ? "Esta ferramenta não abre" : "Ainda não sei abrir", {
          description: fora.slice(0, 2).join(", ") + (fora.length > 2 ? ` e mais ${fora.length - 2}` : ""),
        });
      }
    },
    [ferramentas, tela],
  );

  // A janela inteira aceita arquivos soltos ou colados.
  useEffect(() => {
    const temArquivo = (e: DragEvent) => e.dataTransfer?.types.includes("Files");
    const sobre = (e: DragEvent) => {
      if (!temArquivo(e)) return;
      e.preventDefault();
      setArrastando(true);
    };
    const saiu = (e: DragEvent) => !e.relatedTarget && setArrastando(false);
    const soltou = (e: DragEvent) => {
      if (!temArquivo(e)) return;
      e.preventDefault();
      setArrastando(false);
      receber(e.dataTransfer!.files);
    };
    const colou = (e: ClipboardEvent) => {
      if (e.clipboardData?.files.length) receber(e.clipboardData.files);
    };
    window.addEventListener("dragover", sobre);
    window.addEventListener("dragleave", saiu);
    window.addEventListener("drop", soltou);
    window.addEventListener("paste", colou);
    return () => {
      window.removeEventListener("dragover", sobre);
      window.removeEventListener("dragleave", saiu);
      window.removeEventListener("drop", soltou);
      window.removeEventListener("paste", colou);
    };
  }, [receber]);

  const tirar = (chaves: string[]) => setPendentes((l) => l.filter((x) => !chaves.includes(x.chave)));

  async function processar(ferramenta: IdFerramenta, opcoes: Opcoes, itens: Pendente[]) {
    // Cada grupo vira uma tarefa: um arquivo por vez, ou todos juntos quando a ferramenta os une.
    const fila = RECEITAS[ferramenta].junta ? [itens] : itens.map((i) => [i]);
    const lote = crypto.randomUUID();
    const falhas: Pendente[] = [];
    const total = itens.reduce((s, i) => s + i.arquivo.size, 0) || 1;
    const enviados = new Map<string, number>();
    tirar(itens.map((i) => i.chave));
    setEnvio(0);
    const enviarProximo = async () => {
      for (let p = fila.shift(); p; p = fila.shift()) {
        try {
          await enviar(p.map((i) => i.arquivo), ferramenta, lote, opcoes, (n) => {
            enviados.set(p[0].chave, n);
            setEnvio([...enviados.values()].reduce((a, b) => a + b, 0) / total);
          });
          andando.current.add(lote);
        } catch (e) {
          falhas.push(...p.map((i) => ({ ...i, erro: mensagem(e) })));
        }
      }
    };
    await Promise.all([enviarProximo(), enviarProximo(), enviarProximo()]);
    setPendentes((p) => [...falhas, ...p]);
    await atualizar();
    setEnvio(null);
  }

  async function tentar(acao: () => Promise<unknown>) {
    try {
      await acao();
      await atualizar();
    } catch (e) {
      toast.error("Não deu certo", { description: mensagem(e) });
    }
  }

  const alvo = apagando?.itens.length === 1 ? apagando.itens[0].nome : `${apagando?.itens.length} arquivos`;

  const andamento = tarefas.filter(ativa).length;
  const extensoes = ferramentas
    .filter((f) => !tela || f.id === tela.ferramenta)
    .flatMap((f) => f.extensoes)
    .filter((e) => !tela || DONA.some(([tipo, id]) => aceita(tela, tipo) && ferramentas.find((f) => f.id === id)?.extensoes.includes(e)));

  const lista = (quais: typeof lotes) => (
    <ul className="grid grid-cols-[minmax(0,1fr)] gap-2.5">
      {quais.map(([lote, itens]) => (
        <Lote
          key={lote}
          lote={lote}
          itens={itens}
          ver={setVendo}
          cancelar={(t) => tentar(() => cancelar(t.id))}
          apagar={(l, i) => {
            setApagando({ lote: l, itens: i });
            setConfirmar(true);
          }}
        />
      ))}
    </ul>
  );

  const progresso = envio !== null && (
    <div className="rounded-[22px] bg-card px-5 py-4">
      <p className="mb-2.5 text-sm font-medium">Preparando os arquivos</p>
      <Progress value={Math.round(envio * 100)} aria-label="Preparando os arquivos" />
    </div>
  );

  const daTela = tela ? lotes.filter(([, itens]) => itens[0].ferramenta === tela.ferramenta) : [];

  return (
    <div className="mx-auto grid max-w-[78rem] overflow-x-clip grid-cols-[minmax(0,1fr)] gap-5 px-4 pb-20 sm:px-8">
      <header className="flex items-center gap-3 pt-5">
        <Elo href="/" className="flex items-center gap-3 rounded-xl outline-none focus-visible:ring-3 focus-visible:ring-ring">
          <img src="/icon.svg" alt="" className="size-9" />
          <span className="text-xl font-semibold tracking-[-0.03em]">Desenrola</span>
        </Elo>
        <nav aria-label="Principal" className="ml-auto flex items-center gap-1">
          <Aba href="/" atual={rota === "/"} className="max-sm:hidden">Ferramentas</Aba>
          <Aba href="/history" atual={rota === "/history"}>
            Histórico
            {andamento > 0 && (
              <span className="grid h-5 min-w-5 place-items-center rounded-full bg-imagem px-1.5 text-xs text-white tabular-nums" title="Em andamento">
                {andamento}
              </span>
            )}
          </Aba>
        </nav>
        <Tema />
      </header>

      <main className="grid grid-cols-[minmax(0,1fr)] gap-5">
        {semServidor && (
          <p role="alert" className="rounded-2xl bg-card px-5 py-3.5 font-medium text-destructive">{semServidor}</p>
        )}
        <input
          ref={seletor}
          type="file"
          multiple
          hidden
          accept={[...new Set(extensoes)].join(",")}
          onChange={(e) => {
            receber(e.target.files ?? []);
            e.target.value = "";
          }}
        />

        {tela ? (
          <Oficina
            key={tela.caminho}
            tela={tela}
            pendentes={pendentes}
            arrastando={arrastando}
            ocupado={envio !== null}
            escolher={() => seletor.current?.click()}
            tirar={tirar}
            ordenar={(novos) => setPendentes((l) => [...l.filter((x) => !novos.some((n) => n.chave === x.chave)), ...novos])}
            processar={processar}
          >
            {progresso}
            {daTela.length > 0 && (
              <section className="mt-4">
                <header className="mb-3 flex items-baseline justify-between px-1">
                  <h2 className="text-2xl font-semibold tracking-[-0.03em]">Recentes</h2>
                  {lotes.length > Math.min(daTela.length, RECENTES) && (
                    <Elo href="/history" className="rounded-lg px-1 text-sm font-medium text-muted-foreground outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring">
                      Ver todo o histórico
                    </Elo>
                  )}
                </header>
                {lista(daTela.slice(0, RECENTES))}
              </section>
            )}
          </Oficina>
        ) : rota === "/" ? (
          <Inicio
            pendentes={pendentes}
            arrastando={arrastando}
            escolher={() => seletor.current?.click()}
            limpar={() => setPendentes([])}
          />
        ) : rota === "/history" ? (
          <>
            <h1 className="px-1 pt-3 text-3xl font-semibold tracking-[-0.035em] sm:text-4xl">Histórico</h1>
            {progresso}
            {lotes.length ? lista(lotes) : (
              <Vazio texto="O que você desenrolar aparece aqui, até você apagar." />
            )}
          </>
        ) : (
          <Vazio texto="Esta página não existe." />
        )}
      </main>

      {vendo && <Visor tarefa={vendo} fechar={() => setVendo(null)} />}

      <GlassDialog alert open={confirmar} onOpenChange={setConfirmar}>
        <GlassDialogContent>
          <GlassDialogTitle>Apagar do histórico?</GlassDialogTitle>
          <GlassDialogDescription>
            Some do Desenrola: {alvo}, com o resultado. O arquivo na sua pasta de origem não é tocado.
          </GlassDialogDescription>
          <GlassDialogFooter>
            <GlassDialogClose>Cancelar</GlassDialogClose>
            <GlassDialogClose variant="destructive" onClick={() => tentar(() => apagarLote(apagando!.lote))}>
              Apagar
            </GlassDialogClose>
          </GlassDialogFooter>
        </GlassDialogContent>
      </GlassDialog>

      <GlassToaster aria-label="Avisos" labels={{ less: "Mostrar menos", clear: "Limpar" }} />
    </div>
  );
}

function Aba({ atual, className, ...resto }: ComponentProps<typeof Elo> & { atual: boolean }) {
  return (
    <Elo
      {...resto}
      aria-current={atual ? "page" : undefined}
      className={cn(
        "flex h-10 items-center gap-2 rounded-full px-3.5 text-[0.95rem] font-medium text-muted-foreground transition-colors outline-none hover:text-foreground focus-visible:ring-3 focus-visible:ring-ring aria-[current=page]:text-foreground",
        className,
      )}
    />
  );
}

function Vazio({ texto }: { texto: string }) {
  return (
    <div className="grid justify-items-center gap-4 rounded-[28px] bg-card px-6 py-20 text-center">
      <p className="text-muted-foreground">{texto}</p>
      <Elo href="/" className={cn(buttonVariants({ variant: "secondary" }), "h-10 rounded-full px-4")}>Escolher uma ferramenta</Elo>
    </div>
  );
}

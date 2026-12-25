import {
  AudioLines, Download, Eye, FileText, Film, FolderArchive, ImageIcon, Play, SquareSplitHorizontal, TextQuote, Trash2,
} from "lucide-react";
import { type ComponentProps, type ReactElement, useState } from "react";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Item, ItemActions, ItemContent, ItemDescription, ItemMedia, ItemTitle,
} from "@/components/ui/item";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { relogio, type Tarefa, tamanho } from "@/lib/api";
import { comparavel, sobrepoe, tipoDaTarefa } from "@/lib/receitas";
import { cn } from "@/lib/utils";
import { Fita } from "./Fita";

type Acoes = { ver: (t: Tarefa) => void; cancelar: (t: Tarefa) => void; apagar: (lote: string, itens: Tarefa[]) => void };

const ICONE = { imagem: ImageIcon, video: Film, audio: AudioLines, pdf: FileText, documento: FileText };

/** Como abrir o resultado aqui mesmo, ou null quando só dá para baixar (ZIP, Word). */
function visao(t: Tarefa) {
  if (sobrepoe(t)) return { texto: "Comparar antes e depois", Icone: SquareSplitHorizontal };
  if (t.ferramenta === "transcrever") return { texto: "Ler a transcrição", Icone: TextQuote };
  if (t.ferramenta === "video") return { texto: "Assistir", Icone: Play };
  if (t.ferramenta === "audio") return { texto: "Ouvir", Icone: Play };
  return /\.(gif|pdf|jpg|png|webp)$/.test(t.saida_nome ?? "") ? { texto: "Ver", Icone: Eye } : null;
}

export function Lote({ lote, itens, ...acoes }: { lote: string; itens: Tarefa[] } & Acoes) {
  const apagar = (
    <Dica texto="Apagar">
      <Button
        size="icon"
        variant="ghost"
        className="rounded-full text-muted-foreground"
        aria-label={itens.length === 1 ? `Apagar ${itens[0].nome}` : "Apagar este lote"}
        onClick={() => acoes.apagar(lote, itens)}
      >
        <Trash2 />
      </Button>
    </Dica>
  );

  if (itens.length === 1) {
    return (
      <li className="rounded-[22px] bg-card p-1.5">
        <Linha t={itens[0]} {...acoes}>{apagar}</Linha>
      </li>
    );
  }

  const prontas = itens.filter((t) => t.estado === "pronta");
  const antes = prontas.reduce((s, t) => s + t.tamanho, 0);
  const depois = prontas.reduce((s, t) => s + t.saida_tamanho!, 0);
  return (
    <li className="rounded-[22px] bg-card p-1.5">
      <header className="flex flex-wrap items-center gap-x-3 gap-y-2 py-2 pr-3 pl-4">
        <h3 className="font-semibold">
          {prontas.length < itens.length ? `${prontas.length} de ${itens.length} arquivos` : `${itens.length} arquivos`}
        </h3>
        {prontas.length > 0 && prontas.every(comparavel) && (
          <p className="text-sm text-muted-foreground tabular-nums">{tamanho(antes)} → {tamanho(depois)}</p>
        )}
        <div className="ml-auto flex items-center gap-1">
          {prontas.length > 1 && (
            <a href={`/api/lotes/${lote}/zip`} className={cn(buttonVariants({ variant: "secondary" }), "rounded-full")}>
              <FolderArchive data-icon="inline-start" />
              Baixar todos
            </a>
          )}
          {apagar}
        </div>
      </header>
      {[...itens].reverse().map((t) => <Linha key={t.id} t={t} {...acoes} />)}
    </li>
  );
}

function Linha({ t, ver, cancelar, children }: { t: Tarefa; children?: ReactElement } & Acoes) {
  const [semPrevia, setSemPrevia] = useState(false);
  const pronta = t.estado === "pronta";
  const ativa = t.estado === "fila" || t.estado === "rodando";
  const Icone = ICONE[tipoDaTarefa(t)];
  const olhar = visao(t);
  const { de, para, duracao, paginas, nota } = t.info ?? {};
  const detalhes = [
    !pronta ? tamanho(t.tamanho)
      : comparavel(t) ? `${tamanho(t.tamanho)} → ${tamanho(t.saida_tamanho!)}` : tamanho(t.saida_tamanho!),
    para && de?.join() !== para.join() && `${para.join(" × ")} px`,
    duracao && relogio(duracao),
    paginas && `${paginas} ${paginas === 1 ? "página" : "páginas"}`,
    t.estado === "cancelada" && "cancelado",
  ].filter(Boolean);

  return (
    <Item className="flex-wrap gap-x-4 rounded-2xl border-0 p-2.5 md:flex-nowrap">
      <ItemMedia className="size-14 self-center overflow-hidden rounded-xl bg-muted text-muted-foreground !translate-y-0">
        {pronta && !semPrevia ? (
          <img src={`/api/tarefas/${t.id}/previa`} alt="" loading="lazy" className={cn("size-full object-cover", /^(pdf|documento)/.test(t.ferramenta) && "rounded-[inherit] border object-top", t.ferramenta === "fundo" && "object-contain")} onError={() => setSemPrevia(true)} />
        ) : (
          <Icone className="size-5" strokeWidth={1.75} />
        )}
      </ItemMedia>
      <ItemContent className="min-w-0 gap-0.5">
        <ItemTitle className="block max-w-full truncate text-[0.95rem]" title={t.saida_nome ?? t.nome}>{t.saida_nome ?? t.nome}</ItemTitle>
        <ItemDescription className="tabular-nums">{detalhes.join("  ·  ")}</ItemDescription>
        {nota && <ItemDescription>{nota}</ItemDescription>}
        {t.estado === "erro" && <ItemDescription className="text-destructive">{t.erro}</ItemDescription>}
      </ItemContent>
      {(ativa || pronta) && <div className="order-last w-full md:order-none md:w-64 md:shrink-0"><Fita t={t} /></div>}
      <ItemActions className="shrink-0 justify-end gap-1 md:min-w-44">
        {ativa && <Button variant="ghost" className="rounded-full" onClick={() => cancelar(t)}>Cancelar</Button>}
        {pronta && (
          <>
            {olhar && (
              <Dica texto={olhar.texto}>
                <Button size="icon" variant="ghost" className="rounded-full" aria-label={`${olhar.texto}: ${t.saida_nome}`} onClick={() => ver(t)}>
                  <olhar.Icone />
                </Button>
              </Dica>
            )}
            <a
              href={`/api/tarefas/${t.id}/resultado?baixar=true`}
              aria-label={`Baixar ${t.saida_nome}`}
              className={cn(buttonVariants({ variant: "secondary" }), "rounded-full")}
            >
              <Download data-icon="inline-start" />
              Baixar
            </a>
          </>
        )}
        {children}
      </ItemActions>
    </Item>
  );
}

function Dica({ texto, children }: { texto: string; children: ComponentProps<typeof TooltipTrigger>["render"] }) {
  return (
    <Tooltip>
      <TooltipTrigger render={children} />
      <TooltipContent>{texto}</TooltipContent>
    </Tooltip>
  );
}

import { AudioLines, FileText, Film, ImageIcon, X } from "lucide-react";
import { type ComponentProps, useEffect, useId, useState } from "react";
import { Switch } from "@/components/liquid-glass/controls/Switch";
import { GlassButton } from "@/components/liquid-glass/glass-button";
import { GlassTabs } from "@/components/liquid-glass/glass-tabs";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { type IdFerramenta, lerRelogio, type Opcoes, type Pagina, tamanho, type Tipo } from "@/lib/api";
import { ACOES, type Campo, COR, NOMES, opcoesSalvas, RECEITAS, type Valor } from "@/lib/receitas";
import { ARRASTAVEL, useOrdem } from "@/lib/useOrdem";
import { useUrl } from "@/lib/useUrl";
import { cn } from "@/lib/utils";
import { Corte } from "./Corte";
import { Capa, Paginas } from "./Paginas";

export type Pendente = { chave: string; arquivo: File; tipo: Tipo; erro?: string };

const ICONE = { imagem: ImageIcon, video: Film, audio: AudioLines, pdf: FileText, documento: FileText };

export function Preparar(p: {
  tipo: Tipo;
  itens: Pendente[];
  ocupado: boolean;
  tirar: (chaves: string[]) => void;
  ordenar: (itens: Pendente[]) => void;
  processar: (f: IdFerramenta, opcoes: Opcoes, itens: Pendente[]) => void;
}) {
  const [ferramenta, setFerramenta] = useState<IdFerramenta>(ACOES[p.tipo][0].value);
  const [todas, setTodas] = useState<Partial<Record<IdFerramenta, Opcoes>>>({});
  const [paginas, setPaginas] = useState<Pagina[] | null>(null);
  const [senha, setSenha] = useState("");
  const [corte, setCorte] = useState({ inicio: "", fim: "" });
  const receita = RECEITAS[ferramenta];
  const opcoes = todas[ferramenta] ?? opcoesSalvas(ferramenta);
  const unico = p.itens.length === 1 ? p.itens[0] : null;
  const temCorte = receita.corte && unico;

  const ordem = useOrdem(p.itens, p.ordenar);

  useEffect(() => {
    setCorte({ inicio: "", fim: "" });
    setPaginas(null);
  }, [unico?.chave]);

  const inicio = temCorte ? lerRelogio(corte.inicio) : null;
  const fim = temCorte ? lerRelogio(corte.fim) : null;
  const erroCorte =
    Number.isNaN(inicio) || Number.isNaN(fim)
      ? "Use minutos e segundos, como 1:23."
      : fim !== null && fim <= (inicio ?? 0)
        ? "O fim precisa vir depois do início."
        : undefined;

  function mudar(chave: string, valor: Valor) {
    const novas = { ...opcoes, [chave]: valor };
    if (novas.fundo === "transparente" && novas.formato === "jpg") novas.formato = "png"; // JPG não tem transparência
    setTodas({ ...todas, [ferramenta]: novas });
    localStorage.setItem(`desenrola.${ferramenta}`, JSON.stringify(novas));
  }

  // O que falta para poder começar, dito perto do botão.
  const falta =
    receita.unico && !unico
      ? "Deixe só um PDF para organizar as páginas."
      : ferramenta === "pdf_organizar" && !paginas
        ? "Mude alguma página para continuar."
        : ferramenta === "pdf_juntar" && p.tipo === "pdf" && unico
          ? "Adicione outro PDF para juntar."
          : ferramenta === "pdf_senha" && !senha
            ? "Digite a senha."
            : undefined;

  function processar() {
    const extras: Opcoes = {};
    if (temCorte) Object.assign(extras, { inicio, fim });
    if (ferramenta === "pdf_organizar") extras.paginas = paginas;
    if (ferramenta === "pdf_senha") extras.senha = senha;
    p.processar(ferramenta, { ...opcoes, ...extras }, p.itens);
  }

  const [um, varios] = NOMES[p.tipo];
  const total = p.itens.reduce((s, i) => s + i.arquivo.size, 0);

  return (
    <section
      aria-label={`Preparar ${varios}`}
      className="grid grid-cols-[minmax(0,1fr)] rounded-[28px] bg-card lg:grid-cols-[minmax(0,1fr)_25rem]"
    >
      <div className="flex min-w-0 flex-col gap-4 p-5 sm:p-7 lg:sticky lg:top-0 lg:self-start">
        <header className="flex items-center gap-3">
          <span className="size-3 rounded-full" style={{ background: COR[p.tipo] }} />
          <h2 className="min-w-0 truncate text-lg font-semibold tracking-tight">
            {unico ? unico.arquivo.name : `${p.itens.length} ${varios}`}
          </h2>
          <span className="shrink-0 text-sm text-muted-foreground tabular-nums">{tamanho(total)}</span>
          <Button variant="ghost" size="sm" className="ml-auto text-muted-foreground" onClick={() => p.tirar(p.itens.map((i) => i.chave))}>
            {unico ? "Tirar" : "Tirar todos"}
          </Button>
        </header>
        {unico?.erro && <p className="text-sm text-destructive">{unico.erro}</p>}
        {unico && p.tipo === "pdf" ? (
          <Paginas
            key={unico.chave}
            arquivo={unico.arquivo}
            paginas={paginas}
            mudar={ferramenta === "pdf_organizar" ? setPaginas : undefined}
          />
        ) : unico && p.tipo === "documento" ? (
          <p className="grid place-items-center rounded-2xl bg-muted py-20 text-muted-foreground">
            <FileText className="size-10" strokeWidth={1.25} />
          </p>
        ) : unico && p.tipo !== "imagem" ? (
          <Corte key={unico.chave} arquivo={unico.arquivo} tipo={p.tipo} cortar={!!temCorte} valor={corte} mudar={setCorte} erro={erroCorte} />
        ) : unico ? (
          <Imagem arquivo={unico.arquivo} className="max-h-[30rem] w-full rounded-2xl object-contain" />
        ) : (
          <ul className="grid max-h-[32rem] grid-cols-[repeat(auto-fill,minmax(8.5rem,1fr))] gap-3 overflow-y-auto p-1">
            {p.itens.map((i, n) => (
              <Ficha
                key={i.chave}
                item={i}
                posicao={receita.junta ? n + 1 : undefined}
                arrastar={receita.junta ? { ...ordem(n), tabIndex: 0 } : undefined}
                tirar={() => p.tirar([i.chave])}
              />
            ))}
          </ul>
        )}
      </div>

      <div className="flex flex-col gap-6 border-t p-5 sm:p-7 lg:border-t-0 lg:border-l">
        {ACOES[p.tipo].length > 5 && (
          <div role="group" aria-label="O que fazer" className="grid grid-cols-2 gap-2">
            {ACOES[p.tipo].map(({ value, label, icone: Icone }) => (
              <button
                key={value}
                type="button"
                aria-pressed={value === ferramenta}
                onClick={() => setFerramenta(value)}
                className="flex items-center gap-2.5 rounded-xl bg-muted px-3 py-2.5 text-left text-sm leading-tight font-medium transition-colors outline-none hover:bg-accent focus-visible:ring-3 focus-visible:ring-ring aria-pressed:bg-primary aria-pressed:text-primary-foreground"
              >
                <Icone className="size-4.5 shrink-0" strokeWidth={1.75} />
                {label}
              </button>
            ))}
          </div>
        )}
        {ACOES[p.tipo].length > 1 && ACOES[p.tipo].length <= 5 && (
          <GlassTabs
            aria-label="O que fazer"
            size="lg"
            className="self-start"
            value={ferramenta}
            onValueChange={(v: string) => setFerramenta(v as IdFerramenta)}
            options={ACOES[p.tipo].map(({ value, label }) => ({ value, label }))}
          />
        )}
        {receita.campos
          // O tamanho da página só interessa quando há imagens entrando.
          .filter((c) => (c.mostrar?.(opcoes) ?? true) && !(c.chave === "pagina" && p.tipo === "pdf"))
          .map((c) => (
          <Grupo key={`${ferramenta}.${c.chave}`} campo={c} opcoes={opcoes} mudar={(v) => mudar(c.chave, v)} />
        ))}
        {ferramenta === "pdf_senha" && (
          <label className="grid gap-2 text-sm font-semibold">
            {opcoes.acao === "remover" ? "Senha atual" : "Nova senha"}
            {/* Visível de propósito: errar a senha nova sem ver trancaria o arquivo para sempre. */}
            <Input
              value={senha}
              maxLength={127}
              autoComplete="off"
              spellCheck={false}
              className="h-11 rounded-xl px-3.5 font-normal"
              onChange={(e) => setSenha(e.target.value)}
            />
          </label>
        )}
        {receita.texto && !(ferramenta === "pdf_juntar" && unico) && (
          <p className="text-sm text-pretty text-muted-foreground">{receita.texto}</p>
        )}
        {receita.chave && (
          <Switch
            key={receita.chave.id}
            color="#2f6bff"
            label={receita.chave.rotulo}
            description={receita.chave.detalhe}
            checked={!!opcoes[receita.chave.id]}
            onChange={(v: boolean) => mudar(receita.chave!.id, v)}
          />
        )}
        <div className="sticky bottom-0 z-10 -mx-5 mt-auto -mb-5 rounded-b-[28px] bg-card px-5 pt-3 pb-5 sm:-mx-7 sm:-mb-7 sm:px-7 sm:pb-6 lg:rounded-bl-none">
          {falta && <p className="mb-2.5 text-center text-sm text-muted-foreground">{falta}</p>}
          <GlassButton
            size="lg"
            material="tinted"
            className="w-full bg-primary text-primary-foreground"
            disabled={p.ocupado || !!erroCorte || !!falta}
            onClick={processar}
          >
            {`Desenrolar ${p.itens.length} ${p.itens.length === 1 ? um : varios}`}
          </GlassButton>
        </div>
      </div>
    </section>
  );
}

function Grupo({ campo, opcoes, mudar }: { campo: Campo; opcoes: Opcoes; mudar: (v: Valor) => void }) {
  const id = useId();
  const atual = campo.itens.findIndex(([v]) => v === opcoes[campo.chave]);
  const dica = campo.dica?.(opcoes) ?? campo.itens[atual]?.[2];
  return (
    <div>
      <h3 id={id} className="mb-2 text-sm font-semibold">{campo.titulo}</h3>
      <ToggleGroup
        aria-labelledby={id}
        spacing={1.5}
        className="w-full flex-wrap"
        value={[String(atual)]}
        // Clicar na opção já marcada a desmarcaria; aqui sempre há uma escolhida.
        onValueChange={(v) => v.length && mudar(campo.itens[Number(v[0])][0])}
      >
        {campo.itens.map(([, rotulo], i) => (
          <ToggleGroupItem
            key={rotulo}
            value={String(i)}
            className="h-9 rounded-full bg-muted px-3.5 font-medium hover:bg-accent aria-pressed:bg-primary aria-pressed:text-primary-foreground"
          >
            {rotulo}
          </ToggleGroupItem>
        ))}
      </ToggleGroup>
      {dica && <p className="mt-2 text-sm text-pretty text-muted-foreground">{dica}</p>}
    </div>
  );
}

function Imagem({ arquivo, className }: { arquivo: File; className: string }) {
  const url = useUrl(arquivo);
  const [falhou, setFalhou] = useState(false);
  if (falhou) {
    return (
      <span className={cn("grid place-items-center bg-muted text-muted-foreground", className, "min-h-28")}>
        <ImageIcon className="size-7" strokeWidth={1.5} />
      </span>
    );
  }
  return <img src={url} alt="" draggable={false} decoding="async" loading="lazy" onError={() => setFalhou(true)} className={className} />;
}

function Ficha({ item, posicao, arrastar, tirar }: {
  item: Pendente; posicao?: number; arrastar?: ComponentProps<"li">; tirar: () => void;
}) {
  const Icone = ICONE[item.tipo];
  return (
    <li {...arrastar} className={cn("group relative min-w-0", arrastar && ARRASTAVEL)}>
      {posicao && (
        <span className="absolute top-2 left-2 z-1 grid h-6 min-w-6 place-items-center rounded-full bg-primary px-1.5 text-xs font-semibold text-primary-foreground tabular-nums">
          {posicao}
        </span>
      )}
      {item.tipo === "pdf" ? (
        <Capa arquivo={item.arquivo} />
      ) : item.tipo === "imagem" ? (
        <Imagem arquivo={item.arquivo} className="aspect-square w-full rounded-2xl bg-muted object-cover" />
      ) : (
        <span className="grid aspect-square place-items-center rounded-2xl bg-muted text-muted-foreground">
          <Icone className="size-8" strokeWidth={1.5} />
        </span>
      )}
      <p className="mt-1.5 truncate text-sm font-medium" title={item.arquivo.name}>{item.arquivo.name}</p>
      <p className={cn("text-xs", item.erro ? "text-destructive" : "text-muted-foreground")}>
        {item.erro ?? tamanho(item.arquivo.size)}
      </p>
      <Button
        size="icon-sm"
        variant="secondary"
        aria-label={`Tirar ${item.arquivo.name}`}
        className="absolute top-2 right-2 rounded-full bg-card opacity-0 shadow-sm group-hover:opacity-100 focus-visible:opacity-100 pointer-coarse:opacity-100"
        onClick={tirar}
      >
        <X />
      </Button>
    </li>
  );
}

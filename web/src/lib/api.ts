export type Tipo = "imagem" | "video" | "audio" | "pdf" | "documento";
export type IdFerramenta =
  | "imagem" | "video" | "audio" | "gif" | "transcrever" | "fundo" | "documento"
  | `pdf_${"comprimir" | "juntar" | "organizar" | "dividir" | "imagens" | "word" | "ocr" | "senha"}`;
export type Pagina = { n: number; giro: 0 | 90 | 180 | 270 };
export type Opcoes = Record<string, string | number | boolean | null | Pagina[]>;

export type Tarefa = {
  id: string;
  lote: string;
  ferramenta: IdFerramenta;
  opcoes: Opcoes;
  nome: string;
  tamanho: number;
  estado: "fila" | "rodando" | "pronta" | "erro" | "cancelada";
  erro: string | null;
  saida_nome: string | null;
  saida_tamanho: number | null;
  info: {
    de: [number, number] | null;
    para: [number, number] | null;
    formato: string;
    duracao?: number | null;
    paginas?: number;
    nota: string | null;
  } | null;
  progresso: number | null;
  restante: number | null;
  criada: number;
};

export type Ferramenta = { id: IdFerramenta; nome: string; extensoes: string[] };

const SEM_RESPOSTA = "O Desenrola não respondeu. Veja se a janela dele continua aberta.";

function detalhe(texto: string, status: number): string {
  try {
    const { detail } = JSON.parse(texto);
    if (typeof detail === "string") return detail;
  } catch {
    // resposta sem JSON: usa a mensagem genérica
  }
  return `Erro ${status}`;
}

async function pedir<T>(url: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(url, init);
  } catch {
    throw new Error(SEM_RESPOSTA);
  }
  const texto = await r.text();
  if (!r.ok) throw new Error(detalhe(texto, r.status));
  return JSON.parse(texto);
}

export const listarFerramentas = () => pedir<Ferramenta[]>("/api/tools");
export type Modelo = {
  estado: "falta" | "baixando" | "conferindo" | "preparando" | "pronto";
  tamanho: number;
  baixado: number;
  erro: string | null;
};
export const listarModelos = () => pedir<Record<string, Modelo>>("/api/models");
export const baixarModelo = (id: string) => pedir<Record<string, Modelo>>(`/api/models/${id}/download`, { method: "POST" });
export const pararModelo = (id: string) => pedir<Record<string, Modelo>>(`/api/models/${id}/cancel`, { method: "POST" });
export const listarTarefas = () => pedir<Tarefa[]>("/api/tasks");
export const apagarLote = (lote: string) => pedir(`/api/batches/${lote}`, { method: "DELETE" });
export const cancelar = (id: string) => pedir(`/api/tasks/${id}/cancel`, { method: "POST" });

/** XHR em vez de fetch: é o que informa o progresso do envio, útil em vídeos grandes. */
function mandar(url: string, arquivo: File, enviados: (bytes: number) => void): Promise<void> {
  return new Promise((ok, falha) => {
    const x = new XMLHttpRequest();
    x.open("PUT", url);
    x.upload.onprogress = (e) => enviados(e.loaded);
    x.onload = () => (x.status < 300 ? ok() : falha(new Error(detalhe(x.responseText, x.status))));
    x.onerror = () => falha(new Error(SEM_RESPOSTA));
    x.send(arquivo);
  });
}

/** Manda os arquivos de uma tarefa e a inicia. Vários arquivos só quando a ferramenta os junta. */
export async function enviar(
  arquivos: File[], ferramenta: IdFerramenta, lote: string, opcoes: Opcoes, enviados: (bytes: number) => void,
): Promise<void> {
  const envio = `/api/uploads/${crypto.randomUUID()}`;
  try {
    let antes = 0;
    for (const [i, arquivo] of arquivos.entries()) {
      await mandar(`${envio}/${i}?${new URLSearchParams({ name: arquivo.name })}`, arquivo, (n) =>
        enviados(antes + Math.min(n, arquivo.size)),
      );
      antes += arquivo.size;
    }
    await pedir(`${envio}/start`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ferramenta, lote, opcoes }),
    });
  } catch (e) {
    fetch(envio, { method: "DELETE" }).catch(() => {});
    throw e;
  }
}

export function tamanho(bytes: number): string {
  if (bytes < 1000) return `${bytes} B`;
  const [valor, unidade] = bytes < 1e6 ? [bytes / 1e3, "KB"] : bytes < 1e9 ? [bytes / 1e6, "MB"] : [bytes / 1e9, "GB"];
  return `${valor.toLocaleString("pt-BR", { maximumFractionDigits: valor < 10 ? 1 : 0 })} ${unidade}`;
}

export function relogio(segundos: number, decimos = false): string {
  const total = decimos ? Math.round(segundos * 10) / 10 : Math.round(segundos);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = (total % 60).toFixed(decimos ? 1 : 0).padStart(decimos ? 4 : 2, "0").replace(".", ",");
  return h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

/** Aceita "83", "1:23", "1:23,5" e "1:02:03". Devolve null se vazio e NaN se inválido. */
export function lerRelogio(texto: string): number | null {
  const t = texto.trim().replace(",", ".");
  if (!t) return null;
  if (!/^(\d+:){0,2}\d+(\.\d+)?$/.test(t)) return NaN;
  return t.split(":").reduce((soma, parte) => soma * 60 + Number(parte), 0);
}

export const mensagem = (e: unknown) => (e instanceof Error ? e.message : String(e));

export type Frase = { de: number; ate: number; texto: string };
export type Transcricao = { idioma: string; paragrafos: Frase[][] };
export const lerTranscricao = (id: string) => pedir(`/api/tasks/${id}/transcript`) as Promise<Transcricao>;

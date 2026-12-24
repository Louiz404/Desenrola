// O pdf.js carrega estes arquivos sob demanda: decodificadores de digitalizações, fontes e mapas de caracteres.
import { cpSync, rmSync } from "node:fs";

rmSync("public/pdfjs", { recursive: true, force: true });
for (const pasta of ["wasm", "cmaps", "standard_fonts"]) {
  cpSync(`node_modules/pdfjs-dist/${pasta}`, `public/pdfjs/${pasta}`, { recursive: true });
}

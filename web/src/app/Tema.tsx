import { Moon, Sun } from "lucide-react";
import { useState } from "react";
import { GlassButton } from "@/components/liquid-glass/glass-button";

export function Tema() {
  const [escuro, setEscuro] = useState(() => document.documentElement.classList.contains("dark"));

  function trocar() {
    const raiz = document.documentElement;
    raiz.classList.toggle("dark", !escuro);
    raiz.style.colorScheme = escuro ? "light" : "dark";
    localStorage.setItem("desenrola.tema", escuro ? "claro" : "escuro");
    setEscuro(!escuro);
  }

  return (
    <GlassButton
      className="w-10 !px-0"
      aria-label={escuro ? "Usar tema claro" : "Usar tema escuro"}
      icon={escuro ? <Sun /> : <Moon />}
      onClick={trocar}
    />
  );
}

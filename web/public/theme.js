// Antes da primeira pintura, para o tema escuro não piscar branco. Fica em arquivo porque a página não aceita script embutido.
(() => {
  const salvo = localStorage.getItem("desenrola.tema");
  const escuro = salvo ? salvo === "escuro" : matchMedia("(prefers-color-scheme: dark)").matches;
  document.documentElement.classList.toggle("dark", escuro);
  document.documentElement.style.colorScheme = escuro ? "dark" : "light";
})();

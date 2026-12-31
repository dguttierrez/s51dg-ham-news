/* System preference by default; a manual choice persists across all pages. */
(() => {
  const key = "s51dg-theme";
  const choices = [["auto", "Samodejno"], ["light", "Svetla"], ["dark", "Temna"]];
  let current = "auto";
  try {
    const saved = localStorage.getItem(key);
    if (choices.some(([value]) => value === saved)) current = saved;
  } catch (_) { /* Storage restrictions must not break navigation. */ }

  function apply(value) {
    current = value;
    if (value === "auto") document.documentElement.removeAttribute("data-theme");
    else document.documentElement.setAttribute("data-theme", value);
  }
  apply(current);

  document.addEventListener("DOMContentLoaded", () => {
    const nav = document.querySelector("header nav") || document.querySelector("main nav");
    if (!nav) return;
    const label = document.createElement("label");
    label.className = "theme-control";
    label.textContent = "Tema ";
    const select = document.createElement("select");
    select.setAttribute("aria-label", "Barvna tema");
    for (const [value, text] of choices) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = text;
      select.append(option);
    }
    select.value = current;
    select.addEventListener("change", () => {
      apply(select.value);
      try { localStorage.setItem(key, current); } catch (_) {}
    });
    label.append(select);
    nav.append(label);
  });
})();

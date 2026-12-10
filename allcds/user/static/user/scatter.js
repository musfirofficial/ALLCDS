const plot = document.querySelector(".scatter");
if (plot) {
  const tooltip = plot.querySelector("output");
  for (const dot of plot.querySelectorAll("svg a")) {
    const target = dot.getAttribute("href") || dot.getAttribute("xlink:href");
    if (!target?.startsWith("#cell")) continue;
    const row = document.getElementById(target.slice(1));
    if (!row) continue;
    const text = row.id + " · " + row.dataset.label + " · " + row.dataset.score;
    dot.setAttribute("aria-label", text);
    dot.setAttribute("tabindex", "0");
    function show() {
      tooltip.textContent = text;
      tooltip.hidden = false;
      const bounds = plot.getBoundingClientRect();
      const point = dot.getBoundingClientRect();
      const center = point.left - bounds.left + point.width / 2;
      tooltip.style.left = Math.max(0, Math.min(center - tooltip.offsetWidth / 2, bounds.width - tooltip.offsetWidth)) + "px";
      tooltip.style.top = Math.max(0, point.top - bounds.top - tooltip.offsetHeight - 4) + "px";
    }
    dot.addEventListener("pointerenter", show);
    dot.addEventListener("focus", show);
    dot.addEventListener("blur", () => { tooltip.hidden = true; });
    dot.addEventListener("pointerleave", () => { tooltip.hidden = true; });
  }
}

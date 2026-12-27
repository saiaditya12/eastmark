"use strict";
const sections = [...document.querySelectorAll("section")];
const tabs = [...document.querySelectorAll("nav button")];
function show(id) {
  sections.forEach(s => { s.hidden = s.id !== id; });
  tabs.forEach(t => t.setAttribute("aria-pressed", t.dataset.market === id));
}
tabs.forEach(t => t.onclick = () => show(t.dataset.market));
sections.forEach(section => {
  const body = section.querySelector(".rankings tbody");
  const cards = section.querySelectorAll("article");
  [...body.rows].forEach(r => {
    r.onclick = () => {
      [...body.rows].forEach(o => {
        o.classList.toggle("selected", o === r);
        o.querySelector("button").setAttribute("aria-pressed", o === r);
      });
      cards.forEach(c => c.hidden = c.dataset.stock !== r.dataset.key);
      const target = section.querySelector(".panels");
      if (target.getBoundingClientRect().bottom < 130) target.scrollIntoView({block: "start"});
    };
  });
  const sorts = section.querySelectorAll("[data-sort]");
  sorts.forEach(button => button.onclick = () => {
    const key = button.dataset.sort;
    const desc = button.parentElement.getAttribute("aria-sort") !== "descending";
    sorts.forEach(b => {
      b.parentElement.removeAttribute("aria-sort");
      b.querySelector("span").textContent = "↕";
    });
    button.parentElement.setAttribute("aria-sort", desc ? "descending" : "ascending");
    button.querySelector("span").textContent = desc ? "↓" : "↑";
    [...body.rows].sort((a, b) => {
      const diff = +a.dataset[key] - +b.dataset[key] ||
        (key === "move" ? +a.dataset.change - +b.dataset.change : +a.dataset.score - +b.dataset.score);
      return (desc ? -1 : 1) * diff;
    }).forEach((r, index) => {
      body.appendChild(r);
      r.cells[0].textContent = String(index+1).padStart(2,"0");
    });
  });
});
document.documentElement.classList.add("enhanced");
show("HKEX");

export function initCompare(root) {
  if (!root) return;
  const range = root.querySelector("[data-range]");
  const stock = root.querySelector("[data-stock]");
  const handle = root.querySelector("[data-handle]");
  if (!range || !stock) return;

  const marks = root.querySelectorAll("[data-spot-mark]");

  function paint() {
    const value = Number(range.value);
    stock.style.clipPath = `inset(0 ${100 - value}% 0 0)`;
    if (handle) handle.style.left = `${value}%`;
    range.setAttribute(
      "aria-valuetext",
      `${value} percent stock, ${100 - value} percent built`,
    );
    root.querySelectorAll("[data-view]").forEach((button) => {
      const pressed = (button.dataset.view === "stock" && value >= 98)
        || (button.dataset.view === "built" && value <= 2);
      button.setAttribute("aria-pressed", pressed ? "true" : "false");
    });
  }

  range.addEventListener("input", paint);
  root.querySelectorAll("[data-view]").forEach((button) => {
    button.addEventListener("click", () => {
      range.value = button.dataset.view === "stock" ? "100" : "0";
      paint();
    });
  });

  function show(id) {
    marks.forEach((mark) => {
      mark.hidden = mark.dataset.spotMark !== id;
    });
  }

  root.querySelectorAll("[data-spot]").forEach((button) => {
    const id = button.dataset.spot;
    button.addEventListener("mouseenter", () => show(id));
    button.addEventListener("focus", () => show(id));
    button.addEventListener("mouseleave", () => show(""));
    button.addEventListener("blur", () => {
      if (root.querySelector("[data-spot]:focus")) return;
      show("");
    });
  });

  paint();
}

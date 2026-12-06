const STEPS = [
  {
    column: 0,
    status: "Inbox",
    who: "Assigned to Scout",
    stamp: "",
    log: "The card is in the inbox, assigned to Scout. Nothing has moved.",
  },
  {
    column: 1,
    status: "Active",
    who: "Claimed by Scout",
    stamp: "",
    log: "Scout claims T-1042. One task at a time. The claim is a line in the task history.",
  },
  {
    column: 2,
    status: "Review",
    who: "Submitted by Scout",
    stamp: "",
    log: "Scout fills the report and submits. The card enters review with its checklist intact.",
  },
  {
    column: 2,
    status: "Review",
    who: "Submitted by Scout",
    stamp: "PASS",
    log: "Sentinel verifies T-1042 and records PASS. Sentinel did not do the work.",
  },
  {
    column: 3,
    status: "Done",
    who: "Accepted by Chief",
    stamp: "PASS",
    log: "Chief accepts T-1042. In the real company that move is a git commit.",
  },
];

export function initSim(root) {
  if (!root) return;
  const stage = root.querySelector("[data-stage]");
  const card = root.querySelector("[data-card]");
  const log = root.querySelector("[data-log]");
  const stepBtn = root.querySelector("[data-do='step']");
  const playBtn = root.querySelector("[data-do='play']");
  const resetBtn = root.querySelector("[data-do='reset']");
  if (!stage || !card || !log) return;

  let index = 0;
  let timer = 0;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function render() {
    const step = STEPS[index];
    stage.dataset.step = String(step.column);
    stage.dataset.index = String(index);
    card.querySelector("[data-status]").textContent = step.status;
    card.querySelector("[data-who]").textContent = step.who;
    const stamp = card.querySelector("[data-stamp]");
    stamp.hidden = !step.stamp;
    stamp.textContent = step.stamp;
    log.textContent = step.log;
    root.querySelectorAll("[data-col]").forEach((col) => {
      col.dataset.on = col.dataset.col === ["inbox", "active", "review", "done"][step.column] ? "true" : "false";
    });
    if (stepBtn) stepBtn.disabled = index >= STEPS.length - 1;
    if (playBtn) {
      playBtn.setAttribute("aria-pressed", timer ? "true" : "false");
      playBtn.textContent = timer ? "Pause" : "Play";
    }
  }

  function stop() {
    if (timer) window.clearInterval(timer);
    timer = 0;
  }

  function go(next) {
    index = Math.max(0, Math.min(STEPS.length - 1, next));
    if (index >= STEPS.length - 1) stop();
    render();
  }

  stepBtn?.addEventListener("click", () => go(index + 1));
  resetBtn?.addEventListener("click", () => {
    stop();
    go(0);
  });
  playBtn?.addEventListener("click", () => {
    if (timer) {
      stop();
      render();
      return;
    }
    if (index >= STEPS.length - 1) go(0);
    const tick = () => {
      if (index >= STEPS.length - 1) {
        stop();
        render();
        return;
      }
      go(index + 1);
    };
    tick();
    timer = window.setInterval(tick, reduced ? 1400 : 1600);
  });

  render();
}

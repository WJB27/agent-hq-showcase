/** Affiliate math from the published model. Money rounds half-up to the cent at the end. */

export const CLICK_RATE = 0.1;
export const BUILD_LIST_RATE = 0.08;
export const CASH_OPEX_YEAR1 = 8650;
export const LOADED_FTE = 176774;

export const BASE = {
  visitors: 1000,
  merchantCvr: 0.017,
  aov: 300,
  commission: 0.023859,
};

export const SCENARIOS = [
  row("conservative", 1, 60000, 0.05, 0.012, 175, 0.0190872, 36, 120.25, 0, 0, 0, 0, 0, 120.25, 3600, 88387, 91987, -91866.75, -3479.75),
  row("conservative", 2, 90000, 0.05, 0.012, 175, 0.0190872, 54, 180.37, 0, 0, 0, 0, 0, 180.37, 6350, 88387, 94737, -94556.63, -6169.63),
  row("conservative", 3, 135000, 0.05, 0.012, 175, 0.0190872, 81, 270.56, 675, 0, 0, 0, 0, 945.56, 10150, 132580.5, 142730.5, -141784.94, -9204.44),
  row("base", 1, 180000, 0.1, 0.017, 300, 0.023859, 306, 2190.26, 0, 0, 0, 0, 0, 2190.26, 8650, 176774, 185424, -183233.74, -6459.74),
  row("base", 2, 360000, 0.1, 0.017, 300, 0.023859, 612, 4380.51, 2880, 17640, 0, 0, 0, 24900.51, 21750, 265161, 286911, -262010.49, 3150.51),
  row("base", 3, 720000, 0.1, 0.017, 300, 0.023859, 1224, 8761.02, 10800, 70560, 36000, 25000, 0, 151121.02, 40650, 353548, 394198, -243076.98, 110471.02),
  row("aggressive", 1, 500000, 0.18, 0.025, 450, 0.02743785, 2250, 27780.82, 2500, 0, 0, 0, 0, 30280.82, 23450, 265161, 288611, -258330.18, 6830.82),
  row("aggressive", 2, 1500000, 0.18, 0.025, 450, 0.02743785, 6750, 83342.47, 30000, 296250, 120000, 25000, 25000, 579592.47, 51650, 530322, 581972, -2379.53, 527942.47),
  row("aggressive", 3, 3500000, 0.18, 0.025, 450, 0.02743785, 15750, 194465.76, 122500, 1382500, 560000, 75000, 75000, 2409465.76, 96600, 883870, 980470, 1428995.76, 2312865.76),
];

function row(scenario, year, visitors, click, cvr, aov, commission, orders, affiliate, sponsored, premium, leads, licensing, whiteLabel, revenue, cash, people, cost, margin, beforePeople) {
  return {
    scenario, year, visitors, click, cvr, aov, commission, orders, affiliate, sponsored, premium, leads, licensing, whiteLabel, revenue, cash, people, cost, margin, beforePeople,
  };
}

export function affiliate(visitors, merchantCvr, aov, commission, click = CLICK_RATE) {
  const orders = visitors * click * merchantCvr;
  const revenue = orders * aov * commission;
  const perThousand = 1000 * click * merchantCvr * aov * commission;
  const lists = 1000 * BUILD_LIST_RATE;
  return {
    orders,
    revenue,
    perThousand,
    perOrder: aov * commission,
    perList: perThousand / lists,
    lists,
  };
}

export function money(value) {
  const sign = value < 0 ? "−" : "";
  const cents = Math.round(Math.abs(value) * 100) / 100;
  return sign + cents.toLocaleString("en-US", {
    style: "currency",
    currency: "USD",
  });
}

function visits(value) {
  return Math.round(value).toLocaleString("en-US");
}

function ordersText(value) {
  const rounded = Math.round(value * 100) / 100;
  return rounded.toLocaleString("en-US", { maximumFractionDigits: 2 });
}

export function initEconomics(root) {
  if (!root) return;
  const visitors = root.querySelector("[data-visitors]");
  const cvr = root.querySelector("[data-cvr]");
  const aov = root.querySelector("[data-aov]");
  const commission = root.querySelector("[data-commission]");
  const chart = root.querySelector("[data-chart]");
  if (!visitors || !cvr || !aov || !commission) return;

  function read() {
    return affiliate(
      Number(visitors.value),
      Number(cvr.value) / 10000,
      Number(aov.value),
      Number(commission.value) / 1000000,
    );
  }

  function paint() {
    const cvrRate = Number(cvr.value) / 10000;
    const commissionRate = Number(commission.value) / 1000000;
    const aovValue = Number(aov.value);
    const per = affiliate(1000, cvrRate, aovValue, commissionRate);
    const result = affiliate(Number(visitors.value), cvrRate, aovValue, commissionRate);
    set(root, "unit-orders", ordersText(per.orders));
    set(root, "unit-revenue", money(per.perThousand));
    set(root, "unit-order", money(per.perOrder));
    set(root, "unit-list", money(per.perList));
    set(root, "orders", ordersText(result.orders));
    set(root, "revenue", money(result.revenue));
    set(root, "per1000", money(per.perThousand));
    set(root, "perorder", money(result.perOrder));
    const perVisit = CLICK_RATE * cvrRate * Number(aov.value) * commissionRate;
    set(root, "becash", perVisit > 0 ? visits(CASH_OPEX_YEAR1 / perVisit) : "—");
    set(root, "beloaded", perVisit > 0 ? visits((CASH_OPEX_YEAR1 + LOADED_FTE) / perVisit) : "—");
    const formula = root.querySelector("[data-formula]");
    if (formula) {
      formula.textContent = `${Number(visitors.value).toLocaleString("en-US")} visits × ${(CLICK_RATE * 100).toFixed(0)}% click-through × ${(cvrRate * 100).toFixed(2)}% conversion × ${money(Number(aov.value))} × ${(commissionRate * 100).toFixed(4)}% = ${money(result.revenue)}`;
    }
    root.querySelector("[data-visitors-out]").textContent = Number(visitors.value).toLocaleString("en-US");
    root.querySelector("[data-cvr-out]").textContent = `${(cvrRate * 100).toFixed(2)}%`;
    root.querySelector("[data-aov-out]").textContent = money(Number(aov.value));
    root.querySelector("[data-commission-out]").textContent = `${(commissionRate * 100).toFixed(4)}%`;
  }

  root.querySelectorAll("input[type=range]").forEach((input) => {
    input.addEventListener("input", paint);
  });
  root.querySelectorAll("[data-preset-traffic]").forEach((button) => {
    button.addEventListener("click", () => {
      visitors.value = button.dataset.presetTraffic;
      if (button.dataset.resetRates === "true") {
        cvr.value = "170";
        aov.value = "300";
        commission.value = "23859";
      }
      paint();
    });
  });

  let scenario = "base";
  root.querySelectorAll("[data-scenario]").forEach((button) => {
    button.addEventListener("click", () => {
      scenario = button.dataset.scenario;
      root.querySelectorAll("[data-scenario]").forEach((other) => {
        other.setAttribute("aria-pressed", other === button ? "true" : "false");
      });
      draw(chart, scenario);
    });
  });

  paint();
  draw(chart, scenario);
}

function set(root, name, value) {
  root.querySelectorAll(`[data-out="${name}"]`).forEach((node) => {
    node.textContent = value;
  });
}

function draw(svg, scenario) {
  if (!svg) return;
  const rows = SCENARIOS.filter((item) => item.scenario === scenario);
  const max = Math.max(...rows.flatMap((item) => [item.revenue, item.cost]));
  const width = 640;
  const height = 280;
  const pad = { l: 36, r: 12, t: 16, b: 36 };
  const innerW = width - pad.l - pad.r;
  const innerH = height - pad.t - pad.b;
  const groupW = innerW / rows.length;
  const barW = 18;
  const ns = "http://www.w3.org/2000/svg";
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.replaceChildren();
  const title = document.createElementNS(ns, "title");
  title.textContent = `${scenario} scenario, revenue and cost by year`;
  svg.append(title);
  rows.forEach((item, index) => {
    const cx = pad.l + groupW * index + groupW / 2;
    const revH = (item.revenue / max) * innerH;
    const costH = (item.cost / max) * innerH;
    svg.append(bar(ns, cx - barW - 4, pad.t + innerH - revH, barW, revH, "#e2b56a"));
    svg.append(bar(ns, cx + 4, pad.t + innerH - costH, barW, costH, "#8c4d3e"));
    const label = document.createElementNS(ns, "text");
    label.setAttribute("x", String(cx));
    label.setAttribute("y", String(height - 12));
    label.setAttribute("text-anchor", "middle");
    label.setAttribute("fill", "#cbbfae");
    label.setAttribute("font-size", "13");
    label.setAttribute("font-family", "JetBrains Mono, ui-monospace, monospace");
    label.textContent = `Year ${item.year}`;
    svg.append(label);
  });
  const caption = svg.parentElement?.querySelector("[data-chart-caption]");
  const year3 = rows.find((item) => item.year === 3);
  if (caption && year3) {
    caption.textContent = `${labelScenario(scenario)}, year 3: revenue ${money(year3.revenue)}, cost ${money(year3.cost)}, margin ${money(year3.margin)}. Axis scaled to this scenario's largest bar (${money(max)}).`;
  }
}

function bar(ns, x, y, w, h, fill) {
  const rect = document.createElementNS(ns, "rect");
  rect.setAttribute("x", x.toFixed(1));
  rect.setAttribute("y", y.toFixed(1));
  rect.setAttribute("width", String(w));
  rect.setAttribute("height", Math.max(h, 0).toFixed(1));
  rect.setAttribute("fill", fill);
  rect.setAttribute("rx", "2");
  return rect;
}

function labelScenario(name) {
  return name.charAt(0).toUpperCase() + name.slice(1);
}

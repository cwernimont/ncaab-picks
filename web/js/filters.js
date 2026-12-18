// Shared filter state + helpers for the history-style views.
import { h, segmented, daysBetween } from "./util.js";

export const RANGES = [["7", "7 days"], ["30", "30 days"], ["season", "Season"], ["all", "All"]];

export function inRange(day, range, today) {
  if (range === "all") return true;
  if (range === "season") {
    const [y, m] = today.split("-").map(Number);
    const start = m >= 7 ? `${y}-07-01` : `${y - 1}-07-01`;
    return day >= start;
  }
  return daysBetween(day, today) < Number(range);
}

export function filterRow(state, rerender, { markets = true, results = false, search = false, statuses = false } = {}) {
  const set = (k) => (v) => { state[k] = v; rerender(); };
  const row = h("div", { class: "filters" }, segmented(RANGES, state.range, set("range")));
  if (markets) row.append(segmented([["all", "All markets"], ["spread", "Spread"], ["total", "Total"]], state.market, set("market")));
  if (results) row.append(segmented([["all", "All"], ["W", "Wins"], ["L", "Losses"], ["pending", "Pending"]], state.result, set("result")));
  if (statuses) row.append(segmented([["all", "All games"], ["final", "Final"], ["upcoming", "Upcoming"], ["lined", "Has line"]], state.status, set("status")));
  if (search) {
    const inp = h("input", { class: "input", type: "search", placeholder: "Search team…", value: state.q || "" });
    inp.addEventListener("input", () => { state.q = inp.value; clearTimeout(inp._t); inp._t = setTimeout(rerender, 150); });
    row.append(inp);
    if (state.q) setTimeout(() => { inp.focus(); inp.setSelectionRange(inp.value.length, inp.value.length); });
  }
  return row;
}

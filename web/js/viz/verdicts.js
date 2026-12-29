// Scoreboard: is the model making good picks? Every rule's verdict, how likely each is to pay, and how far the verdicts can be trusted.
import { h, fmt, shortDate } from "../util.js";
import { reveal } from "../motion.js";
import { info } from "../terms.js";
import { ruleHref, VERDICTS, verdictChip } from "../rules.js";

const LATE = new Set(["pregame", "close"]);
const share = (x) => (x < 0.01 ? "under 1" : x > 0.99 && x < 1 ? "over 99" : String(Math.round(x * 100)));
const some = (n, one, many = one + "s") => `${n || "no"} ${n === 1 ? one : many}`;

function odds(rows) {
  return reveal(h("div", { class: "od-list" }, rows.map(({ id, name, v }, i) => h("a", { href: ruleHref(id), class: "od", "aria-label": `${name}: ${share(v.chance)}% likely to pay, ${VERDICTS[v.verdict][0]}` },
    h("b", { text: name }), h("span", { class: "od-bar", "aria-hidden": "true" }, h("i", { class: "v-" + v.verdict, style: `width:${Math.max(1, v.chance * 100)}%;--i:${i}` })),
    h("span", { class: "num", text: `${share(v.chance)}%` }), h("small", { class: "muted", text: `${v.n.toLocaleString("en-US")} bets, ${v.live_n} of them live` })))));
}

export function verdictPanel(S) {
  const E = S.evaluator;
  if (!E) return null;
  const all = (S.rules || []).filter((r) => E.verdicts[r.id]).map((r) => ({ id: r.id, name: r.name || r.id, v: E.verdicts[r.id], late: LATE.has(r.entry) }));
  const of = (k) => all.filter((r) => r.v.verdict === k), keep = of("keep"), drop = of("drop"), late = all.filter((r) => r.late && r.v.verdict === "watch");
  const early = all.filter((r) => !r.late && ["keep", "watch"].includes(r.v.verdict)).sort((a, b) => b.v.chance - a.v.chance);
  const lead = [["card", "The card"], ["confident", "Higher confidence"]].map(([k, name]) => [name, E.verdicts[k]]).filter(([, v]) => v && v.n);
  const C = E.check.open, was = Object.entries(E.outcomes || {}).filter(([, x]) => x.n), T = E.tests?.groups;
  const proven = keep.some((r) => r.v.live_n >= 60); // before that a keep rests on past seasons
  const answer = E.slipping.length ? "Don't trust these right now" : keep.length ? `${some(keep.length, "rule")} worth keeping${proven ? "" : ", going by past seasons"}` : "No rule has earned a keep yet";
  return h("section", { class: "stage sharp-top", id: "verdicts" },
    h("div", { class: "stage-head" }, h("div", {},
      h("h2", {}, "Are the picks good?", info("Are the picks good?", `Every rule starts out assumed to be no better than an idea picked at random, which loses the book's cut. Its bets have to prove otherwise against the closing line. Keep means at least ${Math.round(E.keep * 100)}% likely to pay. Drop means its own bets say it loses. Past seasons count here, so a keep still has to hold up live.`)),
      h("p", { class: "answer", "data-tone": E.slipping.length ? "bad" : proven ? "good" : "even", text: answer }),
      h("p", { text: `${of("watch").length} on watch, ${drop.length} dropped, ${of("early").length} too early to judge.` })),
      h("div", { class: "vd-lead" }, lead.map(([name, v]) => h("div", {}, h("b", { text: name }), verdictChip(v), h("small", { class: "muted", text: `${share(v.chance)}% likely to pay. ${v.live_n ? `Only ${v.live_n} live` : "No live"} bet${v.live_n === 1 ? "" : "s"} yet` }))))),
    ...E.slipping.map((w) => h("p", { class: "note-bad", text: w })),
    early.length ? [h("h3", { class: "od-title", text: "How likely each rule is to pay" }), odds(early.slice(0, 6))] : null,
    late.length ? h("p", { class: "small muted", text: `${late.length} rules that bet in the last hour can only be judged on wins and losses, which takes thousands of bets. They stay on watch.` }) : null,
    h("div", { class: "vd-trust" }, h("h3", {}, "Can we trust these verdicts?", info("Checking the verdicts", `Several times a day the same test judges made-up rules whose true worth we set ourselves, so we can count its mistakes. A rule that exactly breaks even gets a keep about ${share(C.even)} times in 100. We also follow what bets did after each verdict, including bets the dropped rules would have made. If either goes wrong, it opens a task to fix it.`)),
      h("dl", { class: "facts" }, [[`${share(C.fooled)} in 100`, "bad rules it wrongly keeps"], [`${share(C.missed)} in 100`, "good rules it wrongly drops"], [String(C.needs ?? "—"), "bets it usually needs to spot a good one"]].map(([v, k]) => h("div", {}, h("dt", { text: k }), h("dd", { text: v })))),
      h("p", { class: "small muted", text: `Checked ${shortDate(E.date)} on made-up rules.${T?.drop ? ` It also judged ${E.tests.rules.toLocaleString("en-US")} random rules on last season alone: the ${T.drop.rules.toLocaleString("en-US")} it dropped went on to lose ${fmt.num(Math.abs(T.drop.worth) * 100, 1)}% a bet this season.` : ""} ${was.length ? `Since ${shortDate(E.since)}, bets after each verdict returned: ${was.map(([k, x]) => `${VERDICTS[k][0].toLowerCase()} ${fmt.signed(x.worth * 100, 1)}% (${x.n})`).join(", ")}.` : `What bets did after each verdict is counted from ${shortDate(E.since || E.date)}.`}` })));
}

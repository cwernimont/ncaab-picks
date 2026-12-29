"""Is a rule making good picks? One verdict for each: keep, watch or drop. Then: are the verdicts any good?
Owned by the Betting desk; the same file in both. Method and checks: lab/findings/2026-12-29-evaluator.md.

A rule's value is what its bets return on average after the book's cut, read from the closing line (`Paper.worth`), or from
real results for a rule that bets in the last hour or at the close itself. An average flatters a rule that was picked because it looked good, so
every one is pulled toward what an idea picked at random is worth (EVALUATOR `mean`, `spread`): the fewer and noisier
the bets, the harder the pull. That is the allowance for how many ideas we tried. Past seasons count, but a rule can
change from one season to the next (`drift`), so this season's own bets come to outweigh them.

    chance = how likely it is that the rule's true return is above zero
    keep:  chance >= EVALUATOR["keep"]
    drop:  chance <= EVALUATOR["drop"], and its own bets average below zero by "drop_z" standard errors
    watch: anything else
    early: under EVALUATOR["min"] bets, or under "alone" this season for a rule with no past seasons

Nothing here places a bet or promotes a rule. `check` tests the evaluator every day on made-up rules whose true return
we know; `outcomes` follows what happened after each past verdict, dropped rules included (shadow.py, the control group).
A new threshold is a new EVALUATOR "version", with the reason in its comment, never tuned on the bets it then grades.
"""
import csv
import json
import math
import random
from collections import defaultdict
from statistics import NormalDist

from quant import config as C

N = NormalDist()
RESULTS = ("pregame", "close")  # entries judged on results: the line has no time left to move
FIELDS = ["date", "version", "id", "n", "worth", "chance", "verdict"]


def noise(entry: str) -> float:
    """SD of one bet's return: against the closing line, or in real wins and losses for a rule too late to see the line move."""
    return 1.0 if entry in RESULTS else C.EVALUATOR["noise"]


def evidence(bets: list[tuple[str, float]], entry: str = "open") -> tuple[int, float, float] | None:
    """(bets, mean, its standard error) of [(day, return)]. Bets of one day move together, so whole days are the unit
    whenever that makes the error bigger."""
    n = len(bets)
    if not n:
        return None
    m = sum(x for _, x in bets) / n
    days = defaultdict(float)
    for d, x in bets:
        days[d] += x - m
    alone, by_day = (math.sqrt(sum(v * v for v in xs)) / n for xs in ([x - m for _, x in bets], days.values()))
    return n, m, max(alone, by_day, noise(entry) / math.sqrt(n))


def chance(past, live, prior: dict) -> tuple[float, float]:
    """(the rule's likely true return this season, the chance that it is above zero). `past` and `live` are `evidence`."""
    tau, drift = prior["spread"] ** 2, prior["drift"] ** 2
    m, v = prior["mean"], tau + drift
    if past:  # another season: it shares the rule's lasting part, not the season's own
        seen = tau + drift + past[2] ** 2
        m, v = m + tau / seen * (past[1] - m), v - tau * tau / seen
    if live:
        k = v / (v + live[2] ** 2)
        m, v = m + k * (live[1] - m), v * (1 - k)
    return m, N.cdf(m / math.sqrt(v))


def verdict(past, live, entry: str = "open") -> dict:
    """{verdict, chance, likely, n, live_n}. `entry`: a rule that bets the close is held to its own prior."""
    E = C.EVALUATOR
    n, now = (past[0] if past else 0) + (live[0] if live else 0), live[0] if live else 0
    m, p = chance(past, live, E["prior"]["close" if entry in RESULTS else "open"])
    seen = [e for e in (past, live) if e]
    w = sum(e[2] ** -2 for e in seen)
    own = sum(e[1] * e[2] ** -2 for e in seen) / math.sqrt(w) if seen else 0.0  # the bets alone, in standard errors from zero
    early = n < E["min"] or (not past and now < E["alone"])
    return {"verdict": "early" if early else "keep" if p >= E["keep"] else "drop" if p <= E["drop"] and own <= -E["drop_z"] else "watch",
            "chance": round(p, 3), "likely": round(m, 4), "n": n, "live_n": now}


def from_replay(q: dict | None, entry: str):
    """A rule's past seasons as `evidence`: the ones after it was found when they hold 100+ bets, else all of them."""
    if not q:
        return None
    since = q.get("holdout") or {}
    q = since if (since.get("n") or 0) >= 100 else q
    if entry in RESULTS:
        return (q["n"], q["roi"], 1 / math.sqrt(q["n"])) if q.get("n") and q.get("roi") is not None else None
    if q.get("worth_lo") is None or not q.get("clv_n"):
        return None
    return q["clv_n"], q["worth"], max((q["worth_hi"] - q["worth_lo"]) / 3.92, C.EVALUATOR["noise"] / math.sqrt(q["clv_n"]))


def returns(papers: list) -> list[tuple[str, float]]:
    """What each graded, on-time bet returned: against the close, or for real where the bet was the close."""
    out = []
    for p in papers:
        if p.late or p.result not in ("W", "L", "P") or (p.entry == "open" and p.open_line is not None and p.line != p.open_line):
            continue  # an "opener" bet at a number that had already moved says nothing about the opener
        x = p.profit if p.entry in RESULTS else p.worth
        if x is not None:
            out.append((p.date, x))
    return out


# --- checking the evaluator --------------------------------------------------------------------

def check(sims: int = 1500, bets: int = 400, step: int = 20, past: int = 0, entry: str = "open", seed: int = 1222) -> dict:
    """Made-up rules with a known true return, read every `step` bets as a real one is. How often is one with no edge ever
    called keep (`fooled`), and how often is a real one ever called drop (`missed`)? `past`: earlier bets it brings along.
    `entry`: a rule that bets the close is judged on real results, ten times noisier than the closing line."""
    E, rng = C.EVALUATOR, random.Random(seed)
    sd = noise(entry)

    def ever(true: float, what: str) -> tuple[float, float | None]:
        hits, first = 0, []
        for _ in range(sims):
            before = (past, rng.gauss(true, sd / math.sqrt(past)), sd / math.sqrt(past)) if past else None
            total = 0.0
            for n in range(step, bets + 1, step):
                total += rng.gauss(true * step, sd * math.sqrt(step))
                if verdict(before, (n, total / n, sd / math.sqrt(n)), entry)["verdict"] == what:
                    hits += 1
                    first.append(n)
                    break
        first.sort()
        return hits / sims, first[len(first) // 2] if first else None
    fooled, _ = ever(E["no_edge"], "keep")
    even, _ = ever(0.0, "keep")
    missed, _ = ever(E["real_edge"], "drop")
    found, needs = ever(E["real_edge"], "keep")
    return {"fooled": round(fooled, 4), "even": round(even, 4), "missed": round(missed, 4), "found": round(found, 4), "needs": needs, "bets": bets,
            "ok": fooled <= E["max_fooled"] and missed <= E["max_missed"]}


def outcomes(log: list[dict], papers: list) -> dict:
    """What bets returned after each verdict was given, until it changed: {verdict: {n, worth, lo, hi}}."""
    by_rule = defaultdict(list)
    for p in papers:
        by_rule[p.rule].append(p)
    spells = defaultdict(list)
    for row in sorted(log, key=lambda r: r["date"]):
        spells[row["id"]].append((row["date"], row["verdict"]))
    after = defaultdict(list)  # line-judged bets only: wins and losses would drown them
    for rule, seq in spells.items():
        for i, (start, v) in enumerate(seq):
            end = seq[i + 1][0] if i + 1 < len(seq) else "9999"
            after[v] += returns([p for p in by_rule.get(rule, []) if p.entry not in RESULTS and p.posted_at[:10] > start and p.posted_at[:10] <= end])
    out = {}
    for v in ("keep", "watch", "drop"):
        e = evidence(after[v])
        out[v] = {"n": 0, "worth": None, "lo": None, "hi": None} if not e else {
            "n": e[0], "worth": round(e[1], 4), "lo": round(e[1] - 1.96 * e[2], 4), "hi": round(e[1] + 1.96 * e[2], 4)}
    return out


def slipping(checked: dict, seen: dict) -> list[str]:
    """Reasons to stop trusting the verdicts, in words. Empty when all is well."""
    enough = lambda v: seen[v]["n"] >= C.EVALUATOR["alone"]  # noqa: E731
    out = []
    for kind, k in checked.items():
        if not k["ok"]:
            out.append(f"On made-up rules that bet the {kind} it calls {k['fooled']:.1%} of the worthless ones good and drops {k['missed']:.1%} of the good ones.")
    if enough("keep") and seen["keep"]["hi"] < 0:
        out.append(f"Rules it said to keep have lost since: {seen['keep']['worth']:+.1%} a bet over {seen['keep']['n']}.")
    if enough("drop") and seen["drop"]["lo"] > 0:
        out.append(f"Rules it said to drop have paid since: {seen['drop']['worth']:+.1%} a bet over {seen['drop']['n']}.")
    if enough("keep") and enough("drop") and seen["keep"]["hi"] < seen["drop"]["lo"]:
        out.append("Rules it said to drop have done better than rules it said to keep.")
    return out


# --- the dated log, and the report -------------------------------------------------------------

def load_log() -> list[dict]:
    if not C.EVALUATOR_LOG.exists():
        return []
    with C.EVALUATOR_LOG.open() as f:
        return list(csv.DictReader(f))


def add_to_log(log: list[dict], today: str, verdicts: dict[str, dict]) -> list[dict]:
    """A row for every rule whose verdict is new or has changed, or that a new version now judges."""
    last = {r["id"]: r for r in log}
    v = str(C.EVALUATOR["version"])
    return log + [{"date": today, "version": v, "id": i, "n": x["n"], "worth": x["likely"], "chance": x["chance"], "verdict": x["verdict"]}
                  for i, x in verdicts.items() if i not in last or last[i]["verdict"] != x["verdict"] or last[i]["version"] != v]


def save_log(log: list[dict]) -> None:
    with C.EVALUATOR_LOG.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(log)


def judge(rules: list, book: list, control: list, replay: dict) -> dict[str, dict]:
    """{rule id: verdict} for every rule, dropped ones too, then `card` and `confident` as one rule each."""
    from quant.betting import shadow
    by = defaultdict(list)
    for p in [*book, *control]:
        by[p.rule].append(p)
    extra = json.loads(C.EVALUATOR_PAST.read_text()) if C.EVALUATOR_PAST.exists() else {}
    past = lambda i, entry: from_replay(replay.get(i), entry) or (tuple(extra[i]) if i in extra else None)  # noqa: E731
    out = {r.id: verdict(past(r.id, r.entry), evidence(returns(by[r.id]), r.entry), r.entry) for r in rules}
    if C.CARD_RULES:
        old = [e for e in (past(i, "open") for i in C.CARD_RULES) if e]
        n = sum(e[0] for e in old)
        both = (n, sum(e[0] * e[1] for e in old) / n, math.sqrt(sum((e[0] * e[2]) ** 2 for e in old)) / n) if n else None
        out["card"] = verdict(both, evidence(returns(shadow.card(book))))
    out["confident"] = verdict(tuple(extra["confident"]) if "confident" in extra else None, evidence(returns([p for p in book if p.confident])))
    return out


def report(rules: list, book: list, control: list, replay: dict, log: list[dict]) -> dict:
    """What the Scoreboard shows, and the desk's alarm reads (`slipping`)."""
    verdicts, seen = judge(rules, book, control, replay), outcomes(log, [*book, *control])
    checked = {"open": check(), "close": check(sims=600, entry="close")}
    tests = json.loads(C.EVALUATOR_TESTS.read_text()) if C.EVALUATOR_TESTS.exists() else None
    return {"version": C.EVALUATOR["version"], "keep": C.EVALUATOR["keep"], "drop": C.EVALUATOR["drop"], "verdicts": verdicts, "check": checked,
            "outcomes": seen, "tests": tests, "slipping": slipping(checked, seen),
            "since": min((r["date"] for r in log), default=None)}


def update(today) -> list[str]:
    """The pipeline's one call, after the paper bets are graded: judge every rule, log what changed, check the verdicts. Returns what is wrong with them."""
    log, new, doc = build(today)
    if new:
        save_log(log)
    C.EVALUATOR_REPORT.write_text(json.dumps(doc, indent=1) + "\n")
    return doc["slipping"]


def current(today) -> dict:
    """The last full run's report; before there is one, the same worked out here and saved nowhere."""
    return json.loads(C.EVALUATOR_REPORT.read_text()) if C.EVALUATOR_REPORT.exists() else build(today)[2]


def build(today) -> tuple[list[dict], bool, dict]:
    from quant.betting import shadow
    book, control = shadow.load(), shadow.load(C.EVALUATOR_CONTROL)
    replay = json.loads(C.SHADOW_REPLAY.read_text()).get("rules") or {} if C.SHADOW_REPLAY.exists() else {}
    before = load_log()
    log = add_to_log(before, today.isoformat(), judge(shadow.RULES, book, control, replay))
    return log, len(log) > len(before), {"date": today.isoformat(), **report(shadow.RULES, book, control, replay, log)}

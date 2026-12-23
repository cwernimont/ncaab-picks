"""Turn the Model's view of a day into locked picks, and settle old ones. Owned by the Betting desk."""
from datetime import date, timedelta

from quant import config as C
from quant.betting import markets
from quant.betting.ledger import Pick
from quant.data.snapshots import now
from quant.model import Projection, calibrated, rules_view


def candidates(rec: dict, cal: dict) -> list[markets.Option]:
    lt = (rec.get("lines") or {}).get("latest")
    if not lt:
        return []
    p = calibrated(rec, cal)
    opts = []
    if lt.get("home_spread") is not None:
        opts += markets.spread_options(p, lt["home_spread"], lt.get("home_price"), lt.get("away_price"))
    if lt.get("total") is not None:
        opts += markets.total_options(p, lt["total"], lt.get("over_price"), lt.get("under_price"))
    return opts


def fair_line(p: Projection, market: str, side: str) -> float:
    if market == "total":
        return p.total
    return -p.margin if side == "home" else p.margin


def make_picks(snap: dict, ledger: list[Pick], at: str | None = None) -> list[Pick]:
    """Today's new real picks. Nothing while PICKS_PAUSED. With LIVE_RULES set, the listed shadow
    rules make the picks (`rule_picks`) and the EV picker (`select`) is not used."""
    if C.PICKS_PAUSED:
        return []
    snap = rules_view(snap)  # real picks read the projection the rules were tested on
    if C.LIVE_RULES:
        return rule_picks(snap, ledger, C.LIVE_RULES, at)
    return select(snap, ledger)


def rule_picks(snap: dict, ledger: list[Pick], rule_ids: list[str], at: str | None = None) -> list[Pick]:
    """Real picks from shadow rules, as the replay portfolio bets them (lab/studies/shadow_replay.py:
    portfolio): flat MAX_UNITS at the rule's entry line and DraftKings' price, one pick per game and
    market (the first rule in `rule_ids` that fires; rules on opposite sides skip the game-market),
    never a game-market already in the ledger, at most MAX_PLAYS_PER_DAY a day. model_line,
    raw_edge, prob and ev record the model's view of the bet; `rule` says which rule made it."""
    from quant.betting import shadow
    from quant.data import snapshots
    rules = [shadow.BY_ID[i] for i in rule_ids if i in shadow.BY_ID]
    at = at or snapshots.now()
    taken = {p.pick_id for p in ledger}
    room = C.MAX_PLAYS_PER_DAY - sum(p.date == snap["date"] for p in ledger)
    by = {}  # (game id, market) -> [(rule, rec, view, side)], rules in priority order
    for rec, rule, g, side, _ in shadow.fires(snap, rules, lambda rec, r: f"{rec['id']}-{r.market}" in taken, at=at):
        by.setdefault((rec["id"], rule.market), []).append((rule, rec, g, side))
    cal = snap.get("calibration") or {}
    new = []
    for (gid, market), hits in sorted(by.items(), key=lambda kv: (rules.index(kv[1][0][0]), kv[1][0][1]["tipoff"])):
        if len(new) >= room:
            break
        if len({side for *_, side in hits}) > 1:
            continue  # rules disagree: no bet
        rule, rec, g, side = hits[0]
        line = shadow.side_line(g["line"], market, side)
        price = shadow.side_price(g["line"], side) or C.DEFAULT_PRICE
        model_line, raw_edge, prob = line, 0.0, markets.implied(price)
        if rec.get("proj") and cal:
            p = calibrated(rec, cal)
            hs, tot = g["line"].get("home_spread"), g["line"].get("total")
            opts = markets.spread_options(p, hs, None, None) if market == "spread" else markets.total_options(p, tot, None, None)
            o = next(o for o in opts if o.side == side)
            model_line, raw_edge, prob = fair_line(p, market, side), o.raw_edge, o.prob
        new.append(Pick(
            pick_id=f"{gid}-{market}", date=snap["date"], made_at=at, tipoff=rec["tipoff"],
            game_id=gid, away=rec["away"], home=rec["home"], neutral=rec["neutral"],
            market=market, side=side, line=line, price=price, book=(rec.get("lines") or {}).get("book", ""),
            model_line=model_line, raw_edge=raw_edge, prob=prob, ev=prob * markets.payout(price) - (1 - prob),
            units=C.MAX_UNITS, rule=rule.id))
    return new


def select(snap: dict, ledger: list[Pick]) -> list[Pick]:
    """Pure selection for offline replay. Live callers must use make_picks."""
    cal = snap["calibration"]  # written by the Model division (quant.model.annotate)
    taken = {p.pick_id for p in ledger}
    today = [p for p in ledger if p.date == snap["date"]]
    room = C.MAX_PLAYS_PER_DAY - len(today)
    pool = []
    for rec in snap["games"].values():
        if rec.get("status") != "STATUS_SCHEDULED" or not rec.get("proj"):
            continue
        for o in candidates(rec, cal):
            if markets.is_bet(o) and f"{rec['id']}-{o.market}" not in taken:
                pool.append((o, rec))
    pool.sort(key=lambda x: x[0].ev, reverse=True)
    new = []
    for o, rec in pool:
        if len(new) >= room:
            break
        pid = f"{rec['id']}-{o.market}"
        if pid in taken:
            continue
        taken.add(pid)
        new.append(Pick(
            pick_id=pid, date=snap["date"], made_at=now(), tipoff=rec["tipoff"],
            game_id=rec["id"], away=rec["away"], home=rec["home"], neutral=rec["neutral"],
            market=o.market, side=o.side, line=o.line, price=o.price,
            book=rec["lines"].get("book", ""), model_line=fair_line(calibrated(rec, cal), o.market, o.side),
            raw_edge=o.raw_edge, prob=o.prob, ev=o.ev, units=o.units,
        ))
    return new


def close_line(rec: dict, market: str, side: str) -> float | None:
    lt = (rec.get("lines") or {}).get("latest") or {}
    if market == "total":
        return lt.get("total")
    hs = lt.get("home_spread")
    if hs is None:
        return None
    return hs if side == "home" else -hs


def settle(ledger: list[Pick], snapshots: dict[str, dict], today: date) -> int:
    """Grade pending picks from snapshot results. Returns number settled."""
    n = 0
    for p in ledger:
        if p.result != "pending":
            continue
        rec = (snapshots.get(p.date) or {}).get("games", {}).get(p.game_id)
        if rec is None:
            if date.fromisoformat(p.date) < today - timedelta(days=C.VOID_AFTER_DAYS):
                p.settle("void")  # bet at the opener, then the game left the schedule
                n += 1
            continue
        p.close_line = close_line(rec, p.market, p.side)
        res = rec.get("result")
        if res:
            p.settle(markets.grade(p.market, p.side, p.line, res["home_score"], res["away_score"]),
                     res["home_score"], res["away_score"])
            n += 1
        elif date.fromisoformat(p.date) < today - timedelta(days=C.VOID_AFTER_DAYS):
            p.settle("void")
            n += 1
    return n

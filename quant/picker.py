"""Turn a day's snapshot into locked picks, and settle old ones."""
from datetime import date, timedelta

from quant import config as C
from quant import model
from quant.ledger import Pick
from quant.slate import now, projection


def calibration(snap: dict) -> dict:
    sp, tot = [], []
    for rec in snap["games"].values():
        lt = (rec.get("lines") or {}).get("latest") or {}
        if lt.get("home_spread") is not None:
            sp.append((rec["proj"]["margin"], -lt["home_spread"]))
        if lt.get("total") is not None:
            tot.append((rec["proj"]["total"], lt["total"]))
    return model.calibrate(sp, tot)


def calibrated(rec: dict, cal: dict) -> model.Projection:
    return model.scaled(projection(rec), cal["spread_scale"], cal["total_scale"])


def candidates(rec: dict, cal: dict) -> list[model.Option]:
    lt = (rec.get("lines") or {}).get("latest")
    if not lt:
        return []
    p = calibrated(rec, cal)
    opts = []
    if lt.get("home_spread") is not None:
        opts += model.spread_options(p, lt["home_spread"], lt.get("home_price"), lt.get("away_price"))
    if lt.get("total") is not None:
        opts += model.total_options(p, lt["total"], lt.get("over_price"), lt.get("under_price"))
    return opts


def fair_line(p: model.Projection, market: str, side: str) -> float:
    if market == "total":
        return p.total
    return -p.margin if side == "home" else p.margin


def make_picks(snap: dict, ledger: list[Pick]) -> list[Pick]:
    cal = snap["calibration"] = calibration(snap)
    taken = {p.pick_id for p in ledger}
    today = [p for p in ledger if p.date == snap["date"]]
    room = C.MAX_PLAYS_PER_DAY - len(today)
    pool = []
    for rec in snap["games"].values():
        if rec.get("status") != "STATUS_SCHEDULED":
            continue
        for o in candidates(rec, cal):
            if model.is_bet(o) and f"{rec['id']}-{o.market}" not in taken:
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
            continue
        p.close_line = close_line(rec, p.market, p.side)
        res = rec.get("result")
        if res:
            p.settle(model.grade(p.market, p.side, p.line, res["home_score"], res["away_score"]),
                     res["home_score"], res["away_score"])
            n += 1
        elif date.fromisoformat(p.date) < today - timedelta(days=C.VOID_AFTER_DAYS):
            p.settle("void")
            n += 1
    return n

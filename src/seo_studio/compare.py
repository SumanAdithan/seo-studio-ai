"""Join two periods of Search Console rows into before/after pairs with changes."""
from dataclasses import dataclass, field


@dataclass
class Stats:
    clicks: float = 0
    impressions: float = 0
    ctr: float = 0
    position: float = 0

    @classmethod
    def of(cls, row: dict | None) -> "Stats":
        if not row:
            return cls()
        return cls(row.get("clicks", 0), row.get("impressions", 0), row.get("ctr", 0), row.get("position", 0))


@dataclass
class Pair:
    key: str
    before: Stats = field(default_factory=Stats)
    after: Stats = field(default_factory=Stats)

    @property
    def is_new(self) -> bool:
        return self.before.impressions == 0 and self.after.impressions > 0

    def as_dict(self) -> dict:
        b, a = self.before, self.after
        return {
            "key": self.key,
            "clicks": [int(b.clicks), int(a.clicks)],
            "impressions": [int(b.impressions), int(a.impressions)],
            "ctr_pct": [round(b.ctr * 100, 1), round(a.ctr * 100, 1)],
            "position": [round(b.position, 1) if b.impressions else None, round(a.position, 1) if a.impressions else None],
        }


def pct(before: float, after: float) -> str:
    if before == 0:
        return "new" if after else "–"
    return f"{(after - before) / before * 100:+.0f}%"


def join(before_rows: list[dict], after_rows: list[dict], key_index: int = 0) -> list[Pair]:
    pairs: dict[str, Pair] = {}
    for rows, side in ((before_rows, "before"), (after_rows, "after")):
        for row in rows:
            key = row["keys"][key_index]
            pair = pairs.setdefault(key, Pair(key))
            setattr(pair, side, Stats.of(row))
    return sorted(pairs.values(), key=lambda p: (p.after.impressions, p.before.impressions), reverse=True)


def total(rows: list[dict]) -> Stats:
    """Totals from a no-dimension query (one row) or by summing rows (position weighted by impressions)."""
    if not rows:
        return Stats()
    if len(rows) == 1 and not rows[0].get("keys"):
        return Stats.of(rows[0])
    clicks = sum(r["clicks"] for r in rows)
    imps = sum(r["impressions"] for r in rows)
    pos = sum(r["position"] * r["impressions"] for r in rows) / imps if imps else 0
    return Stats(clicks, imps, clicks / imps if imps else 0, pos)

"""History-graph lane layout (SPEC F-7).

Commits arrive in topological order (children before parents). Each lane is a
column waiting for a particular commit. A commit takes the lane that was
waiting for it (or a free one), hands that lane to its first parent, and opens
lanes for any other parents. Lanes never move sideways, which keeps the
drawing simple: straight verticals, plus short diagonals at forks and merges.
"""

from __future__ import annotations

from dataclasses import dataclass

from .git.parsers import Commit


@dataclass
class GraphRow:
    commit: Commit
    col: int
    before: list[str | None]  # lanes entering the row from above
    after: list[str | None]  # lanes leaving the row downwards

    @property
    def width(self) -> int:
        return max(len(self.before), len(self.after), self.col + 1)


def _trim(lanes: list[str | None]) -> list[str | None]:
    while lanes and lanes[-1] is None:
        lanes.pop()
    return lanes


def layout(commits: list[Commit], lanes: list[str | None] | None = None) -> tuple[list[GraphRow], list[str | None]]:
    """Lay out `commits`. Pass the returned lanes back in to continue with the next page."""
    lanes = list(lanes or [])
    rows: list[GraphRow] = []
    for c in commits:
        before = list(lanes)
        hits = [i for i, oid in enumerate(lanes) if oid == c.oid]
        if hits:
            col = hits[0]
            for extra in hits[1:]:  # several children waited for this commit: lanes join
                lanes[extra] = None
        else:
            col = lanes.index(None) if None in lanes else len(lanes)
            if col == len(lanes):
                lanes.append(None)
        lanes[col] = c.parents[0] if c.parents else None
        for p in c.parents[1:]:
            if p in lanes:
                continue
            if None in lanes:
                lanes[lanes.index(None)] = p
            else:
                lanes.append(p)
        lanes = _trim(lanes)
        rows.append(GraphRow(c, col, before, list(lanes)))
    return rows, lanes

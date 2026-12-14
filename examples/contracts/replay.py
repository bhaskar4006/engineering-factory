"""Replay all six read/write orders against two SQLite connections, without timing luck."""
from contextlib import ExitStack, closing
from itertools import combinations
from pathlib import Path
import sqlite3
import tempfile


def schedules():
    for first in combinations(range(4), 2):
        yield "".join("A" if i in first else "B" for i in range(4))


def replay(order, atomic):
    """Each letter is the next step of that request. Every statement commits separately."""
    if sorted(order) != list("AABB"):
        raise ValueError("Each request needs a read and a decision")
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
        db = Path(tmp) / "test.sqlite"
        clients = {k: stack.enter_context(closing(sqlite3.connect(db, isolation_level=None)))
                   for k in "AB"}
        first = clients["A"]
        first.execute("CREATE TABLE cart (id INTEGER PRIMARY KEY, total INTEGER, used INTEGER)")
        first.execute("INSERT INTO cart VALUES (1, 3000, 0)")
        snapshots = {}
        for label in order:
            con = clients[label]
            if label not in snapshots:
                snapshots[label] = con.execute("SELECT used FROM cart WHERE id = 1").fetchone()[0]
            elif not snapshots[label]:
                sql = "UPDATE cart SET total = total - 500, used = 1 WHERE id = 1"
                if atomic:
                    sql += " AND used = 0"
                con.execute(sql)
        return first.execute("SELECT total FROM cart WHERE id = 1").fetchone()[0]


def main():
    print("Order  Split check  Atomic check")
    unsafe = safe = 0
    for order in schedules():
        before, after = replay(order, False), replay(order, True)
        print(f"{order}      {before / 100:6.2f}        {after / 100:6.2f}")
        unsafe += before != 2500
        safe += after != 2500
    print(f"Wrong totals in six schedules: split {unsafe}, atomic {safe}.")
    print("Each letter advances one request. These are ordered steps, not traffic probabilities.")
    return 0 if (unsafe, safe) == (4, 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())

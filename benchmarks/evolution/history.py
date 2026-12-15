"""Read public CI snapshots. No downloads and no execution of supplied code."""
import csv
import hashlib
import math
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple


class Check(NamedTuple):
    name: str
    ns: int
    failed: bool


Cycle = tuple[Check, ...]


@dataclass(frozen=True)
class History:
    project: str
    cycles: tuple[Cycle, ...]
    digest: str

    def split(self) -> tuple[tuple[Cycle, ...], tuple[Cycle, ...]]:
        cut = 3 * len(self.cycles) // 5
        if not cut or any(not c for c in self.cycles):
            raise ValueError("need two or more nonempty cycles")
        return self.cycles[:cut], self.cycles[cut:]


def duration(value: str, unit: int, floor_ns: int) -> int:
    amount = float(value)
    if not math.isfinite(amount) or amount < 0:
        raise ValueError("expected a finite nonnegative duration")
    return max(floor_ns, round(amount * unit))


def read(project: str, files: list[Path], kind: str, *, floor_ns=1_000_000,
         timeouts=True) -> History:
    digest = hashlib.sha256()
    cycles = {}
    for path in files:
        digest.update(hashlib.sha256(path.read_bytes()).digest())
        with path.open(newline="", encoding="utf-8-sig") as stream:
            for row in csv.DictReader(stream, delimiter=";" if kind == "abb" else ","):
                if kind == "abb":
                    key, name = int(row["Cycle"]), row["Name"]
                    ns = duration(row["Duration"], 10**6, floor_ns)
                    failed = {"0": False, "1": True}[row["Verdict"]]
                elif kind == "ui":
                    key, name = path.stem, row["id"]
                    ns = duration(row["duration"], 10**9, floor_ns)
                    failed = {"Passed": False, "Failed": True, "Timeout": timeouts}[row["outcome"]]
                elif kind == "java":
                    key, name = row["cycle_id"], row["test_class_name"]
                    ns = duration(row["time"], 10**9, floor_ns)
                    count = float(row["current_failures"])
                    if not count.is_integer() or count < 0:
                        raise ValueError("invalid failure count")
                    failed = count > 0
                else:
                    raise ValueError("unknown history format")
                if not key or not name:
                    raise ValueError("empty identifier")
                cycles.setdefault(key, []).append(Check(name, ns, failed))
    keys = list(cycles) if kind == "java" else sorted(cycles)
    return History(project, tuple(tuple(cycles[k]) for k in keys), digest.hexdigest())


def load(data: Path, stage: str, **options) -> list[History]:
    if stage == "development":
        ui = sorted((data / "ui").glob("*.csv"))
        if len(ui) != 54:
            raise ValueError("expected 54 dated UI snapshots")
        datasets = [("abb-" + k, [data / f"abb-{k}.csv"], "abb") for k in ("io", "paint")]
        datasets += [("lexis", ui, "ui")]
        common = ("codec", "compress", "imaging", "io", "lang", "math")
        datasets += [(k, [data / "commons" / f"Commons_{k}.csv"], "java") for k in common]
    elif stage == "confirmation":
        projects = ("commons-bcel", "commons-csv", "commons-dbcp", "commons-text",
                    "java-faker", "jedis", "jsoup", "jsprit", "maxwell", "nfe",
                    "spring-data-redis")
        datasets = [(k, [data / "extra" / f"{k}_result.csv"], "java") for k in projects]
    else:
        raise ValueError("unknown stage")
    return [read(name, paths, kind, **options) for name, paths, kind in datasets]

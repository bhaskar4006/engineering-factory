"""Run half of this repository's offline checks. Use verify.py --jobs 2 as the entry point."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
CALIBRATION = ROOT / "benchmarks" / "verification" / "calibration.json"
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from tools import research


def flatten(suite):
    # Rebuilding a custom suite can discard its hooks. Refuse it instead.
    if type(suite) is not unittest.TestSuite:
        raise ValueError("Use serial verification for custom suites")
    for item in suite:
        if isinstance(item, unittest.TestCase):
            yield item
        else:
            yield from flatten(item)


def assignment(inventory):
    """Allocate whole test modules from one fixed calibration. Keep discovery order within workers."""
    if (not isinstance(inventory, list) or not inventory
            or any(not isinstance(row, list) or len(row) != 2
                   or not all(isinstance(s, str) and s for s in row) for row in inventory)
            or len({case for _, case in inventory}) != len(inventory)):
        raise ValueError("Expected a unique test inventory")
    costs = json.loads(CALIBRATION.read_text(encoding="utf8"))
    if not isinstance(costs, dict) or not costs or not all(type(v) is int and v > 0 for v in costs.values()):
        raise ValueError("Check the local verification calibration")
    names = sorted({module for module, _ in inventory})
    if len(names) < 2:
        raise ValueError("Use serial verification for one test module")
    # Historical timing records use basenames. Keep full module names for the inventory.
    durations = [costs.get(name.removeprefix("tests."), 250) for name in names]
    groups = research.allocate("snake", durations, 2)
    if not all(type(g) is int and g in (0, 1) for g in groups) or set(groups) != {0, 1}:
        raise ValueError("Each module needs exactly one active worker")
    return dict(zip(names, groups, strict=True))


class Executed(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.started = []
        self.passed = []

    def startTest(self, test):
        self.started.append(test.id())
        super().startTest(test)

    def addSuccess(self, test):
        self.passed.append(test.id())
        super().addSuccess(test)


def run(index):
    loader = unittest.TestLoader()
    cases = list(flatten(loader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))))
    if loader.errors:
        raise ValueError("Discovery error. Run python3 -m unittest discover -v")
    inventory = [[type(case).__module__, case.id()] for case in cases]
    groups = assignment(inventory)
    selected = [case for case in cases if groups[type(case).__module__] == index]
    expected = [case.id() for case in selected]
    if not expected:
        raise ValueError("Empty test assignment")
    result = unittest.TextTestRunner(verbosity=0, resultclass=Executed).run(unittest.TestSuite(selected))
    if (not result.wasSuccessful() or result.skipped or result.expectedFailures or result.unexpectedSuccesses
            or result.started != expected or result.passed != expected):
        raise ValueError("Incomplete group. Run python3 -m unittest discover -v")
    return {"inventory": inventory, "ran": result.passed}


def confirm(reports):
    """Reconstruct both assignments and require the exact list of executed tests from each."""
    if (not isinstance(reports, list) or len(reports) != 2
            or any(not isinstance(r, dict) or set(r) != {"inventory", "ran"} for r in reports)
            or reports[0]["inventory"] != reports[1]["inventory"]):
        raise ValueError("Workers disagreed on the test inventory")
    inventory = reports[0]["inventory"]
    groups = assignment(inventory)
    for index, report in enumerate(reports):
        expected = [case for module, case in inventory if groups[module] == index]
        if not expected or report["ran"] != expected:
            raise ValueError("Worker coverage differs from the expected test assignment")
    return len(inventory)


if __name__ == "__main__":
    if sys.argv[1:] not in (["0"], ["1"]):
        sys.exit("Run python3 verify.py --jobs 2 from the repository root")
    print(json.dumps(run(int(sys.argv[1])), separators=(",", ":")))

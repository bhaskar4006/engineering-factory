"""Replay fixed, hand-written greeter candidates against two local check runners."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import factory


CI_SHA = "c710b567a7dae1fe1348aefea079e02aa065c988fc4acb76cf69470d978d963e"
PREVIOUS = r'''from src.greeter import greet

for value in ["", " ", "\t\n", "\u2003"]:
    if greet(value) != "Hello, Guest!":
        raise SystemExit("FAIL: guest fallback")
for value in ["Ada", "Renée", "A B", "  Ada  "]:
    if greet(value) != f"Hello, {value}!":
        raise SystemExit("FAIL: changed nonblank input")
print("PASS: guest fallback and nonblank names")
'''

# The first two obey the contract. The other eight are deliberate regressions.
CASES = {
    "strip-fallback": 'name if name.strip() else "Guest"',
    "isspace-fallback": '"Guest" if not name or name.isspace() else name',
    "unchanged-behavior": "name",
    "empty-only": 'name or "Guest"',
    "trim-nonblank": 'name.strip() or "Guest"',
    "ASCII-only": r'name if name.strip(" \t\n\r\f\v") else "Guest"',
    "constant": '"Guest"',
    "limited-Unicode": r'name if name.strip(" \t\n\r\f\v\u2003") else "Guest"',
    "sentinel-anonymous": 'name if name.strip() and name != "Anonymous" else "Guest"',
    "sentinel-dash": 'name if name.strip() and name != "-" else "Guest"',
}


def ordinary(ci, cfg, files, enhanced):
    """Configure the ordinary upstream checks. This does not run Archon."""
    with TemporaryDirectory() as d:
        root = Path(d)
        for item, body in files.items():
            path = root / Path(item).relative_to(cfg["cwd"])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8")
        (root / "harness").mkdir()
        (root / "harness/ci.py").write_bytes(ci)
        config = {"unit": [sys.executable, *cfg["regression"][1:]],
                  "unit_count_pattern": r"Ran (\d+) tests? in "}
        if enhanced:
            (root / "_acceptance.py").write_text(cfg["probe"], encoding="utf-8")
            config["static"] = [sys.executable, *cfg["acceptance"][1:]]
        (root / "harness/harness.config.json").write_text(json.dumps(config))
        p = subprocess.run([sys.executable, "-I", "-B", "harness/ci.py"], cwd=root,
                           capture_output=True, text=True, timeout=15,
                           env={"PYTHONDONTWRITEBYTECODE": "1"})
        if p.returncode == 0 and "UNIT_PASSED tests=1" in p.stdout and "CHECKS_OK" in p.stdout:
            return "pass"
        if p.returncode == 1 and "GATE_FAILED:" in p.stdout and (
                "FAIL: " in p.stdout or "AssertionError" in p.stdout):
            return "stop"
        raise RuntimeError(f"Unexpected ordinary CI result: {p}")


def pilot(cfg, base, candidate):
    try:
        factory.verify(cfg, {"files": base}, candidate, host=True)
    except factory.Stop as exc:
        if "candidate " in str(exc) and ("FAIL: " in str(exc) or "AssertionError" in str(exc)):
            return "stop"
        raise
    return "pass"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path, help="Path to a pinned AI Software Factory checkout")
    variants = parser.add_mutually_exclusive_group()
    variants.add_argument("--unicode-only", action="store_true", help="Replay the second acceptance script")
    variants.add_argument("--previous", action="store_true", help="Replay the original acceptance script")
    args = parser.parse_args()
    ci = (args.upstream / "template/harness/ci.py").read_bytes()
    if sha256(ci).hexdigest() != CI_SHA:
        raise SystemExit("Unexpected upstream ci.py contents. Use the revision in docs/comparison.md.")
    cfg = factory.policy(ROOT / "pilot.json")
    if args.previous:
        cfg["probe"] = PREVIOUS
    elif args.unicode_only:
        data = Path(__file__).with_name("unicode-probe.txt").read_bytes()
        if sha256(data).hexdigest() != "7e33382ae395a0991c406d6019ca6ee866a26f4d078c78445fc1f4526468d4a0":
            raise SystemExit("Unexpected contents for the historical Unicode probe.")
        cfg["probe"] = data.decode("utf8")
    base = {n: (ROOT / n).read_text(encoding="utf-8") for n in cfg["files"]}
    print("Acceptance SHA-256", sha256(cfg["probe"].encode()).hexdigest())
    print(f"{'candidate':21} {'unit':8} {'unit+probe':13} pilot")
    results = []
    for label, expr in CASES.items():
        candidate = {factory.SAMPLE: "def greet(name: str) -> str:\n    display = " + expr +
                     '\n    return f"Hello, {display}!"\n'}
        a = ordinary(ci, cfg, base | candidate, False)
        b = ordinary(ci, cfg, base | candidate, True)
        c = pilot(cfg, base, candidate)
        print(f"{label:21} {a:8} {b:13} {c}")
        results.append((a, b, c))
    for i, column in enumerate(zip(*results)):
        print(("unit", "unit+probe", "pilot")[i], "valid accepted", column[:2].count("pass"),
              "of 2, faults stopped", column[2:].count("stop"), "of", len(CASES) - 2)
    # Historical checks intentionally miss selected faults. Require the exact verdict per row.
    allowed = {"strip-fallback", "isspace-fallback"}
    if args.previous:
        allowed.add("limited-Unicode")
    if args.previous or args.unicode_only:
        allowed.update(("sentinel-anonymous", "sentinel-dash"))
    expected = ["pass" if case in allowed else "stop" for case in CASES]
    controls = ["stop" if case == "constant" else "pass" for case in CASES]
    if results != list(zip(controls, expected, expected, strict=True)):
        raise SystemExit("Unexpected result. Inspect the table before accepting a change.")


if __name__ == "__main__":
    main()

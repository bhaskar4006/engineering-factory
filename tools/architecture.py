"""Render a self-contained, offline system map from a validated local catalog."""

import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import catalog
from tools.dashboard import check_refresh, save


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "tools" / "templates" / "architecture.html"
EXAMPLE = ROOT / "examples" / "catalog" / "catalog.json"
DEMO_REPORT = ROOT / "examples" / "architecture" / "demo.html"


def marker(demo):
    mode = "example" if demo else "local"
    return f'<meta name="report-kind" content="map-{mode}">'


def render(data, demo=False, package=None):
    """Keep the graph sparse. The browser traverses links only for the active package."""
    ids = [entry["id"] for entry in data["packages"]]
    if package is None:
        incoming = Counter(dep for p in data["packages"] for dep in p["depends_on"])
        package = "greeter" if demo and "greeter" in ids else max(ids, key=lambda i: incoming[i])
    if package not in ids:
        raise ValueError("Choose a package ID in this catalog.")
    # Include catalog metadata only. Exclude the source path and any load-time internals.
    payload = {key: data[key] for key in (
        "domains", "systems", "repositories", "packages", "catalog_sha256", "warnings", "cycles",
    )}
    payload.update(demo=demo, selected=package)
    document = TEMPLATE.read_text(encoding="utf-8").replace("__REPORT_KIND__", marker(demo))
    runtime = document.split('<script id="runtime">', 1)[1].split("</script>", 1)[0]
    digest = base64.b64encode(hashlib.sha256(runtime.encode()).digest()).decode()
    safe = json.dumps(payload, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    safe = safe.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return document.replace("__RUNTIME_HASH__", digest).replace("__CATALOG__", safe)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--demo", action="store_true", help="Use the synthetic example catalog")
    inputs.add_argument("--catalog", type=Path, help="Root catalog JSON path")
    parser.add_argument("--package", help="Package to select on first open")
    parser.add_argument("--output", required=True, type=Path, help="Destination HTML report")
    args = parser.parse_args(argv)
    try:
        path = EXAMPLE if args.demo else args.catalog
        demo = path.resolve() == EXAMPLE
        dest = args.output
        if (dest.suffix.lower() != ".html" or dest.is_symlink()
                or dest.resolve() in (TEMPLATE, path.resolve())):
            raise ValueError("Choose a separate local .html file for the report.")
        if not demo and dest.resolve() == DEMO_REPORT:
            raise ValueError("Keep private catalogs out of the published demo. Choose another output path.")
        check_refresh(dest, marker(demo))
        data = catalog.load(path)
        document = render(data, demo=demo, package=args.package)
        dest.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        save(dest, document)
    except (ValueError, OSError, KeyError, RuntimeError, TypeError) as exc:
        print("Map stopped.", ascii(str(exc)), file=sys.stderr)
        return 2
    print(f"Saved {dest} with {len(data['packages'])} packages from {len(data['repositories'])} repositories.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

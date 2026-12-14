"""Offline checks for the system map, without a browser or any third-party packages."""

import base64
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

from tools import architecture
from tools import catalog


def payload(document):
    source = document.split('<script type="application/json" id="catalog">', 1)[1]
    return json.loads(source.split('</script>', 1)[0])


def draft():
    return {
        "schema": 1,
        "domains": [{"id": "shop", "owner": "team-shop"}],
        "systems": [{"id": "orders", "domain": "shop", "owner": "team-api"}],
        "repositories": [{"repo": "example/api", "system": "orders", "owner": "team-api",
                          "revision": "a" * 40}],
        "packages": [
            {"id": name, "owner": "team-" + name, "repo": "example/api", "root": name,
             "depends_on": [] if name == "shared" else ["shared"]}
            for name in ("billing", "cart", "shared")
        ],
    }


class SystemMap(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / "private-catalog.json"
        self.source.write_text(json.dumps(draft()), encoding="utf-8")
        self.output = self.root / "reports" / "map.html"

    def invoke(self, *args, output=None):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return architecture.main([*map(str, args), "--output", str(output or self.output)])

    def read(self):
        return self.output.read_text(encoding="utf-8")

    def test_demo_reproducible_with_pinned_catalog(self):
        self.assertEqual(self.invoke("--demo"), 0)
        document = self.read()
        self.assertEqual(document, architecture.DEMO_REPORT.read_text(encoding="utf-8"))
        data = payload(document)
        self.assertTrue(data["demo"])
        self.assertEqual(data["selected"], "greeter")
        sample = catalog.load(architecture.EXAMPLE)
        for key in ("domains", "systems", "repositories", "packages", "warnings", "cycles", "catalog_sha256"):
            self.assertEqual(data[key], sample[key])
        self.assertEqual(self.invoke("--catalog", architecture.EXAMPLE), 0)
        self.assertEqual(self.read(), document)

    def test_private_reports_focus_on_most_direct_consumers_or_requested_package(self):
        original = self.source.read_bytes()
        self.assertEqual(self.invoke("--catalog", self.source), 0)
        document = self.read()
        self.assertNotIn(str(self.root), document)
        self.assertNotIn(self.source.name, document)
        self.assertFalse(payload(document)["demo"])
        self.assertEqual(payload(document)["selected"], "shared")
        self.assertEqual(self.invoke("--catalog", self.source, "--package", "cart"), 0)
        self.assertEqual(payload(self.read())["selected"], "cart")
        self.assertEqual(original, self.source.read_bytes())

    @unittest.skipUnless(os.name == "posix", "POSIX file permissions")
    def test_report_private_on_creation_and_replacement(self):
        self.assertEqual(self.invoke("--catalog", self.source), 0)
        self.assertEqual(stat.S_IMODE(self.output.parent.stat().st_mode), 0o700)
        self.output.chmod(0o644)
        self.assertEqual(self.invoke("--catalog", self.source), 0)
        self.assertEqual(stat.S_IMODE(self.output.stat().st_mode), 0o600)

    def test_refuses_other_reports_and_demo_to_local_swap(self):
        self.assertEqual(self.invoke("--demo"), 0)
        before = self.output.read_bytes()
        self.assertEqual(self.invoke("--catalog", self.source), 2)
        self.assertEqual(before, self.output.read_bytes())
        for value in ("<html>Another report</html>", '<meta name="report-kind" content="map-local">'):
            self.output.write_text(value, encoding="utf8")
            self.assertEqual(self.invoke("--demo"), 2)
            self.assertEqual(self.read(), value)
        other = architecture.ROOT / "tools" / "templates" / "pipeline.html"
        original = other.read_bytes()
        # Exercise a copy so this test can never damage a template.
        self.output.write_bytes(original)
        self.assertEqual(self.invoke("--demo"), 2)
        self.assertEqual(self.output.read_bytes(), original)

    def test_embedded_data_cannot_end_script_element(self):
        data = catalog.validate(draft())
        sample = '</script><script>alert("x")</script>\u2028<&>__RUNTIME_HASH__'
        data["warnings"].append(sample)
        document = architecture.render(data)
        self.assertNotIn(sample, document)
        self.assertIn(sample, payload(document)["warnings"])
        self.assertEqual(document.count("</script>"), 2)
        for unsafe in (".innerHTML", "document.write(", "eval(", "fetch(", "<script src="):
            self.assertNotIn(unsafe, document)
        runtime = document.split('<script id="runtime">', 1)[1].split('</script>', 1)[0]
        digest = base64.b64encode(hashlib.sha256(runtime.encode()).digest()).decode()
        self.assertIn("default-src 'none'", document)
        self.assertIn(f"script-src 'sha256-{digest}'", document)

    def test_cycles_and_missing_evidence_survive_rendering(self):
        raw = draft()
        raw["packages"][-1]["depends_on"] = ["billing"]
        data = payload(architecture.render(catalog.validate(raw)))
        self.assertEqual(data["cycles"], [["billing", "shared"]])
        self.assertTrue(any("Missing contract" in message for message in data["warnings"]))

    def test_invalid_selection_catalog_or_write_never_replaces_good_snapshot(self):
        self.assertEqual(self.invoke("--demo"), 0)
        before = self.read()
        self.assertEqual(self.invoke("--demo", "--package", "absent"), 2)
        self.assertEqual(self.read(), before)
        self.source.write_text('{"schema":1,"schema":1}', encoding="utf-8")
        self.assertEqual(self.invoke("--catalog", self.source), 2)
        self.assertEqual(self.read(), before)
        with patch("tools.architecture.save", side_effect=OSError):
            self.assertEqual(self.invoke("--demo"), 2)
        self.assertEqual(self.read(), before)

    def test_reject_source_template_published_demo_and_non_html_destinations(self):
        with patch("tools.architecture.save") as write:
            for dest in (self.source, self.root / "report.txt", architecture.TEMPLATE,
                         architecture.DEMO_REPORT):
                self.assertEqual(self.invoke("--catalog", self.source, output=dest), 2)
            write.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "Symlink creation may require privileges")
    def test_reject_destination_symlink(self):
        original = self.source.read_bytes()
        dest = self.root / "alias.html"
        dest.symlink_to(self.source)
        self.assertEqual(self.invoke("--demo", output=dest), 2)
        self.assertTrue(dest.is_symlink())
        self.assertEqual(self.source.read_bytes(), original)

    def test_cli_requires_exactly_one_input(self):
        for args in ((), ("--demo", "--catalog", self.source), ("--dem",)):
            with self.assertRaises(SystemExit) as error:
                self.invoke(*args)
            self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()

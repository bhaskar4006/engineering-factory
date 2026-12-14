"""Exercise real disposable Git worktrees with an in-memory Herdr CLI double."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools import herdr
from tools import worktrees


class LocalSession:
    def __init__(self):
        self.workspaces = []
        self.tabs = []
        self.panes = []
        self.calls = []

    def invoke(self, binary, session, expected, *args):
        assert binary == "/opt/herdr" and session == "factory"
        assert args[:2] == herdr.OPERATIONS[expected]
        self.calls.append(args)
        if expected == "workspace_list":
            return dict(workspaces=self.workspaces)
        if expected == "tab_list":
            return dict(tabs=self.tabs)
        if expected == "pane_list":
            return dict(panes=self.panes)
        if expected == "tab_info":
            assert args[2] == self.tabs[0]["tab_id"]
            self.tabs[0]["label"] = args[3]
            return dict(tab=self.tabs[0])
        assert args[-1] == "--no-focus"
        cwd = args[args.index("--cwd") + 1]
        label = args[args.index("--label") + 1]
        if expected == "workspace_created":
            self.workspaces.append(dict(workspace_id="w3", label=label))
            label = "1"
        else:
            assert expected == "tab_created" and args[2:4] == ("--workspace", "w3")
        tab_id = "w3:t" + str(len(self.tabs) + 1)
        self.tabs.append(dict(workspace_id="w3", tab_id=tab_id, label=label))
        self.panes.append(dict(workspace_id="w3", tab_id=tab_id, cwd=cwd, foreground_cwd=cwd))
        return dict(workspace=self.workspaces[0], tab=self.tabs[-1], root_pane=self.panes[-1])


class LayoutTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.repo = self.root / "Demo's $folder & test"
        self.repo.mkdir()
        self.path = self.root / "report.json"
        env = dict(PATH=os.environ["PATH"], GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
                   GIT_ALLOW_PROTOCOL="", GIT_TERMINAL_PROMPT="0")
        for args in (["init", "-b", "main"], ["commit", "--allow-empty", "-m", "Fixture"]):
            subprocess.run(
                ["git", "-C", str(self.repo), "-c", "user.name=Fixture",
                 "-c", "user.email=local@example.invalid", *args],
                env=env, check=True, capture_output=True, timeout=20,
            )
        self.manifest = dict(base="main", tasks=[
            dict(id="one", purpose="Compare $values", writes=["one.md"], reads=[]),
            dict(id="two", purpose="Review $(inert)", writes=["two.md"], reads=[]),
        ])
        self.report = worktrees.report(self.repo, self.manifest)
        self.path.write_text(json.dumps(self.report), encoding="utf-8")
        self.session = LocalSession()
        mock = patch("tools.herdr._invoke", side_effect=self.session.invoke)
        mock.start()
        self.addCleanup(mock.stop)
        cli = patch("tools.herdr.shutil.which", return_value="/opt/herdr")
        self.which = cli.start()
        self.addCleanup(cli.stop)

    def create(self):
        worktrees.create(self.repo, self.manifest, self.report["approval"])

    def run_cli(self, mode, *args):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = herdr.main([mode, str(self.path), *args])
        return code, out.getvalue(), err.getvalue()

    def test_preview_is_offline_and_fallback_quotes_paths(self):
        code, output, _ = self.run_cli("preview")
        self.assertEqual(code, 0)
        paths = [shlex.split(line) for line in output.splitlines() if line.startswith("   cd -- ")]
        self.assertEqual(paths[0], ["cd", "--", str(self.repo)])
        self.assertEqual(paths[1], ["cd", "--", self.report["tasks"][0]["path"]])
        self.assertIn("pending", output)
        self.assertFalse(Path(paths[1][-1]).exists())
        self.which.assert_not_called()
        self.assertEqual(self.session.calls, [])

    def test_real_worktrees_explicit_open_and_verified_reuse(self):
        before = json.loads(self.run_cli("preview", "--json")[1])
        self.assertFalse(before["ready"])
        self.create()
        for mode in ("opened", "existing"):
            self.session.calls.clear()
            code, output, error = self.run_cli("open", "--approve", before["approval"], "--json")
            self.assertEqual(code, 0, error)
            result = json.loads(output)
            self.assertEqual(result["mode"], mode)
            self.assertTrue(result["ready"])
            self.assertEqual([t["label"] for t in self.session.tabs],
                             ["Research", "Build one", "Build two", "Review", "Observe"])
            self.assertEqual([p["cwd"] for p in self.session.panes], [t["cwd"] for t in before["tabs"]])
            self.assertNotIn("$(inert)", str(self.session.calls))
            if mode == "existing":
                self.assertTrue(all(c[1] == "list" for c in self.session.calls))
        self.assertEqual(len(self.session.workspaces), 1)

    def test_wrong_session_approval_pending_and_dirty_worktrees(self):
        token = herdr.preview(self.report)["approval"]
        self.assertEqual(self.run_cli("open")[0], 2)
        self.assertEqual(self.run_cli("open", "--approve", token)[0], 2)
        self.create()
        self.assertEqual(self.run_cli("open", "--approve", self.report["approval"])[0], 2)
        self.assertEqual(self.run_cli("open", "--approve", token, "--session", "other")[0], 2)
        (Path(self.report["tasks"][0]["path"]) / "changed").write_text("local")
        self.assertEqual(self.run_cli("open", "--approve", token)[0], 2)
        self.which.assert_not_called()
        self.assertFalse(self.session.calls)

    def test_invalid_selectors_cannot_inject_input(self):
        for session in ["--remote", "m a", "../demo", "ssh:box", "a\n", "", "x" * 65]:
            with self.subTest(session=session), self.assertRaises(ValueError):
                herdr.preview(self.report, session)
        for field, value in [("path", "/other"), ("branch", "wrong"), ("purpose", "changed")]:
            report = deepcopy(self.report)
            report["tasks"][0][field] = value
            with self.subTest(key=field), self.assertRaises(ValueError):
                herdr.preview(report)
        self.path.write_text('{"schema":1,"schema":1}')
        self.assertEqual(self.run_cli("preview")[0], 2)
        self.assertFalse(self.session.calls)

    def test_missing_binary_does_not_start_anything(self):
        self.create()
        self.which.return_value = None
        token = herdr.preview(self.report)["approval"]
        code, _, err = self.run_cli("open", "--approve", token)
        self.assertEqual(code, 2)
        self.assertIn("ordinary terminal", err)
        self.assertFalse(self.session.calls)

    def test_existing_workspace_with_moved_panes_is_left_alone(self):
        self.create()
        plan = herdr.preview(self.report)
        herdr.open_layout(self.report, "factory", plan["approval"])
        self.session.panes[1]["foreground_cwd"] = "/other"
        self.session.calls.clear()
        with self.assertRaises(RuntimeError):
            herdr.open_layout(self.report, "factory", plan["approval"])
        self.assertTrue(all(c[1] == "list" for c in self.session.calls))

    def test_partial_workspace_is_never_closed_or_overwritten(self):
        self.create()
        plan = herdr.preview(self.report)
        self.session.workspaces.append(dict(label=plan["workspace"], workspace_id="w3"))
        with self.assertRaises(RuntimeError):
            herdr.open_layout(self.report, "factory", plan["approval"])
        self.assertTrue(all(c[1] == "list" for c in self.session.calls))

    def test_malformed_workspace_id_cannot_become_an_argument(self):
        self.create()
        plan = herdr.preview(self.report)
        self.session.workspaces.append(dict(label=plan["workspace"], workspace_id="--machine"))
        with self.assertRaises(RuntimeError):
            herdr.open_layout(self.report, "factory", plan["approval"])
        self.assertEqual(self.session.calls, [("workspace", "list")])


class InvocationTests(unittest.TestCase):
    @patch("tools.herdr.subprocess.run")
    def test_transport_is_local_with_no_terminal_input(self, run):
        result = dict(type="workspace_list", workspaces=[])
        run.return_value = subprocess.CompletedProcess([], 0, json.dumps(dict(result=result)))
        with patch.dict(os.environ, HERDR_SOCKET_PATH="/tmp/other", HERDR_MACHINE="remote", GH_TOKEN="hidden"):
            reply = herdr._invoke("/opt/herdr", "factory", "workspace_list", "workspace", "list")
        self.assertEqual(reply, result)
        self.assertEqual(run.call_args.args[0], ["/opt/herdr", "--session", "factory", "workspace", "list"])
        self.assertIs(run.call_args.kwargs["stdin"], subprocess.DEVNULL)
        self.assertNotIn("shell", run.call_args.kwargs)
        for key in ["HERDR_SOCKET_PATH", "HERDR_MACHINE", "GH_TOKEN"]:
            self.assertNotIn(key, run.call_args.kwargs["env"])
        with self.assertRaises(RuntimeError):
            herdr._invoke("/opt/herdr", "factory", "pane_list", "pane", "send")
        self.assertEqual(run.call_count, 1)

    @patch("tools.herdr.subprocess.run")
    def test_failure_and_malformed_data_stop_without_leaking_terminal_details(self, run):
        for returncode, text in [(1, "secret"), (0, "secret"), (0, '{"error":"secret"}'),
                                 (0, '{"result":{"type":"secret"}}')]:
            run.return_value = subprocess.CompletedProcess([], returncode, text)
            with self.assertRaises(RuntimeError) as exc:
                herdr._invoke("/opt/herdr", "factory", "workspace_list", "workspace", "list")
            self.assertNotIn("secret", str(exc.exception))


if __name__ == "__main__":
    unittest.main()

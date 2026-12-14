"""Create two independent, disposable example projects for the goal skill."""
import argparse
from pathlib import Path
import tempfile

import skills

CHECKOUT = ("Fix checkout. A valid $5 coupon takes a $30 order to $25. Retrying it leaves the total at $25. "
            "Keep other coupons working. Add and run local tests.")
ORDERS = "Investigate whether retrying only failed orders can lose an order. Explain the risk and propose a test. No edits."
PROJECTS = {
    "checkout": ("examples/sessions/checkout", ("coupon.mjs", "coupon.test.mjs", "README.md"), CHECKOUT),
    "orders": ("examples/java-sqs", ("RetryLab.java", "template.yaml"), ORDERS),
}


def prepare(client):
    """Install only the coordinator and the named fixtures in fresh folders."""
    if client not in ("codex", "claude", "kiro"):
        raise ValueError("Choose codex, claude or kiro.")
    files = {}
    for project, (folder, names, _) in PROJECTS.items():
        files[project] = {name: skills.project_content(f"{folder}/{name}") for name in names}
    root = Path(tempfile.mkdtemp(prefix="factory-practice-")).resolve()
    for project, inputs in files.items():
        target = root / project
        target.mkdir(mode=0o700)
        additions = skills.plan(target, client, goal_only=True)
        skills.install(target, {**inputs, **additions})
    return root


def instructions(root, client):
    prefix = "$" if client == "codex" else "/"
    print("Prepared two practice folders. No client, model or tests started.")
    print("Open each folder separately in a fresh, trusted project session.")
    print("Paste its line into chat. Normal model usage and permissions apply.")
    for name, (_, _, goal) in PROJECTS.items():
        print(f"\n{name.capitalize()}  {root / name}")
        print(f"{prefix}factory-goal {goal}")
    print("\nCheckout tests need Node.js 20+. Orders is read-only.")
    print("Keep the sessions open. Review any permission prompts.")
    print("Temporary files may be cleared by the operating system.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--client", choices=("codex", "claude", "kiro"), required=True)
    args = cli.parse_args()
    try:
        instructions(prepare(args.client), args.client)
    except (ValueError, OSError) as exc:
        cli.exit(1, f"Practice setup stopped. {exc}\n")

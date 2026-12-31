#!/usr/bin/env python3
"""Generate per-client skill copies from one canonical source.

Canonical skills live in skills-src/<name>/SKILL.md (open Agent Skills format,
https://agentskills.io/specification). Client differences live in
skills-src/clients/<client>.yaml. This script regenerates the committed
.agents/.claude/.kiro copies; edit the source, never a generated copy.

Usage: python3 tools/generate_skills.py [--check]
Stdlib only, deterministic: sorted skills-src/clients, no timestamps.
"""
import argparse
import pathlib
import re
import sys

HEADER = ("<!-- Generated from skills-src/{name}/SKILL.md by "
          "tools/generate_skills.py. Edit the source, not this copy. -->")
BLOCK_RE = re.compile(r"^\{\{block:([A-Za-z0-9_-]+)\}\}$")


def parse_client_yaml(text):
    """Parse the constrained YAML subset used by skills-src/clients/*.yaml.

    Supports nested mappings by indentation, plain/quoted scalars, and
    literal block scalars (|). No lists, anchors, or flow style.
    """
    lines = text.split("\n")
    pos = 0

    def parse_map(indent):
        nonlocal pos
        out = {}
        while pos < len(lines):
            line = lines[pos]
            if not line.strip():
                pos += 1
                continue
            cur = len(line) - len(line.lstrip(" "))
            if cur < indent:
                break
            if cur > indent:
                raise ValueError(f"bad indent: {line!r}")
            key, sep, rest = line.strip().partition(":")
            if not sep:
                raise ValueError(f"expected 'key: value': {line!r}")
            rest = rest.strip()
            pos += 1
            if rest in ("|", "|+"):
                block = []
                while pos < len(lines):
                    bline = lines[pos]
                    if bline.strip() and (len(bline) - len(bline.lstrip(" "))) <= indent:
                        break
                    block.append(bline[indent + 2:] if bline.strip() else "")
                    pos += 1
                if rest == "|":
                    while block and block[-1] == "":
                        block.pop()
                out[key] = "\n".join(block)
            elif rest == "":
                out[key] = parse_map(indent + 2)
            elif rest.startswith('"') and rest.endswith('"'):
                out[key] = rest[1:-1]
            else:
                out[key] = rest
        return out

    return parse_map(0)


def parse_skill(text):
    if not text.startswith("---\n"):
        raise ValueError("SKILL.md must start with YAML frontmatter")
    frontmatter, body = text[4:].split("\n---\n", 1)
    fields = {}
    for line in frontmatter.splitlines():
        key, sep, value = line.partition(": ")
        if sep:
            fields[key] = value
    return fields, body.rstrip("\n").split("\n")


def render_skill(name, fields, body_lines, client):
    description = client.get("description_override", {}).get(name, fields["description"])
    frontmatter = [f"name: {name}", f"description: {description}"]
    extra = client.get("frontmatter_extra", {}).get(name, "")
    if extra:
        frontmatter += extra.split("\n")
    blocks = client.get("blocks", {}).get(name, {})
    rendered = []
    for line in body_lines:
        match = BLOCK_RE.match(line)
        if match:
            block = blocks.get(match.group(1))
            if block is None:
                raise ValueError(f"{client['client']}/{name}: missing block {match.group(1)}")
            if block:
                rendered += block.split("\n")
        else:
            rendered.append(line)
    text = "\n".join(rendered).replace("{{invoke}}", client["invoke"])
    return ("---\n" + "\n".join(frontmatter) + "\n---\n"
            + HEADER.format(name=name) + "\n" + text + "\n")


def render_all(root):
    """Return {relative_path: text} for every generated file."""
    root = pathlib.Path(root)
    skills = sorted(p.name for p in (root / "skills-src").iterdir()
                    if (p / "SKILL.md").exists())
    clients = [parse_client_yaml(p.read_text())
               for p in sorted((root / "skills-src/clients").glob("*.yaml"))]
    out = {}
    for name in skills:
        fields, body = parse_skill((root / "skills-src" / name / "SKILL.md").read_text())
        if fields.get("name") != name:
            raise ValueError(f"skills-src/{name}: frontmatter name must match directory")
        for client in clients:
            rel = f"{client['tree']}/{name}/SKILL.md"
            out[rel] = render_skill(name, fields, body, client)
            if "openai_yaml" in client:
                out[f"{client['tree']}/{name}/agents/openai.yaml"] = \
                    client["openai_yaml"] + "\n"
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true",
                        help="exit non-zero naming drifted files; write nothing")
    parser.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent.parent))
    args = parser.parse_args(argv)
    root = pathlib.Path(args.root)
    generated = render_all(root)
    drifted = []
    for rel, text in sorted(generated.items()):
        path = root / rel
        if args.check:
            if not path.exists() or path.read_text() != text:
                drifted.append(rel)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
    if drifted:
        for rel in drifted:
            print(f"drifted: {rel}")
        print("Run: python3 tools/generate_skills.py")
        return 1
    print(f"{'checked' if args.check else 'wrote'} {len(generated)} generated files")
    return 0


if __name__ == "__main__":
    sys.exit(main())

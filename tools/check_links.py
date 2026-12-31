"""Check internal Markdown and HTML links in README.md and docs/.

Relative links must resolve to an existing file; #anchors must match a
heading in the target file (GitHub slug rules). External URLs
are counted and reported, never fetched, so CI stays deterministic.
Exit 1 and print file:line for every broken internal link.
"""
from html.parser import HTMLParser
import re
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HEADING = re.compile(r"^#{1,6}\s+(.*)$", re.M)
FENCE = re.compile(r"^```.*?^```", re.M | re.S)


def slug(text):
    # GitHub: lowercase, drop punctuation, then each space becomes a
    # hyphen. Punctuation between spaces (an em dash, say) therefore
    # leaves a double hyphen: "Experiment 1 — improve" anchors as
    # experiment-1--improve. Collapsing whitespace would not match.
    text = re.sub(r"[`*_~\[\]()]", "", text.strip().lower())
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def anchors(path, cache={}):
    if path not in cache:
        text = FENCE.sub("", path.read_text(encoding="utf8", errors="replace"))
        seen, found = {}, set()
        for heading in HEADING.findall(text):
            base = slug(heading)
            n = seen.get(base, 0)
            seen[base] = n + 1
            found.add(base if n == 0 else f"{base}-{n}")
        found.update(re.findall(r'<a name="([^"]+)"', text))
        cache[path] = found
    return cache[path]


class Navigation(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            target = dict(attrs).get("href")
            if target:
                self.links.append((self.getpos()[0], target))


def links(text):
    # Keep source line numbers intact when skipping fenced examples.
    text = FENCE.sub(lambda match: "\n" * match[0].count("\n"), text)
    for lineno, line in enumerate(text.splitlines(), 1):
        for target in LINK.findall(line):
            yield lineno, target
    page = Navigation()
    page.feed(re.sub(r"(`+)[^`\n]+\1", "", text))
    page.close()
    yield from page.links


def main():
    files = [ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md"))]
    broken, external, checked = [], 0, 0
    for path in files:
        text = path.read_text(encoding="utf8", errors="replace")
        for lineno, target in links(text):
            if target.startswith("//") or re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
                external += 1
                continue
            checked += 1
            file_part, _, anchor = target.partition("#")
            dest = path if not file_part else (path.parent / unquote(file_part)).resolve()
            if file_part and not dest.exists():
                broken.append(f"{path.relative_to(ROOT)}:{lineno}: missing file {target}")
            elif anchor and dest.suffix == ".md" and unquote(anchor) not in anchors(dest):
                broken.append(f"{path.relative_to(ROOT)}:{lineno}: missing anchor {target}")
    for item in broken:
        print("BROKEN", item)
    print(f"{checked} internal links checked in {len(files)} files, "
          f"{external} external links not fetched, {len(broken)} broken")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())

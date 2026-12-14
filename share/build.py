"""Build the offline sharing kit from an explicit list of public resources."""
from __future__ import annotations

import argparse
from html import escape
from io import BytesIO
from pathlib import Path
import re
from urllib.parse import urljoin
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
WEB = "https://github.com/bhaskar4006/engineering-factory/blob/main/"
DOCS = WEB + "docs/"
COVER = "images/what-if-ai-tested-its-own-ideas.png"
BANNER = "images/build-with-ai.png"
PAGES = (
    ("sessions/index.html", "Give each project a goal", "Practice two independent assignments."),
    ("java-sqs/index.html", "Retry an order", "Which message needs another attempt?"),
    ("contracts/index.html", "Test the coupon", "See what happens when two requests overlap."),
    ("iterations/report.html", "Explore 40 schedules", "Inspect a separate simulation with a 40-trial budget."),
    ("research/worksheet.html", "Compare your own experiments", "Enter paired measurements in the local worksheet."),
    ("iterations/sensitivity.html", "Change an assumption", "Revisit the article’s 37-trial simulation."),
    ("pipeline/demo.html", "Follow a release", "Read a simulated delivery timeline for each change."),
)
CREDIT = "What if AI tested its own ideas?"
LINKS = (
    ("Start the tutorial", "tutorial.md"),
    ("Ask an assistant to set up your project", "../INSTALL.md"),
    ("Map several repositories", "meta-repo.md"),
    ("Try all eight skills and meet the agents", "tutorial.md#open-the-instructions"),
    ("Set up Herdr", "herdr.md"),
    ("Check the math", "math.md"),
    ("Trace the research and acknowledgments", "appendix.md"),
)
SOURCE = ROOT / "docs" / "ideas.md"
TEXT = ROOT / "docs" / "ideas.txt"
ARCHIVE = ROOT / "share" / "engineering-factory-share-kit.zip"
LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
IMAGE = re.compile(r"!\[([^\]]+)\]\((images/[a-z0-9-]+\.png)\)")


def resource(path):
    item = ROOT / path
    if not item.is_relative_to(ROOT) or item.resolve() != item or not item.is_file():
        raise ValueError(f"Expected a regular file in the checkout at {path}")
    return item.read_bytes()


def inline(text):
    """Handle only the small set of inline elements used in the article."""
    text = escape(text.replace(r"\$", "$"))

    def link(match):
        url = urljoin(DOCS, match[2])
        if not url.startswith("https://"):
            raise ValueError("Article links must point to an HTTPS resource.")
        return f'<a href="{url}">{match[1]}</a>'

    text = LINK.sub(link, text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", text)


def render():
    blocks = resource(SOURCE.relative_to(ROOT)).decode().strip().split("\n\n")
    if COVER not in blocks[0] or blocks[1] != "# " + CREDIT:
        raise ValueError("Check the opening illustration and headline.")
    body, plain = [], []
    pictures = {BANNER, COVER}
    body.append(f'<img class="cover" src="{COVER}" alt="{CREDIT} One goal leads to parallel research and tests.">')
    for block in blocks[1:]:
        picture = IMAGE.fullmatch(block)
        if picture:
            alt, name = picture.groups()
            pictures.add(name)
            body.append(f'<img src="{name}" alt="{escape(alt)}">')
            continue
        if block.startswith("```"):
            if not block.endswith("```"):
                raise ValueError("Keep each command block together.")
            code = block.split("\n", 1)[1].removesuffix("\n```")
            body.append(f"<pre><code>{escape(code)}</code></pre>")
            plain.append(code)
            continue
        match = re.match(r"^(#{1,3}|>) (.*)$", block)
        tag, content = ("p", block)
        if match:
            marker, content = match.groups()
            tag = "blockquote" if marker == ">" else "h" + str(len(marker))
        # A LinkedIn paste needs real URLs instead of repository-relative navigation.
        if not (content.startswith("[Start with Herdr]") or content.startswith("[Copy the LinkedIn text]")):
            clean = LINK.sub(r"\1", content).replace("**", "").replace("`", "").replace(r"\$", "$")
            plain.append(clean)
        if not content.startswith("[Copy the LinkedIn text]"):
            body.append(f"<{tag}>{inline(content)}</{tag}>")
    plain.extend(f"{label}\n{urljoin(DOCS, path)}" for label, path in LINKS)
    article = "\n".join(body) + '\n<p class="return"><a href="index.html">Back to the sharing kit</a></p>'
    return "\n\n".join(plain) + "\n", article, pictures


def document(title, contents):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>{escape(title)} · Engineering Factory</title>
<style>
* {{ box-sizing:border-box }} body {{ margin:0; color:#22222e; background:white; font:18px/1.62 system-ui,sans-serif }}
main {{ width:min(100% - 36px, 740px); margin:0 auto; padding:28px 0 64px }}
h1,h2,h3 {{ line-height:1.2; text-wrap:balance; letter-spacing:-.025em }}
h1 {{ font-size:clamp(34px,6vw,54px) }} h2 {{ margin-top:1.8em; font-size:1.6em }}
a {{ color:#5521d9; text-underline-offset:.17em; overflow-wrap:anywhere }}
a:hover {{ color:#341389 }} a:focus-visible {{ outline:3px solid #682cff; outline-offset:3px }}
img {{ width:100%; display:block; height:auto; margin:28px auto }}
.cover {{ max-width:560px; margin:0 auto }} code {{ font-size:.91em; overflow-wrap:anywhere }}
blockquote, pre {{ background:#f6f2ff; padding:16px; border-left:4px solid #6b35ff; margin:20px 0 }}
pre {{ white-space:pre-wrap; overflow-wrap:anywhere; line-height:1.4 }}
ul {{ padding:0; list-style:none }} li {{ padding:.85em 0; border-top:1px solid #dddce7 }}
li a {{ font-weight:670 }} .label {{ font-weight:650; color:#5521d9; font-size:.9em }}
@page {{ margin:17mm }}
@media print {{
  body {{ font:11pt/1.42 Arial,sans-serif }} main {{ margin:0; padding:0; width:100% }}
  .cover {{ break-after:page; max-height:234mm; width:100%; object-fit:contain }}
  img {{ break-inside:avoid; width:86%; margin:14px auto }} h1 {{ font-size:26pt }}
  h1,h2,h3 {{ break-after:avoid }} pre,blockquote,p {{ break-inside:avoid }} .return {{ display:none }}
}}
</style>
</head>
<body><main>{contents}</main></body>
</html>
""".encode()


def entry_page():
    exercises = "".join(f'<li><a href="examples/{file}">{title}</a><br>{note}</li>' for file, title, note in PAGES)
    return document("Sharing kit", f"""
<p class="label">Engineering Factory · Offline edition</p>
<h1>{CREDIT}</h1>
<p><a href="article.html"><strong>Read the article</strong></a> ·
<a href="linkedin-article.txt">Copy the LinkedIn text</a> · <a href="posts.txt">Copy short posts</a></p>
<p>To save a PDF, open the article and choose <strong>Print → Save as PDF</strong> in your browser.</p>
<h2>Try the examples</h2>
<p>Keep the files together and enable JavaScript in your browser for the interactive examples. Use the sample data. Nothing is deployed.</p>
<ul>{exercises}</ul>
<h2>Share the lesson</h2>
<p>Use the first line of the text as the headline. Add the
<a href="{COVER}">opening graphic</a> first, and place the six diagrams as shown in the article.
An optional <a href="{BANNER}">wide banner</a> fits a landscape header.</p>
<p>Online · <a href="{DOCS}figures.md">Image descriptions and sharing tips</a> ·
<a href="{DOCS}tutorial.md">Try the agents and skills</a> · <a href="{DOCS}README.md">All guides</a></p>
""")


def build():
    text, article, pictures = render()
    contents = {
        "index.html": entry_page(),
        "article.html": document(CREDIT, article),
        "linkedin-article.txt": text.encode(),
        "posts.txt": resource("share/posts.txt"),
        "LICENSE": resource("LICENSE"),
    }
    for name in pictures:
        contents[name] = resource("docs/" + name)
    for filename, _, _ in PAGES:
        path = "examples/" + filename
        contents[path] = resource(path)
    result = BytesIO()
    with ZipFile(result, "w") as archive:
        for name, data in sorted(contents.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    return {TEXT: text.encode(), ARCHIVE: result.getvalue()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true", help="replace the generated article text and ZIP")
    options = cli.parse_args()
    for path, data in build().items():
        if path.resolve() != path:
            cli.error(f"Refusing linked output at {path.name}")
        if options.write:
            path.write_bytes(data)
        elif path == ARCHIVE:
            # zlib versions may use different encodings for identical files.
            with ZipFile(path) as old, ZipFile(BytesIO(data)) as new:
                if old.namelist() != new.namelist() or any(old.read(n) != new.read(n) for n in new.namelist()):
                    cli.error("Sharing kit is stale. Rebuild with --write.")
        elif path.read_bytes() != data:
            cli.error("Article text is stale. Rebuild with --write.")
        print("Wrote" if options.write else "Checked", path.relative_to(ROOT))


if __name__ == "__main__":
    main()

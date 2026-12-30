"""Check that the relative links and anchors of the repository's Markdown resolve.

usage: python3 tools/check_doc_links.py [FILE.md ...]

With no arguments it checks every Markdown file in the Git index. A relative link must name
a path in the index (a file, or a directory that holds one), and an anchor (`FILE.md#name` or
`#name`) must name a heading of that Markdown file, as GitHub derives anchors from headings,
or an `<a id>` or `<a name>` in it. External links (any with a scheme, such as https:) are
not fetched, and code spans and fenced code are skipped. Run by `make check-repository`.
"""

import os
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
from urllib.parse import unquote


FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*?)(?:[ \t]+#+)?[ \t]*$")
HTML_ANCHOR = re.compile(r"<a\s[^>]*?\b(?:id|name)\s*=\s*[\"']([^\"']+)[\"']", re.I)
CODE_SPAN = re.compile(r"(`+)(?!`).+?(?<!`)\1(?!`)", re.S)
# [text](target "title"): the text may hold one level of brackets and span lines; the
# target may hold one level of parentheses.
INLINE = re.compile(r"!?\[(?:[^\[\]]|\[[^\[\]]*\])*\]\(\s*(<[^>\n]*>|(?:[^\s()]|\([^\s()]*\))+)"
                    r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*\)")
REFERENCE = re.compile(r"^ {0,3}\[[^\]]+\]:[ \t]*(<[^>\n]*>|\S+)", re.M)
SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:")
LINE_ANCHOR = re.compile(r"L\d+(?:C\d+)?(?:-L\d+(?:C\d+)?)?")


def slug(text):
    """GitHub's anchor for a heading's text (github-slugger, after rendering)."""
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)  # a link or image keeps its text
    text = re.sub(r"<[^>]+>", "", text)                       # inline HTML
    text = text.replace("`", "").replace("*", "").lower()
    kept = [ch for ch in text
            if ch in " -" or unicodedata.category(ch)[0] in "LMN" or unicodedata.category(ch) == "Pc"]
    return "".join(kept).replace(" ", "-")


def strip_fences(text):
    """The text with fenced code blanked, keeping its line breaks."""
    out = []
    fence = None
    for line in text.split("\n"):
        marker = FENCE.match(line)
        if fence is None:
            if marker:
                fence = marker.group(1)
                line = ""
        else:
            if marker and marker.group(1)[0] == fence[0] and len(marker.group(1)) >= len(fence) \
                    and not line[marker.end():].strip():
                fence = None
            line = ""
        out.append(line)
    return "\n".join(out)


def blank_code(text):
    """The text with fenced code and code spans blanked, keeping its line breaks."""
    return CODE_SPAN.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), strip_fences(text))


def anchors(text):
    """The anchors a Markdown file defines: its headings' and its explicit HTML anchors."""
    found = set()
    counts = {}
    for line in strip_fences(text).split("\n"):
        heading = HEADING.match(line)
        if heading:
            name = slug(heading.group(2))
            if name in counts:
                counts[name] += 1
                found.add(f"{name}-{counts[name]}")
            else:
                counts[name] = 0
                found.add(name)
        found.update(HTML_ANCHOR.findall(line))
    return found


def links(text):
    """(line, target) for each inline link, image and reference definition outside code."""
    plain = blank_code(text)
    for pattern in (INLINE, REFERENCE):
        for match in pattern.finditer(plain):
            target = match.group(1)
            if target.startswith("<") and target.endswith(">"):
                target = target[1:-1]
            yield plain.count("\n", 0, match.start(1)) + 1, target


def tracked(root):
    """The paths in the Git index and the directories that hold them."""
    listing = subprocess.run(["git", "ls-files", "--cached", "--full-name", "-z"], cwd=root,
                             capture_output=True, check=True).stdout
    files = {os.fsdecode(path) for path in listing.split(b"\0") if path}
    directories = {"."}
    for path in files:
        parent = os.path.dirname(path)
        while parent and parent not in directories:
            directories.add(parent)
            parent = os.path.dirname(parent)
    return files, directories


def check(root, names=None, out=sys.stdout, err=sys.stderr):
    """Report each link that does not resolve; return 1 if any, else 0 (2 without Git)."""
    root = Path(root)
    try:
        files, directories = tracked(root)
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"doc links: cannot read the Git index: {error}", file=err)
        return 2
    if names is None:
        names = sorted(path for path in files if path.endswith(".md"))
    cache = {}

    def defined(path):
        if path not in cache:
            cache[path] = anchors((root / path).read_text(encoding="utf-8"))
        return cache[path]

    problems = []
    count = 0
    for name in names:
        name = os.path.normpath(name)
        text = (root / name).read_text(encoding="utf-8")
        for line, target in links(text):
            if SCHEME.match(target) or target.startswith("//"):
                continue
            count += 1
            path, _, anchor = target.partition("#")
            path = unquote(path)
            if not path:
                resolved = name
            elif path.startswith("/"):
                resolved = os.path.normpath(path.lstrip("/"))
            else:
                resolved = os.path.normpath(os.path.join(os.path.dirname(name), path))
            if resolved.startswith("..") or (resolved not in files and resolved not in directories):
                problems.append(f"{name}:{line}: {target}: no such tracked path")
                continue
            if anchor and resolved in files and resolved.endswith(".md"):
                anchor = unquote(anchor)
                if anchor not in defined(resolved) and anchor.lower() not in defined(resolved):
                    problems.append(f"{name}:{line}: {target}: no such anchor in {resolved}")
            # Anchors into other files can only be line ranges; GitHub checks nothing else.
            elif anchor and resolved in files and not LINE_ANCHOR.fullmatch(anchor):
                problems.append(f"{name}:{line}: {target}: anchor into a file that is not Markdown")
    for problem in problems:
        print(problem, file=err)
    if problems:
        print(f"doc links: {len(problems)} of {count} relative links do not resolve", file=err)
        return 1
    print(f"doc links: {count} relative links in {len(names)} Markdown files resolve", file=out)
    return 0


if __name__ == "__main__":
    sys.exit(check(Path(__file__).resolve().parent.parent, sys.argv[1:] or None))

"""Build the static page directory after Hugo has populated public/."""
import json
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

ROOT = Path("public/page")


class Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self.in_title = self.hugo = self.redirect = False

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        if tag == "meta":
            a = {k: (v or "").lower() for k, v in attrs}
            self.hugo |= a.get("name") == "generator" and a.get("content", "").startswith("hugo")
            self.redirect |= a.get("http-equiv") == "refresh"

    def handle_data(self, data):
        if self.in_title:
            self.title += data

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False


def pages():
    for file in sorted(ROOT.rglob("*")):
        path = file.relative_to(ROOT)
        if (file.suffix.lower() not in (".html", ".htm") or path == Path("index.html")
                or any(p.startswith(".") for p in path.parts)
                or file.is_symlink() or not file.is_file()):
            continue
        head = Head()
        with file.open(encoding="utf-8-sig", errors="replace") as stream:
            head.feed(stream.read(65536).split("</head>")[0])
        # Keep user pages even in numbered folders. Hugo's first page is an alias.
        if (len(path.parts) == 2 and path.parts[0].isdigit() and path.name == "index.html"
                and (head.hugo or head.redirect)):
            continue
        stamp = subprocess.check_output(
            ["git", "--literal-pathspecs", "log", "-1", "--format=%ct", "--", str(file)],
            text=True).strip()
        yield dict(path=path.as_posix(), url="./" + quote(path.as_posix()),
                   title=" ".join(head.title.split()) or path.stem,
                   size=file.stat().st_size, time=int(stamp or file.stat().st_mtime))


if __name__ == "__main__":
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    data = json.dumps(list(pages()), ensure_ascii=False).replace("<", "\\u003c")
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / "index.html").write_text(template.replace("/*PAGES*/[]", data), encoding="utf-8")

"""Egyszeri HTML -> Markdown konvertálás (pip install markdownify beautifulsoup4).
Használat: python tools/html2md.py <html_gyökér> <cél_mappa>"""
import re, sys
from pathlib import Path
from bs4 import BeautifulSoup
from markdownify import MarkdownConverter

src_root, out_root = Path(sys.argv[1]), Path(sys.argv[2])
LANG = {"python": "python", "html": "html", "useful_commands": "bash"}
FENCE = "`" * 3

class Conv(MarkdownConverter):
    def convert_pre(self, el, text, parent_tags=None, **kw):
        lang = self.options.get("lang", "")
        return "\n\n" + FENCE + lang + "\n" + el.get_text().strip("\n") + "\n" + FENCE + "\n\n"

    def convert_div(self, el, text, parent_tags=None, **kw):
        if "code" in (el.get("class") or []):          # <div class="code"> = kódrészlet
            code = el.get_text().strip()
            if el.parent is not None and el.parent.name == "li":
                return "`" + code + "`"
            return "\n\n" + FENCE + "bash\n" + code + "\n" + FENCE + "\n\n"
        return "\n\n" + text.strip() + "\n\n"

    def convert_img(self, el, text, parent_tags=None, **kw):
        src = el.get("src", "")
        m = re.search(r"/sources/(?:[^/]+/)*([^/]+)$", src)
        if m and not src.startswith("http"):
            src = m.group(1)                           # abszolút útvonal -> relatív
        return "![" + el.get("alt", "") + "](" + src + ")"

for f in sorted(src_root.rglob("*.html")):
    if f.stat().st_size == 0:
        continue
    soup = BeautifulSoup(f.read_text(encoding="utf-8"), "html.parser")
    for t in soup(["style", "script", "head", "title"]):
        t.decompose()
    lang = LANG.get(f.parent.name, "")
    md = Conv(heading_style="ATX", bullets="-", strong_em_symbol="*", lang=lang).convert_soup(soup.body or soup)
    md = re.sub(r"\n{3,}", "\n\n", md).strip() + "\n"
    out = out_root / f.relative_to(src_root).with_suffix(".md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    print(f"{str(f.relative_to(src_root)):50s} {f.stat().st_size:6d} -> {len(md):6d} B")

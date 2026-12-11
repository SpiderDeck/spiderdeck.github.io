#!/usr/bin/env python3
"""SpiderDeck site builder.
  writeups/*.md  -> themed HTML pages + homepage cards + archive page
  reports/*.pdf  -> view-only viewer pages (the PDF itself is never published)
Runs automatically on GitHub (.github/workflows/build.yml). Optional local run: python build.py"""
import datetime, html, json, re, shutil
from pathlib import Path
import markdown

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "_site"
TPL = ROOT / "templates"
YEAR = str(datetime.date.today().year)
AUTHOR = "Aniket Jopre"
SEV = {"critical": "#ff2d3d", "high": "#ffe600", "medium": "#19e3ff", "low": "#ff8fd8", "info": "#ffffff"}
CARD = ["#19e3ff", "#ffe600", "#ff8fd8"]  # colour = issue number % 3
MAX_CARDS = 6


def esc(s): return html.escape(str(s), quote=True)
def slugify(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "item"
def strip_date(stem): return re.sub(r"^\d{4}-\d{2}-\d{2}[-_ ]?", "", stem)
def nice(d): return f"{d.strftime('%b')} {d.day}, {d.year}"


def kv(text):
    out = {}
    for line in text.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            out[k.strip().lower()] = v.strip().strip("\"'")
    return out


def split_meta(text):
    text = text.lstrip("\ufeff")
    m = re.match(r"---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|$)", text, re.S)
    return (kv(m.group(1)), text[m.end():]) if m else ({}, text)


def get_date(stem, meta):
    for c in (meta.get("date", ""), stem[:10]):
        try:
            return datetime.date.fromisoformat(c[:10])
        except ValueError:
            pass
    return datetime.date.today()


def fill(tpl, **kw):
    last = [k for k in ("CONTENT", "PAGES_JSON") if k in kw]
    for k, v in kw.items():
        if k not in last:
            tpl = tpl.replace(f"%%{k}%%", v)
    for k in last:
        tpl = tpl.replace(f"%%{k}%%", kw[k])
    return tpl


def shell(name, root, **kw):
    tpl = (TPL / name).read_text(encoding="utf-8")
    header = (TPL / "header.html").read_text(encoding="utf-8").replace("%%ROOT%%", root)
    css = (TPL / "style.css").read_text(encoding="utf-8")
    return fill(tpl, CSS=css, HEADER=header, ROOT=root, YEAR=YEAR, **kw)


def build_writeups():
    posts, seen = [], set()
    for f in sorted((ROOT / "writeups").glob("*.md")):
        if f.name.lower().startswith(("readme", "_")):
            continue
        meta, body = split_meta(f.read_text(encoding="utf-8"))
        h1 = re.match(r"\s*#[ \t]+(.+?)[ \t]*\r?\n", body)
        title = meta.get("title") or (h1.group(1).strip() if h1 else strip_date(f.stem).replace("-", " ").title())
        if h1 and h1.group(1).strip() == title:
            body = body[h1.end():]
        content = markdown.markdown(body, extensions=["tables", "fenced_code", "sane_lists"])
        content = re.sub(r"\{sev:(critical|high|medium|low|info)\}",
                         lambda m: '<span class="sev %s">%s</span>' % (m.group(1).lower(), m.group(1).upper()),
                         content, flags=re.I)
        content = re.sub(r'(src=")/?assets/', r"\1../assets/", content)
        summary = meta.get("summary") or meta.get("description")
        if not summary:
            p = re.search(r"<p>(.*?)</p>", content, re.S)
            summary = html.unescape(re.sub(r"<[^>]+>", "", p.group(1))).strip() if p else title
            if len(summary) > 140:
                summary = summary[:137].rsplit(" ", 1)[0] + "..."
        slug = slugify(meta.get("slug") or strip_date(f.stem))
        while slug in seen:
            slug += "-2"
        seen.add(slug)
        posts.append(dict(title=title, summary=summary, date=get_date(f.stem, meta), slug=slug,
                          cat=meta.get("category") or "Writeups", content=content, stem=f.stem))
    posts.sort(key=lambda p: (p["date"], p["stem"]))
    for n, p in enumerate(posts, 1):
        p["n"] = n
    posts.reverse()
    (OUT / "writeups").mkdir(parents=True, exist_ok=True)
    for p in posts:
        page = shell("post.html", "../", TITLE=esc(p["title"]), DESCRIPTION=esc(p["summary"]),
                     BYLINE='<p class="byline">By %s &middot; %s</p>' % (AUTHOR, nice(p["date"])), CONTENT=p["content"])
        (OUT / "writeups" / (p["slug"] + ".html")).write_text(page, encoding="utf-8")
    items = "".join('<li><span class="date">%s &middot; %s</span><a href="%s.html">%s</a><p>%s</p></li>'
                    % (nice(p["date"]), esc(p["cat"]), p["slug"], esc(p["title"]), esc(p["summary"])) for p in posts)
    listing = '<ul class="archive">%s</ul>' % items if posts else "<p>No catches yet.</p>"
    arch = shell("post.html", "../", TITLE="All catches", DESCRIPTION="All SpiderDeck catches: writeups and research.",
                 BYLINE="", CONTENT=listing)
    (OUT / "writeups" / "index.html").write_text(arch, encoding="utf-8")
    return posts


def build_reports():
    pdfs = sorted((ROOT / "reports").glob("*.pdf"), reverse=True)
    reps = []
    if not pdfs:
        return reps
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    from PIL import Image
    for f in pdfs:
        sc = f.with_suffix(".txt")
        side = kv(sc.read_text(encoding="utf-8")) if sc.exists() else {}
        title = side.get("title") or strip_date(f.stem).replace("-", " ").replace("_", " ").title()
        sev = side.get("severity", "").lower()
        sev = sev if sev in SEV else ""
        slug = slugify(strip_date(f.stem))
        folder = OUT / "reports" / slug
        folder.mkdir(parents=True, exist_ok=True)
        urls = []
        for i, pg in enumerate(fitz.open(f), 1):
            if i > 80:
                break
            s = min(2.0, 1400 / pg.rect.width)
            pix = pg.get_pixmap(matrix=fitz.Matrix(s, s), alpha=False)
            Image.frombytes("RGB", (pix.width, pix.height), pix.samples).save(
                folder / ("page-%02d.webp" % i), "WEBP", quality=80)
            urls.append("%s/page-%02d.webp" % (slug, i))
        meta = side.get("meta", "")
        badge = '<span class="sev %s">%s</span>' % (sev, sev.upper()) if sev else ""
        page = shell("report.html", "../", TITLE=esc(title), DESCRIPTION=esc(side.get("description") or meta or title),
                     SEVBADGE=badge, META=esc(meta), PAGECOUNT=str(len(urls)), PAGES_JSON=json.dumps(urls))
        (OUT / "reports" / (slug + ".html")).write_text(page, encoding="utf-8")
        reps.append(dict(title=title, sev=sev, meta=meta, slug=slug))
    return reps


def card(p):
    return ('<div class="card" style="flex:1 1 300px;background:%s;border:4px solid #0b0b14;box-shadow:8px 8px 0 #0b0b14;padding:24px;display:flex;flex-direction:column;gap:12px;box-sizing:border-box">'
            '<div style="display:flex;justify-content:space-between;font-size:13px;font-weight:700"><span>CATCH #%03d</span><span>%s</span></div>'
            '<h3 style="margin:0;font-family:Bangers,sans-serif;font-weight:400;font-size:32px;letter-spacing:0.03em;line-height:1.05">%s</h3>'
            '<p style="margin:0;font-size:15px;line-height:1.6;font-weight:500">%s</p>'
            '<a class="cbtn" href="writeups/%s.html" style="align-self:flex-start;background:#0b0b14;color:#ffffff;padding:10px 18px;min-height:44px;box-sizing:border-box">OPEN THE CATCH &rarr;</a></div>'
            % (CARD[p["n"] % 3], p["n"], esc(p["cat"]), esc(p["title"]), esc(p["summary"]), p["slug"]))


def row(r, last):
    border = "" if last else "border-bottom:4px solid #0b0b14"
    return ('<div class="rrow" style="display:flex;align-items:center;gap:20px;flex-wrap:wrap;padding:20px 24px;%s">'
            '<span style="font-family:Bangers,sans-serif;font-size:24px;background:%s;border:3px solid #0b0b14;padding:2px 14px;min-width:96px;text-align:center">%s</span>'
            '<div style="flex:1 1 300px"><div style="font-weight:700;font-size:18px">%s</div><div style="font-size:14px;margin-top:4px;color:#475569">%s</div></div>'
            '<a class="go" href="reports/%s.html" style="text-decoration:underline;display:inline-block">VIEW REPORT &rarr;</a></div>'
            % (border, SEV.get(r["sev"], "#ffffff"), (r["sev"] or "report").upper(), esc(r["title"]), esc(r["meta"]), r["slug"]))


def inject(text, name, content):
    pat = re.compile(r"(<!--%s:START-->).*?(<!--%s:END-->)" % (name, name), re.S)
    if not pat.search(text):
        print("WARNING: marker <!--%s:START--> not found in index.html, section not updated" % name)
        return text
    return pat.sub(lambda m: m.group(1) + "\n" + content + "\n" + m.group(2), text)


def build_home(posts, reps):
    text = (ROOT / "index.html").read_text(encoding="utf-8")
    cards = "\n".join(card(p) for p in posts[:MAX_CARDS]) or '<p style="margin:0;font-weight:700">The first catch is coming soon.</p>'
    rows = "\n".join(row(r, i == len(reps) - 1) for i, r in enumerate(reps)) or '<div style="padding:20px 24px;font-weight:700">First report coming soon.</div>'
    text = inject(text, "WRITEUPS", cards)
    text = inject(text, "REPORTS", rows)
    (OUT / "index.html").write_text(text, encoding="utf-8")


def copy_static():
    for f in ROOT.iterdir():
        if f.is_file() and (f.suffix.lower() in {".png", ".jpg", ".jpeg", ".svg", ".ico", ".webp", ".txt", ".xml"}
                            or f.name in {"CNAME", "404.html"}):
            shutil.copy(f, OUT / f.name)
    if (ROOT / "assets").exists():
        shutil.copytree(ROOT / "assets", OUT / "assets", dirs_exist_ok=True)
    (OUT / ".nojekyll").write_text("")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    copy_static()
    posts = build_writeups()
    reps = build_reports()
    build_home(posts, reps)
    print("Built %d writeup(s) and %d report(s) into %s" % (len(posts), len(reps), OUT))


if __name__ == "__main__":
    main()

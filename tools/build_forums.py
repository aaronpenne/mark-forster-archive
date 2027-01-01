#!/usr/bin/env python3
"""Turn captured forum pages into browsable archive pages.

    python3 tools/build_forums.py CAPTURE_DIR

Reads the output of capture.py and rewrites _topics/, forum/ and fv-forum/.
Posts judged to be spam are left out and listed in removed-spam.tsv, so a
wrong call can be looked up on the original and undone.
"""
import gzip
import hashlib
import html
import json
import re
import shutil
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

from bs4 import BeautifulSoup, NavigableString

import capture

REPO = Path(__file__).resolve().parent.parent
ROOT = "http://markforster.squarespace.com"
OWN = re.compile(r"^(www\.)?markforster\.(net|squarespace\.com)$")
FORUMS = {"forum": "General Forum", "fv-forum": "FV and FVP Forum"}
KEEP = {"a", "br", "b", "i", "em", "strong", "p", "ul", "ol", "li", "blockquote", "u", "s", "sub", "sup",
        "h2", "h3", "h4", "h5", "h6", "hr", "pre", "code", "table", "tbody", "thead", "tr", "td", "th"}
# Category numbers used in the original's oldest links.
CATEGORIES = {
    "166609": "getting-going-again", "168784": "caffeine", "75353": "getting-to-your-goals", "75905": "dieting",
    "76372": "brainbuilder-roadtest", "77921": "journalling-road-test", "81951": "note-taking-software",
    "89062": "fitness", "90409": "resistance-principle", "92107": "advertisement-income",
}
# Front pages, by original address.
FRONTS = {"": "/blog/", "blog": "/blog/", "blog-archive": "/archive/", "forum": "/forum/", "fv-forum": "/fv-forum/"}
# Posts Mark renamed, which left links to the old address broken on the original.
RENAMED = {
    "the-final-version-perfected-fvp.html": "the-final-version-perfected-fvp-instructions-reposted.html",
    "the-revised-autofocus-system.html": "the-revised-autofocus-system-autofocus-3.html",
}
SPAM_ERA = datetime(2025, 3, 1)
SPAM = re.compile(
    r"\b(viagra|cialis|tramadol|sildenafil|tadalafil|zopiclone?|modafinil|armodafinil|xanax|ambien"
    r"|lorazepam|alprazolam|clonazepam|klonopin|valium|diazepam|adderall|ritalin|phentermine"
    r"|levitra|kamagra|ozempic|pr[eé]gabaline?|lyrica|oxycodone|hydrocodone|casino|payday loans?"
    r"|escorts?|togel|slot gacor|replica watches|ordonnance|senza ricetta|sin receta|rezeptfrei)\b"
    r"|WA 08\d\d", re.I)

# Read by hand on 2026-12-31: every topic started from this date on is an advert.
LAST_REAL_TOPIC = datetime(2026, 3, 20)
GAME_ADS = re.compile(r"mmoexp|u4gm|rsvsr|nba2king|eld\.gg|rsorder|diablo 4 gold", re.I)
CHECKED_SPAM = {"/forum/post/2800220", "/forum/post/2800221", "/forum/post/2800222",
                "/fv-forum/post/2801872", "post2802503"}

# Only applied to posts since the spam began: investment scams, and posts that are nothing but a link.
LATE_SPAM = re.compile(r"(stolen|lost|recover\w*)\W+(my |your |their )?(crypto|bitcoin|funds)|pocket option", re.I)


def only_link(text):
    return "http" in text and not re.sub(r"<[^>]*>|https?://\S+|\W", "", text)


def baseurl():
    return re.search(r'^baseurl: "(.*)"', (REPO / "_config.yml").read_text(), re.M)[1]


def blog_paths():
    """Original blog path -> address in the archive."""
    found = {}
    for f in (REPO / "_posts").iterdir():
        head = f.read_text(encoding="utf-8").split("\n---\n")[0]
        url = re.search(r'^original_url: "(.*)"', head, re.M)[1]
        day = re.search(r"^date: (\d{4})-(\d\d)-(\d\d)", head, re.M)
        found[urlparse(url).path] = "/{}/{}/{}/{}/".format(*day.groups(), f.stem[11:])
    return found


class Builder:
    def __init__(self, capture):
        self.raw = Path(capture) / "raw"
        rows = map(json.loads, (Path(capture) / "manifest.jsonl").read_text().splitlines())
        self.saved = {r["url"] for r in rows if r["status"] == 200}
        self.files = {unquote(u): u for u in self.saved if u.startswith(("/storage/", "/picture/"))}
        self.base = baseurl()
        self.blog = blog_paths()
        self.slugs = defaultdict(list)
        for path, address in self.blog.items():
            self.slugs[path.rsplit("/", 1)[1]].append(address)
        self.topics = {"/{}/post/{}".format(*f.stem.rsplit("-", 1)) for f in (REPO / "_topics").glob("*.html")}
        self.replies = {}
        for f in (REPO / "_topics").glob("*.html"):
            for n in re.findall(r'<div class="comment[^>]* id="post(\d+)"', f.read_text(encoding="utf-8")):
                self.replies[n] = "/{}/post/{}/#post{}".format(*f.stem.rsplit("-", 1), n)
        self.pages = {re.search(r'^permalink: "(.*)"', f.read_text(encoding="utf-8"), re.M)[1]
                      for f in (REPO / "pages").glob("*.html")}
        self.removed = []

    def page(self, url):
        name = hashlib.sha1(url.encode()).hexdigest() + ".gz"
        return BeautifulSoup(gzip.decompress((self.raw / name).read_bytes()), "lxml")

    def file(self, href):
        """Archive address of an image or download, if it was saved."""
        u = urlparse(href.strip())
        path = unquote(u.path).rstrip(",")
        if (not u.netloc or OWN.match(u.netloc)) and path in self.files:
            return self.base + quote(path)

    def display(self, href):
        """Archive address for the original's old /display/ links."""
        u = urlparse(href)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if "/display/ShowImage" in href:
            image = re.search(r"imageUrl=([^&']+)", href)
            return self.file(unquote(image[1])) if image else None
        if u.netloc and not OWN.match(u.netloc):
            return None
        if u.path == "/display/Search":
            return f"{self.base}/search/?q={quote(q.get('searchQuery', ''))}"
        if u.path == "/display/ShowJournal":
            category = CATEGORIES.get(q.get("categoryId"))
            return f"{self.base}/blog/category/{category}/" if category else f"{self.base}/blog/"
        if u.path == "/display/ShowPost":
            return self.link(f"/forum/post/{q.get('postId')}")

    def copy_files(self):
        """Put every saved image and download at its original address."""
        for path, url in self.files.items():
            target = REPO / path.lstrip("/")
            target.parent.mkdir(parents=True, exist_ok=True)
            name = hashlib.sha1(url.encode()).hexdigest() + ".gz"
            target.write_bytes(gzip.decompress((self.raw / name).read_bytes()))

    def link(self, href):
        href = re.sub(r"^(\.\./)+", "/", href.strip())
        if "markforster" in href:
            href = re.sub(r"""[).,:;"'\]>*/]+$""", "", href)  # punctuation typed after a link
        try:
            u = urlparse(href)
        except ValueError:
            return None
        if saved := self.file(href) or self.display(href):
            return saved
        if re.search(r"[<>\s]", href.strip()):
            return None
        if u.scheme not in ("", "http", "https", "mailto") or (not u.scheme and not href.startswith("/")):
            return None
        if u.scheme and not OWN.match(u.netloc):
            return href
        path = re.sub(r"\.html/$", ".html", re.sub(r";jsessionid=[^/?]*", "", u.path))
        if path.strip("/") in FRONTS:
            return self.base + FRONTS[path.strip("/")]
        if path in self.blog:
            return self.base + self.blog[path]
        name = path.rsplit("/", 1)[-1]
        if path.startswith("/blog/") and len(moved := self.slugs.get(RENAMED.get(name, name), ())) == 1:
            return self.base + moved[0]  # the original changed the post's date and broke its links
        page = path if path.endswith(".html") else path.rstrip("/") + "/"
        if page in self.pages:
            return self.base + page
        if re.match(r"^/(fv-)?forum/post/\d+$", path) and path in self.topics:
            return f"{self.base}{path}/" + (f"#{u.fragment}" if u.fragment else "")
        if "forum/post/" in path and (number := path.rsplit("/", 1)[1]) in self.replies:
            return self.base + self.replies[number]
        return ROOT + path + (f"?{u.query}" if u.query else "")

    def clean(self, el):
        """Keep simple formatting and links; show anything else as its text."""
        out = []
        for node in el.children if el else []:
            if isinstance(node, NavigableString):
                if type(node) is NavigableString:
                    out.append(html.escape(str(node), quote=False))
            elif node.name in ("script", "style"):
                continue
            elif node.name in ("br", "hr"):
                out.append(f"<{node.name}>")
            elif node.name == "img" and "inline-icon" not in node.get("class", []):
                src = node.get("src", "")
                if re.search(r"file:|rs6\.net|update_client_images", src):
                    continue  # a path on the writer's own computer, a tracker, or a broken advert
                src = self.file(src) or (src if urlparse(src).netloc else ROOT + src)
                out.append(f'<img src="{html.escape(src)}" alt="{html.escape(node.get("alt", ""))}" loading="lazy">')
            elif node.name in ("iframe", "embed"):
                if src := self.link(node.get("src", "")):
                    out.append(f'<a href="{html.escape(src)}">Embedded media</a>')
            elif node.name == "div" and node.find_parent(class_="body"):
                out.append(f"<div>{self.clean(node)}</div>")
            elif node.name == "a" and (href := self.link(node.get("href", ""))):
                out.append(f'<a href="{html.escape(href)}">{self.clean(node)}</a>')
            elif node.name in KEEP and node.name != "a":
                out.append(f"<{node.name}>{self.clean(node)}</{node.name}>")
            else:
                out.append(self.clean(node))
        return "".join(out).strip() if el.name == "div" else "".join(out)

    def posts(self, url):
        """Every post in a topic, across its pages, in order."""
        pages = [url] + sorted((u for u in self.saved if u.startswith(url + "?currentPage=")),
                               key=lambda u: int(u.rsplit("=", 1)[1]))
        seen, title = {}, ""
        for page in pages:
            soup = self.page(page)
            head = soup.select_one("h2.document-title")
            title = title or (head.get_text(" ", strip=True).split(">", 1)[-1].strip() if head else "")
            for c in soup.select(".discussion-comment-thread .comment"):
                sig = " ".join(c.select_one(".signature").get_text(" ", strip=True).split())
                when, _, who = sig.partition(" | ")
                body = c.select_one(".body")
                seen[c["id"]] = {
                    "id": c["id"], "author": who.strip() or "Anonymous",
                    "date": datetime.strptime(when.strip(), "%B %d, %Y at %H:%M"),
                    "html": self.clean(body), "text": body.get_text(" ", strip=True),
                }
        return title, list(seen.values())

    @staticmethod
    def stamp(p):
        return f'{p["date"]:%B} {p["date"].day}, {p["date"].year} at {p["date"].hour}:{p["date"]:%M}'

    def opening(self, title, p):
        return (f'<article id="{p["id"]}">\n<h1>{html.escape(title)}</h1>\n'
                f'<p class="meta"><time datetime="{p["date"]:%Y-%m-%d}">{self.stamp(p)}</time>'
                f' | <b class="author">{html.escape(p["author"])}</b></p>\n'
                f'<div class="body"><p>{p["html"]}</p></div>\n</article>')

    def reply(self, p):
        mark = " by-mark" if p["author"] == "Mark Forster" else ""
        return (f'<div class="comment{mark}" id="{p["id"]}"><div class="body"><p>{p["html"]}</p></div>'
                f'<p class="signature">{self.stamp(p)} | <b>{html.escape(p["author"])}</b></p></div>')

    def is_spam(self, title, post):
        if post["date"] >= SPAM_ERA and (LATE_SPAM.search(post["text"]) or only_link(post["text"])):
            return True
        if SPAM.search(title) or SPAM.search(post["text"]) or SPAM.search(post["author"]):
            return post["date"] >= SPAM_ERA or len(SPAM.findall(title + " " + post["text"])) > 2
        return False

    def advert(self, url, title, first):
        """True for a whole topic that is spam."""
        return (first["date"] >= LAST_REAL_TOPIC or url in CHECKED_SPAM
                or first["date"] >= SPAM_ERA and GAME_ADS.search(title))

    def complete(self, url):
        """True once every page of a topic is saved."""
        pages = capture.last_page(gzip.decompress(
            (self.raw / (hashlib.sha1(url.encode()).hexdigest() + ".gz")).read_bytes()))
        return all(f"{url}?currentPage={n}" in self.saved for n in range(2, pages + 1))

    def listed(self):
        """Topics on the saved list pages that the archive should hold, by forum."""
        found = defaultdict(set)
        for page in self.saved:
            if m := re.match(r"^/((?:fv-)?forum)/\?currentPage=", page):
                raw = gzip.decompress((self.raw / (hashlib.sha1(page.encode()).hexdigest() + ".gz")).read_bytes())
                found[m[1]] |= {u for u, started, replies in capture.rows(raw)
                                if started < capture.SPAM_ERA or replies}
        return found

    def build(self):
        self.wanted = self.listed()
        self.topics = {u for u in set().union(*self.wanted.values()) & self.saved if self.complete(u)}
        out = REPO / "_topics"
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir()
        listing = {f: [] for f in FORUMS}
        for url in sorted(self.topics, key=lambda u: int(u.rsplit("/", 1)[1])):
            forum, number = url.split("/")[1], url.rsplit("/", 1)[1]
            title, posts = self.posts(url)
            if self.advert(url, title, posts[0]):
                self.removed.append((url, "topic", posts[0]["date"].date()))
                continue
            good = []
            for p in posts:
                if p["id"] in CHECKED_SPAM or self.is_spam(title if p is posts[0] else "", p):
                    self.removed.append((url, p["id"], p["date"].date()))
                else:
                    good.append(p)
            if not good or good[0] is not posts[0]:
                if good:
                    self.removed.append((url, "topic", posts[0]["date"].date()))
                continue
            first, last = good[0], good[-1]
            meta = {"title": title or "Untitled", "forum": forum, "forum_title": FORUMS[forum],
                    "started": first["date"].strftime("%Y-%m-%d"), "author": first["author"],
                    "permalink": f"{url}/", "original_url": ROOT + url}
            body = "\n".join([self.opening(meta["title"], first), *map(self.reply, good[1:])])
            head = "\n".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in meta.items())
            (out / f"{forum}-{number}.html").write_text(
                f"---\n{head}\n---\n{{% raw %}}{body.replace('{% endraw %}', '')}{{% endraw %}}\n", encoding="utf-8")
            listing[forum].append((first["date"], last["date"], url, meta["title"], first["author"], len(good) - 1))
        for forum, topics in listing.items():
            self.lists(forum, topics)
        with (REPO / "tools" / "removed-spam.tsv").open("w", encoding="utf-8") as f:
            f.writelines("\t".join(" ".join(str(x).split()) for x in r) + "\n" for r in self.removed)
        print({f: len(t) for f, t in listing.items()}, "removed", len(self.removed))

    def lists(self, forum, topics):
        """One page of topics per year, newest first, with the latest year in front."""
        where = REPO / forum
        waiting = len(self.wanted[forum] - self.topics)
        note = (f"<p><i>Archive note: this forum is still being restored. "
                f"About {waiting:,} more topics are being added. "
                f'Until then they are on the <a href="{ROOT}/{forum}/">original site</a>.</i></p>\n') if waiting else ""
        shutil.rmtree(where, ignore_errors=True)
        years = defaultdict(list)
        for t in topics:
            years[t[0].year].append(t)
        order = sorted(years, reverse=True) or [""]
        for i, year in enumerate(order):
            nav = " | ".join(
                f"<b>{y}</b>" if y == year else f'<a href="{self.base}/{forum}/{"" if j == 0 else f"{y}/"}">{y}</a>'
                for j, y in enumerate(order))
            table = "\n".join(
                f'<tr><td><a href="{self.base}{url}/">{html.escape(title)}</a><span>by {html.escape(who)}</span></td>'
                f"<td>{replies}</td><td>{last:%b} {last.day}, {last.year}</td></tr>"
                for first, last, url, title, who, replies in sorted(years[year], key=lambda t: t[1], reverse=True))
            target = where / ("index.html" if i == 0 else f"{year}/index.html")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(
                f'---\nlayout: default\ntitle: "{FORUMS[forum]}{f", topics from {year}" if year else ""}"\nforum: {forum}\n---\n{{% raw %}}'
                f'<h1>{FORUMS[forum]}</h1>\n<p>{len(topics):,} topics, by the year they started.</p>\n{note}'
                f'<p class="post-nav">{nav if topics else ""}</p>\n<table class="topics">\n<thead><tr><th>Topic</th><th>Replies</th>'
                f"<th>Last post</th></tr></thead>\n<tbody>\n{table}\n</tbody>\n</table>{{% endraw %}}\n", encoding="utf-8")


if __name__ == "__main__":
    Builder(sys.argv[1]).build()

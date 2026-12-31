#!/usr/bin/env python3
"""Build the search index in assets/search/ from the built site.

Run `jekyll build` first, then `python3 tools/build_search.py [SITE_DIR]`.
Reads posts and forum topics (an <article> plus div.comment blocks) and the
standalone pages listed in pages/, apart from the category lists.
assets/search.js reads these files:

meta.json  pages    [url, title, kind (0 post, 1 forum topic, 2 page), index of first entry, reply anchors or 0]
           entries  parallel lists: author, day (since 2000-01-01, -1 if undated), length
           systems  [name, entry numbers as gaps]
           common   words kept in their own shard and optional in a query
vocab.txt  one "word count" per line
N.json     {word: [entry gap, n, n position gaps, ...]} for hash(word) = N
wN.json    the same for the Nth common word
Entry 0 of a page is its opening text; the rest are its comments or replies.
"""
import datetime
import json
import pathlib
import re
import sys
import unicodedata
from collections import defaultdict
from html.parser import HTMLParser

import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "search"
SHARDS = 256
EPOCH = datetime.date(2000, 1, 1)
VOID = {"area", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}
INLINE = {"a", "abbr", "b", "code", "del", "em", "i", "ins", "s", "small", "span", "strong", "sub", "sup", "u"}
COMMON = (
    "a about all also am an and any are as at be been but by can could did do does for from get had has "
    "have he her his how i if im in is it its ive just like me more my no not of on one or our out so some than "
    "that the their them then there these they this to up us was we were what when which who will with would "
    "you your"
).split()


class Page(HTMLParser):
    """Collects the article and comments of one page."""

    def __init__(self, whole=False):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.whole = whole
        self.name = ""
        self.title = self.date = self.author = ""
        self.entries = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        role = None
        if tag == "article" or (tag == "main" and self.whole):
            role = "text" if tag == "main" else None
            self.entries.append({"id": "", "text": [], "signature": []})
        elif "comment" in classes and self.entries:
            role = "comment"
            self.entries.append({"id": attrs.get("id") or "", "text": [], "signature": []})
        elif "body" in classes and self.entries:
            role = "text"
        elif "signature" in classes:
            role = "signature"
        elif tag == "title":
            role = "name"
        elif tag == "h1" and (self.whole or self.inside("article")):
            role = "title"
        elif tag == "time" and self.inside("article") and not self.date:
            self.date = attrs.get("datetime", "")
        elif "author" in classes and self.inside("article"):
            role = "author"
        elif "gap" in classes:
            role = "skip"
        if tag not in INLINE:
            self.handle_data(" ")
        if tag not in VOID:
            self.stack.append((tag, role))

    def inside(self, tag):
        return any(t == tag for t, _ in self.stack)

    def handle_endtag(self, tag):
        if tag not in INLINE:
            self.handle_data(" ")
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        role = next((r for _, r in reversed(self.stack) if r), None)
        if role in ("title", "author", "name"):
            setattr(self, role, getattr(self, role) + data)
        elif role in ("text", "signature"):
            self.entries[-1][role].append(data)


def words(text):
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.category(c).startswith("M"))
    return re.findall(r"[^\W_]+", re.sub("['’]", "", text.lower()))


def shard(word):
    h = 0
    for c in word:
        h = (h * 31 + ord(c)) % 1000003
    return h % SHARDS


def gaps(numbers):
    return [b - a for a, b in zip([0] + numbers, numbers)]


def day(text):
    text = text.split(" at ")[0]
    if not text:
        return -1
    for form in ("%Y-%m-%d", "%B %d, %Y"):
        try:
            return (datetime.datetime.strptime(text.strip(), form).date() - EPOCH).days
        except ValueError:
            pass
    raise ValueError(f"unreadable date {text!r}")


def system_finder(systems):
    """Longest name wins, so "Autofocus 4" does not also count as Autofocus."""
    squash = lambda name: re.sub(r"[\s-]+", "", name.lower())
    owner, patterns = {}, []
    for i, system in enumerate(systems):
        for name in [system["name"], *system.get("aka", [])]:
            owner[squash(name)] = i
            pattern = r"[\s-]*".join(re.escape(w) for w in re.split(r"[\s-]+", name))
            # Short single words such as AF and Bounce only count with their capitals.
            short = " " not in name and len(name) < 9
            patterns.append((len(name), pattern if short else f"(?i:{pattern})"))
    regex = re.compile(r"(?<![\w/.])(?:" + "|".join(p for _, p in sorted(patterns, reverse=True)) + r")(?![\w/])")
    return lambda text: {owner[squash(m)] for m in regex.findall(text.replace("’", "'"))}


def main():
    site = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "_site")
    systems = yaml.safe_load((ROOT / "_data/systems.yml").read_text(encoding="utf-8"))
    find = system_finder(systems)
    pages, authors, columns = [], {}, ([], [], [])
    postings, tagged = defaultdict(list), defaultdict(list)
    count = 0
    paths = [p for d in ("[0-9]*", "forum/post", "fv-forum/post") for p in site.glob(f"{d}/**/index.html")]
    standalone = set()
    for source in (ROOT / "pages").glob("*.html"):
        link = re.search(r'^permalink: "?/([^"\n]*)', source.read_text(encoding="utf-8"), re.M)[1]
        if not link.startswith("blog/"):
            standalone.add(site / link / "index.html" if link.endswith("/") else site / link)
    for path in sorted([*paths, *standalone]):
        page = Page(whole=path in standalone)
        page.feed(path.read_text(encoding="utf-8"))
        if not page.entries:
            continue
        url = path.relative_to(site).as_posix().removesuffix("index.html")
        forum = int("forum" in url.split("/")[0])
        title = " ".join((page.title or page.name.split(" | ")[0]).split())
        in_title = find(title)
        anchors = [e["id"] for e in page.entries[1:]]
        if not all(anchors):
            sys.exit(f"{url}: a comment has no id")
        numbered = anchors == [f"c{i + 1}" for i in range(len(anchors))]
        pages.append([url, title, 2 if page.whole else forum, count, 0 if numbered else anchors])
        for i, entry in enumerate(page.entries):
            text = "".join(entry["text"])
            if i:
                date, _, author = "".join(entry["signature"]).partition("|")
            else:
                date, author = page.date, page.author or ("" if forum else "Mark Forster")
            tokens = words(text)
            for column, value in zip(columns, (authors.setdefault(" ".join(author.split()), len(authors)), day(date), len(tokens))):
                column.append(value)
            places = defaultdict(list)
            for position, token in enumerate(tokens):
                if len(token) <= 40:
                    places[token].append(position)
            for token, positions in places.items():
                postings[token].append((count, positions))
            for s in in_title | find(text):
                tagged[s].append(count)
            count += 1

    files = defaultdict(dict)
    for word in sorted(postings):
        name = f"w{COMMON.index(word)}" if word in COMMON else str(shard(word))
        last, flat = 0, []
        for entry, positions in postings[word]:
            flat += [entry - last, len(positions), *gaps(positions)]
            last = entry
        files[name][word] = flat
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.iterdir():
        old.unlink()

    def write(name, data):
        (OUT / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

    for name, data in files.items():
        write(f"{name}.json", data)
    (OUT / "vocab.txt").write_text("".join(f"{w} {len(p)}\n" for w, p in sorted(postings.items())), encoding="utf-8")
    write("meta.json", {
        "pages": pages, "authors": list(authors), "author": columns[0], "day": columns[1], "length": columns[2],
        "systems": [[s["name"], gaps(tagged[i])] for i, s in enumerate(systems) if tagged[i]],
        "common": COMMON, "shards": SHARDS,
    })
    kinds = [sum(p[2] == kind for p in pages) for kind in range(3)]
    print(f"{kinds[0]} posts, {kinds[1]} forum topics, {kinds[2]} pages, {count - len(pages)} comments and replies, {len(postings)} words")


if __name__ == "__main__":
    main()

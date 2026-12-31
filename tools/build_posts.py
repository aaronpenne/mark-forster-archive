#!/usr/bin/env python3
"""Rebuild blog posts from the captured pages.

    python3 tools/build_posts.py CAPTURE_DIR

Each captured post replaces its file in _posts/. A post is only rebuilt once
every page of its comments is saved, and never if that would lose text or
comments the archive already has; those are reported instead. Images and
downloads are copied to their original addresses.
"""
import html
import json
import re
import sys
from datetime import datetime
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from build_forums import REPO, ROOT, Builder

LONDON = ZoneInfo("Europe/London")
POST = re.compile(r"^/blog/(?:\d{4}/\d+/\d+/|NaN/NaN/NaN/)?[^/?]+\.html$")
COMMENTS = '<h2 id="comments">Comments</h2>'


def when(text):
    return datetime.strptime(" ".join(text.split()), "%B %d, %Y at %H:%M")


def words(markup):
    """Count words a reader sees, in HTML or in the old Markdown."""
    text = re.sub(r"<[^>]+>|!\[[^\]]*\]\([^)]*\)|\]\([^)]*\)|^\s*\d+\\?\.\s|\{\{.*?\}\}", " ", markup, flags=re.M)
    return len(re.findall(r"[^\W_]+", html.unescape(text)))


class PostBuilder(Builder):
    def existing(self):
        found = {}
        for f in (REPO / "_posts").iterdir():
            head, _, body = f.read_text(encoding="utf-8").partition("\n---\n")
            url = re.search(r'^original_url: "(.*)"', head, re.M)[1]
            found[urlparse(url).path] = (f, body)
        return found

    def comments(self, url, first):
        """All comments across pages, or None if a page is not captured yet."""
        pages = max([int(n) for n in re.findall(re.escape(url) + r"\?currentPage=(\d+)", str(first))] or [1])
        seen = {}
        for n in range(1, pages + 1):
            address = url if n == 1 else f"{url}?currentPage={n}"
            if address not in self.saved:
                return None
            for c in (first if n == 1 else self.page(address)).select(".journal-comment-area .comment"):
                stamp, _, who = c.select_one(".signature").get_text(" ", strip=True).partition("|")
                body = c.select_one(".body")
                seen[c["id"]] = {"id": c["id"], "date": when(stamp), "author": " ".join(who.split()) or "Anonymous",
                                 "html": self.clean(body), "text": body.get_text(" ", strip=True)}
        return list(seen.values())

    def build(self):
        old, built, waiting, kept, shown = self.existing(), 0, 0, [], 0
        for url in sorted(u for u in self.saved if POST.match(u)):
            soup = self.page(url)
            entry = soup.select_one(".single-journal-entry-wrapper .journal-entry")
            if not entry:
                kept.append(f"{url}: no post on the page")
                continue
            comments = self.comments(url, soup)
            if comments is None:
                waiting += 1
                continue
            good = []
            for c in comments:
                if self.is_spam("", c):
                    self.removed.append((url, c["id"], c["date"].date()))
                else:
                    good.append(c)
            title = entry.select_one("h2.title").get_text(" ", strip=True)
            stamp = entry.select_one(".posted-on").get_text(" ", strip=True)
            date = when(stamp.split(", ", 1)[1]).replace(tzinfo=LONDON)
            text = self.clean(entry.select_one(".body"))
            before, had = old.get(url, (None, ""))
            if before and before.suffix == ".md":
                was, _, was_comments = had.partition("\n## Comments\n")
                lost = was_comments.count("**Author:**") - len(comments)
                if words(text) < words(was) * 0.9 or lost > 0:
                    kept.append(f"{url}: words {words(was)} -> {words(text)}, comments lost {max(lost, 0)}")
                    continue
            meta = {"title": title, "author": "Mark Forster", "date": f"{date:%Y-%m-%d %H:%M:%S %z}",
                    "original_url": ROOT + url}
            for key, part in (("categories", "/category/"), ("tags", "/blog/tag/")):
                names = [" ".join(a.get_text().split()) for a in entry.select(f'a[href*="{part}"]')
                         if not a.find_parent(class_="body")]
                if names:
                    meta[key] = names
            head = "\n".join(f"{k}: {v if k == 'date' else json.dumps(v, ensure_ascii=False)}" for k, v in meta.items())
            parts = [text]
            if good:
                parts.append(COMMENTS)
                parts += [f'<p><strong>Author:</strong> {html.escape(c["author"], quote=False)}\n<strong>Date:</strong> '
                          f'{c["date"]:%Y-%m-%d}</p>\n<div id="{c["id"]}">{c["html"]}</div>' for c in good]
            if before:
                before.unlink()
            body = "\n\n".join(parts).replace("{% endraw %}", "")
            (REPO / "_posts" / f"{date:%Y-%m-%d}-{url.rsplit('/', 1)[1][:-5]}.html").write_text(
                f"---\n{head}\nlayout: post\n---\n{{% raw %}}{body}{{% endraw %}}\n", encoding="utf-8")
            built += 1
            shown += len(good)
        with (REPO / "tools" / "removed-spam-blog.tsv").open("w", encoding="utf-8") as f:
            f.writelines("\t".join(" ".join(str(x).split()) for x in r) + "\n" for r in self.removed)
        print(f"rebuilt {built} posts with {shown} comments, {waiting} waiting for comment pages, "
              f"{len(self.removed)} spam comments left out")
        print(*kept, sep="\n")


if __name__ == "__main__":
    builder = PostBuilder(sys.argv[1])
    builder.build()
    builder.copy_files()

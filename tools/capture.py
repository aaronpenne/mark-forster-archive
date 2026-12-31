#!/usr/bin/env python3
"""Save untouched copies of markforster.squarespace.com.

Sequential, slow and resumable: every response is stored gzipped under OUT with
one line per URL in manifest.jsonl, and a rerun skips what is already saved.
Parsing the content is a separate step, so it never needs another crawl.

    python3 tools/capture.py OUT
"""
import argparse
import gzip
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

from bs4 import BeautifulSoup

ROOT = "http://markforster.squarespace.com"
OWN_HOSTS = re.compile(r"^(www\.)?markforster\.(net|squarespace\.com)$")
# Paths the site's robots.txt disallows, plus views that only repeat other pages.
SKIP = re.compile(
    r"^/(login|display/(admin|Search|Login|RecoverPassword)|contributor|member|universal"
    r"|registration|sb-|[\w-]+/(category|week|month|author|recommend|trackback|tag)(/|$))"
)
FILE = re.compile(r"^/(storage|picture)/|\.(jpe?g|png|gif|pdf|docx?|xlsx?|zip|mp3|txt)$", re.I)
FORUMS = ("/forum/", "/fv-forum/")
REAL_PAGES = (110, 20)  # how many final list pages hold the pre-spam topics
SEEDS = [
    "/", "/blog-archive/", "/tm-systems/", "/final-version-faqs/", "/contact/",
    "/autofocus-system/", "/autofocus-index/", "/do-it-tomorrow/",
    "/do-it-tomorrow-chapter-one/", "/how-to-make-your-dreams-come-true/",
    "/get-the-file-out/", "/muddy-field/", "/to-do-lists/",
    "/dutch/", "/finnish/", "/french/", "/german/", "/italian/", "/polish/",
    "/portuguese/", "/romanian/", "/spanish/", "/turkish/",
]
# Forum topics started after this date are almost all spam. Their list rows are
# still saved, and any that drew a reply are captured for later review.
SPAM_ERA = datetime(2025, 6, 1)


class Throttled(Exception):
    pass


class Capture:
    def __init__(self, out, delay):
        self.out = Path(out)
        (self.out / "raw").mkdir(parents=True, exist_ok=True)
        self.manifest = self.out / "manifest.jsonl"
        self.delay = self.fastest = delay
        self.calm = 0
        self.done = {}
        if self.manifest.exists():
            for line in self.manifest.read_text(encoding="utf-8").splitlines():
                row = json.loads(line)
                self.done[row["url"]] = row

    def path(self, url):
        return self.out / "raw" / (hashlib.sha1(url.encode()).hexdigest() + ".gz")

    def fetch(self, url):
        """Return the body for a site path, from disk or the network."""
        if url in self.done:
            row = self.done[url]
            return gzip.decompress(self.path(url).read_bytes()) if row["status"] == 200 else b""
        for attempt in range(5):
            time.sleep(self.delay)
            status, ctype, final, body = self.request(ROOT + url)
            if status == 429 or b"429 Too Many Requests" in body[:1500]:
                pause = 60 * 2 ** min(attempt, 2)
                self.delay = min(self.delay + 0.5, 8)
                self.calm = 0
                print(f"throttled, waiting {pause}s, then {self.delay:.1f}s apart", flush=True)
                time.sleep(pause)
                continue
            if status == 0 or status >= 500:
                time.sleep(10 * (attempt + 1))
                continue
            break
        else:
            raise Throttled(url)
        row = {
            "url": url, "status": status, "type": ctype, "bytes": len(body),
            "sha256": hashlib.sha256(body).hexdigest(),
            "fetched": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        if urlparse(final).netloc != urlparse(ROOT).netloc:
            row["served_from"] = final.split("?")[0]
        if status == 200:
            self.path(url).write_bytes(gzip.compress(body, 9, mtime=0))
        with self.manifest.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        self.done[url] = row
        self.calm += 1
        if self.calm % 20 == 0:
            self.delay = max(self.delay - 0.5, self.fastest)
        return body if status == 200 else b""

    @staticmethod
    def request(url):
        cmd = ["curl", "-sSL", "--compressed", "-m", "60", "-A", "archive-capture/1.0",
               "-w", "\n%{http_code}\t%{content_type}\t%{url_effective}"]
        proxy = os.environ.get("HTTPS_PROXY")
        if proxy:
            cmd += ["--proxytunnel", "-x", proxy]
        out = subprocess.run(cmd + [url], capture_output=True).stdout
        body, _, tail = out.rpartition(b"\n")
        status, ctype, final = (tail.decode(errors="replace").split("\t") + ["", "", ""])[:3]
        return int(status or 0), ctype, final, body


def normalise(href, base):
    """Turn a link into a path on the site, or None if it is not ours to save."""
    try:
        u = urlparse(urljoin(ROOT + base, href.strip()))
    except ValueError:
        return None
    if u.scheme not in ("http", "https") or not OWN_HOSTS.match(u.netloc):
        return None
    path = re.sub(r";jsessionid=[^/?]*", "", u.path) or "/"
    if SKIP.match(path):
        return None
    page = re.search(r"(?:^|&)currentPage=(\d+)", u.query)
    if page and int(page[1]) > 1:
        return f"{path}?currentPage={page[1]}"
    return path


def links(body, base):
    soup = BeautifulSoup(body, "lxml")
    found = set()
    for el in soup.find_all(["a", "img"]):
        href = el.get("href") or el.get("src")
        if href and (url := normalise(href, base)):
            found.add(url)
        full = re.search(r"imageUrl=([^&'\"]+)", el.get("href") or "")
        if full:
            if url := normalise(unquote(full[1]), base):
                found.add(url)
    return found


def rows(body):
    """Topics on a forum list page: (url, started, replies)."""
    for tr in BeautifulSoup(body, "lxml").select("tr.discussion-table-row"):
        a = tr.select_one(".topic-title a")
        when = re.search(r"on (\w+ \d+, \d{4})", tr.select_one(".topic-created").get_text())
        count = re.sub(r"\D", "", tr.select_one(".replycount-cell").get_text())
        if a and when:
            started = datetime.strptime(when[1], "%B %d, %Y")
            yield normalise(a["href"], "/"), started, int(count or 0)


def last_page(body):
    return max([int(n) for n in re.findall(rb"currentPage=(\d+)", body)] or [1])


def is_topic(url):
    return re.match(r"^/(fv-)?forum/post/\d+", url)


def crawl_style(cap):
    """The original look: stylesheets plus every image and font they name."""
    soup = BeautifulSoup(cap.fetch("/"), "lxml")
    for sheet in soup.select('link[rel~="stylesheet"], link[rel~="icon"]'):
        url = sheet["href"]
        css = cap.fetch(url).decode("utf-8", "replace")
        if "stylesheet" not in sheet["rel"]:
            continue
        for ref in re.findall(r"url\(\s*['\"]?([^'\")]+)", css):
            full = urlparse(urljoin(ROOT + url, ref.strip()))
            if OWN_HOSTS.match(full.netloc):
                cap.fetch(full.path + (f"?{full.query}" if full.query else ""))
            elif full.scheme.startswith("http"):
                print("theme asset elsewhere:", full.geturl(), flush=True)


def crawl_site(cap):
    """Blog, comments and standalone pages, following links as they turn up."""
    listed = Path(__file__).resolve().parent.parent / "blog_post_urls.json"
    posts = [p["path"] for p in json.loads(listed.read_text(encoding="utf-8"))["posts"]]
    queue, seen, files, topics = SEEDS + posts, set(), set(), set()
    while queue:
        url = queue.pop(0)
        if url in seen:
            continue
        seen.add(url)
        body = cap.fetch(url)
        if not body or "html" not in cap.done[url]["type"]:
            continue
        for link in sorted(links(body, url) - seen):
            if FILE.search(link.split("?")[0]):
                files.add(link)
            elif is_topic(link):
                topics.add(link)
            elif not link.startswith(FORUMS):
                # Comment pages first, so a thread is saved close together.
                queue.insert(0, link) if "currentPage" in link else queue.append(link)
    return files, topics


def crawl_lists(cap, forum, pages):
    """Save topic list pages and return the topics worth saving in full."""
    topics = set()
    for n in pages:
        for url, started, replies in rows(cap.fetch(f"{forum}?currentPage={n}")):
            if started < SPAM_ERA or replies:
                topics.add(url)
    return topics


def crawl_topics(cap, topics, files):
    todo = sorted(topics, key=lambda u: int(re.search(r"\d+", u)[0]))
    for url in todo:
        body = cap.fetch(url)
        for n in range(2, last_page(body) + 1):
            files |= {f for f in links(cap.fetch(f"{url}?currentPage={n}"), url)
                      if FILE.search(f.split("?")[0])}
        files |= {f for f in links(body, url) if FILE.search(f.split("?")[0])}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out")
    ap.add_argument("--delay", type=float, default=2.5, help="seconds between requests")
    ap.add_argument("--first", help="file of site paths to save before anything else")
    args = ap.parse_args()
    cap = Capture(args.out, args.delay)
    try:
        crawl_style(cap)
        for url in Path(args.first).read_text().split() if args.first else []:
            for n in range(2, last_page(cap.fetch(url)) + 1):
                cap.fetch(f"{url}?currentPage={n}")
        files, topics = set(), set()
        # The final pages hold the real discussions, so save those first. New spam
        # pushes topics to later pages: moving forward repeats some, but misses none.
        spam_pages = {}
        for forum, real in zip(FORUMS, REAL_PAGES):
            last = last_page(cap.fetch(forum))
            start = max(2, last - real)
            spam_pages[forum] = range(1, start)
            topics |= crawl_lists(cap, forum, range(start, last + 4))
        print(f"real topic lists done: {len(topics)} topics", flush=True)
        crawl_topics(cap, topics, files)
        print("real topics done", flush=True)
        site_files, linked = crawl_site(cap)
        files |= site_files
        crawl_topics(cap, linked - topics, files)
        topics |= linked
        for url in sorted(files):
            cap.fetch(url)
        print(f"site and {len(files)} files done", flush=True)
        for forum, pages in spam_pages.items():
            crawl_topics(cap, crawl_lists(cap, forum, pages) - topics, files)
        for url in sorted(files):
            cap.fetch(url)
    except Throttled as e:
        sys.exit(f"stopped: the site keeps refusing requests at {e}. Run again later.")
    failed = [u for u, r in cap.done.items() if r["status"] != 200]
    print(f"complete: {len(cap.done)} URLs, {len(failed)} not found")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Rebuild the standalone pages and the category lists from the captured site.

    python3 tools/build_pages.py CAPTURE_DIR

Rewrites pages/. Every page keeps its original address inside the archive.
"""
import json
import re
import shutil
import sys

from build_forums import REPO, ROOT, Builder

SKIP = re.compile(r"^/$|\?|^/(blog|blog-archive|contact|newsletter-subscribe-page|registration|forum|fv-forum|testy|display|layout|universal)\b|\.\w+$(?<!\.html)")


class PageBuilder(Builder):
    def write(self, url, title, body, original=True):
        meta = {"layout": "default", "title": title, "permalink": url}
        head = "\n".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in meta.items())
        foot = f'\n<p class="meta"><a href="{ROOT}{url}">Original page</a></p>' if original else ""
        name = re.sub(r"\.html$", "", url.strip("/")).replace("/", "--") + ".html"
        (REPO / "pages" / name).write_text(f"---\n{head}\n---\n{body}{foot}\n", encoding="utf-8")

    def build(self):
        out = REPO / "pages"
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir()
        archive = self.page("/blog-archive/")
        categories = {}
        for a in archive.select('#content a[href*="/blog/category/"]'):
            categories[a["href"].rstrip("/") + "/"] = " ".join(a.get_text().split())
        standalone = sorted(u for u in self.saved if not SKIP.search(u))
        self.pages = {*standalone, *categories}
        for url in standalone:
            soup = self.page(url)
            title = " ".join(soup.title.get_text().split()).removesuffix(" - Get Everything Done")
            content = soup.select_one("#content")
            for el in content.select("form, .header, .h2subtitle, script"):
                el.decompose()
            text = self.clean(content)
            heading = "" if content.select_one("h2, h3") else f"<h1>{title}</h1>\n"
            crumbs = content.select("h2 a") if url.endswith(".html") else []
            title = crumbs[-1].get_text(" ", strip=True) if crumbs else title.split(" - ")[0]
            self.write(url, title, f"{{% raw %}}{heading}{text}{{% endraw %}}")
        for url, name in categories.items():
            self.write(url, name, f"""<h1>{name}</h1>
{{%- assign posts = site.categories[{json.dumps(name)}] %}}
<p>{{{{ posts | size }}}} posts, newest first.</p>
<ul class="post-list dated">
  {{%- for post in posts %}}
  <li><time datetime="{{{{ post.date | date: '%Y-%m-%d' }}}}">{{{{ post.date | date: "%b %-d, %Y" }}}}</time> <a href="{{{{ post.url | relative_url }}}}">{{{{ post.title | escape }}}}</a></li>
  {{%- endfor %}}
</ul>""", original=False)
        print(len(standalone), "pages,", len(categories), "categories")


if __name__ == "__main__":
    PageBuilder(sys.argv[1]).build()

# Mark Forster Archive

An unofficial archive of [markforster.squarespace.com](http://markforster.squarespace.com), where Mark Forster wrote about time management from 2006 to 2024. It is kept so that his work is not lost.

**Read it here: [aaronpenne.github.io/mark-forster-archive](https://aaronpenne.github.io/mark-forster-archive/)**

## What is here

All 1,031 blog posts we know of, with reader comments, in the look of the original site. TM Systems, the Final Version FAQs, the Autofocus instructions and their translations are here too.

Still being restored from a fresh capture of the original:

- Comments beyond the first 50 on 29 posts
- Links, bold text and images inside many posts
- Both forums
- Downloads such as PDFs

## How it works

GitHub Pages builds the site with Jekyll from the `main` branch.

| Path | Purpose |
| --- | --- |
| `_posts/` | Blog posts and comments |
| `pages/` | Standalone pages and category lists, generated |
| `_layouts/`, `_includes/`, `assets/` | Page templates and styling |
| `tools/capture.py` | Saves untouched copies of the original pages |
| `tools/build_posts.py` | Rebuilds blog posts from the capture, with links and formatting |
| `tools/build_pages.py` | Rebuilds the standalone pages and category lists |
| `tools/build_forums.py` | Turns captured forum topics into archive pages |

Other Python files in the root belong to the first crawl in 2025 and are no longer used.

```bash
gem install jekyll -v 3.10.0
gem install kramdown-parser-gfm jekyll-feed jekyll-seo-tag jekyll-sitemap webrick
jekyll serve

pip install beautifulsoup4 lxml
python3 tools/capture.py CAPTURE_DIR        # slow; run again to resume
python3 tools/build_posts.py CAPTURE_DIR
python3 tools/build_pages.py CAPTURE_DIR
python3 tools/build_forums.py CAPTURE_DIR
```

All writing belongs to Mark Forster and the people who commented. This project is not affiliated with his estate.

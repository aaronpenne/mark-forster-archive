# Mark Forster Archive

An unofficial archive of [markforster.squarespace.com](http://markforster.squarespace.com), where Mark Forster wrote about time management from 2006 to 2024. It is kept so that his work is not lost.

**Read it here: [aaronpenne.github.io/mark-forster-archive](https://aaronpenne.github.io/mark-forster-archive/)**

## What is here

- **[Original blog](https://aaronpenne.github.io/mark-forster-archive/blog/)**: all 1,033 posts and 10,689 comments, with images and downloads, in the look of the original site. It includes TM Systems, the Final Version FAQs, the Autofocus instructions and their translations.
- **[General Forum](https://aaronpenne.github.io/mark-forster-archive/forum/)** and **[FV and FVP Forum](https://aaronpenne.github.io/mark-forster-archive/fv-forum/)**: 3,988 topics and 46,330 replies. Recent spam is left out and listed in `tools/removed-spam*.tsv`.
- **[Systems](https://aaronpenne.github.io/mark-forster-archive/systems/)**: a guide to 43 of Mark's systems, with a page and a [rule card](https://aaronpenne.github.io/mark-forster-archive/systems/cards/) for each. Added later, and labelled so.
- **[Start here](https://aaronpenne.github.io/mark-forster-archive/start-here/)** and **[Topics](https://aaronpenne.github.io/mark-forster-archive/topics/)**: an introduction, and posts by subject. Added later, and labelled so.
- **[Search](https://aaronpenne.github.io/mark-forster-archive/search/)**: every post, comment, page and forum topic. It allows for misspellings. Added later, and labelled so.

The copy was checked against the original on 31 December 2026. Left out: spam, member profiles, feeds and the original's contact and sign-up forms.

## How it works

GitHub Pages builds the site with Jekyll from the `main` branch.

| Path | Purpose |
| --- | --- |
| `_posts/` | Blog posts and comments |
| `blog/`, `archive.html` | The blog's front page and the full list by year |
| `_layouts/default.html`, `assets/style.css` | Look of the blog, as on the original site |
| `_layouts/guide.html`, `assets/guide.css` | Look of the guide: plain, light, in the typefaces of the original site |
| `index.html`, `start-here.html`, `topics.html`, `systems.html`, `cards.html`, `videos.html` | Guide pages |
| `_data/guide_nav.yml` | Guide menu and home page |
| `_data/start_here.yml`, `_data/trails.yml` | Posts and forum replies listed on Start here and Topics |
| `_systems/` | One account per system, written from Mark's posts, comments and forum replies, with links to each source |
| `_data/systems.yml`, `_data/system_*.yml` | Facts and card rules for each system |
| `_data/videos.yml`, `assets/videos/` | The systems that have a video, and the videos. Off the site while they are redesigned |
| `search.html`, `assets/search.js` | Search page |
| `assets/search/` | Search index, generated |
| `storage/` | Images and downloads, at their original addresses |
| `_topics/`, `forum/`, `fv-forum/` | Forum topics and their lists, generated |
| `pages/` | Standalone pages and category lists, generated |
| `tools/capture.py` | Saves untouched copies of the original pages |
| `tools/build_posts.py` | Rebuilds blog posts from the capture, with links and formatting |
| `tools/build_pages.py` | Rebuilds the standalone pages and category lists |
| `tools/build_forums.py` | Turns captured forum topics into archive pages |
| `tools/videos/` | Makes the videos: `scripts.js` says what happens, `check.js` checks it against the rules, `storyboard.py` lays out every moment and its timing and lists problems, `draw.py` draws it, `sound.py` adds the sound of the pen |
| `tools/build_search.py` | Rebuilds the search index from the built site |

Other Python files in the root belong to the first crawl in 2025 and are no longer used.

```bash
gem install jekyll -v 3.10.0
gem install kramdown-parser-gfm jekyll-feed jekyll-seo-tag jekyll-sitemap webrick
jekyll serve

pip install beautifulsoup4 lxml PyYAML
python3 tools/capture.py CAPTURE_DIR        # slow; run again to resume
python3 tools/build_posts.py CAPTURE_DIR
python3 tools/build_pages.py CAPTURE_DIR
python3 tools/build_forums.py CAPTURE_DIR
jekyll build && python3 tools/build_search.py   # after any change to content or systems.yml

pip install numpy scipy opencv-python-headless scikit-image pillow fonttools   # videos, also needs ffmpeg
cd tools/videos && node check.js && node timeline.js > /tmp/timeline.json
python3 storyboard.py /tmp/timeline.json /tmp/storyboards    # look at these before drawing
python3 draw.py /tmp/timeline.json ../../assets/videos fvp    # 2 minutes each
```

Type in the videos: Figtree. Handwriting: Nothing You Could Do by Kimberly Geswein. Both SIL Open Font License.

All writing belongs to Mark Forster and the people who commented. This project is not affiliated with his estate.

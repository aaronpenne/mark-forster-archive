# Mark Forster Archive

An unofficial archive of Mark Forster's productivity blog, preserving his influential work on time management systems like Autofocus, Do It Tomorrow, and Final Version Perfected (FVP).

## 🌐 View the Archive

**Website**: [aaronpenne.github.io/mark-forster-archive](https://aaronpenne.github.io/mark-forster-archive)

The site has two parts:

- **The guide**, at the front, was written for this archive. [Systems](https://aaronpenne.github.io/mark-forster-archive/systems/) says which system fits which situation, compares them and shows when each appeared. Each system has its own page with Mark's later comments about it, and a [rule card](https://aaronpenne.github.io/mark-forster-archive/systems/cards/) to print. [Search](https://aaronpenne.github.io/mark-forster-archive/search/) covers every post and comment, forgives spelling mistakes and filters by year, system or Mark's own words.
- **[The original blog](https://aaronpenne.github.io/mark-forster-archive/blog/)** is the copy of Mark's site.

## 📚 Key Topics & Systems

### Time Management Systems
- [**Autofocus**](https://aaronpenne.github.io/mark-forster-archive/2008/12/20/autofocus/) - The original revolutionary system
- [**Do It Tomorrow**](https://aaronpenne.github.io/mark-forster-archive/2006/10/23/do-it-tomorrow-interview/) - Closed list system 
- [**Final Version Perfected (FVP)**](https://aaronpenne.github.io/mark-forster-archive/2015/05/27/a-day-with-fvp/) - Mark's ultimate system
- [**No-List Methods**](https://aaronpenne.github.io/mark-forster-archive/2016/04/17/no-list-tag/) - Later experiments

### Popular Posts
- [**"Dreams" - The Underestimated Book**](https://aaronpenne.github.io/mark-forster-archive/2008/02/28/dreams-the-underestimated-book/)
- [**Secrets of Productive People**](https://aaronpenne.github.io/mark-forster-archive/2016/02/11/secrets-of-productive-people/)
- [**101 Little Hacks to Get Work Finished**](https://aaronpenne.github.io/mark-forster-archive/2007/10/15/101-little-hacks-to-help-you-get-your-work-finished-more-qui/)
- [**A Message from Mark's Daughter Anna**](https://aaronpenne.github.io/mark-forster-archive/2015/07/23/a-message-from-marks-daughter-anna/)

### Categories
- **Articles** - Core productivity content
- **Dieting** - The "No S Diet" experiments  
- **Dreams & Goals** - Goal achievement methods
- **Reviews** - Book and system reviews
- **Road Tests** - System trials and reports

## 📖 What is here so far

- **1,029 blog posts** from 2006 to 2024, with reader comments
- Links between archived posts stay inside the archive

Known gaps, being restored from a fresh capture of the original site:

- 63 posts have a title but no text yet
- 29 long comment threads stop at 50 comments
- Many links, bold text and images inside posts are missing
- The two forums and the standalone pages (TM Systems, Final Version FAQs, Autofocus instructions) are not included yet

## 💾 For Developers

```
_posts/                  Blog posts with comments, as Markdown
blog/, archive.html      The blog's front page and the full list by year
_layouts/default.html    Page template for the blog, styled by assets/style.css
_layouts/guide.html      Page template for the guide, styled by assets/guide.css
_data/systems.yml        Facts about each system
_data/system_rules.yml   Steps for the rule cards
_data/system_comments.yml  Mark's comments shown on the system pages
_data/system_forum.yml  Mark's forum posts shown on the system pages
_data/guide_nav.yml      The guide's menu and home page cards
index.html, systems.html The guide's home page and systems index
_systems/                One page per system
cards.html               The rule cards page
search.html, assets/search.js  The search page
assets/search/           Search index, made by tools/build_search.py
tools/capture.py         Saves untouched copies of the original pages
```

`tools/capture.py` is slow and resumable. Run `python3 tools/capture.py OUT` again to carry on where it stopped.

### Running Locally
```bash
# Install Jekyll (if not already installed)
gem install jekyll -v 3.10.0
gem install kramdown-parser-gfm jekyll-feed jekyll-seo-tag jekyll-sitemap webrick

# Serve locally
jekyll serve

# Build for production
jekyll build
```

### Updating Search
Rebuild the index after posts, comments, forum pages or `_data/systems.yml` change, and commit the result:
```bash
pip install PyYAML
jekyll build && python3 tools/build_search.py
```

### Content Format
All posts are stored in `_posts/` with Jekyll front matter:
```yaml
---
title: "Post Title"
author: "Mark Forster"
date: 2006-08-14
original_url: "http://markforster.squarespace.com/blog/2006/8/14/post-title.html"
layout: post
---
```

---

**Original site**: markforster.squarespace.com 
**Archive created**: 2025 as a community project
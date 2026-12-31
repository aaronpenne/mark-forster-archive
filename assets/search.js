// Fuzzy search over the index made by tools/build_search.py, which describes the file format.
(() => {
  const form = document.getElementById('search');
  const status = document.getElementById('search-status');
  const results = document.getElementById('search-results');
  const more = document.getElementById('search-more');
  const root = form.dataset.root;
  const field = form.elements;
  const PAGE_SIZE = 10;
  const EPOCH = Date.UTC(2000, 0, 1);
  const cache = new Map();
  let index, run = 0;

  const load = (path, kind) => {
    if (!cache.has(path)) {
      const request = fetch(root + path).then(r => {
        if (!r.ok) throw new Error(`${path}: ${r.status}`);
        return r[kind]();
      });
      request.catch(() => cache.delete(path));
      cache.set(path, request);
    }
    return cache.get(path);
  };

  const words = text => text.normalize('NFKD').replace(/[\p{M}'’]/gu, '').toLowerCase().match(/[\p{L}\p{N}]+/gu) || [];
  const plural = (n, one, many = `${one}s`) => `${n.toLocaleString('en')} ${n === 1 ? one : many}`;
  const element = (tag, props, ...children) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...children);
    return node;
  };

  async function open() {
    const [meta, vocab] = await Promise.all([load('assets/search/meta.json', 'json'), load('assets/search/vocab.txt', 'text')]);
    const count = new Map(vocab.trimEnd().split('\n').map(line => {
      const [word, n] = line.split(' ');
      return [word, +n];
    }));
    const pageOf = new Uint32Array(meta.day.length);
    meta.pages.forEach((page, i) => pageOf.fill(i, page[3], meta.pages[i + 1]?.[3]));
    const systems = new Map(meta.systems.map(([name, gaps]) => {
      let entry = 0;
      return [name, new Set(gaps.map(gap => entry += gap))];
    }));
    return {
      ...meta, count, pageOf, systems,
      common: new Map(meta.common.map((word, i) => [word, i])),
      titles: meta.pages.map(page => words(page[1])),
      years: meta.day.map(day => new Date(EPOCH + day * 864e5).getUTCFullYear()),
      mark: meta.authors.indexOf('Mark Forster'),
      averageLength: meta.length.reduce((a, b) => a + b, 0) / meta.length.length,
    };
  }

  // Edit distance where swapping two neighbouring letters counts once. Gives up above max.
  function distance(a, b, max) {
    if (Math.abs(a.length - b.length) > max) return Infinity;
    let before = [], last = Array.from({ length: b.length + 1 }, (_, i) => i);
    for (let i = 1; i <= a.length; i++) {
      const row = [i];
      let best = i;
      for (let j = 1; j <= b.length; j++) {
        let d = Math.min(last[j] + 1, row[j - 1] + 1, last[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
        if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d = Math.min(d, before[j - 2] + 1);
        row.push(d);
        if (d < best) best = d;
      }
      if (best > max) return Infinity;
      [before, last] = [last, row];
    }
    return last[b.length] <= max ? last[b.length] : Infinity;
  }

  function stem(word) {
    if (word.length < 4) return word;
    const cut = word.replace(/(?<=.{5})ions?$|(?:ings?|ed|es|s|e)$/, '');
    return cut.length < 3 ? word : cut.replace(/([^aeiouls])\1$/, '$1');
  }

  // The indexed words that a typed word may stand for, each with a weight.
  function expand(typed) {
    const own = index.count.get(typed) || 0;
    const found = new Map(own ? [[typed, 1]] : []);
    if (typed.length < 3 || /^\d+$/.test(typed)) return { found, corrected: [] };
    const root = stem(typed), prefixes = [], typos = [];
    const max = typed.length < 4 ? 0 : typed.length < 8 ? 1 : 2;
    let inflected = 0;
    for (const [word, n] of index.count) {
      if (word === typed || index.common.has(word)) continue;
      if (stem(word) === root) {
        found.set(word, 0.9);
        inflected += n;
      } else if (word.startsWith(typed)) prefixes.push([word, n]);
      else if (max) {
        const d = distance(typed, word, max);
        if (d <= max) typos.push([word, n, d]);
      }
    }
    prefixes.sort((a, b) => b[1] - a[1]).slice(0, 8).forEach(([word]) => found.set(word, 0.4));
    const known = own + inflected;
    let corrected = [];
    if (own >= 5 || known >= 20) {
      // A real word: only add its rare misspellings.
      typos.filter(([word, n, d]) => d === 1 && typed.length > 6 && n * 20 <= known && word[0] === typed[0])
        .forEach(([word]) => found.set(word, 0.7));
    } else {
      const likely = typos.filter(([, n]) => n > own * 3);
      const nearest = Math.min(...likely.map(t => t[2]));
      const value = ([word, n]) => Math.log(1 + n) * (word[0] === typed[0] ? 2 : 1);
      const close = likely.filter(t => t[2] === nearest).sort((a, b) => value(b) - value(a)).slice(0, 5);
      if (close.length) {
        const top = value(close[0]);
        close.forEach(t => found.set(t[0], 0.85 * value(t) / top));
        corrected = [close[0][0]];
        // Other forms of the corrected word, such as its plural.
        for (const word of index.count.keys()) if (!found.has(word) && stem(word) === stem(close[0][0])) found.set(word, 0.75);
      }
    }
    return { found, corrected };
  }

  function parse(query) {
    const slots = [], phrases = [], corrected = [];
    let place = 0;
    query.split(/["“”]/).forEach((part, i, parts) => {
      const quoted = i % 2 === 1 && i < parts.length - 1;
      const tokens = words(part);
      if (quoted && tokens.length) phrases.push(tokens);
      for (const word of tokens) {
        const exact = quoted || index.common.has(word);
        const { found, corrected: fixes } = exact ? { found: new Map([[word, 1]]), corrected: [] } : expand(word);
        slots.push({ word, place: place++, found, quoted, optional: !quoted && index.common.has(word) });
        corrected.push(...fixes);
      }
    });
    // "auto focus" also means "autofocus".
    const joined = [];
    for (let i = 0; i + 1 < slots.length; i++) {
      const word = slots[i].word + slots[i + 1].word;
      if (!slots[i].quoted && !slots[i + 1].quoted && index.count.get(word) > 2) joined.push([word, i]);
    }
    if (slots.every(s => s.optional)) slots.forEach(s => { s.optional = false; });
    return { slots, phrases, corrected, joined };
  }

  function shard(word) {
    if (index.common.has(word)) return `w${index.common.get(word)}`;
    let h = 0;
    for (const c of word) h = (h * 31 + c.codePointAt(0)) % 1000003;
    return h % index.shards;
  }

  // Map of entry number to word positions.
  async function postings(word) {
    if (!index.count.has(word)) return new Map();
    const flat = (await load(`assets/search/${shard(word)}.json`, 'json'))[word];
    const list = new Map();
    for (let i = 0, entry = 0; i < flat.length;) {
      entry += flat[i++];
      const positions = [];
      for (let n = flat[i++], p = 0; n > 0; n--) positions.push(p += flat[i++]);
      list.set(entry, positions);
    }
    return list;
  }

  async function match({ slots, phrases, joined }) {
    const lists = new Map();
    const wanted = new Set([...slots.flatMap(s => [...s.found.keys()]), ...joined.map(j => j[0])]);
    await Promise.all([...wanted].map(async word => lists.set(word, await postings(word))));

    const total = index.day.length;
    const hits = new Map();
    const titleHits = index.titles.map(() => new Map());
    const add = (i, found, idf) => {
      for (const [word, weight] of found) {
        for (const [entry, positions] of lists.get(word)) {
          if (!hits.has(entry)) hits.set(entry, new Map());
          const hit = hits.get(entry);
          const length = 0.4 + 0.6 * index.length[entry] / index.averageLength;
          const score = weight * idf * 2.2 * positions.length / (positions.length + 1.2 * length);
          const old = hit.get(i);
          hit.set(i, { score: Math.max(score, old?.score || 0), positions: old ? old.positions.concat(positions) : positions });
        }
      }
      index.titles.forEach((title, page) => {
        const weight = Math.max(0, ...title.map(word => found.get(word) || 0));
        if (weight) titleHits[page].set(i, Math.max(weight * idf, titleHits[page].get(i) || 0));
      });
    };
    slots.forEach((slot, i) => {
      const n = Math.max(1, ...[...slot.found.keys()].map(word => index.count.get(word) || 0));
      slot.idf = slot.optional ? 0.05 : Math.log(1 + total / n);
      add(i, slot.found, slot.idf);
    });
    for (const [word, i] of joined) {
      const found = new Map([[word, 1]]);
      add(i, found, slots[i].idf);
      add(i + 1, found, slots[i + 1].idf);
    }
    index.pages.forEach((page, i) => {
      if (titleHits[i].size && !hits.has(page[3])) hits.set(page[3], new Map());
    });

    const required = slots.flatMap((slot, i) => slot.optional ? [] : [i]);
    const all = [], partial = [];
    for (const [entry, hit] of hits) {
      const page = index.pageOf[entry], opening = index.pages[page][3] === entry;
      const title = titleHits[page];
      if (phrases.length && !phrases.every(phrase => hasPhrase(entry, phrase, lists) || (opening && inTitle(index.titles[page], phrase)))) continue;
      const own = required.filter(i => hit.has(i) || (opening && title.has(i))).length;
      if (!own) continue;
      const matched = required.filter(i => hit.has(i) || title.has(i)).length;
      let score = 0;
      for (const { score: s } of hit.values()) score += s;
      for (const s of title.values()) score += s * (opening ? 2 : 0.5);
      for (let i = 0; i + 1 < slots.length; i++) {
        const a = hit.get(i), b = hit.get(i + 1);
        if (!a || !b) continue;
        const next = new Set(b.positions);
        if (a.positions.some(p => next.has(p + 1))) score += Math.max(slots[i].idf, slots[i + 1].idf);
      }
      if (opening) score *= 1.3;
      if (index.author[entry] === index.mark) score *= 1.2;
      score *= (matched / required.length) ** 2;
      (matched === required.length ? all : partial).push({ entry, score });
    }
    return { all, partial };
  }

  const hasPhrase = (entry, phrase, lists) => {
    const sets = phrase.map(word => new Set(lists.get(word)?.get(entry)));
    return [...sets[0]].some(p => sets.every((set, i) => set.has(p + i)));
  };
  const inTitle = (title, phrase) => title.some((_, at) => phrase.every((word, i) => title[at + i] === word));

  function filter() {
    const kind = field.in.value, year = +field.year.value, system = index.systems.get(field.system.value);
    return entry => {
      const page = index.pages[index.pageOf[entry]];
      return (!kind || kind === (page[2] ? 'forum' : entry === page[3] ? 'posts' : 'comments'))
        && (!year || index.years[entry] === year)
        && (!system || system.has(entry))
        && (!field.mark.checked || index.author[entry] === index.mark);
    };
  }

  function group(hits, sort) {
    const pages = new Map();
    for (const hit of hits) {
      const page = index.pageOf[hit.entry];
      if (!pages.has(page)) pages.set(page, []);
      pages.get(page).push(hit);
    }
    const byDate = (a, b) => index.day[a.entry] - index.day[b.entry] || a.entry - b.entry;
    const order = { new: (a, b) => byDate(b, a), old: byDate }[sort] || ((a, b) => b.score - a.score || a.entry - b.entry);
    const groups = [...pages].map(([page, list]) => ({ page, list: list.sort(order) }));
    for (const g of groups) g.score = g.list[0].score * (1 + Math.min(0.3, 0.05 * (g.list.length - 1)));
    return groups.sort((a, b) => sort ? order(a.list[0], b.list[0]) : b.score - a.score || a.page - b.page);
  }

  function excerpt(text, marked) {
    text = text.replace(/\s+/g, ' ').trim();
    const spots = [];
    for (const m of text.matchAll(/[\p{L}\p{N}\p{M}'’]+/gu)) {
      if (words(m[0]).some(word => marked.has(word))) spots.push([m.index, m.index + m[0].length, words(m[0])[0]]);
    }
    const SIZE = 260;
    let start = 0, best = 0;
    for (const [from] of spots) {
      const near = spots.filter(s => s[0] >= from && s[1] <= from + SIZE - 60);
      const value = new Set(near.map(s => s[2])).size * 10 + near.length;
      if (value > best) [best, start] = [value, from];
    }
    start = Math.max(0, start - 60);
    if (start) start = text.indexOf(' ', start) + 1;
    let end = Math.min(text.length, start + SIZE);
    if (end < text.length) end = Math.max(text.lastIndexOf(' ', end), start + 1);
    const out = [start ? '… ' : ''];
    let at = start;
    for (const [from, to] of spots) {
      if (from < start || to > end) continue;
      out.push(text.slice(at, from), element('mark', { textContent: text.slice(from, to) }));
      at = to;
    }
    out.push(text.slice(at, end), end < text.length ? ' …' : '');
    return out;
  }

  const anchor = entry => {
    const page = index.pages[index.pageOf[entry]], i = entry - page[3];
    return i ? (page[4] ? page[4][i - 1] : `c${i}`) : '';
  };

  function show({ page: number, list }, marked) {
    const page = index.pages[number], url = root + page[0];
    const box = element('article', { className: 'result' },
      element('h2', {}, element('a', { href: url, textContent: page[1] || 'Untitled' })));
    const texts = [];
    const add = ({ entry }) => {
      const id = anchor(entry);
      const kind = page[2] ? (id ? 'Forum reply' : 'Forum topic') : id ? 'Comment' : 'Post';
      const date = new Date(EPOCH + index.day[entry] * 864e5).toLocaleDateString('en-US', { dateStyle: 'long', timeZone: 'UTC' });
      const author = index.authors[index.author[entry]];
      const text = element('p', { textContent: '…' });
      box.append(element('div', { className: id ? 'hit reply' : 'hit' }, text,
        element('p', { className: 'signature' }, element('a', { href: url + (id && `#${id}`), textContent: kind }), ` | ${date}`, ...(author ? [' | ', element('b', { textContent: author })] : []))));
      texts.push([text, id]);
    };
    const fill = async () => {
      let doc;
      try {
        doc = new DOMParser().parseFromString(await load(page[0], 'text'), 'text/html');
      } catch {
        texts.forEach(([node]) => { node.textContent = ''; });
        return;
      }
      for (const [node, id] of texts.splice(0)) {
        const body = (id ? doc.getElementById(id) : doc.querySelector('article'))?.querySelector('.body');
        body?.querySelectorAll('p, br, li, blockquote, div').forEach(n => n.after(' '));
        node.replaceChildren(...excerpt(body?.textContent || '', marked));
      }
    };
    list.slice(0, 2).forEach(add);
    if (list.length > 2) {
      const rest = element('button', { className: 'link', textContent: `${plural(list.length - 2, 'more match', 'more matches')} on this page` });
      rest.addEventListener('click', () => {
        rest.remove();
        list.slice(2).forEach(add);
        fill();
      });
      box.append(rest);
    }
    fill();
    return box;
  }

  async function search() {
    const mine = ++run;
    const query = words(field.q.value).length ? field.q.value.trim() : '';
    const filters = ['in', 'year', 'system', 'mark'].some(name => new FormData(form).get(name));
    const params = new URLSearchParams([...new FormData(form)].filter(([, value]) => value));
    history.replaceState(null, '', params.size ? `?${params}` : location.pathname);
    more.hidden = true;
    if (!query && !filters) {
      results.replaceChildren();
      const forums = index.pages.filter(p => p[2]).length;
      status.textContent = `Searches ${plural(index.pages.length - forums, 'post')}${forums ? `, ${plural(forums, 'forum topic')}` : ''} and ${plural(index.day.length - index.pages.length, forums ? 'reply' : 'comment', forums ? 'comments and replies' : 'comments')}. Spelling mistakes are fine. Put words in "quotes" to match them exactly.`;
      return;
    }
    const allowed = filter();
    let hits, note = '', marked = new Set();
    if (query) {
      const parsed = parse(query);
      const { all, partial } = await match(parsed);
      if (mine !== run) return;
      hits = all.filter(h => allowed(h.entry));
      if (hits.length < 3 && !parsed.phrases.length) {
        const loose = partial.filter(h => allowed(h.entry));
        if (loose.length) note = hits.length ? ' Some match only part of your search.' : ' No entry has all your words, so these match some of them.';
        hits = hits.concat(loose);
      }
      if (parsed.corrected.length) note += ` Including results for ${parsed.corrected.join(', ')}.`;
      marked = new Set([...parsed.slots.filter(s => !s.optional).flatMap(s => [...s.found.keys()]), ...parsed.joined.map(j => j[0])]);
    } else {
      hits = index.day.map((_, entry) => ({ entry, score: 0 })).filter(h => allowed(h.entry));
    }
    const groups = group(hits, field.sort.value || (query ? '' : 'new'));
    status.textContent = hits.length ? `${plural(hits.length, 'match', 'matches')} on ${plural(groups.length, 'page')}.${note}` : 'Nothing found. Try fewer words or clear a filter.';
    results.replaceChildren();
    let shown = 0;
    const next = () => {
      results.append(...groups.slice(shown, shown += PAGE_SIZE).map(g => show(g, marked)));
      more.hidden = shown >= groups.length;
    };
    more.onclick = next;
    next();
  }

  const fail = error => {
    console.error(error);
    status.textContent = 'The search files could not be loaded. Check your connection and try again.';
  };
  let timer;
  const start = () => { clearTimeout(timer); if (index) search().catch(fail); };
  form.addEventListener('submit', event => { event.preventDefault(); start(); });
  form.addEventListener('input', event => {
    clearTimeout(timer);
    timer = setTimeout(start, event.target === field.q ? 250 : 0);
  });

  status.textContent = 'Loading…';
  open().then(opened => {
    index = opened;
    const years = [...new Set(index.years)].sort((a, b) => b - a);
    field.year.append(...years.map(year => new Option(year)));
    field.system.append(...[...index.systems.keys()].map(name => new Option(name)));
    if (!index.pages.some(p => p[2])) field.in.querySelector('[value=forum]').remove();
    const params = new URLSearchParams(location.search);
    for (const [name, value] of params) {
      if (name === 'mark') field.mark.checked = true;
      else if (['q', 'in', 'year', 'system', 'sort'].includes(name)) field[name].value = value;
    }
    for (const select of form.querySelectorAll('select')) if (select.selectedIndex < 0) select.value = '';
    if (!params.size) field.q.focus();
    return search();
  }).catch(fail);
})();

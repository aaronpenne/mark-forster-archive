// Turns a script into a list of timed events. draw.py draws them.
class Video {
  constructor(id, title, year, layout, steps) { Object.assign(this, { id, title, year, layout, steps, T: .6, sheets: {}, events: [], log: [], read: 0, seen: new Set(), lines: {} }); }
  add(kind, d, o = {}) { const e = { kind, t: +this.T.toFixed(3), d, ...o }; this.events.push(e); return e; }
  wait(s) { this.T += s; return this; }
  // Moves the highlight to a step. The first time, it waits long enough for the step to be read.
  step(n) {
    this.T = Math.max(this.T, this.read); this.add('step', 0, { n: n - 1 });
    const first = !this.seen.has(n); this.seen.add(n);
    this.read = this.T + (first ? .8 + this.steps[n - 1].split(/\s+/).length * .27 : .9);
    this.T += first ? .9 : .45; return this;
  }
  settle() { this.T = Math.max(this.T, this.read); return this; }
  pages(ids) { [].concat(ids).forEach(i => { this.sheets[i] = { id: i }; }); this.log.push(['view', [].concat(ids)]); return this; }
  write(sheet, row, text, { col = 0, speed = 1 } = {}) {
    const item = { sheet, row, col, text, id: this.events.length }, d = (.25 + text.length * .085) / speed;
    this.add('write', d, { sheet, row, col, text, id: item.id }); this.T += d + .16; this.log.push(['write', item]); return item;
  }
  head(sheet, text) { const d = .2 + text.length * .07; this.add('head', d, { sheet, text }); this.T += d + .2; return this; }
  dot(it) { this.add('dot', .22, { id: it.id }); this.T += .4; this.log.push(['dot', it]); return this; }
  cross(it) {
    this.add('cross', .38, { id: it.id }); this.T += .5; it.crossed = true; this.log.push(['cross', it]);
    // As Mark did, join neighbouring crossed-out tasks with a line down the side.
    const near = this.log.filter(l => l[0] === 'cross').map(l => l[1]).filter(o => o !== it && o.sheet === it.sheet && o.col === it.col && Math.abs(o.row - it.row) === 1 && !(this.lines[it.sheet] || []).includes(Math.min(o.row, it.row)));
    near.forEach(o => { this.add('join', .2, { a: Math.min(o.row, it.row), sheet: it.sheet, col: it.col, ids: [o.id, it.id] }); this.T += .28; });
    return this;
  }
  line(sheet, row) { this.add('line', .65, { sheet, row }); this.T += .9; (this.lines[sheet] = this.lines[sheet] || []).push(row); this.log.push(['line', { sheet, row }]); return this; }
  columns(sheet) { this.add('columns', .8, { sheet }); this.T += 1; return this; }
  highlight(items) { items.forEach(it => { this.add('dismiss', .5, { id: it.id }); this.T += .65; this.log.push(['dismiss', it]); }); return this; }
  // Looks at each task in turn. With yes, the last one is chosen. With ask, each look is answered yes or no.
  look(items, { yes = false, step = .5, ask = false, log = 'look' } = {}) {
    items.forEach((it, i) => {
      const hit = yes && i === items.length - 1, d = hit ? 1.05 : step + .15;
      this.add('look', d, { id: it.id, hit, label: ask ? (hit ? 'Yes' : 'No') : '' }); this.T += d; this.log.push([log, it, hit]);
    });
    this.T += .12; return this;
  }
  work(it, { more = false, d = 1.7 } = {}) { this.add('work', d + .8, { id: it.id, busy: d, label: more ? 'Not finished' : 'Finished' }); this.T += d + .9; this.log.push(['work', it, more]); return this; }
  end() { this.settle(); this.T += 2.5; this.total = this.T; return this; }
}
module.exports = { Video };
if (require.main === module) { const S = require('./scripts.js'), o = {}; for (const k in S) { const v = S[k](); o[k] = { title: v.title, year: v.year, layout: v.layout, steps: v.steps, total: v.total, events: v.events }; } console.log(JSON.stringify(o)); }

// Turns a script into a list of timed events. draw.py draws them.
// Everything happens on a steady beat. Each kind of action always takes the same time, and a step or a stroke of the pen starts on every other beat.
// Only one thing happens at a time: a step lights up, there is time to read it, and then it happens on the page.
// Words decide how long a step stays: three a second, and half of that when it comes round again.
const BEAT = .75, READ = s => 2 * Math.ceil((.9 + s.split(' ').length * .3) / BEAT / 2), TAKES = { write: 2, head: 2, dot: 2, cross: 2, join: 1, line: 2, columns: 2, dismiss: 2, scan: 1, chosen: 2, ask: 6, work: 4, verdict: 2 };

class Video {
  constructor(id, title, year, layout, steps, ready = 'Stands out') { Object.assign(this, { id, title, year, layout, steps, ready, beat: 2, sheets: {}, events: [], log: [], seen: new Set(), lines: {} }); }
  // Adds an event that is drawn in d seconds, and moves on by the beats that its kind takes.
  add(kind, takes, o = {}, d = takes * BEAT) { if (kind !== 'look' && kind !== 'join') this.even(); const e = { kind, t: +(this.beat * BEAT).toFixed(3), d: +d.toFixed(3), ...o }; this.events.push(e); this.beat += takes; return e; }
  even() { this.beat += this.beat % 2; return this; }
  step(n) { this.even(); if (this.now === n) return this; this.now = n; const first = !this.seen.has(n); this.seen.add(n); this.add('step', first ? Math.max(4, READ(this.steps[n - 1])) : Math.max(2, 2 * Math.round(READ(this.steps[n - 1]) / 4)), { n: n - 1 }); return this; }
  pages(ids) { [].concat(ids).forEach(i => { this.sheets[i] = { id: i }; }); this.log.push(['view', [].concat(ids)]); return this; }
  write(sheet, row, text, { col = 0 } = {}) {
    const item = { sheet, row, col, text, id: this.events.length };
    this.add('write', TAKES.write, { sheet, row, col, text, id: item.id }, Math.min(.84, .3 + text.length * .045)); this.log.push(['write', item]); return item;
  }
  head(sheet, text) { this.add('head', TAKES.head, { sheet, text }, .7); return this; }
  dot(it) { this.add('dot', TAKES.dot, { id: it.id }, .3); this.log.push(['dot', it]); return this; }
  cross(it) {
    this.add('cross', TAKES.cross, { id: it.id }, .5); this.log.push(['cross', it]);
    // Join crossed-out tasks that are directly above or below each other.
    const near = this.log.filter(l => l[0] === 'cross').map(l => l[1]).filter(o => o !== it && o.sheet === it.sheet && o.col === it.col && Math.abs(o.row - it.row) === 1 && !(this.lines[it.sheet] || []).includes(Math.min(o.row, it.row)));
    near.forEach(o => this.add('join', TAKES.join, { ids: [o.id, it.id] }, .3)); return this.even();
  }
  line(sheet, row) { this.add('line', TAKES.line, { sheet, row }, .7); (this.lines[sheet] = this.lines[sheet] || []).push(row); this.log.push(['line', { sheet, row }]); return this; }
  columns(sheet) { this.add('columns', TAKES.columns, { sheet }, .8); return this; }
  highlight(items) { items.forEach(it => { this.add('dismiss', TAKES.dismiss, { id: it.id }, .6); this.log.push(['dismiss', it]); }); return this; }
  read(items, labels = []) { items.forEach((it, i) => { this.add('look', labels[i] ? 2 : TAKES.scan, { id: it.id, label: labels[i] || '' }); this.log.push(['read', it]); }); return this.stretch(); }
  // Holds the last thing for one more beat when that is needed to end on an even one.
  stretch() { if (this.beat % 2) { this.events[this.events.length - 1].d += BEAT; this.beat++; } return this; }
  // Stays on the last thing for some more beats.
  hold(n) { this.events[this.events.length - 1].d += n * BEAT; this.beat += n; return this; }
  // Looks at each task in turn. With yes, the last one is chosen.
  look(items, { yes = false } = {}) {
    items.forEach((it, i) => { const hit = yes && i === items.length - 1; this.add('look', hit ? TAKES.chosen : TAKES.scan, { id: it.id, hit, label: hit ? this.ready : '', wait: BEAT / 2 }); this.log.push(['look', it, hit]); });
    return this.stretch();
  }
  // Compares each task with the last dotted one: four beats to read the question, two for the answer.
  ask(than, items, { yes = false, word = 'More than' } = {}) {
    this.add('box', 0, { id: than.id }, items.length * TAKES.ask * BEAT);
    items.forEach((it, i) => { const hit = yes && i === items.length - 1; this.add('look', TAKES.ask, { id: it.id, hit, ask: [word, than.text + '?'], label: hit ? 'Yes' : 'No', wait: 4 * BEAT }); this.log.push(['look', it, hit]); });
    return this;
  }
  work(it, { more = false } = {}) { this.add('work', TAKES.work, { id: it.id, label: 'Working' }); it.more = more; this.log.push(['work', it, more]); return this; }
  // Says whether the task is finished. The word stays while the step that deals with it is read, and goes when the arrow does.
  done(it, n) { const o = { id: it.id, label: it.more ? 'Not finished' : 'Finished' }; const e = this.add('verdict', TAKES.verdict, o); if (n) { this.step(n); e.d = +(this.beat * BEAT - e.t - .65).toFixed(3); } return this; }
  end() { this.beat += 6; this.total = this.beat * BEAT; return this; }
}
module.exports = { Video };
if (require.main === module) { const S = require('./scripts.js'), o = {}; for (const k in S) { const v = S[k](); o[k] = { title: v.title, year: v.year, layout: v.layout, steps: v.steps, total: v.total, events: v.events }; } console.log(JSON.stringify(o)); }

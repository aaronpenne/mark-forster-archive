// Turns a script into a list of timed events. draw.py draws them.
// Only one thing moves at a time: a step lights up, there is time to read it, and then it happens on the page.
class Video {
  constructor(id, title, year, layout, steps, ready = 'Stands out') { Object.assign(this, { id, title, year, layout, steps, ready, T: .5, sheets: {}, events: [], log: [], seen: new Set(), lines: {}, asks: 0 }); }
  add(kind, d, o = {}) { const e = { kind, t: +this.T.toFixed(3), d: +d.toFixed(3), ...o }; this.events.push(e); return e; }
  wait(s) { this.T += s; return this; }
  hold(n) { const first = !this.seen.has(n); this.seen.add(n); return first ? .7 + this.steps[n - 1].split(/\s+/).length * .21 : .6; }
  step(n) { this.add('step', 0, { n: n - 1 }); this.T += this.hold(n); return this; }
  pages(ids) { [].concat(ids).forEach(i => { this.sheets[i] = { id: i }; }); this.log.push(['view', [].concat(ids)]); return this; }
  write(sheet, row, text, { col = 0, speed = 1 } = {}) {
    const item = { sheet, row, col, text, id: this.events.length }, d = (.25 + text.length * .085) / speed;
    this.add('write', d, { sheet, row, col, text, id: item.id }); this.T += d + .16; this.log.push(['write', item]); return item;
  }
  head(sheet, text) { const d = .2 + text.length * .07; this.add('head', d, { sheet, text }); this.T += d + .2; return this; }
  dot(it) { this.add('dot', .25, { id: it.id }); this.T += .6; this.log.push(['dot', it]); return this; }
  cross(it) {
    this.add('cross', .42, { id: it.id }); this.T += .55; this.log.push(['cross', it]);
    // Join crossed-out tasks that are directly above or below each other.
    const near = this.log.filter(l => l[0] === 'cross').map(l => l[1]).filter(o => o !== it && o.sheet === it.sheet && o.col === it.col && Math.abs(o.row - it.row) === 1 && !(this.lines[it.sheet] || []).includes(Math.min(o.row, it.row)));
    near.forEach(o => { this.add('join', .22, { ids: [o.id, it.id] }); this.T += .3; });
    this.T += .2; return this;
  }
  line(sheet, row) { this.add('line', .7, { sheet, row }); this.T += 1; (this.lines[sheet] = this.lines[sheet] || []).push(row); this.log.push(['line', { sheet, row }]); return this; }
  columns(sheet) { this.add('columns', .8, { sheet }); this.T += 1; return this; }
  highlight(items) { items.forEach(it => { this.add('dismiss', .55, { id: it.id }); this.T += .75; this.log.push(['dismiss', it]); }); return this; }
  read(items, labels = []) { items.forEach((it, i) => { const d = labels[i] ? .9 : .3; this.add('look', d, { id: it.id, label: labels[i] || '' }); this.T += d; this.log.push(['read', it]); }); this.T += .2; return this; }
  // Looks at each task in turn. With yes, the last one is chosen.
  look(items, { yes = false, step = .5 } = {}) {
    items.forEach((it, i) => { const hit = yes && i === items.length - 1, d = hit ? 1.5 : step + .1; this.add('look', d, { id: it.id, hit, label: hit ? this.ready : '', wait: .35 }); this.T += d; this.log.push(['look', it, hit]); });
    this.T += .1; return this;
  }
  // Compares each task with the last dotted one, which is boxed. Slower the first few times.
  ask(than, items, { yes = false, word = 'More than' } = {}) {
    const box = this.add('box', 0, { id: than.id }), t0 = this.T; this.T += .35;
    items.forEach((it, i) => {
      const hit = yes && i === items.length - 1, think = this.asks < 2 ? 1.5 : this.asks < 5 ? 1 : .6, d = think + (hit ? 1.1 : this.asks < 5 ? .9 : .6); this.asks++;
      this.add('look', d, { id: it.id, hit, ask: [word, than.text + '?'], label: hit ? 'Yes' : 'No', wait: think }); this.T += d; this.log.push(['look', it, hit]);
    });
    box.d = +(this.T - t0).toFixed(3); this.T += .1; return this;
  }
  work(it, { more = false, d = 1.8 } = {}) { this.add('work', d, { id: it.id, label: 'Working' }); this.T += d; it.more = more; this.log.push(['work', it, more]); return this; }
  // Says whether the task is finished, as the step that deals with it lights up.
  done(it, n) { if (n) this.add('step', 0, { n: n - 1 }); const d = Math.max(1, n ? this.hold(n) : 1); this.add('verdict', d, { id: it.id, label: it.more ? 'Not finished' : 'Finished' }); this.T += d + .1; return this; }
  end() { this.T += 3; this.total = this.T; return this; }
}
module.exports = { Video };
if (require.main === module) { const S = require('./scripts.js'), o = {}; for (const k in S) { const v = S[k](); o[k] = { title: v.title, year: v.year, layout: v.layout, steps: v.steps, total: v.total, events: v.events }; } console.log(JSON.stringify(o)); }

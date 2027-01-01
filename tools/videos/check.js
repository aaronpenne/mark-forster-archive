// node check.js   Replays each video and fails if a step breaks the rules of its system.
const assert = require('assert'), scripts = require('./scripts.js');
const names = a => a.map(i => i.text).join(', ');

function replay(id, rules) {
  const v = scripts[id](), st = { v, items: [], gone: new Set(), dismissed: new Set(), prev: null };
  st.open = f => st.items.filter(i => !st.gone.has(i) && !st.dismissed.has(i) && (!f || f(i)));
  st.ok = (c, m) => assert(c, `${id}: ${m}`);
  let owed = null, done = null;
  for (const [what, it, x] of v.log) {
    if (['look', 'work', 'dot', 'dismiss', 'read'].includes(what)) st.ok(st.open().includes(it), `${what} on a task that is gone: ${it.text}`);
    if (['look', 'work', 'read', 'write', 'cross'].includes(what) && v.sheets[it.sheet]) st.ok(st.shown.includes(it.sheet), `${what} ${it.text} on a page that is not showing`);
    if (what === 'view') st.shown = it;
    if (what === 'write') {
      const col = st.items.filter(i => i.sheet === it.sheet && i.col === it.col);
      st.ok(!col.some(i => i.row === it.row), `two tasks on one line: ${it.text}`);
      if (owed && it.text === owed.text) owed = null;
    }
    if (what === 'cross') { st.ok(done === it || st.deleted === it, `crossed out without work: ${it.text}`); if (owed) { st.ok(id === 'five-two', `crossed out before writing again: ${it.text}`); } }
    (rules[what] || (() => {}))(it, x, st);
    if (what === 'write') st.items.push(it);
    if (what === 'work') { st.ok(!owed, `${owed && owed.text} was never written again`); done = it; if (x) owed = it; }
    if (what === 'cross') st.gone.add(it);
    if (what === 'delete') st.deleted = it;
    if (what === 'dismiss') st.dismissed.add(it);
  }
  st.ok(!owed, 'unfinished task left out'); if (rules.end) rules.end(st);
  return `${id}: ${v.log.length} steps, ${v.total.toFixed(0)} seconds`;
}
const atEnd = (it, x, st) => st.ok(st.items.every(i => i.row < it.row), `${it.text} is not at the end`);

// Final Version and Final Version Perfected: dots, comparisons, order of work.
function chain(perfected) {
  let dots = [], from = null, seen = [], building = true;
  const below = st => st.open(i => i.row > from.row);
  return {
    write: atEnd,
    dot(it, x, st) {
      if (!dots.length) st.ok(it === st.open()[0], 'the first dot is not on the first task');
      else if (!(seen.length && seen[seen.length - 1][1] && seen[seen.length - 1][0] === it)) st.ok(!perfected && it === st.open().slice(-1)[0], `dot without a yes: ${it.text}`);
      dots.push(it); from = it; seen = [];
    },
    look(it, hit, st) { const want = below(st).filter(i => !seen.some(s => s[0] === i)); st.ok(it === want[0], `looked at ${it.text}, expected ${want[0] && want[0].text}`); seen.push([it, hit]); },
    work(it, x, st) {
      st.ok(it === dots[dots.length - 1], `${it.text} is not the last dotted task`);
      if (perfected || building) { const missed = below(st).filter(i => !seen.some(s => s[0] === i)); st.ok(!missed.length, `did not look at ${names(missed)}`); }
      dots.pop(); from = it; seen = []; building = !dots.length;
    },
  };
}
// Lists worked by going round: the next task looked at is always the next open one.
function rounds(region, extra = {}) {
  let last = null, hit = null; const o = {
    passEmpty: 0,
    look(it, h, st) {
      const r = st.open(region(it, st)).sort((a, b) => a.col - b.col || a.row - b.row), key = i => i.col * 100 + i.row;
      const same = last && region(it, st)(last), next = same ? r.find(i => key(i) > key(last)) || r[0] : r[0];
      st.ok(it === next, `looked at ${it.text}, expected ${next && next.text}`);
      if (!same) o.passEmpty = 0; last = it; hit = h ? it : null; o.passEmpty = h ? 0 : o.passEmpty + 1;
    },
    work(it, x, st) { st.ok(hit === it, `${it.text} did not stand out`); hit = null; },
    ...extra,
  }; return o;
}
const out = [];
out.push(replay('fvp', chain(true)), replay('fv', chain(false)));
out.push(replay('simple-scanning', rounds(() => () => true, { write: atEnd })));
{
  const page = it => i => i.sheet === it.sheet, lastPage = st => st.items.map(i => i.sheet).sort().slice(-1)[0];
  const r = rounds(page, { write(it, x, st) { st.ok(st.items.every(i => i.sheet < it.sheet || (i.sheet === it.sheet && i.row < it.row)), `${it.text} is not at the end`); },
    dismiss(it, x, st) { st.ok(it.sheet !== lastPage(st), 'dismissed on the last page'); st.ok(r.passEmpty >= st.open(page(it)).length, `dismissed ${it.text} too early`); } });
  out.push(replay('af1', r));
}
{
  let line = 0, lines = 0; const closed = i => i.row <= line, r = rounds(it => i => closed(i) === closed(it), {
    write: atEnd, line(it, x, st) { st.ok(!lines++ || !st.open(closed).length, 'new line drawn too early'); line = it.row; },
    dismiss(it, x, st) { st.ok(closed(it), 'dismissed from the open list'); st.ok(r.passEmpty >= st.open(closed).length, `dismissed ${it.text} too early`); } });
  out.push(replay('af4', r));
}
{
  // Column 2 must all be worked on before the page is left, and dismissing needs a visit with nothing done in column 1.
  let did = {}; const worked = new Set(), urgent = new Set(['Call bank']);
  const r = rounds(it => i => i.sheet === it.sheet, {
    write(it, x, st) { if (it.col === 1) st.ok(urgent.has(it.text) ? it.sheet === r.page : true, 'urgent task on the wrong page'); else st.ok(st.items.filter(i => i.col === 0).every(i => i.sheet < it.sheet || i.row < it.row), `${it.text} is not at the end of column 1`); },
    dismiss(it, x, st) { st.ok(it.col === 0 && it.sheet === '1' && !did[it.sheet], `dismissed ${it.text} wrongly`); st.ok(!st.open(i => i.sheet === it.sheet && i.col === 1 && !worked.has(i)).length, 'column 2 was not worked on'); },
  });
  const w = r.work; r.work = (it, x, st) => { if (it.col === 0) w(it, x, st); worked.add(it); if (it.col === 0) did[it.sheet] = true; };
  const l = r.look; r.look = (it, h, st) => { if (it.sheet !== r.page) { if (r.page) st.ok(!st.open(i => i.sheet === r.page && i.col === 1 && !worked.has(i)).length, 'left a page before working on column 2'); r.page = it.sheet; did[it.sheet] = false; } l(it, h, st); };
  
  out.push(replay('superfocus', r));
}
{
  let line = null, first = true;
  out.push(replay('dit', {
    line(it, x, st) { if (line) st.ok(!st.open(i => i.sheet === line.sheet).length, 'the next day started with tasks left'); line = line || it; },
    write(it, x, st) { if (line && it.sheet === line.sheet) st.ok(it.row > line.row, 'added to a closed list'); },
    work(it, x, st) { if (first) { st.ok(line && it.text === 'Clear garage', 'the Current Initiative was not first'); first = false; } },
  }));
}
{
  let fed = true;
  out.push(replay('five-two', {
    work(it, x, st) { const o = st.open(); st.ok(it === o[0], `${it.text} is out of order`); st.ok(o.length > 2, 'two left, but no tasks were added'); st.batch = 0; st.expect = x ? it.text : null; },
    write(it, x, st) { atEnd(it, x, st); if (st.expect === it.text) { st.expect = null; return; } if (!st.batch) st.ok([0, 2].includes(st.open().length), `topped up with ${st.open().length} left`); st.batch = (st.batch || 0) + 1; st.ok(st.open().length < 5, 'more than five tasks'); },
  }));
}
console.log(out.join('\n'));

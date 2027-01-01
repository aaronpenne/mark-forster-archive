// What happens in each video. Every rule shown comes from the system's page in _systems/.
const { Video } = require('./timeline.js');
const S = {};
const again = (v, it, row, where = it.sheet) => { const n = v.write(where, row, it.text); v.cross(it); return n; };
const list = (v, sheet, names, from = 1, speed = 1.35) => names.map((n, i) => v.write(sheet, from + i, n, { speed }));
const TASKS = ['Write report', 'Tidy desk', 'Email', 'Call plumber', 'Pay bills', 'Read a chapter'];

S.fvp = () => {
  const v = new Video('fvp', ['Final Version', 'Perfected'], 2015, 'one', ['List your tasks.', 'Dot the first one. Don’t do it yet.', 'What do I want to do more than this? Dot it and ask again.', 'At the end, do the last dotted task.', 'Not finished? Write it again at the end.', 'Go to the dot before it. Ask again, looking only below.', 'First task done? Dot the next one left.', 'Urgent? Write it at the end.']).pages('p');
  v.step(1); const [rep, desk, mail, call, bills, read] = list(v, 'p', TASKS);
  v.step(2).dot(rep);
  v.step(3).wait(.8).look([desk, mail], { yes: true, ask: true, step: .9 }).dot(mail).look([call, bills], { yes: true, ask: true, step: .8 }).dot(bills).look([read], { ask: true, step: .8 });
  v.step(4).work(bills).cross(bills);
  v.step(6).look([read], { ask: true, step: 1 }).step(4).work(mail, { more: true });
  v.step(5); const mail2 = again(v, mail, 7);
  v.step(6).look([call], { yes: true, ask: true }).dot(call).look([read, mail2], { ask: true, step: .6 });
  v.step(4).work(call, { d: 1.3 }).cross(call);
  v.step(6).look([read, mail2], { ask: true, step: .6 }).step(4).work(rep, { more: true, d: 2 });
  v.step(5); const rep2 = again(v, rep, 8);
  v.step(7).dot(desk);
  v.step(8); const bank = v.write('p', 9, 'Call the bank');
  v.step(3).look([read, mail2, rep2, bank], { yes: true, ask: true, step: .35 }).dot(bank).step(4).work(bank, { d: 1.3 }).cross(bank);
  return v.end();
};

S.fv = () => {
  const v = new Video('fv', ['The Final Version'], 2012, 'one', ['List your tasks.', 'Dot the first one. Don’t do it yet.', 'What do I want to do before I do this? Dot it and ask again.', 'At the end, do the dotted tasks in reverse order.', 'Not finished? Write it again at the end.', 'All the dots done? Start again from the first task left.', 'Urgent? Write it at the end, dot it and do it next.']).pages('p');
  v.step(1); const [rep, desk, mail, call, bills, read] = list(v, 'p', TASKS);
  v.step(2).dot(rep);
  v.step(3).wait(.8).look([desk, mail], { yes: true, ask: true, step: .9 }).dot(mail).look([call, bills], { yes: true, ask: true, step: .8 }).dot(bills).look([read], { ask: true, step: .8 });
  v.step(4).work(bills).cross(bills).work(mail, { more: true });
  v.step(5); const mail2 = again(v, mail, 7);
  v.step(4).work(rep, { more: true, d: 2 }).step(5); const rep2 = again(v, rep, 8);
  v.step(6).dot(desk).step(3).look([call], { yes: true, ask: true }).dot(call).look([read, mail2, rep2], { ask: true, step: .4 });
  v.step(7); const bank = v.write('p', 9, 'Call the bank'); v.dot(bank).work(bank, { d: 1.3 }).cross(bank);
  v.step(4).work(call, { d: 1.2 }).cross(call).work(desk, { d: 1.2 }).cross(desk);
  v.step(6).dot(read);
  return v.end();
};

S['simple-scanning'] = () => {
  const v = new Video('simple-scanning', ['Simple Scanning'], 2017, 'one', ['List your tasks.', 'Read the list through once, quickly.', 'Go down it until a task stands out.', 'Work on it for as long as you like.', 'More to do? Write it again at the end and cross out the old one.', 'Carry on down. At the end, go back to the top.', 'New task? Add it at the end.', 'Delete tasks you no longer want to do.']).pages('p');
  v.step(1); const [rep, desk, mail, call, bills, hol, read] = list(v, 'p', ['Write report', 'Tidy desk', 'Email', 'Call plumber', 'Pay bills', 'Plan holiday', 'Read a chapter']);
  v.step(2).look([rep, desk, mail, call, bills, hol, read], { step: .12, log: 'read' });
  v.step(3).look([rep, desk, mail], { yes: true });
  v.step(4).work(mail, { more: true });
  v.step(5); const mail2 = again(v, mail, 8);
  v.step(6).look([call, bills], { yes: true }).work(bills, { d: 1.4 }).cross(bills).look([hol, read, mail2]).look([rep], { yes: true });
  v.step(4).work(rep, { more: true, d: 2 }).step(5); const rep2 = again(v, rep, 9);
  v.step(7); const st = v.write('p', 10, 'Buy stamps');
  v.step(6).look([desk, call], { yes: true, step: .35 }).work(call, { d: 1.2 }).cross(call).look([hol, read], { yes: true, step: .35 }).work(read, { d: 1.2 }).cross(read).look([mail2, rep2, st], { step: .3 });
  v.step(8).settle(); v.log.push(['delete', hol]); v.cross(hol);
  return v.end();
};

S.af1 = () => {
  const v = new Video('af1', ['Autofocus'], 2009, 'two', ['Write one long list. Add new tasks at the end.', 'Read the first page without doing anything.', 'Go through it slowly until a task stands out. Work on it.', 'Not finished? Write it again at the end and cross out the old one.', 'Go round the page until nothing else stands out. Then go to the next.', 'After the last page, go back to the first.', 'Nothing stands out at all? Dismiss what is left. Not on the last page.', 'Review dismissed tasks later.']).pages(['1', '2']);
  v.step(1); const [mail, photos, call, ital, bills, garage] = list(v, '1', ['Email', 'Sort photos', 'Call plumber', 'Learn Italian', 'Pay bills', 'Clear garage']);
  const [hol, read, shelf] = list(v, '2', ['Plan holiday', 'Read a chapter', 'Fix shelf']);
  v.step(2).look([mail, photos, call, ital, bills, garage], { step: .12, log: 'read' });
  v.step(3).look([mail], { yes: true }).work(mail, { more: true });
  v.step(4); const mail2 = again(v, mail, 4, '2');
  v.step(5).look([photos, call], { yes: true }).work(call, { d: 1.4 }).cross(call).look([ital, bills], { yes: true }).work(bills, { d: 1.2 }).cross(bills).look([garage, photos, ital, garage]);
  v.settle().look([hol, read, shelf, mail2], { step: .1, log: 'read' }).look([hol, read], { yes: true }).work(read, { more: true });
  v.step(4); const read2 = again(v, read, 5); v.step(5).look([shelf, mail2, read2, hol, shelf, mail2, read2], { step: .22 });
  v.step(6).look([photos, ital, garage], { step: .8 });
  v.step(7).settle().highlight([photos, ital, garage]);
  v.step(8).write('2', 6, 'Review dismissed');
  return v.end();
};

S.af4 = () => {
  const v = new Video('af4', ['Autofocus 4'], 2009, 'one', ['List your tasks and draw a line under them.', 'New tasks go below the line.', 'Go round the tasks above the line. Do what feels ready.', 'More to do? Write it again at the end.', 'A whole round and nothing feels ready? Go once through the tasks below.', 'Go back above the line. Nothing the first time through? Dismiss what is left.', 'Nothing left above? Draw a new line at the end.']).pages('p');
  v.step(1); const [rep, mail, photos, bills, garage] = list(v, 'p', ['Write report', 'Email', 'Sort photos', 'Pay bills', 'Clear garage']); v.line('p', 5);
  v.step(2); const [call, st] = list(v, 'p', ['Call plumber', 'Buy stamps'], 6);
  v.step(3).look([rep, mail], { yes: true }).work(mail, { more: true });
  v.step(4); const mail2 = again(v, mail, 8);
  v.step(3).look([photos, bills], { yes: true }).work(bills, { d: 1.3 }).cross(bills).look([garage, rep], { yes: true }).work(rep, { more: true, d: 2 });
  v.step(4); const rep2 = again(v, rep, 9);
  v.step(3).look([photos, garage]).look([photos, garage]);
  v.step(5).wait(.6).look([call], { yes: true }).work(call, { d: 1.4 }).cross(call).look([st, mail2, rep2]);
  v.step(6).wait(.8).look([photos, garage], { step: .8 }).settle().highlight([photos, garage]);
  v.step(7).line('p', 9).step(2).write('p', 10, 'Book dentist');
  return v.end();
};

S.superfocus = () => {
  const v = new Video('superfocus', ['SuperFocus'], 2011, 'two', ['Rule two columns. List your tasks in column 1.', 'Go through column 1. Do what feels ready.', 'Done, but will come up again? Write it at the end of column 1.', 'Not finished? Write it in column 2 of the next page.', 'Urgent? Write it in column 2 of this page.', 'Work on everything in column 2 before you leave the page.', 'Did nothing in column 1? Dismiss what is left in it. Not on the last page.']).pages(['1', '2']);
  v.step(1).columns('1'); const [mail, photos, rep, call, ital, bills] = list(v, '1', ['Email', 'Photos', 'Report', 'Plumber', 'Italian', 'Bills']);
  v.columns('2'); const [hol, book, shelf] = list(v, '2', ['Holiday', 'Read', 'Shelf']);
  v.step(2).look([mail], { yes: true }).work(mail, { d: 1.4 });
  v.step(3); const mail2 = again(v, mail, 4, '2');
  v.step(2).look([photos, rep], { yes: true }).work(rep, { more: true });
  v.step(4); const rep2 = v.write('2', 1, 'Report', { col: 1 }); v.cross(rep);
  v.step(5); const bank = v.write('1', 1, 'Bank', { col: 1 });
  v.step(2).look([call], { yes: true }).work(call, { d: 1.2 }).cross(call).look([ital, bills], { yes: true }).work(bills, { d: 1.2 }).cross(bills);
  v.step(6).look([bank], { yes: true }).work(bank, { d: 1.4 }).cross(bank).look([photos, ital], { step: .35 });
  v.step(2).look([hol, book], { yes: true }).work(book, { d: 1.3 }).cross(book).look([shelf, mail2], { step: .35 });
  v.step(6).look([rep2], { yes: true }).work(rep2, { more: true });
  v.step(4); const rep3 = v.write('1', 2, 'Report', { col: 1 }); v.cross(rep2).look([hol, shelf, mail2], { step: .25 });
  v.step(2).look([photos, ital], { step: .8 }).step(6).look([rep3], { yes: true }).work(rep3, { d: 2 }).cross(rep3);
  v.step(7).settle().highlight([photos, ital]);
  return v.end();
};

S.dit = () => {
  const v = new Video('dit', ['Do It Tomorrow'], 2006, 'two', ['Keep a page for each day.', 'Start the day by drawing a line under today’s list.', 'Do some work on your Current Initiative first. This is one project you start every day with.', 'Then finish everything above the line, in any order.', 'Write new work on tomorrow’s page.', 'Can’t wait until tomorrow? Write it below the line and do it today.', 'More than a few days behind? Find out why and cut your work.']).pages(['m', 't']);
  v.step(1).head('m', 'Monday').head('t', 'Tuesday'); const [garage, mail, rep, bills] = list(v, 'm', ['Clear garage', 'Email', 'Write report', 'Pay bills']);
  v.step(2).line('m', 4);
  v.step(3).wait(.8).work(garage, { more: true, d: 2 }).write('t', 1, 'Clear garage'); v.cross(garage);
  v.step(4).work(mail, { d: 1.4 }).cross(mail);
  v.step(5).write('t', 2, 'Email'); v.write('t', 3, 'Call plumber'); v.write('t', 4, 'Buy stamps');
  v.step(4).work(bills, { d: 1.3 }).cross(bills);
  v.step(6); const bank = v.write('m', 5, 'Call the bank'); v.work(bank, { d: 1.5 }).cross(bank);
  v.step(4).work(rep, { d: 2 }).cross(rep);
  v.step(2).line('t', 4).step(7);
  return v.end();
};

S['five-two'] = () => {
  const v = new Video('five-two', ['The 5/2 list'], 2015, 'long', ['Write five tasks.', 'Work on them in order.', 'Not finished? Cross it out and write it at the end.', 'Only two left? Add three more.', 'There is no long list behind it. Ask what you should be doing now.']).pages('p');
  v.step(1); const [rep, mail, bills, desk, call] = list(v, 'p', ['Write report', 'Email', 'Pay bills', 'Tidy desk', 'Call plumber']);
  v.step(2).work(rep, { more: true });
  v.step(3).cross(rep); const rep2 = v.write('p', 6, 'Write report');
  v.step(2).work(mail, { d: 1.3 }).cross(mail).work(bills, { d: 1.3 }).cross(bills).work(desk, { d: 1.3 }).cross(desk);
  v.step(4).look([call, rep2], { step: .5, log: 'read' }).step(5); const [den, st, hol] = list(v, 'p', ['Book dentist', 'Buy stamps', 'Plan holiday'], 7);
  v.step(2).work(call, { d: 1.2 }).cross(call).work(rep2, { d: 2 }).cross(rep2).work(den, { d: 1.2 }).cross(den);
  v.step(4).look([st, hol], { step: .5, log: 'read' }); list(v, 'p', ['Email', 'Fix shelf', 'Read a chapter'], 10);
  return v.end();
};
module.exports = S;

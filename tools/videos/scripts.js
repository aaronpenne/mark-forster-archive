// What happens in each video. Every rule shown comes from the system's page in _systems/.
const { Video } = require('./timeline.js');
const S = {};
const again = (v, it, row, where = it.sheet) => { const n = v.write(where, row, it.text); v.cross(it); return n; };
const list = (v, sheet, names, from = 1, speed = 1.35) => names.map((n, i) => v.write(sheet, from + i, n, { speed }));
const TASKS = ['Write report', 'Tidy desk', 'Email', 'Call plumber', 'Pay bills', 'Read a chapter'];
const CROSS = 'Cross it out. If it isn’t finished, write it again at the end first.';

S.fvp = () => {
  const v = new Video('fvp', ['Final Version', 'Perfected'], 2015, 'one', ['List your tasks.', 'Dot the first one.', 'Go down the list. Do I want to do this more than the last dotted task?', 'If yes, dot it.', 'At the end of the list, do the last dotted task.', 'Cross it out. If it isn’t finished, write it again at the end first.', 'Go back to the previous dot. Ask again, only below the task you just did.', 'First task done? Dot the next one left.', 'Urgent? Write it at the end.']).pages('p');
  v.step(1); const [rep, desk, mail, call, bills, read] = list(v, 'p', TASKS);
  v.step(2).dot(rep);
  v.step(3).ask(rep, [desk, mail], { yes: true }).step(4).dot(mail);
  v.step(3).ask(mail, [call, bills], { yes: true }).step(4).dot(bills);
  v.step(3).ask(bills, [read]);
  v.step(5).work(bills).done(bills, 6).cross(bills);
  v.step(7).ask(mail, [read]).step(5).work(mail, { more: true }).done(mail, 6); const mail2 = again(v, mail, 7);
  v.step(7).ask(rep, [call], { yes: true }).step(4).dot(call).step(3).ask(call, [read, mail2]);
  v.step(5).work(call).done(call, 6).cross(call);
  v.step(7).ask(rep, [read, mail2]).step(5).work(rep, { more: true, d: 2.2 }).done(rep, 6); const rep2 = again(v, rep, 8);
  v.step(8).dot(desk);
  v.step(9); const bank = v.write('p', 9, 'Call the bank');
  v.step(3).ask(desk, [read, mail2, rep2, bank], { yes: true }).step(4).dot(bank).step(5).work(bank).done(bank, 6).cross(bank);
  return v.end();
};

S.fv = () => {
  const word = 'Before', v = new Video('fv', ['The Final Version'], 2012, 'one', ['List your tasks.', 'Dot the first one. Don’t do it yet.', 'Go down the list. Do I want to do this before the last dotted task?', 'Yes? Dot it.', 'At the end of the list, do the dotted tasks in reverse order.', CROSS, 'All the dots done? Start again from the first task left.', 'Urgent? Write it at the end, dot it and do it next.']).pages('p');
  v.step(1); const [rep, desk, mail, call, bills, read] = list(v, 'p', TASKS);
  v.step(2).dot(rep);
  v.step(3).ask(rep, [desk, mail], { yes: true, word }).step(4).dot(mail);
  v.step(3).ask(mail, [call, bills], { yes: true, word }).step(4).dot(bills);
  v.step(3).ask(bills, [read], { word });
  v.step(5).work(bills).done(bills, 6).cross(bills);
  v.step(5).work(mail, { more: true }).done(mail, 6); const mail2 = again(v, mail, 7);
  v.step(5).work(rep, { more: true, d: 2.2 }).done(rep, 6); const rep2 = again(v, rep, 8);
  v.step(7).dot(desk).step(3).ask(desk, [call], { yes: true, word }).step(4).dot(call).step(3).ask(call, [read, mail2, rep2], { word });
  v.step(8); const bank = v.write('p', 9, 'Call the bank'); v.dot(bank).work(bank).done(bank, 6).cross(bank);
  v.step(5).work(call).done(call, 6).cross(call).step(5).work(desk).done(desk, 6).cross(desk);
  v.step(7).dot(read);
  return v.end();
};

S['simple-scanning'] = () => {
  const v = new Video('simple-scanning', ['Simple Scanning'], 2017, 'one', ['List your tasks.', 'Read the list through once, quickly.', 'Go down the list until a task stands out.', 'Work on it for as long as you like.', CROSS, 'At the end of the list, go back to the top.', 'New task? Add it at the end.', 'Delete tasks you no longer want to do.']).pages('p');
  v.step(1); const [rep, desk, mail, call, bills, hol, read] = list(v, 'p', ['Write report', 'Tidy desk', 'Email', 'Call plumber', 'Pay bills', 'Plan holiday', 'Read a chapter']);
  v.step(2).read([rep, desk, mail, call, bills, hol, read]);
  v.step(3).look([rep, desk, mail], { yes: true }).step(4).work(mail, { more: true }).done(mail, 5); const mail2 = again(v, mail, 8);
  v.step(3).look([call, bills], { yes: true }).step(4).work(bills).done(bills, 5).cross(bills);
  v.step(3).look([hol, read, mail2]).step(6).look([rep], { yes: true }).step(4).work(rep, { more: true, d: 2.2 }).done(rep, 5); const rep2 = again(v, rep, 9);
  v.step(7); const st = v.write('p', 10, 'Buy stamps');
  v.step(3).look([desk, call], { yes: true }).step(4).work(call).done(call, 5).cross(call);
  v.step(3).look([hol, read], { yes: true }).step(4).work(read).done(read, 5).cross(read);
  v.step(3).look([mail2, rep2, st]);
  v.step(8); v.log.push(['delete', hol]); v.cross(hol);
  return v.end();
};

S.af1 = () => {
  const v = new Video('af1', ['Autofocus'], 2009, 'two', ['Write one long list. Add new tasks at the end.', 'Read the page through quickly.', 'Go round the page until a task stands out. Work on it.', 'Cross it out. If it isn’t finished, write it again at the end of the list first.', 'Nothing else stands out? Go to the next page. After the last, go back to the first.', 'Nothing at all stands out on a visit? Dismiss what is left with a highlighter. Not on the last page.', 'Review dismissed tasks later.']).pages(['1', '2']);
  v.step(1); const [mail, photos, call, ital, bills, garage] = list(v, '1', ['Email', 'Sort photos', 'Call plumber', 'Learn Italian', 'Pay bills', 'Clear garage']);
  const [hol, read, shelf] = list(v, '2', ['Plan holiday', 'Read a chapter', 'Fix shelf']);
  v.step(2).read([mail, photos, call, ital, bills, garage]);
  v.step(3).look([mail], { yes: true }).work(mail, { more: true }).done(mail, 4); const mail2 = again(v, mail, 4, '2');
  v.step(3).look([photos, call], { yes: true }).work(call).done(call, 4).cross(call);
  v.step(3).look([ital, bills], { yes: true }).work(bills).done(bills, 4).cross(bills).step(3).look([garage, photos, ital, garage]);
  v.step(5).step(2).read([hol, read, shelf, mail2]);
  v.step(3).look([hol, read], { yes: true }).work(read, { more: true }).done(read, 4); const read2 = again(v, read, 5);
  v.step(3).look([shelf, mail2, read2, hol, shelf, mail2, read2], { step: .3 });
  v.step(5).step(3).look([photos, ital, garage], { step: .8 });
  v.step(6).highlight([photos, ital, garage]);
  v.step(7).write('2', 6, 'Review dismissed');
  return v.end();
};

S.af4 = () => {
  const v = new Video('af4', ['Autofocus 4'], 2009, 'one', ['List your tasks and draw a line under them.', 'New tasks go below the line.', 'Go round the tasks above the line. Work on what feels ready.', CROSS, 'A whole round and nothing feels ready? Go once through the tasks below the line.', 'Go back above the line. Nothing the first time through? Dismiss what is left.', 'Nothing left above? Draw a new line at the end.'], 'Feels ready').pages('p');
  v.step(1); const [rep, mail, photos, bills, garage] = list(v, 'p', ['Write report', 'Email', 'Sort photos', 'Pay bills', 'Clear garage']); v.line('p', 5);
  v.step(2); const [call, st] = list(v, 'p', ['Call plumber', 'Buy stamps'], 6);
  v.step(3).look([rep, mail], { yes: true }).work(mail, { more: true }).done(mail, 4); const mail2 = again(v, mail, 8);
  v.step(3).look([photos, bills], { yes: true }).work(bills).done(bills, 4).cross(bills);
  v.step(3).look([garage, rep], { yes: true }).work(rep, { more: true, d: 2.2 }).done(rep, 4); const rep2 = again(v, rep, 9);
  v.step(3).look([photos, garage]).look([photos, garage]);
  v.step(5).look([call], { yes: true }).work(call).done(call, 4).cross(call).step(5).look([st, mail2, rep2]);
  v.step(6).look([photos, garage], { step: .8 }).highlight([photos, garage]);
  v.step(7).line('p', 9).step(2).write('p', 10, 'Book dentist');
  return v.end();
};

S.superfocus = () => {
  const v = new Video('superfocus', ['SuperFocus'], 2011, 'two', ['Rule two columns. List your tasks in column 1.', 'Go through column 1. Work on what feels ready. Cross it out.', 'Will it come up again? Write it at the end of column 1.', 'Not finished? Write it in column 2 of the next page. After the last page comes the first.', 'Urgent? Write it in column 2 of this page.', 'Work on everything in column 2 before you leave the page.', 'Did nothing in column 1? Dismiss what is left in it. Not on the last page.'], 'Feels ready').pages(['1', '2']);
  v.step(1).columns('1'); const [mail, photos, rep, call, ital, bills] = list(v, '1', ['Email', 'Photos', 'Report', 'Plumber', 'Italian', 'Bills']);
  v.columns('2'); const [hol, book, shelf] = list(v, '2', ['Holiday', 'Read', 'Shelf']);
  v.step(2).look([mail], { yes: true }).work(mail).done(mail, 3); const mail2 = again(v, mail, 4, '2');
  v.step(2).look([photos, rep], { yes: true }).work(rep, { more: true }).done(rep, 4); const rep2 = v.write('2', 1, 'Report', { col: 1 }); v.cross(rep);
  v.step(5); const bank = v.write('1', 1, 'Bank', { col: 1 });
  v.step(2).look([call], { yes: true }).work(call).done(call).cross(call).look([ital, bills], { yes: true }).work(bills).done(bills).cross(bills);
  v.step(6).look([bank]).work(bank).done(bank).cross(bank).step(2).look([photos, ital]);
  v.step(2).look([hol, book], { yes: true }).work(book).done(book).cross(book).look([shelf, mail2]);
  v.step(6).look([rep2]).work(rep2, { more: true }).done(rep2, 4); const rep3 = v.write('1', 2, 'Report', { col: 1 }); v.cross(rep2).step(2).look([hol, shelf, mail2], { step: .3 });
  v.step(2).look([photos, ital], { step: .8 }).step(6).look([rep3]).work(rep3, { d: 2.2 }).done(rep3).cross(rep3);
  v.step(7).highlight([photos, ital]);
  return v.end();
};

S.dit = () => {
  const v = new Video('dit', ['Do It Tomorrow'], 2006, 'two', ['Keep a page for each day.', 'Start the day by drawing a line under today’s list.', 'Do some work on your Current Initiative. This is one project you start every day with.', 'Then finish everything above the line, in any order.', 'Write new work on tomorrow’s page.', 'Can’t wait until tomorrow? Write it below the line and do it today.', 'More than a few days behind? Find out why and cut your work.']).pages(['m', 't']);
  v.step(1).head('m', 'Monday').head('t', 'Tuesday'); const [garage, mail, rep, bills] = list(v, 'm', ['Clear garage', 'Email', 'Write report', 'Pay bills']);
  v.step(2).line('m', 4);
  v.step(3).work(garage, { more: true, d: 2.2 }).done(garage); again(v, garage, 1, 't');
  v.step(4).work(mail).done(mail).cross(mail);
  v.step(5); v.write('t', 2, 'Call plumber'); v.write('t', 3, 'Buy stamps');
  v.step(4).work(bills).done(bills).cross(bills);
  v.step(6); const bank = v.write('m', 5, 'Call the bank'); v.work(bank).done(bank).cross(bank);
  v.step(4).work(rep, { d: 2.2 }).done(rep).cross(rep);
  v.step(2).line('t', 3).step(7);
  return v.end();
};

S['five-two'] = () => {
  const v = new Video('five-two', ['The 5/2 list'], 2015, 'long', ['Write five tasks.', 'Work on them in order. Cross out what you finish.', 'Not finished? Cross it out and write it again at the end.', 'Only two left? Add three more.', 'There is no long list behind it. Ask what you should be doing now.']).pages('p');
  v.step(1); const [rep, mail, bills, desk, call] = list(v, 'p', ['Write report', 'Email', 'Pay bills', 'Tidy desk', 'Call plumber']);
  v.step(2).work(rep, { more: true }).done(rep, 3).cross(rep); const rep2 = v.write('p', 6, 'Write report'), go = (...a) => a.forEach(i => v.work(i, { d: 1.5 }).done(i).cross(i));
  v.step(2); go(mail, bills, desk);
  v.step(4).read([call, rep2], ['1 left', '2 left']); const [den, st, hol] = list(v, 'p', ['Book dentist', 'Buy stamps', 'Plan holiday'], 7);
  v.step(5).step(2); go(call, rep2, den);
  v.step(4).read([st, hol], ['1 left', '2 left']); list(v, 'p', ['Email', 'Fix shelf', 'Read a chapter'], 10);
  return v.end();
};
module.exports = S;

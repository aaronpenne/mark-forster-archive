"""Lays out each video before it is made: the beats, every moment as a small picture, and anything that looks wrong.

python3 storyboard.py TIMELINE.json OUT_DIR ID...      makes ID-storyboard.jpg and prints the problems
"""
import json, os, sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import cv2, numpy as np
from PIL import Image, ImageDraw
import draw
from draw import F

BEAT, ROW, M = .75, 32, 60                          # seconds in a beat, beats in a row of the chart, margin
NAME = dict(write='Write:', head='Write:', dot='Dot', cross='Cross out', join='Join', line='Draw line', columns='Rule columns', dismiss='Highlight', work='Work on')
COLOUR = dict(write='#cfe0ee', head='#cfe0ee', line='#cfe0ee', columns='#cfe0ee', dot='#9dbfda', cross='#9dbfda', join='#9dbfda', dismiss='#f3c6dd', look='#f6df9b', work='#bfdcc8', verdict='#bfdcc8')


def moments(d):
    names, o = {}, []
    for e in d['events']:
        if 'text' in e and 'id' in e: names[e['id']] = e['text']
        if e['kind'] == 'box': continue
        what = names.get(e.get('id', (e.get('ids') or [None])[-1]), e.get('text', ''))
        if e['kind'] == 'step': say = f'Step {e["n"] + 1}'
        elif e['kind'] == 'look': say = (f'{what}? {e["label"]}' if e.get('label') else f'Look at {what}')
        elif e['kind'] == 'verdict': say = e['label']
        else: say = (NAME[e['kind']] + ' ' + what).strip()
        o.append(dict(e, say=say))
    return o


def problems(film, d, ev):
    """Everything that a person would notice as a stumble, found from the timings alone."""
    o = []; say = lambda e, s: o.append((e['t'], s)); main = [e for e in ev if not (e['kind'] == 'verdict' and any(q['kind'] == 'step' and q['t'] == e['t'] for q in ev))]
    for i, e in enumerate(main):
        nx = main[i + 1]['t'] if i + 1 < len(main) else d['total']; gap = nx - e['t']
        if abs(e['t'] / BEAT - round(e['t'] / BEAT)) > .01: say(e, f'{e["say"]} is off the beat')
        if e['kind'] in ('step', 'write', 'dot', 'work', 'verdict', 'cross', 'line') and round(e['t'] / BEAT) % 2: say(e, f'{e["say"]} starts on an odd beat')
        if e['kind'] in draw.Film.PEN and e['t'] + e['d'] > nx - .08: say(e, f'{e["say"]} is still being drawn when the next thing starts')
        if i + 1 < len(main) and gap > 6 * BEAT + .01 and e['kind'] != 'step': say(e, f'{e["say"]} holds for {gap:.1f} seconds')
        if e['kind'] == 'step' and not any(q['kind'] == 'step' and q['n'] == e['n'] for q in main[:i]) and len(d['steps'][e['n']].split()) / (e['d'] - .5) > 3.5: say(e, f'{e["say"]} is too quick to read')
        if e['kind'] == 'step' and i + 1 < len(main) and main[i + 1]['kind'] == 'step' and not any(e['t'] < s[0] < nx for s in film.stops): say(e, f'{e["say"]} lights up but nothing happens before {main[i + 1]["say"]}')
        if e['kind'] == 'step' and (p := [q for q in main[:i] if q['kind'] == 'step']) and p[-1]['n'] == e['n']: say(e, f'{e["say"]} lights up again straight after itself')
    for (a0, xa, ya), (t0, x0, y0), (t1, x1, y1) in zip(film.stops, film.stops[1:], film.stops[2:]):
        if t1 - t0 < film.glide(xa, ya, x0, y0): o.append((t1, 'The arrow is sent away before it arrives'))
    for e, _ in film.notes:
        if e.get('ask'):                          # three and a half words a second, once the arrow has arrived
            words = len(' '.join(e['ask']).split())
            if words / (e['wait'] - .6) > 3.5: say(e, 'The question is too quick to read')
            if film.aside(film.items[e['id']])[0] + 70 + max(draw.F(500, 42).getlength(q) for q in e['ask']) + 36 + draw.F(600, 92).getlength(e['label']) > 1900: say(e, 'The question runs off the page')
        elif e.get('label') and film.two and not film.items[e['id']]['col']:
            it = film.items[e['id']]; words = e['label'].split(' ') if ' ' in e['label'] else [e['label']]; edge = 1192 if film.sheets.index(it['sheet']) == 0 else 1900
            if film.aside(it)[0] + 70 + max(draw.F(600, 35).getlength(q) for q in words) > edge: say(e, f'{e["label"]} runs into the spiral')
    runs, last = [], 0
    for e in main:
        if e['kind'] == 'step': runs.append((e['t'] - last, last)); last = e['t']
    for g, t in runs:
        if g > 36: o.append((t, f'The same step stays lit for {g:.0f} seconds'))
    return sorted(o)


def board(a):
    vid, d, out = a; cv2.setNumThreads(1); film = draw.Film(vid, d); film.stops = film.path(); ev = moments(d); bad = problems(film, d, ev); cells = []
    main = [e for e in ev if e['kind'] != 'join' and not (e['kind'] == 'verdict' and any(q['kind'] == 'step' and q['t'] == e['t'] for q in ev))]
    for i, e in enumerate(main):
        nx = main[i + 1]['t'] if i + 1 < len(main) else d['total'] - 1; say = e['say'] + ''.join(f', {q["say"].lower()}' for q in ev if q['kind'] == 'verdict' and q['t'] == e['t'] and q['say'] != e['say'])
        cells.append((e, say, nx - e['t'], cv2.cvtColor(cv2.resize(film.frame(nx - .2), (480, 270), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)))
    per = 6; W = M * 2 + per * 500 - 20; rows = int(np.ceil(d['total'] / BEAT / ROW)); top = 190 + 24 * max(1, len(bad)); chart = top + rows * 118 + 40; im = Image.new('RGB', (W, chart + int(np.ceil(len(cells) / per)) * 340 + 40), '#fff'); p = ImageDraw.Draw(im)
    p.text((M, 50), ' '.join(d['title']), font=F(600, 54), fill='#111'); p.text((M, 122), f'{d["total"]:.0f} seconds, {d["total"] / BEAT:.0f} beats of three quarters of a second. Dark blocks are steps lighting up on the left. Coloured blocks are what happens on the page.', font=F(400, 24), fill='#333')
    if not bad: p.text((M, 160), 'No timing problems found.', font=F(500, 22), fill='#1a5c45')
    for i, (t, s) in enumerate(bad): p.text((M, 160 + 24 * i), f'{t:.1f} s: {s}', font=F(500, 20), fill='#b3261e')
    u = (W - 2 * M) / ROW
    for r in range(rows):
        y = top + r * 118
        for b in range(ROW + 1): p.line([(M + b * u, y), (M + b * u, y + 84)], fill='#ccc' if b % 4 else '#888', width=1 if b % 4 else 2)
        for b in range(0, ROW, 4): p.text((M + b * u + 4, y + 86), f'{(r * ROW + b) * BEAT:.0f} s', font=F(400, 16), fill='#666')
    def block(t, n, lane, fill, text, ink='#111'):
        b = t / BEAT
        while n > .01:
            r = int(b // ROW); k = min(n, ROW - b % ROW); x, y = M + (b % ROW) * u, top + r * 118 + lane * 42; p.rectangle([x + 2, y + 2, x + k * u - 2, y + 40], fill=fill)
            f = F(500, 15)
            while text and f.getlength(text) > k * u - 8: text = text[:-1]
            p.text((x + 6, y + 21), text, font=f, fill=ink, anchor='lm'); b += k; n -= k; text = ''
    for i, e in enumerate(ev):
        later = [q['t'] for q in ev if q['t'] > e['t']]; n = ((min(later) if later else d['total']) - e['t']) / BEAT
        block(e['t'], n, 0 if e['kind'] == 'step' else 1, '#1f4f48' if e['kind'] == 'step' else COLOUR[e['kind']], e['say'], '#fff' if e['kind'] == 'step' else '#111')
    for i, (e, say, n, pic) in enumerate(cells):
        x, y = M + i % per * 500, chart + i // per * 340; im.paste(Image.fromarray(pic), (x, y)); p.text((x, y + 276), f'{e["t"]:.0f} s, {n / BEAT:.0f} beat{"s" if n / BEAT > 1.1 else ""}', font=F(400, 18), fill='#555'); p.text((x, y + 298), say, font=F(600, 21), fill='#111')
    im.save(f'{out}/{vid}-storyboard.jpg', quality=82); return vid, d['total'], bad


if __name__ == '__main__':
    draw.fonts(); data, out, ids = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3:] or None; os.makedirs(out, exist_ok=True)
    with ProcessPoolExecutor(4, get_context('spawn')) as p:
        for vid, total, bad in p.map(board, [(k, data[k], out) for k in ids or data]): print(f'{vid}: {total:.0f} s', *(f'\n  {t:5.1f}  {s}' for t, s in bad))

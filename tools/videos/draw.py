"""Draws the videos: a pen writing in a spiral notebook, on a desk that carries the steps.

python3 draw.py TIMELINE.json OUT_DIR ID...            makes ID.mp4 and ID.jpg
python3 draw.py TIMELINE.json OUT_DIR ID --still 12.5  saves one frame

Three rules keep the picture calm. Handwriting is what you would put on paper. Type is the explanation, in the green of
the desk. To point at a task, an arrow floats over to it and the rest of the page fades; nothing is boxed.
"""
import json, math, os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
from skimage.morphology import skeletonize
import sound

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '../..')
FPS, K, W, H, LEFT = 30, 48, 1920, 1080, 640       # K: drawing pixels per mm of paper, LEFT: where the notebook starts
LAYOUT = {'one': (12, (700, 44)), 'long': (12, (700, -150)), 'two': (9.6, (1244, 44))}   # video pixels per mm, and the top of the spiral
INK, GREEN, PINK = np.float32([.008, .006, .006]), np.float32([.070, .082, .016]), np.float32([.72, .52, 1.])   # BGR, linear
HAND, SPIN = os.path.join(HERE, 'type/handwriting.ttf'), '/tmp/spinnaker.ttf'
ease = lambda k: (lambda k: k * k * (3 - 2 * k))(min(1, max(0, k)))
lin = lambda a: np.where(a <= .04045, a / 12.92, ((np.maximum(a, 0) + .055) / 1.055) ** 2.4).astype('f4')
CURVE = (np.where((v := np.linspace(0, 1, 4097)) <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055) * 255 + .5).astype('u1')
F = lambda w, s, c={}: c.setdefault((w, s), ImageFont.truetype(os.path.join(HERE, f'type/fig{w}.ttf'), s))


def trace(mask):
    """Order in which a pen would cover the strokes: an array of time, 0 to 1, and the length in pixels."""
    sk = skeletonize(mask > .35); left = {tuple(p) for p in np.argwhere(sk)}
    near = lambda p: [(p[0] + a, p[1] + b) for a in (-1, 0, 1) for b in (-1, 0, 1) if (a or b) and (p[0] + a, p[1] + b) in left]
    n, lab = cv2.connectedComponents(sk.astype('u1'), connectivity=8); comp = {}
    for p in left: comp.setdefault(lab[p], []).append(p)
    # Left to right, with small marks such as the dot of an i after the stem.
    big = max(map(len, comp.values())) if comp else 1
    order, path = sorted(comp.values(), key=lambda c: (len(c) < big * .2, min(p[1] for p in c))), []
    for c in order:
        mine = set(c)
        while mine:
            ends = [p for p in mine if len(near(p)) <= 1] or list(mine)
            p = min(ends, key=lambda q: q[1] + .8 * q[0]); run = []
            while p:
                left.discard(p); mine.discard(p); run.append(p); d = np.subtract(p, run[max(0, len(run) - 9)])
                nx = near(p); p = max(nx, key=lambda q: np.dot(np.subtract(q, run[-1]), d)) if nx else None
            path += run
    if not path: return None, 0
    when = np.zeros(mask.shape, 'f4'); seed = np.ones(mask.shape, 'u1')
    for i, p in enumerate(path): seed[p] = 0; when[p] = i / len(path)
    _, lb = cv2.distanceTransformWithLabels(seed, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    look = np.zeros(lb.max() + 1, 'f4'); look[lb[seed == 0]] = when[seed == 0]
    return look[lb], len(path)


def pointer():
    """The arrow, tip at the corner of the array, four times its size: first with its white edge, then without."""
    P = np.float32([[0, 0], [-46, -22], [-36, 0], [-46, 22]]); out = []
    for edge in (9, 0):
        im = np.zeros((420, 420), 'u1'); q = np.round((P * 4 + (300, 210)) * 16).astype(int); cv2.fillPoly(im, [q], 255, cv2.LINE_AA, 4); cv2.polylines(im, [q], True, 255, 14 + edge * 3, cv2.LINE_AA, 4); out.append(cv2.GaussianBlur(im, (0, 0), 1.6).astype('f4') / 255)
    return out
POINTER = pointer()


class Film:
    PEN = ('write', 'head', 'dot', 'cross', 'join', 'line', 'columns', 'dismiss')
    def __init__(self, vid, d):
        self.id, self.d, self.rng = vid, d, np.random.default_rng(11); self.Z, self.page = LAYOUT[d['layout']]; self.two = d['layout'] == 'two'
        self.cols, self.sheets, self.gap = any(e['kind'] == 'columns' for e in d['events']), list(dict.fromkeys(e['sheet'] for e in d['events'] if 'sheet' in e)), 4 if self.two else 7.2
        im = cv2.imread(os.path.join(HERE, 'paper', d['layout'] + '.png'), cv2.IMREAD_UNCHANGED); self.scene = lin(im[..., :3].astype('f4') / np.iinfo(im.dtype).max)
        self.size = 208; self.font = ImageFont.truetype(HAND, self.size)
        g = self.rng.normal(0, 1, (H, W)).astype('f4'); self.scene *= (1 + .010 * g)[..., None]; self.paper = self.scene[:, LEFT:]
        tooth = cv2.GaussianBlur(g, (0, 0), .8); self.dens = np.clip(.975 + .02 * tooth / tooth.std(), .85, 1)[:, LEFT:, None]
        self.items, self.marks, self.focus, self.notes, self.steps = {}, [], [], [], []
        ev = d['events']
        for i, e in enumerate(ev):                # a Yes stays up until the dot it leads to is on the page
            if e.get('ask') and e['hit']:
                dot = next(q for q in ev[i:] if q['kind'] == 'dot' and q['id'] == e['id']); box = next(q for q in ev[i::-1] if q['kind'] == 'box'); e['d'] = dot['t'] + dot['d'] + .15 - e['t']; box['d'] = e['t'] + e['d'] - box['t']
        for i, e in enumerate(ev): e['fade'] = e['t'] - (.5 if i and ev[i - 1]['kind'] == 'step' else 0)       # the page holds still while a step is read
        for i, e in reversed(list(enumerate(ev))):                # tasks stay faded from one look to the next, so that the page does not flicker
            n = next((q for q in ev[i + 1:] if q['kind'] != 'step'), None); own = e['t'] + e['d']
            e['until'] = own if n is None or n['kind'] not in ('box', 'look', 'work', 'dot', 'verdict') else max(n['until'], own) if e['kind'] == 'box' and n['kind'] == 'look' and n['hit'] else own if e['kind'] == 'box' else max(own, n['fade'])
        for e in ev: getattr(self, 'do_' + e['kind'])(e)
        self.marks.sort(key=lambda m: m['t']); self.ink, self.hl = np.zeros((H, W - LEFT), 'f4'), np.zeros((H, W - LEFT), 'f4'); self.panels()

    # ---- marks on the page, in mm from its top left corner ----
    def xy(self, sheet, row, col=0): return (28.6 if not self.two else (-51, 19)[self.sheets.index(sheet)] + 26 * col), 13 + row * 7.1 - .5

    def mark(self, t, d, mask, when, ox, oy, n, kind='ink'):
        h, w = mask.shape; u, v = self.page[0] - LEFT + ox * self.Z, self.page[1] + oy * self.Z; x0, y0 = int(u) - 1, int(v) - 1; x1, y1 = int(u + w * self.Z / K) + 3, int(v + h * self.Z / K) + 3
        if x0 < 0 or y0 < 0 or x1 > W - LEFT or y1 > H: raise ValueError('off the page: ' + self.id)
        q = 4; M = np.float32([[q * self.Z / K, 0, (u - x0) * q], [0, q * self.Z / K, (v - y0) * q]]); sz = ((x1 - x0) * q, (y1 - y0) * q); small = lambda a, b: cv2.resize(cv2.warpAffine(a, M, sz, borderMode=b), (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
        self.marks.append(dict(t=t, d=d, a=small(mask, cv2.BORDER_CONSTANT), tm=small(when, cv2.BORDER_REPLICATE), at=np.s_[y0:y1, x0:x1], kind=kind, n=n, done=False))

    def text(self, t, x, b, t0, dur):
        rng, S, f = self.rng, self.size, self.font; x = x * K + rng.normal(0, 7); y = b * K; x0 = x; drift = rng.normal(-.006, .008); got = []
        for ch in t:
            adv = f.getlength(ch)
            if ch != ' ':
                n = S * 3; im = Image.new('L', (n, n), 0); ImageDraw.Draw(im).text((S, S * 2), ch, font=f, fill=255, anchor='ls'); g = np.asarray(im).astype('f4') / 255
                A = cv2.getRotationMatrix2D((S * 1.3, S * 2), rng.normal(0, 1.5), 1 + rng.normal(0, .035)); A[0, 1] += rng.normal(0, .03); g = cv2.warpAffine(g, A, (n, n), flags=cv2.INTER_CUBIC)
                yy, xx = np.mgrid[0:n, 0:n].astype('f4'); wob = lambda: cv2.resize(rng.normal(0, 1, (11, 11)).astype('f4'), (n, n), interpolation=cv2.INTER_CUBIC) * S * .016
                g = np.clip(cv2.remap(g, xx + wob(), yy + wob(), cv2.INTER_LINEAR), 0, 1); when, ln = trace(g)
                g = cv2.GaussianBlur(cv2.dilate(g, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))), (0, 0), 1.6) ** .6 * np.clip(rng.normal(.96, .03), .88, 1)
                ys, xs = np.where(g > .02); q = np.s_[max(0, ys.min() - 4):ys.max() + 5, max(0, xs.min() - 4):xs.max() + 5]
                got.append((g[q], when[q], (x - S + q[1].start) / K, (y - S * 2 + rng.normal(0, S * .018) + drift * (x - x0) + q[0].start) / K, ln))
            else: got.append(None)
            x += adv * (1 + abs(rng.normal(0, .02))) + abs(rng.normal(0, S * .014)) + S * (.03 if ch in 'aeiln' else .008)
        gap = 30; total = sum((q[4] if q else 20) + gap for q in got); at = 0
        for q in got:
            ln = q[4] if q else 20
            if q: self.mark(t0 + dur * at / total, dur * ln / total, q[0], q[1], q[2], q[3], ln)
            at += ln + gap
        return x / K

    def stroke(self, pts, w, t, d):
        p = np.float32(pts); ox, oy = p.min(0) - 1; W, H = ((p.max(0) - p.min(0) + 2) * K).astype(int) + 1; m, tm = np.zeros((H, W), 'f4'), np.zeros((H, W), 'f4'); p = (p - [ox, oy]) * K; n = len(p)
        seed = np.ones((H, W), 'u1'); at = np.zeros((H, W), 'f4')
        for i in range(n - 1):
            q = w * K * (.78 + .22 * min(1, 9 * min(i / n, 1 - i / n) + .3)) * (1 + .05 * math.sin(i * .4)); cv2.line(m, tuple(int(v * 16) for v in p[i]), tuple(int(v * 16) for v in p[i + 1]), .96, max(2, round(q)), cv2.LINE_AA, 4)
            c = (min(W - 1, int(p[i][0])), min(H - 1, int(p[i][1]))); seed[c[1], c[0]] = 0; at[c[1], c[0]] = i / n
        _, lb = cv2.distanceTransformWithLabels(seed, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); look = np.zeros(lb.max() + 1, 'f4'); look[lb[seed == 0]] = at[seed == 0]
        self.mark(t, d, cv2.GaussianBlur(m, (0, 0), 1.3), look[lb], ox, oy, 40)

    def do_write(self, e):
        x, b = self.xy(e['sheet'], e['row'], e.get('col', 0)); end = self.text(e['text'], x, b, e['t'], e['d'])
        self.items[e['id']] = dict(x=x, b=b, end=end, sheet=e['sheet'], col=e.get('col', 0), dot=(x - self.gap + self.rng.normal(0, .2), b - 1.85 + self.rng.normal(0, .15)))
        room = 20 if self.cols else 29.5 if self.two else 40
        if end - x > room: raise ValueError(f'{self.id}: {e["text"]} is {end - x:.0f} mm wide, and there is room for {room}')
    def do_head(self, e): x, b = self.xy(e['sheet'], 0); self.text(e['text'], x, b, e['t'], e['d'])
    def do_columns(self, e): x = self.xy(e['sheet'], 1)[0] + 20.5; self.stroke([(x + .10 * math.sin(j / 8), 7 + 62 * j / 90) for j in range(91)], .31, e['t'], e['d'])
    def do_dismiss(self, e):
        it = self.items[e['id']]; w, h = int((it['end'] - it['x'] + 2.4) * K), int(4.8 * K); yy, xx = np.mgrid[0:h, 0:w].astype('f4'); edge = 10 * np.sin(xx / 120 + it['b']) + 5 * np.sin(xx / 34)
        m = np.clip((yy - 16 - edge) / 6, 0, 1) * np.clip((h - 16 + edge - yy) / 6, 0, 1) * np.clip((xx - 8) / 6, 0, 1) * np.clip((w - 8 - xx) / 6, 0, 1); self.mark(e['t'], e['d'], (m * (.9 + .1 * np.cos(yy / h * 6.28))).astype('f4'), xx / w, it['x'] - 1.2, it['b'] - 4.1, 40, 'dismiss')
    # A dot grows from its middle, so that it never looks like a ring. The other tasks stay back while it is made.
    def do_dot(self, e):
        if e is not [q for q in self.d['events'] if q['kind'] != 'step'][-1]: self.focus.append(e)
        cx, cy = self.items[e['id']]['dot']; self.stroke([(cx + .40 * j / 40 * math.cos(j * .7), cy + .37 * j / 40 * math.sin(j * .7)) for j in range(41)], .5, e['t'], e['d'])
    # The line runs from the dot, or from where a dot would be, right across the task.
    def do_cross(self, e):
        it = self.items[e['id']]; (x, y), end, n, r = it['dot'], it['end'] + 1.2, 70, self.rng.uniform(0, 6)
        self.stroke([(x + (end - x) * j / n, y - .35 * j / n + .10 * math.sin(j / n * 6 + r) * min(1, j / 9) + .02 * math.sin(j * .9)) for j in range(n + 1)], .31, e['t'], e['d'])
    def do_join(self, e): (xa, ya), (xb, yb) = sorted((self.items[i]['dot'] for i in e['ids']), key=lambda q: q[1]); self.stroke([(xa + (xb - xa) * j / 24 + .09 * math.sin(j / 24 * 3.1), ya + (yb - ya) * j / 24) for j in range(25)], .31, e['t'], e['d'])
    def do_line(self, e): x, b = self.xy(e['sheet'], e['row']); self.stroke([(x - self.gap + (46 if self.two else 60) * j / 70, b + 1.9 + .12 * math.sin(j / 6)) for j in range(71)], .34, e['t'], e['d'])
    def do_step(self, e): self.steps.append((e['t'], e['n']))
    def do_box(self, e): self.focus.append(e)
    def do_look(self, e): self.focus.append(e); self.notes.append((e, next((q for q in self.focus[::-1] if q['kind'] == 'box'), None)))
    do_work = do_verdict = do_look

    # ---- one frame ----
    def frame(self, t):
        for m in self.marks:
            if not m['done'] and t >= m['t'] + m['d']: to = (self.ink if m['kind'] == 'ink' else self.hl)[m['at']]; np.maximum(to, m['a'], out=to); m['done'] = True
        ink, hl, live = self.ink, self.hl, [m for m in self.marks if not m['done'] and m['t'] <= t]
        if live:
            ink, hl = ink.copy(), hl.copy()
            for m in live: to = (ink if m['kind'] == 'ink' else hl)[m['at']]; np.maximum(to, m['a'] * np.clip(((t - m['t']) / m['d'] - m['tm']) / .04 + .5, 0, 1), out=to)
        ink = ink * self.faded(t); im = self.scene.copy(); p = im[:, LEFT:]
        p *= (1 - hl[..., None] * (1 - PINK)) * (1 - ink[..., None] * self.dens * (1 - INK)); n = self.note(t)
        if n is not None: p *= 1 - n[..., None] * (1 - GREEN)
        s = im[:, :LEFT]; a = self.panel(t)[..., None]; s += (np.float32([.93, .96, .95]) - s) * a
        self.arrow(im, t)
        return CURVE[(np.clip(im, 0, 1) * 4096).astype('i2')]

    def faded(self, t):
        """Everything but the tasks in question fades back."""
        up = lambda e: ease((t - e['fade']) / .28) * ease((e['until'] + .22 - t) / .22); on = [(k, self.items[e['id']]) for e in self.focus if (k := up(e)) > 0]
        if not on: return 1
        a = np.full((H, W - LEFT), 1 - .68 * min(1, 1.25 * sum(k for k, _ in on)), 'f4')
        for k, it in on: x0, y0, y1 = int(self.page[0] - LEFT + (it['dot'][0] - (1 if it['col'] else 2)) * self.Z), int(self.page[1] + (it['b'] - 5.0) * self.Z), int(self.page[1] + (it['b'] + 2.05) * self.Z); z = a[y0:y1, x0:x0 + int((24 if self.cols else 46 if self.two else 72) * self.Z)]; z += (1 - z) * k
        return a

    def aside(self, it): return (self.page[0] + (it['end'] + 1.9) * self.Z + 10, self.page[1] + (it['b'] - 1.9) * self.Z)      # the tip of the arrow, when it points from the right
    def note(self, t):
        """What you are asking yourself, and the answer, set in type beside the task."""
        now = [(e, b) for e, b in self.notes if e['t'] <= t < e['t'] + e['d'] and e.get('label')]
        if not now: return None
        S = 2; im = Image.new('L', ((W - LEFT) * S, H * S)); d = ImageDraw.Draw(im); px = lambda x, y: ((self.page[0] - LEFT + x * self.Z) * S, (self.page[1] + y * self.Z) * S)
        for e, box in now:
            s, it = t - e['t'], self.items[e['id']]; out = ease((e['d'] - s) / .16); tone = lambda k, q=1: int(255 * q * ease(k) * out); x, y = px(*((self.xy(it['sheet'], 0)[0], 12.5) if self.cols else (self.xy(it['sheet'], 1)[0] + (28 if self.two else 41), it['b']))); big = 28 if self.two else 42
            said = s - e.get('wait', 0); rise = lambda k: 10 * S * (1 - ease(k))
            if not self.two:                       # right behind the arrow, so that the eye stays in one place
                x, y = self.aside(it); x = (x - LEFT + 70) * S; y *= S
                if e.get('ask'):
                    f = F(500, 42 * S); k = (s - .5) / .25; w = max(f.getlength(q) for q in e['ask'])
                    for j, q in enumerate(e['ask']): d.text((x, y + (-9 + 47 * j) * S), q, font=f, fill=tone(k), anchor='ls')
                    d.text((x + w + 36 * S, y + 32 * S + rise(said / .25)), e['label'], font=F(600, 92 * S), fill=tone(said / .25), anchor='ls')
                else:
                    f = F(600, 50 * S); k = said / .25 if e['kind'] != 'work' else s / .25; d.text((x, y + 17 * S + rise(k)), e['label'], font=f, fill=tone(k), anchor='ls')
                    if e['kind'] == 'work' and (k := (s - .15) / (e['d'] - .45)) > 0: d.line([(x, y + 32 * S), (x + f.getlength('Working') * min(1, k), y + 32 * S)], fill=tone(1), width=5 * S)      # time passes
                continue
            if e.get('ask'):
                d.text((x, y - 7.1 * self.Z * S), ' '.join(e['ask']), font=F(500, 32 * S), fill=tone(s / .25, .93), anchor='ls')
                d.text((x, y + rise(said / .22)), e['label'], font=F(600, 74 * S), fill=tone(said / .22, 1 if e['hit'] else .93), anchor='ls')
            elif e['kind'] == 'work':
                k = (s - .15) / (e['d'] - .35); u = y + .5 * self.Z * S; d.text((x, y), 'Working', font=F(600, big * S), fill=tone(s / .2), anchor='ls')
                if k > 0: d.line([(x, u), (x + (17 if self.two else 27) * self.Z * S * min(1, k), u)], fill=tone(1), width=5 * S)      # time passes along the ruled line
            else: d.text((x, y + rise(said / .2)), e['label'], font=F(600, big * S), fill=tone(said / .2, .93 if e['label'] == 'Not finished' else 1), anchor='ls')
        return cv2.resize(np.asarray(im).astype('f4') / 255, (W - LEFT, H), interpolation=cv2.INTER_AREA)

    def path(self):
        """Where the arrow goes. It sets off when a step lights up and is waiting at the task when the pen gets there."""
        stops, ev, led = [], self.d['events'], None
        for e in ev:
            if e['kind'] == 'step': led = e['t'] if led is None else led; continue
            if e['kind'] in ('join', 'columns') or (not self.two and not stops and e['kind'] == 'write'): continue       # the first list needs no pointing
            x, y = self.items[e['id']]['dot'] if 'id' in e else (self.xy(e['sheet'], r := e.get('row', 0))[0] - self.gap, self.xy(e['sheet'], r)[1] + (1.9 if e['kind'] == 'line' else -1.9))
            if 'id' in e and self.items[e['id']]['col']: x += 1.4                  # clear of the word in column 1
            if not self.two: x = (self.aside(self.items[e['id']])[0] - 10 - self.page[0]) / self.Z if 'id' in e else x + 62
            at = e['t'] - (.65 if led is not None else {'look': 0, 'dismiss': .12}.get(e['kind'], .3)); led = None      # it waits while a step is read
            if stops and abs(stops[-1][1] - x) < 1 and abs(stops[-1][2] - y) < 1: continue
            stops.append((at, x, y))
        return stops
    def glide(self, x0, y0, x1, y1): return .46 + .03 * min(math.hypot(x1 - x0, y1 - y0) / 7.1, 6)
    def arrow(self, im, t):
        """A pointer that floats above the page. Its shadow falls further away as it lifts off to move."""
        if not hasattr(self, 'stops'): self.stops = self.path()
        end = self.d['total'] - 2; i = max([j for j, s in enumerate(self.stops) if s[0] <= t], default=-1)
        if i < 0 or t > end + .5: return
        (t0, x1, y1), (_, x0, y0) = self.stops[i], self.stops[max(0, i - 1)]; far = math.hypot(x1 - x0, y1 - y0) / 7.1; D = self.glide(x0, y0, x1, y1); u = min(1, (t - t0) / D);
        k = u * u * u * (u * (u * 6 - 15) + 10); lift = math.sin(math.pi * u) * min(1, .5 + far * .15) if u < 1 else 0; idle = math.sin(t * math.pi / 1.5)      # one slow sway every four beats
        x, y = self.page[0] + (x0 + (x1 - x0) * k) * self.Z + (-17 - 13 * lift + 2.2 * idle if self.two else 10 + 13 * lift - 2.2 * idle), self.page[1] + (y0 + (y1 - y0) * k) * self.Z; turn = math.copysign(7 * lift, y1 - y0) if y1 != y0 else 0; size = 1 + .10 * lift; show = ease((t - self.stops[0][0]) / .3) * (1 - ease((t - end) / .4))
        M = cv2.getRotationMatrix2D((0, 0), -turn, size / 4); M[0] *= 1 if self.two else -1; M[:, 2] += (x, y) - M[:, :2] @ (300, 210); hi = 2 + 7 * lift
        for shape, colour, a, dx, dy, blur in ((POINTER[0], np.float32([.015, .018, .012]), .34, 4 + hi, 7 + hi * 1.3, 3 + hi * .7), (POINTER[0], np.float32([1, 1, 1]), 1, 0, 0, 0), (POINTER[1], GREEN, 1, 0, 0, 0)):
            N = M.copy(); N[:, 2] += (dx, dy); x0_, y0_ = int(x) - (110 if self.two else 60), int(y) - 70; N[:, 2] -= (x0_, y0_); m = cv2.warpAffine(shape, N, (170, 160), flags=cv2.INTER_LINEAR)
            if blur: m = cv2.GaussianBlur(m, (0, 0), blur)
            u0, u1 = max(0, -y0_), min(160, H - y0_); z = im[y0_ + u0:y0_ + u1, x0_:x0_ + 170]; z += (colour - z) * (m[u0:u1] * a * show)[..., None]

    # ---- the steps, set on the desk ----
    def panels(self):
        """Each step is drawn twice, light and bold, so that it can fade from one to the other."""
        self.head = np.asarray(self.sheet(lambda d: ([d.text((72, 92 + 62 * i), s, font=ImageFont.truetype(SPIN, 52), fill=255, anchor='ls') for i, s in enumerate(self.d['title'])], d.text((72, 92 + 62 * len(self.d['title']) - 14), f'Mark Forster, {self.d["year"]}', font=F(400, 25), fill=165, anchor='ls'), d.text((72, 1036), 'Explainer added later', font=F(400, 21), fill=135, anchor='ls'))))
        top, size = 92 + 62 * len(self.d['title']) + 60, 32
        while True:
            rows = [even(s, F(600, size), 486) for s in self.d['steps']]; lh = round(size * 1.25); gap = min(34, (985 - top - sum(map(len, rows)) * lh) / (len(rows) - 1))
            if gap >= size * .62: break
            size -= 1
        self.at, self.text2, y = [], [], top
        for n, r in enumerate(rows):
            def one(w): return lambda d: (d.text((72, y), str(n + 1), font=F(w, size), fill=255, anchor='ls'), [d.text((114, y + j * lh), l, font=F(w, size), fill=255, anchor='ls') for j, l in enumerate(r)])
            self.at.append(y - size * .35); self.text2.append([self.sheet(one(w)) for w in (400, 500, 600)]); y += len(r) * lh + gap
    def sheet(self, f): im = Image.new('L', (LEFT, H)); f(ImageDraw.Draw(im)); return np.asarray(im).astype('f4') / 255
    def panel(self, t):
        i = max([j for j, s in enumerate(self.steps) if s[0] <= t], default=-1); k = ease((t - self.steps[i][0]) / .3) if i >= 0 else 1
        if getattr(self, 'kept', (None,))[0] == (i, k): return self.kept[1]
        def look(i):   # how strongly each step shows: not yet, done before, now
            cur, seen = (self.steps[i][1], max(s[1] for s in self.steps[:i + 1])) if i >= 0 else (-1, -1)
            return np.float32([(0, 0, 1) if n == cur else (0, .80, 0) if n <= seen else (.54, 0, 0) for n in range(len(self.at))])
        c = look(i) * k + look(i - 1) * (1 - k); a = self.head.copy()
        for n, q in enumerate(self.text2): a = np.maximum(a, sum(c[n][j] * q[j] for j in range(3) if c[n][j]))
        if i >= 0: y = self.at[self.steps[i][1]] * k + (self.at[self.steps[i - 1][1]] if i else self.at[self.steps[i][1]]) * (1 - k); a = np.maximum(a, cv2.warpAffine(POINTER[1], np.float32([[.125, 0, 56 - 37.5], [0, .125, y - 26.25]]), (LEFT, H), flags=cv2.INTER_AREA))
        self.kept = ((i, k), a); return a


def wrap(t, f, w):
    o, l = [], ''
    for q in t.split():
        n = (l + ' ' + q).strip()
        if f.getlength(n) > w and l: o.append(l); l = q
        else: l = n
    return o + [l]


def even(t, f, w):
    """Wraps to lines of about the same length, breaking after a sentence or a comma where it can."""
    n = len(wrap(t, f, w)); o = [q for m in range(120, w + 1, 6) if len(q := wrap(t, f, m)) == n and all(f.getlength(l) <= w for l in q)]
    return max(o, key=lambda q: (sum(l[-1] in '.?,' for l in q[:-1]), -max(map(f.getlength, q))) if min(map(f.getlength, q)) > w * .25 else (-1, 0))


def fonts():
    from fontTools.ttLib import TTFont
    if not os.path.exists(SPIN): f = TTFont(os.path.join(ROOT, 'assets/spinnaker.woff2')); f.flavor = None; f.save(SPIN)


def part(a):
    """Encodes one stretch of a video, so that several can run at once."""
    vid, d, i0, i1, path = a; cv2.setNumThreads(1); film = Film(vid, d)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-vf', 'scale=out_color_matrix=bt709', '-c:v', 'libx264', '-threads', '1', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', path], stdin=subprocess.PIPE)
    for i in range(i0, i1): ff.stdin.write(film.frame(i / FPS).tobytes())
    ff.stdin.close(); assert ff.wait() == 0


if __name__ == '__main__':
    fonts()
    data, out, ids = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3:]; os.makedirs(out, exist_ok=True)
    if '--still' in ids:
        film = Film(ids[0], data[ids[0]])
        for t in sorted(map(float, ids[2:])): cv2.imwrite(f'{out}/{ids[0]}-{t:06.2f}.png', film.frame(t))
        sys.exit()
    for vid in ids:
        d = data[vid]; n, c = int(d['total'] * FPS), os.cpu_count(); cut = [n * i // c for i in range(c + 1)]; parts = [f'/tmp/{vid}-{i}.mp4' for i in range(c)]
        with ProcessPoolExecutor(c, get_context('spawn')) as p: list(p.map(part, [(vid, d, cut[i], cut[i + 1], parts[i]) for i in range(c)]))
        film = Film(vid, d); sound.write(f'/tmp/{vid}.wav', film.marks, d['total']); open(f'/tmp/{vid}.txt', 'w').writelines(f"file '{q}'\n" for q in parts)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'/tmp/{vid}.txt', '-i', f'/tmp/{vid}.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '96k', '-shortest', '-movflags', '+faststart', f'{out}/{vid}.mp4'], check=True)
        cv2.imwrite(f'{out}/{vid}.jpg', film.frame(d['total']), [cv2.IMWRITE_JPEG_QUALITY, 88]); print(vid, f'{d["total"]:.0f}s', round(os.path.getsize(f'{out}/{vid}.mp4') / 1e6, 1), 'MB')

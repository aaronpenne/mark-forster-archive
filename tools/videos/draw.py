"""Draws the videos: a pen writing in a spiral notebook, on a desk that carries the steps.

python3 draw.py TIMELINE.json OUT_DIR ID...            makes ID.mp4 and ID.jpg
python3 draw.py TIMELINE.json OUT_DIR ID --still 12.5  saves one frame

Three rules keep the picture calm. Handwriting is what you would put on paper. Type is the explanation, in the green of
the desk. To point at a task, the rest of the page fades; nothing is boxed or laid on top.
"""
import json, math, os, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
from skimage.morphology import skeletonize
import sound

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '../..')
FPS, K, Z, W, H = 30, 48, 12, 1920, 1080          # K: drawing pixels per mm of paper, Z: video pixels per mm
PAGE, LEFT = (700, 44), 640                       # where the corner of the page is, and where the notebook starts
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


class Film:
    def __init__(self, vid, d):
        self.id, self.d, self.rng = vid, d, np.random.default_rng(11)
        im = cv2.imread(os.path.join(HERE, 'paper', d['layout'] + '.png'), cv2.IMREAD_UNCHANGED); self.scene = lin(im[..., :3].astype('f4') / np.iinfo(im.dtype).max)
        self.size = 208; self.font = ImageFont.truetype(HAND, self.size)
        g = self.rng.normal(0, 1, (H, W)).astype('f4'); self.scene *= (1 + .010 * g)[..., None]; self.paper = self.scene[:, LEFT:]
        tooth = cv2.GaussianBlur(g, (0, 0), .8); self.dens = np.clip(.975 + .02 * tooth / tooth.std(), .85, 1)[:, LEFT:, None]
        self.items, self.marks, self.focus, self.notes, self.steps = {}, [], [], [], []
        ev = d['events']
        for i, e in enumerate(ev):                # a Yes stays up until the dot it leads to is on the page
            if e.get('ask') and e['hit']:
                dot = next(q for q in ev[i:] if q['kind'] == 'dot' and q['id'] == e['id']); box = next(q for q in ev[i::-1] if q['kind'] == 'box'); e['d'] = dot['t'] + dot['d'] + .15 - e['t']; box['d'] = e['t'] + e['d'] - box['t']
        for e in ev: getattr(self, 'do_' + e['kind'])(e)
        self.marks.sort(key=lambda m: m['t']); self.ink, self.hl = np.zeros((H, W - LEFT), 'f4'), np.zeros((H, W - LEFT), 'f4'); self.panels()

    # ---- marks on the page, in mm from its top left corner ----
    def xy(self, sheet, row, col=0): return 28.6, 13 + row * 7.1 - .5

    def mark(self, t, d, mask, when, ox, oy, n, kind='ink'):
        h, w = mask.shape; u, v = PAGE[0] - LEFT + ox * Z, PAGE[1] + oy * Z; x0, y0 = int(u) - 1, int(v) - 1; x1, y1 = int(u + w * Z / K) + 3, int(v + h * Z / K) + 3
        if x0 < 0 or y0 < 0 or x1 > W - LEFT or y1 > H: raise ValueError('off the page: ' + self.id)
        q = 4; M = np.float32([[q * Z / K, 0, (u - x0) * q], [0, q * Z / K, (v - y0) * q]]); sz = ((x1 - x0) * q, (y1 - y0) * q); small = lambda a, b: cv2.resize(cv2.warpAffine(a, M, sz, borderMode=b), (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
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
        self.items[e['id']] = dict(x=x, b=b, end=end, dot=(x - 7.2 + self.rng.normal(0, .2), b - 1.85 + self.rng.normal(0, .15)))
    def do_dot(self, e): cx, cy = self.items[e['id']]['dot']; self.stroke([(cx + .40 * (1 - j / 40) * math.cos(j * .7), cy + .37 * (1 - j / 40) * math.sin(j * .7)) for j in range(41)], .5, e['t'], e['d'])
    # The line runs from the dot, or from where a dot would be, right across the task.
    def do_cross(self, e):
        it = self.items[e['id']]; (x, y), end, n, r = it['dot'], it['end'] + 1.2, 70, self.rng.uniform(0, 6)
        self.stroke([(x + (end - x) * j / n, y - .35 * j / n + .10 * math.sin(j / n * 6 + r) * min(1, j / 9) + .02 * math.sin(j * .9)) for j in range(n + 1)], .31, e['t'], e['d'])
    def do_join(self, e): (xa, ya), (xb, yb) = sorted((self.items[i]['dot'] for i in e['ids']), key=lambda q: q[1]); self.stroke([(xa + (xb - xa) * j / 24 + .09 * math.sin(j / 24 * 3.1), ya + (yb - ya) * j / 24) for j in range(25)], .31, e['t'], e['d'])
    def do_line(self, e): x, b = self.xy(e['sheet'], e['row']); self.stroke([(x - 7.5 + 60 * j / 70, b + 1.9 + .12 * math.sin(j / 6)) for j in range(71)], .34, e['t'], e['d'])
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
        return CURVE[(np.clip(im, 0, 1) * 4096).astype('i2')]

    def faded(self, t):
        """Everything but the tasks in question fades back."""
        up = lambda e: ease((t - e['t']) / .28) * ease((e['t'] + e['d'] + .22 - t) / .22); on = [(k, self.items[e['id']]) for e in self.focus if (k := up(e)) > 0]
        if not on: return 1
        a = np.full((H, W - LEFT), 1 - .68 * min(1, 1.25 * sum(k for k, _ in on)), 'f4')
        for k, it in on: x0, y0, y1 = int(PAGE[0] - LEFT + (it['dot'][0] - 2) * Z), int(PAGE[1] + (it['b'] - 5.0) * Z), int(PAGE[1] + (it['b'] + 2.05) * Z); z = a[y0:y1, x0:x0 + 860]; z += (1 - z) * k
        return a

    def note(self, t):
        """What you are asking yourself, and the answer, set in type beside the task."""
        now = [(e, b) for e, b in self.notes if e['t'] <= t < e['t'] + e['d'] + .2 and e.get('label')]
        if not now: return None
        S = 2; im = Image.new('L', ((W - LEFT) * S, H * S)); d = ImageDraw.Draw(im); px = lambda x, y: ((PAGE[0] - LEFT + x * Z) * S, (PAGE[1] + y * Z) * S)
        for e, box in now:
            s, it = t - e['t'], self.items[e['id']]; out = ease((e['d'] + .2 - s) / .2); tone = lambda k, q=1: int(255 * q * ease(k) * out); x, y = px(69.6, it['b'])
            said = s - e.get('wait', 0); rise = lambda k: 10 * S * (1 - ease(k))
            if e.get('ask'):
                d.text((x, y - 7.1 * Z * S), ' '.join(e['ask']), font=F(500, 32 * S), fill=tone(s / .25, .93), anchor='ls')
                d.text((x, y + rise(said / .22)), e['label'], font=F(600, 74 * S), fill=tone(said / .22, 1 if e['hit'] else .93), anchor='ls')
                self.arc(d, self.items[box['id']]['dot'], it['dot'], px, s, 0 if e['hit'] else said, tone)
            elif e['kind'] == 'work':
                k = (s - .15) / (e['d'] - .35); u = y + .5 * Z * S; d.text((x, y), 'Working', font=F(600, 42 * S), fill=tone(s / .2), anchor='ls')
                if k > 0: d.line([(x, u), (x + 27 * Z * S * min(1, k), u)], fill=tone(1), width=5 * S)      # time passes along the ruled line
            else: d.text((x, y + rise(said / .2)), e['label'], font=F(600, 42 * S), fill=tone(said / .2, .93 if e['label'] == 'Not finished' else 1), anchor='ls')
        return cv2.resize(np.asarray(im).astype('f4') / 255, (W - LEFT, H), interpolation=cv2.INTER_AREA)

    def arc(self, d, a, b, px, s, no, tone):
        """A line from the last dotted task to the one being weighed against it, ending in the place a dot would go."""
        (xa, ya), (xb, yb) = px(*a), px(*b); r = 13 * 2; bend = xa - 2 * min(74, 34 + .10 * (yb - ya) / 2); p = []
        for j in range(61): k = j / 60 * ease(s / .4); p.append(((1 - k) ** 3 * (xa - 22) + 3 * (1 - k) ** 2 * k * bend + 3 * (1 - k) * k * k * bend + k ** 3 * (xb - r - 4), (1 - k) ** 3 * ya + 3 * (1 - k) ** 2 * k * (ya + (yb - ya) * .12) + 3 * (1 - k) * k * k * (yb - (yb - ya) * .12) + k ** 3 * yb))
        d.line(p, fill=tone(s / .15, .85 - .6 * ease(no / .3)), width=7, joint='curve'); k = (s - .25) / .2; d.ellipse([xb - r, yb - r, xb + r, yb + r], outline=tone(k, .85 * (1 - ease(no / .3))), width=7)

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
        if i >= 0: y = self.at[self.steps[i][1]] * k + (self.at[self.steps[i - 1][1]] if i else self.at[self.steps[i][1]]) * (1 - k); d = Image.new('L', (160, 160)); ImageDraw.Draw(d).ellipse([80 - 32, 80 - 32, 80 + 32, 80 + 32], fill=255); M = np.float32([[.25, 0, 44 - 20], [0, .25, y - 20]]); a = np.maximum(a, cv2.warpAffine(cv2.GaussianBlur(np.asarray(d).astype('f4') / 255, (0, 0), 2), M, (LEFT, H)))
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


def part(a):
    """Encodes one stretch of a video, so that several can run at once."""
    vid, d, i0, i1, path = a; cv2.setNumThreads(1); film = Film(vid, d)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-vf', 'scale=out_color_matrix=bt709', '-c:v', 'libx264', '-threads', '1', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', path], stdin=subprocess.PIPE)
    for i in range(i0, i1): ff.stdin.write(film.frame(i / FPS).tobytes())
    ff.stdin.close(); assert ff.wait() == 0


if __name__ == '__main__':
    from fontTools.ttLib import TTFont
    if not os.path.exists(SPIN): f = TTFont(os.path.join(ROOT, 'assets/spinnaker.woff2')); f.flavor = None; f.save(SPIN)
    data, out, ids = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3:]; os.makedirs(out, exist_ok=True)
    if '--still' in ids:
        film = Film(ids[0], data[ids[0]])
        for t in sorted(map(float, ids[2:])): cv2.imwrite(f'{out}/{ids[0]}-{t:06.2f}.png', film.frame(t))
        sys.exit()
    for vid in ids:
        d = data[vid]; n, c = int(d['total'] * FPS), os.cpu_count(); cut = [n * i // c for i in range(c + 1)]; parts = [f'/tmp/{vid}-{i}.mp4' for i in range(c)]
        with ProcessPoolExecutor(c) as p: list(p.map(part, [(vid, d, cut[i], cut[i + 1], parts[i]) for i in range(c)]))
        film = Film(vid, d); sound.write(f'/tmp/{vid}.wav', film.marks, d['total']); open(f'/tmp/{vid}.txt', 'w').writelines(f"file '{q}'\n" for q in parts)
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', f'/tmp/{vid}.txt', '-i', f'/tmp/{vid}.wav', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '96k', '-shortest', '-movflags', '+faststart', f'{out}/{vid}.mp4'], check=True)
        cv2.imwrite(f'{out}/{vid}.jpg', film.frame(d['total']), [cv2.IMWRITE_JPEG_QUALITY, 88]); print(vid, f'{d["total"]:.0f}s', round(os.path.getsize(f'{out}/{vid}.mp4') / 1e6, 1), 'MB')

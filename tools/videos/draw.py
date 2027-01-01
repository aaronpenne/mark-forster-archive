"""Draws the videos: pen on a spiral notebook, with the steps down the left.

python3 draw.py TIMELINE.json OUT_DIR ID...            makes ID.mp4 and ID.jpg
python3 draw.py TIMELINE.json OUT_DIR ID --still 12.5  saves one frame
"""
import json, math, os, subprocess, sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont
from skimage.morphology import skeletonize
import sound

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, '../..')
FPS, K, PW, PH = 30, 24, 1280, 1080          # K: drawing pixels per mm of paper
INK, TINT = np.float32([.0105, .009, .009]), {'now': (.33, .83, 1.), 'dismiss': (.72, .52, 1.)}   # BGR, linear
GREEN, GREY, BLUE, SPIN = '#1a7f37', '#444', '#0b4a99', '/tmp/spinnaker.ttf'
HAND = os.path.join(HERE, 'nothing-you-could-do.ttf')
SANS = '/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf'
ease = lambda k: (lambda k: k * k * (3 - 2 * k))(min(1, max(0, k)))
lin = lambda a: np.where(a <= .04045, a / 12.92, ((np.maximum(a, 0) + .055) / 1.055) ** 2.4).astype('f4')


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
        self.two = d['layout'] == 'two'; a = os.path.join(HERE, 'paper', d['layout'])
        im = cv2.imread(a + '.png', cv2.IMREAD_UNCHANGED); self.paper = lin(im[..., :3].astype('f4') / np.iinfo(im.dtype).max)
        m = json.load(open(a + '.json')); k = list(m)
        self.H = cv2.getPerspectiveTransform(np.float32([[float(v) * 10 for v in q.split(',')] for q in k]), np.float32([[m[q][0] * PW, m[q][1] * PH] for q in k]))
        self.size = 98 if not self.two else 96; self.font = ImageFont.truetype(HAND, self.size)
        g = self.rng.normal(0, 1, (PH, PW)).astype('f4'); tooth = cv2.GaussianBlur(g, (0, 0), .9); tooth /= tooth.std()
        slow = cv2.resize(self.rng.normal(0, 1, (20, 24)).astype('f4'), (PW, PH), interpolation=cv2.INTER_CUBIC)
        self.dens = np.clip(.95 + .04 * tooth + .03 * slow, .7, 1)[..., None]
        self.paper *= (1 + .012 * g)[..., None]
        self.items, self.marks, self.bands, self.boxes, self.steps = {}, [], [], [], []
        for e in d['events']: getattr(self, 'do_' + e['kind'])(e)
        self.marks.sort(key=lambda m: m['t'])

    # ---- where things go, in mm from the top of the spiral ----
    def xy(self, sheet, row, col=0):
        b = 6 + row * 7.1 - .45
        if not self.two: return 35, b
        n = list(dict.fromkeys(e['sheet'] for e in self.d['events'] if 'sheet' in e)).index(sheet) if not hasattr(self, 'order') else self.order.index(sheet)
        split = any(e['kind'] == 'columns' for e in self.d['events'])
        return ((16 if split else 19) + 21.3 * col if n else (-51.5 if split else -48.5) + 21.3 * col), b + 7.1 * (any(e['kind'] in ('head', 'columns') for e in self.d['events']))

    def px(self, pts): return cv2.perspectiveTransform(np.float32(pts).reshape(-1, 1, 2), self.H).reshape(-1, 2)

    def mark(self, t, d, mask, when, ox, oy, n, kind='ink', order=0):
        """Warps a patch drawn at K px per mm, with its top left at (ox, oy) mm, on to the photographed page."""
        h, w = mask.shape; c = self.px([[ox, oy], [ox + w / K, oy], [ox + w / K, oy + h / K], [ox, oy + h / K]])
        x0, y0 = np.floor(c.min(0)).astype(int) - 2; x1, y1 = np.ceil(c.max(0)).astype(int) + 2
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(PW, x1), min(PH, y1)
        if x1 <= x0 or y1 <= y0: raise ValueError('off the page: ' + self.id)
        M = np.float64([[3, 0, -3 * x0], [0, 3, -3 * y0], [0, 0, 1]]) @ self.H @ np.float64([[1 / K, 0, ox], [0, 1 / K, oy], [0, 0, 1]])
        sz = ((x1 - x0) * 3, (y1 - y0) * 3); small = lambda a: cv2.resize(a, (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA)
        a = cv2.GaussianBlur(small(cv2.warpPerspective(mask, M, sz)), (0, 0), .42) ** .85; tm = small(cv2.warpPerspective(when, M, sz, borderMode=cv2.BORDER_REPLICATE))
        self.marks.append(dict(t=t, d=d, a=a, tm=tm, box=(x0, y0, x1, y1), kind=kind, n=n, done=False))

    # ---- marks on the page ----
    def text(self, t, x, b, t0, dur):
        rng, S, f = self.rng, self.size, self.font; x = x * K + rng.normal(0, 7); y = b * K; x0 = x; drift = rng.normal(-.006, .008); got = []
        for ch in t:
            adv = f.getlength(ch)
            if ch != ' ':
                n = S * 3; im = Image.new('L', (n, n), 0); ImageDraw.Draw(im).text((S, S * 2), ch, font=f, fill=255, anchor='ls'); g = np.asarray(im).astype('f4') / 255
                A = cv2.getRotationMatrix2D((S * 1.3, S * 2), rng.normal(0, 1.5), 1 + rng.normal(0, .035)); A[0, 1] += rng.normal(0, .03); g = cv2.warpAffine(g, A, (n, n), flags=cv2.INTER_CUBIC)
                yy, xx = np.mgrid[0:n, 0:n].astype('f4'); wob = lambda: cv2.resize(rng.normal(0, 1, (11, 11)).astype('f4'), (n, n), interpolation=cv2.INTER_CUBIC) * S * .016
                g = np.clip(cv2.remap(g, xx + wob(), yy + wob(), cv2.INTER_LINEAR), 0, 1); when, ln = trace(g)
                g = cv2.GaussianBlur(cv2.dilate(g, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (6, 6))), (0, 0), 1.4) ** .6 * np.clip(rng.normal(.96, .03), .88, 1)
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
        gap = 7.3 if not self.two else 3.4
        self.items[e['id']] = dict(x=x, b=b, end=end, dot=(x - gap + self.rng.normal(0, .25), b - 1.75 + self.rng.normal(0, .2)), sheet=e['sheet'], col=e.get('col', 0))
        limit = (21 if any(q['kind'] == 'columns' for q in self.d['events']) else 38) if self.two else 62
        if end - x > limit: raise ValueError(f'{self.id}: {e["text"]} is too wide')
    def do_head(self, e): x, b = self.xy(e['sheet'], 0); self.text(e['text'], x + 7, b, e['t'], e['d'])
    def do_dot(self, e): cx, cy = self.items[e['id']]['dot']; self.stroke([(cx + .36 * (1 - j / 40) * math.cos(j * .7), cy + .32 * (1 - j / 40) * math.sin(j * .7)) for j in range(41)], .5, e['t'], e['d'])
    # The line runs from the dot, or from where a dot would be, right across the task.
    def do_cross(self, e):
        it = self.items[e['id']]; (x, y), end, n, r = it['dot'], it['end'] + 1.2, 70, self.rng.uniform(0, 6)
        self.stroke([(x + (end - x) * j / n, y - .35 * j / n + .10 * math.sin(j / n * 6 + r) * min(1, j / 9) + .025 * math.sin(j * .9)) for j in range(n + 1)], .29, e['t'], e['d'])
    def do_join(self, e): (xa, ya), (xb, yb) = sorted((self.items[i]['dot'] for i in e['ids']), key=lambda q: q[1]); self.stroke([(xa + (xb - xa) * j / 24 + .09 * math.sin(j / 24 * 3.1), ya + (yb - ya) * j / 24) for j in range(25)], .29, e['t'], e['d'])
    def do_line(self, e):
        x, b = self.xy(e['sheet'], e['row']); w = 52 if not self.two else 42; x -= 7.5 if not self.two else 5
        self.stroke([(x + w * j / 70, b + 1.75 + .12 * math.sin(j / 6)) for j in range(71)], .34, e['t'], e['d'])
    def do_columns(self, e):
        x, b = self.xy(e['sheet'], 1, 1); x -= 4.9
        self.stroke([(x + .10 * math.sin(j / 8), b - 5 + 60 * j / 90) for j in range(91)], .30, e['t'], e['d'])
    def do_dismiss(self, e):
        it = self.items[e['id']]; w, h = int((it['end'] - it['x'] + 3) * K), int(4.6 * K); m = np.ones((h, w), 'f4'); yy, xx = np.mgrid[0:h, 0:w].astype('f4')
        edge = 5 * np.sin(xx / 60 + it['b']) + 3 * np.sin(xx / 17); m = np.clip((yy - 8 - edge) / 3, 0, 1) * np.clip((h - 8 + edge - yy) / 3, 0, 1) * np.clip((xx - 4) / 3, 0, 1) * np.clip((w - 4 - xx) / 3, 0, 1)
        self.mark(e['t'], e['d'], (m * (.88 + .12 * np.cos(yy / h * 6.28))).astype('f4'), xx / w, it['x'] - 1.5, it['b'] - 3.9, 40, 'dismiss')
    def do_step(self, e): self.steps.append((e['t'], e['n']))
    def do_look(self, e): self.bands.append(e)
    do_work = do_verdict = do_look
    def do_box(self, e): self.boxes.append(e)

    # ---- one frame ----
    def quad(self, it, k=1):
        if not self.two: x0, x1 = 24.6, 85 if self.d['layout'] == 'one' else 97
        elif any(e['kind'] == 'columns' for e in self.d['events']): x0 = it['x'] - 4.4; x1 = x0 + 20.6
        else: x0 = it['x'] - 5.5; x1 = x0 + 43
        b = it['b']; return self.px([[x0, b - 5.05], [x0 + (x1 - x0) * k, b - 5.05], [x0 + (x1 - x0) * k, b + 1.6], [x0, b + 1.6]]), x0, x1
    def page(self, t):
        if not hasattr(self, 'base'): self.ink = np.zeros((PH, PW, 1), 'f4'); self.hl = np.zeros((PH, PW, 1), 'f4'); self.base = None
        dirty = self.base is None; live = []
        for m in self.marks:
            if m['done'] or m['t'] > t: continue
            x0, y0, x1, y1 = m['box']; to = self.ink if m['kind'] == 'ink' else self.hl
            if t >= m['t'] + m['d']: r = to[y0:y1, x0:x1, 0]; np.maximum(r, m['a'], out=r); m['done'] = True; live.append(m['box'])
            else: live.append((m, m['a'] * np.clip(((t - m['t']) / m['d'] - m['tm']) / .05 + .5, 0, 1)))
        if dirty: self.base = self.shade(self.ink, self.hl, np.s_[:, :])
        for q in live:
            if len(q) == 4: s = np.s_[q[1]:q[3], q[0]:q[2]]; self.base[s] = self.shade(self.ink[s], self.hl[s], s)
        out = self.base; part = [q for q in live if len(q) == 2]
        if part:
            out = out.copy(); ink, hl = self.ink.copy(), self.hl.copy()
            for m, a in part: x0, y0, x1, y1 = m['box']; to = (ink if m['kind'] == 'ink' else hl)[y0:y1, x0:x1, 0]; np.maximum(to, a, out=to)
            for m, _ in part: x0, y0, x1, y1 = m['box']; s = np.s_[y0:y1, x0:x1]; out[s] = self.shade(ink[s], hl[s], s)
        return out
    def shade(self, ink, hl, s): return self.paper[s] * (1 - hl * (1 - np.float32(TINT['dismiss']))) * (1 - ink * self.dens[s] * (1 - INK))
    def frame(self, t):
        a = self.page(t); cards = []
        for e in self.bands:
            if not e['t'] <= t < e['t'] + e['d']: continue
            it = self.items[e['id']]; q = self.quad(it)[0]; m = np.zeros((PH, PW), 'u1'); cv2.fillConvexPoly(m, np.round(q * 16).astype(int), 255, cv2.LINE_AA, 4); x, y, w, h = cv2.boundingRect(q.astype('f4')); z = np.s_[max(0, y - 2):y + h + 3, max(0, x - 2):x + w + 3]
            a = a.copy(); a[z] *= 1 - (m[z][..., None] / 255.) * min(1, (t - e['t']) / .08 + .3) * (1 - np.float32(TINT['now'])); cards.append((e, it, t - e['t']))
        b = np.clip(a, 0, 1); b = np.where(b <= .0031308, b * 12.92, 1.055 * np.sqrt(np.sqrt(b)) ** (4 / 2.4) - .055); right = Image.fromarray((b[..., ::-1] * 255 + .5).astype('uint8')); d = ImageDraw.Draw(right)
        for e in self.boxes:
            if e['t'] <= t < e['t'] + e['d']: self.outline(d, self.items[e['id']])
        for c in cards: self.card(d, *c)
        im = Image.new('RGB', (1920, 1080), '#fff'); im.paste(self.panel(t), (0, 0)); im.paste(right, (640, 0)); return im
    def outline(self, d, it):
        """Boxes the dotted task that the others are compared with."""
        x, y = it['dot']; q = self.px([[x - 2, it['b'] - 5.1], [it['end'] + 2, it['b'] - 5.1], [it['end'] + 2, it['b'] + 1.7], [x - 2, it['b'] + 1.7]]); p = [tuple(v) for v in q]; d.line(p + p[:2], fill=BLUE, width=6, joint='curve')
    def card(self, d, e, it, s):
        """The question and its answer, or what is happening, printed beside the task."""
        end, top, low = self.px([[it['end'], it['b'] - 1.75], [it['end'], it['b'] - 5.05], [it['end'], it['b'] + 1.6]]); mid, wide = (top[1] + low[1]) / 2, not self.two
        said = e['label'] if s >= e.get('wait', 0) else ''
        if e.get('ask'):
            f, g, x1, w = F('Regular', 32), F('Bold', 58), 1264, max([236] + [int(F('Regular', 32).getlength(v)) + 32 for v in e['ask']]); x0, y0 = x1 - w, mid - 84; d.rectangle([x0, y0, x1, y0 + 168], fill='#fff', outline='#111', width=3)
            for j, v in enumerate(e['ask']): d.text((x0 + w / 2, y0 + 25 + j * 36), v, font=f, fill='#111', anchor='mm')
            if said: d.rectangle([x0, y0 + 84, x1, y0 + 168], fill=GREEN if said == 'Yes' else GREY); d.text((x0 + w / 2, y0 + 127), said, font=g, fill='#fff', anchor='mm')
            return
        if not said: return
        f = F('Bold', 42 if wide else 32); w, h = f.getlength(said) + (44 if wide else 28), 72 if wide else 50; x0 = PW - 16 - w if wide else end[0] + 12; y0 = mid - h / 2
        if x0 + w > PW - 8: x0, y0 = PW - 8 - w, low[1] + 4
        fill = GREEN if e.get('hit') or said == 'Finished' else GREY if said == 'Not finished' else '#fff'; d.rectangle([x0, y0, x0 + w, y0 + h], fill=fill, outline='#111' if fill == '#fff' else fill, width=3)
        if e['kind'] == 'work': d.rectangle([x0 + 3, y0 + h - 11, x0 + 3 + (w - 6) * min(1, s / (e['d'] - .2)), y0 + h - 3], fill=GREEN)
        d.text((x0 + w / 2, y0 + h / 2 - (3 if e['kind'] == 'work' else 0)), said, font=f, fill='#111' if fill == '#fff' else '#fff', anchor='mm')
    def panel(self, t):
        i = max([j for j, s in enumerate(self.steps) if s[0] <= t], default=-1); cur = self.steps[i][1] if i >= 0 else -1; top = max([s[1] for s in self.steps[:i + 1]], default=-1); k = ease((t - self.steps[i][0]) / .12) if i >= 0 else 1
        key = (cur, top, round(k, 2)); c = getattr(self, 'cache', None)
        if c and c[0] == key: return c[1]
        im = Image.new('RGB', (640, 1080), '#fff'); d = ImageDraw.Draw(im); T = ImageFont.truetype(SPIN, 54); y = 50
        for s in self.d['title']: d.text((56, y), s, font=T, fill='#111'); y += 64
        y += 42; size = 35
        while True:
            rows = [wrap(s, F('Bold', size), 505) for s in self.d['steps']]; lh, gap = round(size * 1.24), round(size * .78); h = sum(len(r) * lh + gap for r in rows)
            if y + h < 1020: break
            size -= 1
        ys = []
        for r in rows: ys.append((y, y + len(r) * lh)); y += len(r) * lh + gap
        if cur >= 0:
            a = ys[cur]; p = ys[self.steps[i - 1][1]] if i > 0 else a; d.rectangle([0, a[0] * k + p[0] * (1 - k) - gap * .46, 640, a[1] * k + p[1] * (1 - k) + gap * .36], fill='#ffeb99')
        for n, r in enumerate(rows):
            f = F('Bold' if n <= top else 'Regular', size); col = '#111' if n <= top else '#666'; d.text((56, ys[n][0]), str(n + 1), font=f, fill=col)
            for j, l in enumerate(r): d.text((102, ys[n][0] + j * lh), l, font=f, fill=col)
        d.text((56, 1036), f'Mark Forster, {self.d["year"]}. Explainer added later.', font=F('Regular', 22), fill='#666'); self.cache = (key, im); return im


def F(n, s, c={}): return c.setdefault((n, s), ImageFont.truetype(SANS % n, s))
def wrap(t, f, w):
    o, l = [], ''
    for q in t.split():
        n = (l + ' ' + q).strip()
        if f.getlength(n) > w and l: o.append(l); l = q
        else: l = n
    return o + [l]


if __name__ == '__main__':
    from fontTools.ttLib import TTFont
    if not os.path.exists(SPIN): f = TTFont(os.path.join(ROOT, 'assets/spinnaker.woff2')); f.flavor = None; f.save(SPIN)
    data, out, ids = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3:]
    if '--still' in ids:
        for t in ids[2:]: Film(ids[0], data[ids[0]]).frame(float(t)).save(f'{out}/{ids[0]}-{t}.png')
        sys.exit()
    os.makedirs(out, exist_ok=True)
    for vid in ids:
        d = data[vid]; film = Film(vid, d); wav = f'/tmp/{vid}.wav'; sound.write(wav, film.marks, d['total']); n = int(d['total'] * FPS)
        ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1920x1080', '-r', str(FPS), '-i', '-', '-i', wav, '-vf', 'scale=out_color_matrix=bt709', '-c:v', 'libx264', '-preset', 'medium', '-crf', '21', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', f'{out}/{vid}.mp4'], stdin=subprocess.PIPE)
        for i in range(n): im = film.frame(i / FPS); ff.stdin.write(im.tobytes())
        ff.stdin.close(); assert ff.wait() == 0; im.save(f'{out}/{vid}.jpg', quality=84); print(vid, f'{d["total"]:.0f}s', round(os.path.getsize(f'{out}/{vid}.mp4') / 1e6, 1), 'MB')

"""STERLING NEWS renderer (rebuilt). render(spec, outdir) -> list of JPEG paths."""
import os, re, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1350
FONT_DIR = os.environ.get('STERLING_FONTS', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts'))
GF = 'https://raw.githubusercontent.com/google/fonts/main/ofl/'
FONT_FILES = {
    'xl': ('Poppins-ExtraLight.ttf', 'poppins/'), 'l': ('Poppins-Light.ttf', 'poppins/'),
    'r': ('Poppins-Regular.ttf', 'poppins/'), 'm': ('Poppins-Medium.ttf', 'poppins/'),
    'sb': ('Poppins-SemiBold.ttf', 'poppins/'), 'b': ('Poppins-Bold.ttf', 'poppins/'),
    'serif': ('DMSerifDisplay-Regular.ttf', 'dmserifdisplay/'),
}
DEJAVU = {'xl': 'DejaVuSans-ExtraLight.ttf', 'l': 'DejaVuSans.ttf', 'r': 'DejaVuSans.ttf', 'm': 'DejaVuSans.ttf',
          'sb': 'DejaVuSans-Bold.ttf', 'b': 'DejaVuSans-Bold.ttf', 'serif': 'DejaVuSerif.ttf'}

GRADS = {
    'Tech': ['#00E5FF', '#2979FF'], 'AI': ['#B388FF', '#40C4FF'], 'Finance': ['#00E6A8', '#B2FF59'],
    'Markets': ['#69F0AE', '#00B0FF'], 'Energy': ['#FFD54F', '#FF5252'], 'Startups': ['#FF6CAB', '#7366FF'],
    'Business': ['#4FACFE', '#00F2FE'], 'RealEstate': ['#F6D365', '#FDA085'], 'Policy': ['#43E97B', '#38F9D7'],
}
GOLD = ['#AA771C', '#FCF6BA', '#BF953F', '#FBF5B7', '#B38728']
_fc = {}


def _ensure(key):
    fn, sub = FONT_FILES[key]
    p = os.path.join(FONT_DIR, fn)
    if not os.path.exists(p):
        try:
            import requests
            os.makedirs(FONT_DIR, exist_ok=True)
            r = requests.get(GF + sub + fn, timeout=30)
            if r.ok and len(r.content) > 10000:
                open(p, 'wb').write(r.content)
        except Exception:
            pass
    if os.path.exists(p):
        return p
    for d in ['/usr/share/fonts/truetype/dejavu', '/usr/share/fonts/dejavu', '/usr/share/fonts']:
        q = os.path.join(d, DEJAVU[key])
        if os.path.exists(q):
            return q
    return None


def F(key, size):
    k = (key, size)
    if k not in _fc:
        p = _ensure(key)
        _fc[k] = ImageFont.truetype(p, size) if p else ImageFont.load_default()
    return _fc[k]


def hexrgb(h):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def grad_strip(colors, w, h):
    cs = np.array([hexrgb(c) for c in colors], float)
    xs = np.linspace(0, 1, w)
    pos = np.linspace(0, 1, len(cs))
    row = np.stack([np.interp(xs, pos, cs[:, i]) for i in range(3)], -1)
    arr = np.repeat(row[None, :, :], h, 0).astype(np.uint8)
    return Image.fromarray(arr, 'RGB')


def parse(text):
    out = []
    for i, part in enumerate(re.split(r'\*([^*]+)\*', text)):
        for j, wd in enumerate(part.split()):
            if j == 0 and out and part[:1] in ',.;:!?)' and wd[:1] in ',.;:!?)':
                out[-1] = (out[-1][0] + wd, out[-1][1])
                continue
            out.append((wd, i % 2 == 1))
    return out


def layout(tokens, fn, fh, size, maxw, upper):
    sp = fn(size).getlength(' ')
    lines, cur, cw = [], [], 0
    for wd, hl in tokens:
        t = wd.upper() if upper else wd
        f = fh(size) if hl else fn(size)
        w = f.getlength(t)
        add = w + (sp if cur else 0)
        if cur and cw + add > maxw:
            lines.append((cur, cw)); cur, cw = [], 0; add = w
        cur.append((t, hl, w)); cw += add
    if cur:
        lines.append((cur, cw))
    return lines, sp


def draw_rich(img, text, fn, fh, size, x0, maxw, y, grad, align='center', upper=False, color=(255, 255, 255),
              lh=1.08, plain_hl=False):
    tokens = parse(text)
    lines, sp = layout(tokens, fn, fh, size, maxw, upper)
    d = ImageDraw.Draw(img)
    asc = fn(size).getmetrics()[0]
    gimg = grad_strip(grad, maxw, int(size * 1.5))
    for words, lw in lines:
        x = x0 + (maxw - lw) / 2 if align == 'center' else x0
        for t, hl, w in words:
            f = fh(size) if hl else fn(size)
            if hl and not plain_hl:
                m = Image.new('L', (int(w) + 8, int(size * 1.5)), 0)
                ImageDraw.Draw(m).text((0, 0), t, font=f, fill=255)
                gx = int(x - x0)
                g = gimg.crop((max(0, gx), 0, max(0, gx) + m.width, m.height))
                if g.width < m.width:
                    g = g.resize(m.size)
                img.paste(g, (int(x), int(y)), m)
            elif hl:
                d.text((x, y), t, font=f, fill=hexrgb(grad[0]))
            else:
                d.text((x, y), t, font=f, fill=color)
            x += w + sp
        y += size * lh
    return y, len(lines)


def fit_headline(text, fn, fh, maxw, start, minsize, maxlines, upper=True):
    s = start
    while s > minsize:
        lines, _ = layout(parse(text), fn, fh, s, maxw, upper)
        if len(lines) <= maxlines and all(lw <= maxw for _, lw in lines):
            return s
        s -= 4
    return minsize


def cover_photo(path, w, h, focus_y=0.4):
    im = Image.open(path).convert('RGB')
    sc = max(w / im.width, h / im.height)
    im = im.resize((math.ceil(im.width * sc), math.ceil(im.height * sc)), Image.LANCZOS)
    l = (im.width - w) // 2
    t = int((im.height - h) * focus_y)
    return im.crop((l, t, l + w, t + h))


def motif_art(grad, motif, w, h):
    base = np.zeros((h, w, 3), float)
    yy, xx = np.mgrid[0:h, 0:w]
    cs = [np.array(hexrgb(c), float) for c in grad]
    for i, (cx, cy, r) in enumerate([(0.3, 0.35, 0.45), (0.72, 0.45, 0.4), (0.5, 0.2, 0.3)]):
        dd = ((xx - cx * w) ** 2 + (yy - cy * h) ** 2) / (r * w) ** 2
        base += np.exp(-dd * 2.5)[..., None] * cs[i % len(cs)] * 0.55
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    col = hexrgb(grad[-1])
    if motif in ('rings', 'globe', 'sun', 'diamond'):
        for k in range(6):
            r = 80 + k * 55
            d.ellipse((w / 2 - r, h * 0.42 - r, w / 2 + r, h * 0.42 + r), outline=col + (0,), width=2)
    else:
        for k in range(0, w, 60):
            d.line((k, 0, k, h), fill=tuple(int(c * 0.25) for c in col), width=1)
        for k in range(0, h, 60):
            d.line((0, k, w, k), fill=tuple(int(c * 0.25) for c in col), width=1)
    return img.filter(ImageFilter.GaussianBlur(1))


def fade(img, y0, y1, top_dark=0.0):
    a = np.array(img).astype(float)
    h = a.shape[0]
    ys = np.arange(h)
    k = np.clip((ys - y0) / max(1, (y1 - y0)), 0, 1)
    k = 1 - (k ** 1.3)
    if top_dark:
        k = k * (1 - top_dark * np.clip(1 - ys / 260, 0, 1))
    a *= k[:, None, None]
    return Image.fromarray(a.astype(np.uint8))


def header(img, spec, grad, lux):
    d = ImageDraw.Draw(img)
    f = F('sb', 30)
    for i, t in enumerate(['STERLING', 'NEWS']):
        tw = f.getlength(t)
        d.text((W - 60 - tw, 52 + i * 34), t, font=f, fill=(255, 255, 255))
    k = (spec.get('kicker') or '').upper()
    x = 60
    if spec.get('breaking'):
        bf = F('b', 26); bw = bf.getlength('BREAKING')
        d.rounded_rectangle((x, 56, x + bw + 36, 100), radius=22, fill=(229, 37, 37))
        d.text((x + 18, 60), 'BREAKING', font=bf, fill=(255, 255, 255))
        x += bw + 56
    kf = F('m', 26)
    d.ellipse((x, 70, x + 14, 84), fill=hexrgb(grad[1] if not lux else '#FCF6BA'))
    d.text((x + 26, 60), k, font=kf, fill=(235, 235, 235))


def footer(img, spec, dots=None, idx=0):
    d = ImageDraw.Draw(img)
    f = F('r', 24)
    src = spec.get('source')
    if src:
        d.text((60, H - 82), ('SOURCE: ' + src).upper(), font=f, fill=(150, 150, 150))
    h = '@STERLING.INSIGHTS'
    d.text((W - 60 - F('m', 24).getlength(h), H - 82), h, font=F('m', 24), fill=(210, 210, 210))
    if dots:
        n = dots; gap = 26; tot = (n - 1) * gap
        for i in range(n):
            cx = W / 2 - tot / 2 + i * gap
            r = 7 if i == idx else 5
            d.ellipse((cx - r, H - 138 - r, cx + r, H - 138 + r), fill=(255, 255, 255) if i == idx else (90, 90, 90))


def lux_frame(img):
    d = ImageDraw.Draw(img)
    d.rectangle((24, 24, W - 24, H - 24), outline=hexrgb('#C9A74B'), width=2)


def render_cover(spec, grad, lux, ndots):
    if spec.get('photo') and os.path.exists(spec['photo']):
        ph = cover_photo(spec['photo'], W, 980, spec.get('focus_y', 0.45))
        ph = fade(ph, 430, 980, top_dark=0.55)
    else:
        ph = fade(motif_art(grad, spec.get('motif', 'network'), W, 980), 500, 980)
    img = Image.new('RGB', (W, H), (0, 0, 0))
    img.paste(ph, (0, 0))
    header(img, spec, grad, lux)
    fn = (lambda s: F('serif', s)) if lux else (lambda s: F('xl', s))
    fh = (lambda s: F('serif', s)) if lux else (lambda s: F('sb', s))
    maxw = W - 120
    size = fit_headline(spec['headline'], fn, fh, maxw, 132, 64, 3)
    lines, _ = layout(parse(spec['headline']), fn, fh, size, maxw, True)
    hh = len(lines) * size * 1.08
    has_sub = bool(spec.get('sub'))
    bottom = H - (175 if ndots else 120) - (90 if has_sub else 0)
    y = bottom - hh
    d = ImageDraw.Draw(img)
    if spec.get('stat'):
        sf = F('sb', 34); lf = F('r', 26)
        st = spec['stat']; lb = (spec.get('stat_label') or '').upper()
        sw = sf.getlength(st); lw = lf.getlength(lb)
        pw = sw + (lw + 30 if lb else 0) + 56
        px = (W - pw) / 2; py = y - 92
        pill = Image.new('RGBA', (int(pw), 62), (0, 0, 0, 0))
        ImageDraw.Draw(pill).rounded_rectangle((0, 0, pw - 1, 61), radius=31, fill=(20, 20, 24, 215),
                                               outline=hexrgb(grad[-1] if not lux else '#C9A74B'), width=2)
        img.paste(pill, (int(px), int(py)), pill)
        m = Image.new('L', (int(sw) + 6, 50), 0); ImageDraw.Draw(m).text((0, 0), st, font=sf, fill=255)
        img.paste(grad_strip(grad, m.width, m.height), (int(px + 28), int(py + 8)), m)
        if lb:
            d.text((px + 28 + sw + 30, py + 16), lb, font=lf, fill=(220, 220, 220))
    draw_rich(img, spec['headline'], fn, fh, size, 60, maxw, y, grad, upper=True)
    if has_sub:
        draw_rich(img, spec['sub'], lambda s: F('l', s), lambda s: F('m', s), 34, 90, W - 180, bottom + 24,
                  grad, color=(175, 175, 175), lh=1.3)
    if lux:
        lux_frame(img)
    footer(img, spec, ndots, 0)
    return img


def bg_slide(grad):
    a = np.zeros((H, W, 3), float)
    yy, xx = np.mgrid[0:H, 0:W]
    c1, c2 = np.array(hexrgb(grad[0]), float), np.array(hexrgb(grad[-1]), float)
    a += np.exp(-(((xx - W * 1.0) ** 2 + (yy - 0) ** 2) / (700 ** 2)))[..., None] * c2 * 0.22
    a += np.exp(-(((xx - 0) ** 2 + (yy - H) ** 2) / (650 ** 2)))[..., None] * c1 * 0.14
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def render_slide(spec, sl, i, n, grad, lux):
    img = bg_slide(grad)
    header(img, spec, grad, lux)
    num = '%02d' % i
    nf = F('serif', 230) if lux else F('xl', 250)
    m = Image.new('L', (int(nf.getlength(num)) + 10, 330), 0)
    ImageDraw.Draw(m).text((0, 0), num, font=nf, fill=255)
    img.paste(grad_strip(grad, m.width, m.height), (60, 150), m)
    y = 470
    if sl.get('stat'):
        sf = F('serif', 110) if lux else F('sb', 110)
        m2 = Image.new('L', (int(sf.getlength(sl['stat'])) + 10, 160), 0)
        ImageDraw.Draw(m2).text((0, 0), sl['stat'], font=sf, fill=255)
        img.paste(grad_strip(grad, m2.width, m2.height), (60, y), m2)
        y += 170
    fn = (lambda s: F('serif', s)) if lux else (lambda s: F('l', s))
    fh = (lambda s: F('serif', s)) if lux else (lambda s: F('sb', s))
    hs = fit_headline(sl['heading'], fn, fh, W - 120, 76, 46, 2, upper=False)
    y, _ = draw_rich(img, sl['heading'], fn, fh, hs, 60, W - 120, y, grad, align='left', lh=1.12)
    y += 30
    d = ImageDraw.Draw(img)
    d.line((60, y, 180, y), fill=hexrgb(grad[-1]), width=3)
    y += 40
    ts = 40
    while ts > 30:
        lines, _ = layout(parse(sl['text']), lambda s: F('l', s), lambda s: F('m', s), ts, W - 120, False)
        if y + len(lines) * ts * 1.45 < H - 190:
            break
        ts -= 2
    draw_rich(img, sl['text'], lambda s: F('l', s), lambda s: F('m', s), ts, 60, W - 120, y, grad,
              align='left', color=(215, 215, 215), lh=1.45)
    if lux:
        lux_frame(img)
    footer(img, spec, n, i)
    return img


def render_follow(spec, n, grad, lux):
    img = bg_slide(grad)
    header(img, spec, grad, lux)
    fn = (lambda s: F('serif', s)) if lux else (lambda s: F('xl', s))
    fh = (lambda s: F('serif', s)) if lux else (lambda s: F('sb', s))
    y, _ = draw_rich(img, 'Follow *@sterling.insights*', fn, fh, 84, 60, W - 120, 470, grad, upper=True, lh=1.15)
    draw_rich(img, 'Daily business, finance, energy and tech insights. *Save* this and *share* it with a friend.',
              lambda s: F('l', s), lambda s: F('m', s), 38, 110, W - 220, y + 50, grad, color=(200, 200, 200), lh=1.4)
    if lux:
        lux_frame(img)
    footer(img, {k: v for k, v in spec.items() if k != 'source'}, n, n - 1)
    return img


def render(spec, outdir):
    os.makedirs(outdir, exist_ok=True)
    lux = bool(spec.get('lux'))
    grad = GOLD if lux else GRADS.get(spec.get('sector'), GRADS['Business'])
    slides = spec.get('slides') or []
    n = len(slides) + 2 if slides else 0
    imgs = [render_cover(spec, grad, lux, n)]
    for i, sl in enumerate(slides, 1):
        imgs.append(render_slide(spec, sl, i, n, grad, lux))
    if slides:
        imgs.append(render_follow(spec, n, grad, lux))
    paths = []
    for i, im in enumerate(imgs):
        p = os.path.join(outdir, '%s_%02d.jpg' % (spec.get('id', 'post'), i))
        im.save(p, 'JPEG', quality=92, optimize=True)
        paths.append(p)
    return paths

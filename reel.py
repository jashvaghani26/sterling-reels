"""Sterling News reel engine: photo/stock beats + free gTTS voice + original synth music -> 1080x1920 MP4."""
import os, sys, json, math, subprocess, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
from gtts import gTTS

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
FFM = os.environ.get('FFMPEG', 'ffmpeg')
FD = os.environ.get('SFONTS', '/tmp/sfonts'); os.makedirs(FD, exist_ok=True)
GURL = 'https://raw.githubusercontent.com/google/fonts/main/ofl/'
GOLD, GOLD2, WHITE, GREY = (201, 150, 44), (255, 236, 170), (255, 255, 255), (190, 195, 205)
_FC = {}
def F(name, s):
    k = (name, s)
    if k in _FC: return _FC[k]
    p = os.path.join(FD, name + '.ttf')
    if not os.path.exists(p):
        import urllib.request
        u = GURL + ('dmserifdisplay/DMSerifDisplay-Regular.ttf' if name == 'Serif' else f'poppins/Poppins-{name}.ttf')
        try: urllib.request.urlretrieve(u, p)
        except Exception:
            for c in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'):
                if os.path.exists(c): p = c; break
    _FC[k] = ImageFont.truetype(p, s); return _FC[k]
def ease(t): t = max(0, min(1, t)); return 1 - (1 - t) ** 3

def sh(cmd): subprocess.run(cmd.replace('ffmpeg ', f'"{FFM}" ', 1), shell=True, check=True, capture_output=True)
def dur(p):
    with wave.open(p) as w: return w.getnframes() / w.getframerate()

def voice(text, out, speed=1.25):
    raw = out + '.raw.mp3'
    for tld in ('co.in', 'com', 'co.uk'):           # free voice, fall back across Google endpoints
        try: gTTS(text, lang='en', tld=tld).save(raw); break
        except Exception: continue
    sh(f'ffmpeg -y -i "{raw}" -af "atempo={speed},silenceremove=start_periods=1:start_threshold=-45dB" -ar 44100 -ac 1 "{out}"')
    return dur(out)

def music(seconds, out, seed=7):
    """Original ambient-cinematic bed: detuned pads + sub pulse + shimmer. Generated here, so no licence issue."""
    sr = 44100; t = np.arange(int(sr * seconds)) / sr; rng = np.random.default_rng(seed)
    prog = [(110.0, 130.81, 164.81), (87.31, 110.0, 130.81), (98.0, 123.47, 146.83), (82.41, 103.83, 123.47)]
    bar = 4.0; sig = np.zeros_like(t)
    for i, ch in enumerate(prog * int(seconds // (bar * 4) + 1)):
        s, e = int(i * bar * sr), int((i + 1) * bar * sr + sr)
        if s >= len(t): break
        e = min(e, len(t)); tt = t[s:e] - t[s]; env = np.minimum(1, tt / 1.2) * np.minimum(1, (tt[-1] - tt + 1e-3) / 1.0)
        for f in ch:
            for d in (-0.6, 0, 0.6):
                sig[s:e] += env * np.sin(2 * np.pi * (f * 2 + d) * tt + rng.random() * 6) * 0.05
        sig[s:e] += env * np.sin(2 * np.pi * ch[0] / 2 * tt) * 0.10
    beat = 60 / 92; ph = (t % beat) / beat
    sig += np.sin(2 * np.pi * 55 * t) * np.exp(-ph * 9) * 0.22          # sub pulse
    hat = rng.standard_normal(len(t)) * np.exp(-((t + beat / 2) % beat) / beat * 40) * 0.025
    sig += hat
    sig += np.sin(2 * np.pi * 1760 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.25 * t)) * 0.006  # shimmer
    fade = np.minimum(1, t / 1.5) * np.minimum(1, (seconds - t) / 2.0); sig *= fade
    sig = np.tanh(sig * 1.4) * 0.6
    with wave.open(out, 'w') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((sig * 32767).astype(np.int16).tobytes())

def sfx(T, beats, out):
    """Original synthesized SFX: whoosh at every cut, deep impact when a stat lands, soft riser before the CTA."""
    sr = 44100; n = int(sr * T); sig = np.zeros(n); rng = np.random.default_rng(3); off = 0
    def add(at, x):
        s = int(at * sr); e = min(n, s + len(x));
        if s < n: sig[s:e] += x[:e - s]
    for i, b in enumerate(beats):
        L = int(0.55 * sr); tt = np.arange(L) / sr; nz = rng.standard_normal(L)
        k = np.exp(-((tt - 0.28) / 0.12) ** 2); sweep = np.convolve(nz, np.ones(6) / 6, 'same')
        add(max(0, off - 0.25), sweep * k * (0.35 if i else 0.2))
        if b.get('stat'):
            L = int(0.9 * sr); tt = np.arange(L) / sr
            boom = np.sin(2 * np.pi * (60 * np.exp(-tt * 3)) * tt * 2) * np.exp(-tt * 5) * 0.8
            add(off + 0.05, boom)
        if i == len(beats) - 1 and i:
            L = int(1.2 * sr); tt = np.arange(L) / sr
            add(max(0, off - 1.2), rng.standard_normal(L) * (tt / 1.2) ** 2 * 0.12)
        off += b['dur']
    with wave.open(out, 'w') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(sig, -1, 1) * 32767).astype(np.int16).tobytes())

def cover_fit(im, w, h):
    r = max(w / im.width, h / im.height); im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2; return im.crop((x, y, x + w, y + h))

def wrap(d, text, font, maxw):
    lines, cur = [], ''
    for w in text.split():
        t = (cur + ' ' + w).strip()
        if d.textlength(t.replace('*', ''), font=font) <= maxw: cur = t
        else: lines.append(cur); cur = w
    lines.append(cur); return lines

GRAD = None
def overlay():
    global GRAD
    if GRAD is None:
        a = np.zeros((H, W), np.float32); y = np.linspace(0, 1, H)[:, None]
        a[:] = np.clip(0.25 + 0.75 * np.clip((y - 0.35) / 0.5, 0, 1) ** 1.2, 0, 0.93) + np.clip((0.12 - y) / 0.12, 0, 1) * 0.55
        GRAD = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
    return GRAD

def frame(bg, beat, lt, total_t, T, idx, nb):
    """bg: pre-scaled large image; lt: local time in beat; total_t: global time."""
    bd = beat['dur']; z = 1.0 + 0.10 * (lt / bd)                       # Ken Burns
    cw, ch = int(W * 1.12 / z), int(H * 1.12 / z)
    dx = int((bg.width - cw) * (0.5 + 0.25 * math.sin(idx * 1.7) * (lt / bd)))
    dy = int((bg.height - ch) * 0.4)
    im = bg.crop((dx, dy, dx + cw, dy + ch)).resize((W, H), Image.BILINEAR)
    if lt < 0.35 and idx: im = Image.blend(im, Image.new('RGB', (W, H), WHITE), (0.35 - lt) / 0.35 * 0.55)  # flash cut
    im.paste((0, 0, 0), (0, 0), overlay()); d = ImageDraw.Draw(im)
    # header
    d.text((70, 110), 'STERLING', font=F('Bold', 34), fill=WHITE)
    d.text((70 + d.textlength('STERLING ', font=F('Bold', 34)), 110), 'NEWS', font=F('Bold', 34), fill=GOLD)
    kicker = beat.get('kicker', '')
    if kicker:
        kw = d.textlength(kicker, font=F('Medium', 26)) + 40
        d.rounded_rectangle((W - 70 - kw, 104, W - 70, 152), 24, outline=GOLD, width=2)
        d.text((W - 70 - kw + 20, 112), kicker, font=F('Medium', 26), fill=GOLD2)
    # progress bar
    for i in range(nb):
        x0 = 70 + i * ((W - 140) // nb); x1 = x0 + (W - 140) // nb - 10
        d.rounded_rectangle((x0, 180, x1, 186), 3, fill=(255, 255, 255, 60) if i > idx else GOLD2)
        if i == idx: d.rounded_rectangle((x0, 180, x0 + int((x1 - x0) * lt / bd), 186), 3, fill=GOLD)
        elif i > idx: d.rounded_rectangle((x0, 180, x1, 186), 3, fill=(70, 70, 70))
    # stat
    y = 880
    if beat.get('stat'):
        a = ease(lt / 0.6); f = F('Serif', 210)
        s = beat['stat']; sw = d.textlength(s, font=f)
        layer = Image.new('RGBA', (W, 260), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
        ld.text((70, 0), s, font=f, fill=GOLD2 + (int(255 * a),))
        im.paste(layer, (0, int(y - 60 * (1 - a))), layer); d = ImageDraw.Draw(im)
        if beat.get('stat_label'): d.text((76, y + 225), beat['stat_label'].upper(), font=F('Medium', 30), fill=GOLD)
        y += 310
    # headline word reveal with *gold* highlights
    room = H - 380 - y                                   # space above captions
    for size in (96, 88, 80, 72, 64, 58, 52):
        f = F('Serif', size); lines = wrap(d, beat['headline'], f, W - 140)
        if len(lines) * size * 1.12 <= room and all(d.textlength(l.replace('*', ''), font=f) <= W - 140 for l in lines): break
    words = beat['headline'].split()
    n = 0; per = min(0.12, (bd * 0.45) / max(1, len(words)))
    for ln in lines:
        x = 70
        for w in ln.split():
            a = ease((lt - 0.15 - n * per) / 0.25); n += 1
            hl = w.startswith('*') or w.endswith('*') or beat.get('_hl', False)
            if w.startswith('*'): beat['_hl'] = True
            if w.endswith('*'): beat['_hl'] = False
            t = w.replace('*', '')
            col = (GOLD2 if hl else WHITE)
            if a > 0:
                layer = Image.new('RGBA', (int(d.textlength(t, font=f)) + 10, 110), (0, 0, 0, 0))
                ImageDraw.Draw(layer).text((0, 0), t, font=f, fill=col + (int(255 * a),))
                im.paste(layer, (int(x), int(y + 30 * (1 - a))), layer)
            x += d.textlength(t + ' ', font=f)
        y += int(f.size * 1.12)
    beat['_hl'] = False; d = ImageDraw.Draw(im)
    # caption (spoken line, chunked)
    cap = beat.get('cap_chunks', [])
    if cap:
        k = min(len(cap) - 1, int(lt / bd * len(cap))); c = cap[k]; fc = F('Bold', 44)
        cl = wrap(d, c, fc, W - 220); cy = H - 330
        for l in cl:
            lw = d.textlength(l, font=fc); d.rounded_rectangle(((W - lw) / 2 - 22, cy - 8, (W + lw) / 2 + 22, cy + 62), 14, fill=(0, 0, 0))
            d.text(((W - lw) / 2, cy), l, font=fc, fill=WHITE); cy += 76
    # footer
    d.line((70, H - 150, W - 70, H - 150), fill=(80, 70, 40), width=1)
    d.text((70, H - 125), beat.get('source', ''), font=F('Regular', 26), fill=GREY)
    fl = '@sterling.insights'; d.text((W - 70 - d.textlength(fl, font=F('Medium', 28)), H - 127), fl, font=F('Medium', 28), fill=GOLD2)
    return im

def chunks(text, n=5):
    w = text.split(); return [' '.join(w[i:i + n]) for i in range(0, len(w), n)]

def build(spec, out_mp4):
    tmp = tempfile.mkdtemp(); beats = spec['beats']; vfiles = []
    for i, b in enumerate(beats):
        vf = f'{tmp}/v{i}.wav'; b['vdur'] = voice(b['say'], vf); b['dur'] = max(2.0, b['vdur'] + 0.3)
        b['cap_chunks'] = chunks(b['say']); vfiles.append(vf)
    T = sum(b['dur'] for b in beats)
    # voice track with offsets
    inputs = ''.join(f'-i "{v}" ' for v in vfiles); off = 0; fl = []
    for i, b in enumerate(beats):
        ms = int((off + 0.2) * 1000); fl.append(f'[{i}]adelay={ms}|{ms}[a{i}]'); off += b['dur']
    mix = ''.join(f'[a{i}]' for i in range(len(beats)))
    sh(f'ffmpeg -y {inputs} -filter_complex "{";".join(fl)};{mix}amix=inputs={len(beats)}:normalize=0[o]" -map "[o]" -t {T} -ar 44100 "{tmp}/voice.wav"')
    music(T + 0.5, f'{tmp}/music.wav', seed=spec.get('seed', 7))
    sfx(T, beats, f'{tmp}/sfx.wav')
    sh(f'ffmpeg -y -i "{tmp}/voice.wav" -i "{tmp}/music.wav" -i "{tmp}/sfx.wav" -filter_complex '
       f'"[0]asplit[v1][v2];[1]volume=0.55[m];[m][v1]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[d];[d][v2][2]amix=inputs=3:normalize=0,loudnorm=I=-14:TP=-1.5[o]" '
       f'-map "[o]" -t {T} -c:a aac -b:a 192k "{tmp}/audio.m4a"')
    # video frames piped to ffmpeg
    p = subprocess.Popen(f'"{FFM}" -y -f rawvideo -pix_fmt rgb24 -s {W}x{H} -r {FPS} -i - -i "{tmp}/audio.m4a" '
                         f'-c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -profile:v high -c:a copy -shortest -movflags +faststart "{out_mp4}"',
                         shell=True, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    t0 = 0
    for i, b in enumerate(beats):
        ph = b['photo']
        if ph.startswith('http'):
            import urllib.request; lp = f'{tmp}/p{i}.jpg'
            urllib.request.urlretrieve(ph, lp); ph = lp
        src = Image.open(ph).convert('RGB')
        src = ImageEnhance.Contrast(ImageEnhance.Color(src).enhance(0.85)).enhance(1.08)
        bg = cover_fit(src, int(W * 1.12), int(H * 1.12)) if b.get('fit', 'cover') == 'cover' else src
        for k in range(int(b['dur'] * FPS)):
            lt = k / FPS; p.stdin.write(frame(bg, b, lt, t0 + lt, T, i, len(beats)).tobytes())
        t0 += b['dur']
    p.stdin.close(); p.wait()
    return out_mp4, T

if __name__ == '__main__':
    spec = json.load(open(sys.argv[1])); print(build(spec, sys.argv[2]))

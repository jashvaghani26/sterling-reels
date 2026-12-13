"""Sterling 'edit' reel (HyperFrames): editorial poster motion style (user-approved 13 Dec 2026).
Light paper + green circles/blocks + B&W cut-out photos + giant sliding words, then a dark second half.
Fast cuts: each scene lasts as long as its (sped-up) voice line, ~1.2-1.8 s.
spec = {"engine":"edit","seed":7,"lines":[{"type":..,"say":..,"small":..,"big":..,"word":..,"label":..,"side":..,"img":URL,
        "value":..,"prefix":..,"suffix":..}]}
types: cover, slab, quote, pedestal, pill, or, number, dark, marquee, end
"""
import os, sys, json, subprocess, tempfile, html, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reel import sh
from reel2 import tts
from hf_build import fetch

E = html.escape
_USED = set()
CSS = """*{margin:0;padding:0;box-sizing:border-box}html,body,#root{width:1080px;height:1920px;overflow:hidden;background:#000;font-family:Inter,sans-serif}
.sc{position:absolute;inset:0;overflow:hidden}.paper{background:#e8e7e2;color:#111}.white{background:#f4f4f2;color:#111}.dark{background:#060606;color:#f2f2f2}
.abs{position:absolute}.green{background:#14a95f}.circ{border-radius:50%}
.hdr{left:56px;right:56px;top:54px;display:flex;justify-content:space-between;align-items:center;font:600 22px Inter;letter-spacing:.02em;border-bottom:2px solid currentColor;padding-bottom:14px;opacity:.85}
.dark .hdr{border-color:#333}.dots{display:flex;gap:14px}.dots i{width:12px;height:12px;border:2px solid currentColor;border-radius:50%;display:block}
.tiny{font:500 22px/1.35 Inter}.giant{font:900 400px/.82 Inter;letter-spacing:-.06em;white-space:nowrap}
.cut{filter:drop-shadow(0 18px 28px rgba(0,0,0,.25))}.bar{display:flex;gap:4px;height:160px}.bar i{display:block;background:#111;height:100%}
.pill{border:3px solid currentColor;border-radius:40px;padding:10px 28px;font:800 34px Inter;letter-spacing:.04em;white-space:nowrap}
.badge{border:2px solid #fff;padding:6px 12px;font:800 20px Inter;letter-spacing:.1em}"""
HDR = '<div class="abs hdr"><span>sterling.news</span><span class="dots"><i></i><i></i><i></i></span></div>'

def fit(s, mx, w=940, k=.56):
    return int(max(48, min(mx, w / max(1, len(s)) / k)))

UA = {'User-Agent': 'SterlingReels/1.0 (github.com/jashvaghani26/sterling-reels)'}
def find_image(q, used=()):
    """'q:marble statue head' -> URL of a public-domain / CC0 photo (Openverse, then Wikimedia Commons)."""
    import requests
    try:
        r = requests.get('https://api.openverse.org/v1/images/', params={'q': q, 'license': 'cc0,pdm', 'page_size': 12, 'mature': 'false'}, headers=UA, timeout=20).json()
        for x in r.get('results', []):
            if (x.get('width') or 0) >= 700 and x['url'] not in used and x['url'].lower().split('?')[0].endswith(('.jpg', '.jpeg', '.png')): return x['url']
    except Exception as ex: print('openverse', ex)
    try:
        r = requests.get('https://commons.wikimedia.org/w/api.php', params={'action': 'query', 'format': 'json', 'generator': 'search', 'gsrnamespace': 6,
            'gsrsearch': q + ' filetype:bitmap', 'gsrlimit': 15, 'prop': 'imageinfo', 'iiprop': 'url|size|extmetadata', 'iiurlwidth': 1400}, headers=UA, timeout=20).json()
        pages = sorted(r.get('query', {}).get('pages', {}).values(), key=lambda p: p.get('index', 99))
        for p in pages:
            ii = (p.get('imageinfo') or [{}])[0]; lic = ii.get('extmetadata', {}).get('LicenseShortName', {}).get('value', '').lower()
            u = ii.get('thumburl') or ii.get('url')
            if ('public domain' in lic or 'cc0' in lic or lic == 'pd') and ii.get('width', 0) >= 700 and u not in used: return u
    except Exception as ex: print('commons', ex)
    return None

def cutout(url, out):
    """Download a photo, cut out the subject, make it B&W. Returns True when a usable cut-out was made."""
    try:
        from PIL import Image, ImageOps, ImageEnhance
        raw = out + '.src'
        if url.startswith('q:'):
            url = find_image(url[2:].strip(), _USED)
            if not url: return False
            _USED.add(url); print('image', url)
        if url.startswith('http'):
            import requests; open(raw, 'wb').write(requests.get(url, headers=UA, timeout=60).content)
        else: fetch(url, raw)
        im = Image.open(raw).convert('RGB'); im.thumbnail((1400, 1400))
        g = ImageEnhance.Contrast(ImageOps.grayscale(im)).enhance(1.25).convert('RGB')
        try:
            from rembg import remove, new_session
            global _SES
            if '_SES' not in globals(): _SES = new_session('u2net')
            a = remove(im, session=_SES).split()[-1]
            bb = a.getbbox()
            if not bb or (bb[2] - bb[0]) * (bb[3] - bb[1]) < 0.04 * im.size[0] * im.size[1]: raise ValueError('empty cut')
        except Exception as ex:  # no cut-out possible -> rounded photo card
            print('cutout fallback', ex); a = Image.new('L', im.size, 255); bb = (0, 0) + im.size
        g.putalpha(a); g.crop(bb).save(out); return True
    except Exception as ex:
        print('image failed', url, ex); return False

def scene(i, l, st, d, img):
    t = l.get('type', 'dark'); sm, bg, wd = E(l.get('small', '')), E(l.get('big', '')), E((l.get('word') or l.get('big') or '').strip())
    lab, side = E(l.get('label', '')), E(l.get('side', '')).replace('|', '<br>')
    I = lambda css, cls='cut': f'<img class="abs {cls}" id="i{i}" src="{img}" style="{css}">' if img else ''
    M = lambda w, n=2: ' '.join([w] * n)
    h, a, cls = '', [], 'paper'
    a.append(f"tl.from('#s{i} .hdr',{{opacity:0,duration:.2}},{st})" if i == 0 else '')
    if t == 'cover':
        p = (l.get('big') or 'NEW|EDIT').split('|'); fs = fit(max(p, key=len), 110, 600, .62)
        h = (f'<div class="abs" id="a{i}" style="left:70px;top:250px;font:900 {fs}px/.9 Inter;letter-spacing:-.03em">{"<br>".join(E(x) for x in p)}</div>'
             f'<div class="abs tiny" id="b{i}" style="left:70px;top:{270 + fs * len(p)}px;width:330px">{side}</div>'
             f'<div class="abs tiny" id="r{i}" style="right:70px;top:270px;text-align:right">{lab.replace("|", "<br>")}</div>'
             f'<div class="abs circ green" id="c{i}" style="width:820px;height:820px;left:40px;top:820px"></div>'
             '<div class="abs bar" style="right:80px;top:760px"><i style="width:6px"></i><i style="width:2px"></i><i style="width:10px"></i><i style="width:3px"></i><i style="width:7px"></i></div>'
             '<div class="abs tiny" style="right:84px;top:950px;writing-mode:vertical-rl">STERLING / NEWS</div>'
             + I('max-height:1050px;max-width:860px;left:120px;bottom:0'))
        a += [f"tl.from('#a{i}',{{y:60,opacity:0,duration:.5,ease:E}},{st + .05})", f"tl.from('#b{i},#r{i}',{{y:30,opacity:0,duration:.4,ease:E,stagger:.06}},{st + .15})",
              f"tl.from('#c{i}',{{scale:0,duration:.7,ease:E}},{st})", f"tl.from('#i{i}',{{y:600,duration:.75,ease:E}},{st + .1})" if img else '']
    elif t == 'slab':
        h = (f'<div class="abs green" id="c{i}" style="left:150px;top:330px;width:780px;height:860px"></div>' + I('max-width:900px;max-height:900px;left:90px;top:520px')
             + f'<div class="abs giant" id="w{i}" style="top:1360px;left:0">{M(wd.upper())}</div>')
        a += [f"tl.from('#c{i}',{{scaleY:0,transformOrigin:'50% 100%',duration:.5,ease:E}},{st})", f"tl.from('#i{i}',{{y:400,rotation:-6,duration:.6,ease:E}},{st + .05})" if img else '',
              f"tl.fromTo('#w{i}',{{x:300}},{{x:-{len(wd) * 250},duration:{d},ease:'none'}},{st})"]
    elif t == 'quote':
        h = ('<div class="abs green" style="left:150px;top:330px;width:780px;height:860px"></div>' + I('max-width:760px;max-height:760px;left:160px;top:600px')
             + f'<div class="abs" id="a{i}" style="left:190px;top:390px;font:500 {fit(sm, 58, 700)}px Inter;color:#fff;letter-spacing:-.02em">{sm}</div>'
             f'<div class="abs" id="b{i}" style="left:186px;top:455px;font:800 {fit(bg, 150, 700, .58)}px/1 Inter;color:#fff;letter-spacing:-.05em;white-space:nowrap">{bg}</div>'
             f'<div class="abs giant" id="w{i}" style="top:1360px;left:0;color:transparent;-webkit-text-stroke:4px #111">{M(wd.upper())}</div>')
        a += [f"tl.from('#a{i}',{{y:30,opacity:0,duration:.35,ease:E}},{st + .05})", f"tl.from('#b{i}',{{y:80,opacity:0,duration:.45,ease:E}},{st + .15})",
              f"tl.fromTo('#i{i}',{{scale:1.15}},{{scale:1,duration:{d},ease:P}},{st})" if img else '', f"tl.fromTo('#w{i}',{{x:0}},{{x:-{len(wd) * 250},duration:{d},ease:'none'}},{st})"]
    elif t == 'pedestal':
        cls = 'white'
        h = (f'<div class="abs" id="p{i}" style="left:440px;top:1080px;width:200px;height:900px;background:#0d0d0d"></div>' + I('max-height:200px;max-width:200px;left:440px;bottom:838px', '')
             + f'<div class="abs" id="a{i}" style="left:0;right:0;top:640px;text-align:center;font:500 40px Inter">{sm}</div>'
             f'<div class="abs" id="b{i}" style="left:40px;right:40px;top:690px;text-align:center;font:800 {fit(bg, 96)}px Inter;letter-spacing:-.04em">{bg}</div>')
        a += [f"tl.from('#p{i}',{{y:800,duration:.6,ease:E}},{st})", f"tl.from('#i{i}',{{y:800,duration:.6,ease:E}},{st + .02})" if img else '',
              f"tl.from('#a{i}',{{opacity:0,y:20,duration:.35,ease:E}},{st + .3})", f"tl.from('#b{i}',{{opacity:0,y:40,duration:.45,ease:E}},{st + .4})"]
    elif t == 'pill':
        h = (f'<div class="abs pill" id="a{i}" style="left:50%;top:180px;transform:translateX(-50%)">■■ {lab or bg}</div>'
             f'<div class="abs circ green" id="c{i}" style="width:980px;height:980px;left:-240px;top:520px"></div>' + I('max-height:1380px;max-width:1000px;left:120px;bottom:0')
             + f'<div class="abs tiny" id="b{i}" style="right:70px;top:420px;text-align:right">{side}</div>')
        a += [f"tl.from('#a{i}',{{scale:.6,opacity:0,duration:.4,ease:'back.out(2)'}},{st + .02})", f"tl.from('#c{i}',{{x:-700,duration:.6,ease:E}},{st})",
              f"tl.from('#i{i}',{{x:500,opacity:0,duration:.6,ease:E}},{st + .08})" if img else '', f"tl.from('#b{i}',{{opacity:0,duration:.3}},{st + .3})"]
    elif t == 'or':
        p = (l.get('big') or 'or|more').split('|') + ['']
        h = (f'<div class="abs circ green" id="d{i}" style="width:90px;height:90px;left:120px;top:300px"></div>'
             f'<div class="abs" id="a{i}" style="left:250px;right:40px;top:450px;font:300 {fit(" ".join(p), 92, 780)}px Inter;letter-spacing:-.04em">{E(p[0])} <b style="font-weight:700">{E(p[1])}</b></div>'
             f'<div class="abs circ green" id="c{i}" style="width:1000px;height:1000px;left:-420px;top:900px"></div>' + I('max-width:1000px;max-height:1050px;left:40px;bottom:0')
             + f'<div class="abs tiny" id="b{i}" style="left:70px;top:620px">{side}</div>')
        a += [f"tl.from('#d{i}',{{scale:0,duration:.35,ease:'back.out(3)'}},{st})", f"tl.from('#a{i}',{{x:120,opacity:0,duration:.45,ease:E}},{st + .05})",
              f"tl.from('#c{i}',{{scale:0,duration:.6,ease:E}},{st})", f"tl.from('#i{i}',{{x:-700,duration:.65,ease:E}},{st + .07})" if img else '', f"tl.from('#b{i}',{{opacity:0,duration:.3}},{st + .3})"]
    elif t == 'number':
        v = float(l.get('value', 0)); dec = 0 if v == int(v) else (1 if abs(v * 10 - round(v * 10)) < 1e-9 else 2)
        txt = f"{l.get('prefix', '')}{v:,.{dec}f}{l.get('suffix', '')}"
        h = (f'<div class="abs circ green" id="c{i}" style="width:900px;height:900px;left:90px;top:520px"></div>'
             f'<div class="abs" id="a{i}" style="left:0;right:0;top:300px;text-align:center;font:500 44px Inter">{sm}</div>'
             f'<div class="abs" id="n{i}" style="left:0;right:0;top:820px;text-align:center;font:900 {fit(txt, 240, 800, .62)}px Inter;letter-spacing:-.05em;color:#fff">{E(txt)}</div>'
             f'<div class="abs" id="b{i}" style="left:60px;right:60px;top:1500px;text-align:center;font:700 {fit(bg, 70)}px Inter;letter-spacing:-.03em">{bg}</div>')
        a += [f"tl.from('#c{i}',{{scale:0,duration:.6,ease:E}},{st})", f"tl.from('#a{i},#b{i}',{{y:30,opacity:0,duration:.4,ease:E,stagger:.15}},{st + .1})",
              f"(()=>{{const o={{v:0}},el=document.querySelector('#n{i}');tl.to(o,{{v:{v},duration:{min(1.0, d - .2):.2f},ease:'power2.out',onUpdate:()=>{{el.textContent='{E(l.get('prefix', ''))}'+o.v.toLocaleString('en-IN',{{minimumFractionDigits:{dec},maximumFractionDigits:{dec}}})+'{E(l.get('suffix', ''))}'}}}},{st})}})()"]
    elif t == 'dark':
        cls = 'dark'
        h = (f'<div class="abs badge" id="l{i}" style="left:50%;transform:translateX(-50%);top:300px">{lab or "STERLING"}</div>'
             f'<div class="abs" id="a{i}" style="left:0;right:0;top:720px;text-align:center;font:400 58px Inter">{sm}</div>'
             f'<div class="abs" id="b{i}" style="left:40px;right:40px;top:790px;text-align:center;font:600 {fit(bg, 128)}px Inter;letter-spacing:-.04em">{bg}</div>'
             + I('max-width:760px;max-height:640px;left:160px;top:1180px;filter:brightness(1.3)', ''))
        a += [f"tl.from('#l{i}',{{opacity:0,duration:.3}},{st + .02})", f"tl.from('#a{i}',{{opacity:0,y:30,duration:.4,ease:E}},{st + .06})",
              f"tl.from('#b{i}',{{opacity:0,y:60,scale:.9,duration:.5,ease:E}},{st + .18})",
              f"tl.fromTo('#i{i}',{{y:300,rotation:-12,opacity:0}},{{y:0,rotation:3,opacity:1,duration:.8,ease:E}},{st + .1})" if img else '']
    elif t == 'marquee':
        cls = 'dark'; n = len(wd) * 230
        h = ('<div class="abs" style="right:110px;top:300px;width:60px;height:100px;border-radius:30px;background:#fff"></div>'
             f'<div class="abs giant" id="w{i}" style="top:1050px;left:0;color:#d8d8d8;font-weight:500">{M(wd, 3)}</div>'
             f'<div class="abs giant" id="v{i}" style="top:1400px;left:0;color:#d8d8d8;font-weight:500">{M(wd, 3)}</div>'
             + I('max-width:1300px;max-height:1000px;left:150px;top:560px;filter:brightness(1.15)', '')
             + (f'<div class="abs" id="a{i}" style="left:70px;top:420px;font:500 54px Inter">{sm}</div>' if sm else ''))
        a += [f"tl.fromTo('#w{i}',{{x:0}},{{x:-{n},duration:{d},ease:'none'}},{st})", f"tl.fromTo('#v{i}',{{x:-{n}}},{{x:0,duration:{d},ease:'none'}},{st})",
              f"tl.fromTo('#i{i}',{{x:600,scale:.8}},{{x:-150,scale:1,duration:{d},ease:P}},{st})" if img else '', f"tl.from('#a{i}',{{opacity:0,y:20,duration:.35}},{st + .1})" if sm else '']
    else:  # end
        cls = 'dark'; n = len(wd) * 230
        h = ('<div class="abs" style="right:110px;top:300px;width:60px;height:100px;border-radius:30px;background:#fff"></div>' + I('max-height:1250px;max-width:900px;left:-300px;top:560px', '')
             + f'<div class="abs" id="a{i}" style="left:500px;top:640px;font:400 50px Inter">{sm}</div>'
             f'<div class="abs" id="b{i}" style="left:496px;top:700px;font:500 {fit(bg, 140, 540)}px Inter;letter-spacing:-.05em;color:#8a8a8a;white-space:nowrap">{bg}</div>'
             f'<div class="abs giant" id="w{i}" style="top:1180px;left:0;color:#eee;font-weight:500">{M(wd, 3)}</div>'
             f'<div class="abs giant" id="v{i}" style="top:1530px;left:0;color:#eee;font-weight:500">{M(wd, 3)}</div>')
        a += [f"tl.fromTo('#i{i}',{{x:-300,opacity:0}},{{x:0,opacity:1,duration:.7,ease:E}},{st})" if img else '', f"tl.from('#a{i}',{{opacity:0,y:20,duration:.35,ease:E}},{st + .15})",
              f"tl.from('#b{i}',{{opacity:0,y:50,duration:.5,ease:E}},{st + .25})", f"tl.fromTo('#w{i}',{{x:0}},{{x:-{n},duration:{d},ease:'none'}},{st})",
              f"tl.fromTo('#v{i}',{{x:-{n}}},{{x:0,duration:{d},ease:'none'}},{st})"]
    return f'<div class="sc {cls} clip" id="s{i}" data-start="{st}" data-duration="{d}">{HDR}{h}</div>', ';'.join(x for x in a if x) + ';'

def audio(T, cuts, out, seed=7):
    """Dark, serious bed like the reference: deep 808 sub pulses (~129 bpm, B minor), low drone, faint ticks, sub boom on each cut."""
    sr = 44100; n = int(sr * T); s = np.zeros(n); r = np.random.default_rng(seed)
    def add(at, x, g=1):
        a0 = int(at * sr); e = min(n, a0 + len(x))
        if 0 <= a0 < n: s[a0:e] += x[:e - a0] * g
    t = lambda d_: np.arange(int(d_ * sr)) / sr; b = 60 / 129
    roots = [[61.7, 61.7, 58.3, 55.0], [61.7, 55.0, 58.3, 61.7]][seed % 2]  # B1, A#1, A1
    def sub(f, d_):
        x = t(d_); return np.tanh(1.6 * np.sin(2 * np.pi * (f + 40 * np.exp(-x * 25)) * x)) * np.exp(-x * 2.2)
    for k in range(int(T / b) + 1):
        f = roots[(k // 8) % 4]
        if k % 4 in (0, 3) or (k % 8 == 6): add(k * b, sub(f, b * 1.8), .55)
        x = t(.03); add(k * b + b / 2, np.diff(np.r_[0, r.standard_normal(len(x))]) * np.exp(-x * 90), .025)
    x = np.arange(n) / sr  # low drone pad (B + F#), slow swell
    s += (np.sin(2 * np.pi * 123.5 * x) + .6 * np.sin(2 * np.pi * 185 * x) + .4 * np.sin(2 * np.pi * 61.7 * x)) * (.05 + .03 * np.sin(2 * np.pi * x / 7))
    for c in cuts[1:]:
        x = t(1.2); add(c, np.sin(2 * np.pi * (38 + 60 * np.exp(-x * 18)) * x) * np.exp(-x * 3), .5)
        x = t(.5); add(c - .35, np.convolve(r.standard_normal(len(x)), np.ones(40) / 40, 'same') * (x / .5) ** 2, .25)
    s = np.convolve(s, np.ones(3) / 3, 'same'); s = s / max(1e-6, np.max(np.abs(s))) * .9
    with wave.open(out, 'w') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((s * 32767).astype(np.int16).tobytes())

def build(spec, out_mp4, wd=None):
    wd = wd or tempfile.mkdtemp(); os.makedirs(f'{wd}/a', exist_ok=True); L = spec['lines']; vf = []
    here = os.path.dirname(os.path.abspath(__file__)); cb = os.environ.get('CB_PY')
    if cb and os.path.exists(f'{here}/ref_voice.ogg'):  # the Sterling narrator voice (cloned from the user's reference clip)
        jobs = [[l['say'], f'{wd}/a/cb{i}.wav'] for i, l in enumerate(L) if l.get('say') and not os.path.exists(f'{wd}/a/cb{i}.wav')]
        json.dump(jobs, open(f'{wd}/a/jobs.json', 'w'))
        r = subprocess.run(f'"{cb}" "{here}/voice_cb.py" "{wd}/a/jobs.json"', shell=True, capture_output=True, text=True); print(r.stdout[-1500:], r.stderr[-800:])
    for i, l in enumerate(L):
        p = f'{wd}/a/v{i}.wav'; c = f'{wd}/a/cb{i}.wav'
        if l.get('say') and os.path.exists(c):
            sh(f'ffmpeg -y -i "{c}" -af "silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse,atempo=0.93" -ar 44100 -ac 1 "{p}"')
            from reel import dur; l['vd'] = dur(p)
        else: l['vd'] = tts(l['say'], p, speed=1.25) if l.get('say') else 0
        l['dur'] = round(max(l.get('min', 1.15), l['vd'] + 0.15), 3); vf.append(p)
    L[-1]['dur'] = round(L[-1]['dur'] + 0.5, 3)
    T = round(sum(l['dur'] for l in L), 3); cuts = np.cumsum([0] + [l['dur'] for l in L])[:-1].tolist()
    ins = ''.join(f'-i "{v}" ' for v, l in zip(vf, L) if l['vd']); fl, k = [], 0
    for i, l in enumerate(L):
        if l['vd']: ms = int(cuts[i] * 1000) + 40; fl.append(f'[{k}]adelay={ms}|{ms}[a{k}]'); k += 1
    sh(f'ffmpeg -y {ins} -filter_complex "{";".join(fl)};{"".join(f"[a{j}]" for j in range(k))}amix=inputs={k}:normalize=0[o]" -map "[o]" -t {T} -ar 44100 "{wd}/a/voice.wav"')
    audio(T, cuts, f'{wd}/a/music.wav', spec.get('seed', 7))
    sh(f'ffmpeg -y -i "{wd}/a/voice.wav" -i "{wd}/a/music.wav" -filter_complex '
       f'"[0]asplit[v1][v2];[1]volume=0.5[m];[m][v1]sidechaincompress=threshold=0.04:ratio=4:attack=20:release=300[d];[d][v2]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5[o]" '
       f'-map "[o]" -t {T} -ar 44100 "{wd}/mix.wav"')
    S, A = [], []
    for i, l in enumerate(L):
        img = f'a/k{i}.png' if l.get('img') and cutout(l['img'], f'{wd}/a/k{i}.png') else None
        h, j = scene(i, l, round(cuts[i], 3), l['dur'], img); S.append(h); A.append(j)
    doc = f"""<!doctype html><html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800;900&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script><style>{CSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{T}" data-width="1080" data-height="1920">
<audio src="mix.wav" data-start="0" data-duration="{T}" data-volume="1"></audio>{''.join(S)}</div>
<script>const tl=gsap.timeline({{paused:true}});const E='expo.out',P='power3.out';{''.join(A)}window.__timelines["main"]=tl;tl.seek(0);</script></body></html>"""
    open(f'{wd}/index.html', 'w').write(doc); json.dump({"name": "reel"}, open(f'{wd}/meta.json', 'w'))
    if not os.path.exists(f'{wd}/hyperframes.json'): json.dump({}, open(f'{wd}/hyperframes.json', 'w'))
    hf = os.environ.get('HF_BIN', 'npx --yes hyperframes@0.9.106')
    r = subprocess.run(f'{hf} render --output "{os.path.abspath(out_mp4)}"', shell=True, cwd=wd, capture_output=True, text=True)
    if r.returncode or not os.path.exists(out_mp4): raise RuntimeError('render failed:\n' + (r.stdout + r.stderr)[-3000:])
    return out_mp4, T

if __name__ == '__main__':
    print(build(json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None))

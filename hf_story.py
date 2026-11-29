"""Sterling 'story' reel (HyperFrames). Style blend of the 3 reference reels:
 - title : black intertitle sentence, words fade up one by one          (a1tkid)
 - word  : footage + one giant centred word                              (a1tkid)
 - chip  : dark UI chat bubble / pill with purple glow, slides in        (mikedesign)
 - stat  : big number counting up inside glowing rings                   (mikedesign)
 - echo  : footage frame repeated as a B&W grid, centre tile glows       (sayantan_visuals)
spec = {"seed":1,"lines":[{"type":..,"say":..,"text":..,"media":..,"ss":..,"sub":..,"value":..}]}
"""
import os, sys, json, subprocess, tempfile, html
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reel import music, sh
from reel2 import tts
import wave
from hf_build import fetch

W, H = 1080, 1920
CSS = """*{margin:0;padding:0;box-sizing:border-box}html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
#root{position:relative;width:1080px;height:1920px;font-family:'Inter',sans-serif;color:#fff}
.scene{position:absolute;inset:0;overflow:hidden;background:#000}
.scene video,.scene img.bgm{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.dim{position:absolute;inset:0;background:rgba(0,0,0,.35)}
.ctr{position:absolute;left:70px;right:70px;top:50%;transform:translateY(-50%);text-align:center}
.title{font-weight:500;font-size:64px;line-height:1.22;letter-spacing:-.02em}
.title span{display:inline-block;opacity:0;margin:0 .14em}
.giant{font-weight:800;letter-spacing:-.05em;line-height:.95;text-shadow:0 10px 60px rgba(0,0,0,.5)}
.sub{margin-top:28px;font-weight:500;font-size:44px;color:rgba(255,255,255,.85)}
.bub{display:inline-block;max-width:860px;padding:44px 56px;border-radius:56px;text-align:left;font-weight:500;font-size:58px;line-height:1.25;
 background:linear-gradient(135deg,#8B3DFF,#5B21D6);border:3px solid rgba(255,255,255,.28);box-shadow:0 0 120px rgba(139,61,255,.55)}
.pill{display:inline-flex;gap:18px;align-items:center;margin-top:40px;padding:26px 40px;border-radius:60px;background:#1d1d24;border:2px solid #34343f;font-weight:600;font-size:40px;color:#e9e9f2}
.ring{position:absolute;left:50%;top:50%;border:2px solid rgba(160,110,255,.45);border-radius:50%;transform:translate(-50%,-50%)}
.num{font-weight:800;font-size:220px;letter-spacing:-.05em;background:linear-gradient(180deg,#fff,#C9B3FF);-webkit-background-clip:text;color:transparent;filter:drop-shadow(0 0 40px rgba(139,61,255,.6))}
.grid{position:absolute;inset:0;display:grid;grid-template-columns:repeat(3,1fr);grid-template-rows:repeat(5,1fr);gap:14px;padding:14px}
.grid div{background-size:cover;background-position:center;filter:grayscale(1) contrast(1.15) brightness(.55);border-radius:18px}
.grid .hot{filter:none;box-shadow:0 0 90px 10px rgba(255,214,120,.65)}
.tag{position:absolute;bottom:110px;left:0;right:0;text-align:center;font:600 28px 'Inter';letter-spacing:.22em;color:rgba(255,255,255,.55)}"""

def sfx(T, L, cuts, out):
    sr = 44100; n = int(sr * T); sig = np.zeros(n); rng = np.random.default_rng(5)
    def add(at, x):
        s0 = int(max(0, at) * sr); e = min(n, s0 + len(x))
        if s0 < n: sig[s0:e] += x[:e - s0]
    def tt(sec): return np.arange(int(sec * sr)) / sr
    for i, l in enumerate(L):
        c, t = cuts[i], l.get('type', 'word')
        if i:  # whoosh into every cut
            x = tt(.35); add(c - .16, np.convolve(rng.standard_normal(len(x)), np.ones(10) / 10, 'same') * np.exp(-((x - .16) / .08) ** 2) * .28)
        if t == 'word':  # low thump under the giant word
            x = tt(.5); add(c + .02, np.sin(2 * np.pi * 70 * np.exp(-x * 4) * x * 3) * np.exp(-x * 9) * .5)
        if t == 'chip':  # bubble pop + notification ding
            x = tt(.12); add(c + .05, np.sin(2 * np.pi * 900 * x * (1 - x * 3)) * np.exp(-x * 40) * .35)
            x = tt(.6); add(c + .5, (np.sin(2 * np.pi * 1319 * x) + .6 * np.sin(2 * np.pi * 1760 * x)) * np.exp(-x * 7) * .16)
        if t == 'stat':  # ticks while counting, then impact
            for k in range(14): x = tt(.03); add(c + k * .09, rng.standard_normal(len(x)) * np.exp(-x * 200) * .18)
            x = tt(.9); add(c + 1.3, np.sin(2 * np.pi * 50 * np.exp(-x * 3) * x * 3) * np.exp(-x * 4) * .7)
        if t == 'echo':  # shimmer swell
            x = tt(1.2); add(c, np.sin(2 * np.pi * 2093 * x) * np.sin(np.pi * x / 1.2) * .06 + rng.standard_normal(len(x)) * np.sin(np.pi * x / 1.2) * .03)
        if t == 'title' and i == len(L) - 1:  # riser into the outro
            x = tt(1.0); add(c - 1.0, rng.standard_normal(len(x)) * (x / 1.0) ** 2 * .12)
    with wave.open(out, 'w') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(sig, -1, 1) * 32767).astype(np.int16).tobytes())

def build(spec, out_mp4, wd=None):
    wd = wd or tempfile.mkdtemp(); os.makedirs(f'{wd}/a', exist_ok=True); L = spec['lines']; vf = []
    for i, l in enumerate(L):
        p = f'{wd}/a/v{i}.wav'; l['vd'] = tts(l['say'], p) if l.get('say') else 0
        l['dur'] = round(max(l.get('min', 1.0), l['vd'] + 0.15), 3); vf.append(p)
    T = round(sum(l['dur'] for l in L) + 0.6, 3); cuts = np.cumsum([0] + [l['dur'] for l in L])[:-1].tolist()
    L[-1]['dur'] += 0.6
    ins = ''.join(f'-i "{v}" ' for v, l in zip(vf, L) if l['vd']); fl, k = [], 0
    for i, l in enumerate(L):
        if l['vd']: ms = int(cuts[i] * 1000); fl.append(f'[{k}]adelay={ms}|{ms}[a{k}]'); k += 1
    sh(f'ffmpeg -y {ins} -filter_complex "{";".join(fl)};{"".join(f"[a{j}]" for j in range(k))}amix=inputs={k}:normalize=0[o]" -map "[o]" -t {T} -ar 44100 "{wd}/a/voice.wav"')
    music(T + .5, f'{wd}/a/music.wav', seed=spec.get('seed', 7)); sfx(T, L, cuts, f'{wd}/a/sfx.wav')
    sh(f'ffmpeg -y -i "{wd}/a/voice.wav" -i "{wd}/a/music.wav" -i "{wd}/a/sfx.wav" -filter_complex '
       f'"[0]asplit[v1][v2];[1]volume=0.55[m];[m][v1]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[d];[d][v2][2]amix=inputs=3:normalize=0,loudnorm=I=-14:TP=-1.5[o]" '
       f'-map "[o]" -t {T} -ar 44100 "{wd}/mix.wav"')
    S, A = [], []
    for i, l in enumerate(L):
        st, d, t = round(cuts[i], 3), l['dur'], l.get('type', 'word'); e = html.escape; inner = ''
        if l.get('media'):
            raw = f'{wd}/a/src{i}'; fetch(l['media'], raw)
            is_img = open(raw, 'rb').read(4)[:3] in (b'\xff\xd8\xff', b'\x89PN', b'RIF')
            if is_img:  # still photo -> slow push-in clip
                n = int((d + 0.3) * 30)
                sh(f'ffmpeg -y -loop 1 -i "{raw}" -t {d + 0.3} -an -vf "scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},zoompan=z=\'1+0.08*on/{n}\':x=\'iw/2-(iw/zoom/2)\':y=\'ih/2-(ih/zoom/2)\':d=1:s={W}x{H}:fps=30" -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p "{wd}/a/c{i}.mp4"')
            else:
                sh(f'ffmpeg -y -ss {l.get("ss", 0.5)} -i "{raw}" -t {d + 0.3} -an -vf "scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30" -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p "{wd}/a/c{i}.mp4"')
            sh(f'ffmpeg -y -ss 0.4 -i "{wd}/a/c{i}.mp4" -frames:v 1 -vf scale=360:640 "{wd}/a/f{i}.jpg"')
        if t == 'title':
            words = ''.join(f'<span class="w{i}">{e(w)}</span>' for w in l['text'].split())
            inner = f'<div class="ctr title">{words}</div>'
            A.append(f'tl.set(".w{i}",{{y:18}},0);tl.to(".w{i}",{{opacity:1,y:0,duration:.35,stagger:.07,ease:"power2.out"}},{st + .05});tl.fromTo("#sc{i} .title",{{scale:1}},{{scale:1.06,duration:{d},ease:"none"}},{st});')
        elif t == 'word':
            fs = 230 if len(l['text']) <= 6 else 180 if len(l['text']) <= 9 else 140 if len(l['text']) <= 13 else 110
            inner = (f'<video id="vv{i}" src="a/c{i}.mp4" muted playsinline data-start="{st}" data-duration="{d}"></video><div class="dim"></div>'
                     f'<div class="ctr"><div class="giant" id="g{i}" style="font-size:{fs}px">{e(l["text"])}</div>'
                     + (f'<div class="sub" id="u{i}">{e(l["sub"])}</div>' if l.get('sub') else '') + '</div>')
            A.append(f'tl.fromTo("#g{i}",{{opacity:0,scale:1.12,filter:"blur(10px)"}},{{opacity:1,scale:1,filter:"blur(0px)",duration:.35,ease:"power3.out"}},{st});')
            if l.get('sub'): A.append(f'tl.fromTo("#u{i}",{{opacity:0,y:20}},{{opacity:1,y:0,duration:.3}},{st + .2});')
            A.append(f'tl.fromTo("#vv{i}",{{scale:1.02}},{{scale:1.14,duration:{d},ease:"none"}},{st});tl.to("#g{i}",{{y:-30,letterSpacing:"-0.03em",duration:{d},ease:"none"}},{st + .35});')
        elif t == 'cap':
            sm, bg = (l['text'].split('|') + [''])[:2]
            fs = 150 if len(bg) <= 8 else 118 if len(bg) <= 12 else 92
            inner = (f'<video id="vv{i}" src="a/c{i}.mp4" muted playsinline data-start="{st}" data-duration="{d}"></video><div class="dim"></div>'
                     f'<div class="ctr">' + (f'<div class="sub" id="u{i}" style="margin:0 0 6px;font-size:58px;color:#fff">{e(sm)}</div>' if sm else '') +
                     f'<div class="giant" id="g{i}" style="font-size:{fs}px;font-weight:800">{e(bg)}</div></div>')
            if sm: A.append(f'tl.fromTo("#u{i}",{{opacity:0,y:24}},{{opacity:1,y:0,duration:.22,ease:"power3.out"}},{st});')
            A.append(f'tl.fromTo("#g{i}",{{opacity:0,y:40,scale:.94,filter:"blur(6px)"}},{{opacity:1,y:0,scale:1,filter:"blur(0px)",duration:.28,ease:"power4.out"}},{st + .08});'
                     f'tl.fromTo("#vv{i}",{{scale:1.12,x:-20}},{{scale:1.02,x:20,duration:{d},ease:"none"}},{st});')
        elif t == 'chip':
            inner = (f'<div class="ctr"><div class="bub" id="bb{i}">{e(l["text"])}</div><br>'
                     + (f'<div class="pill" id="pl{i}">{e(l["sub"])}</div>' if l.get('sub') else '') + '</div>')
            A.append(f'tl.fromTo("#bb{i}",{{opacity:0,y:120,scale:.85}},{{opacity:1,y:0,scale:1,duration:.5,ease:"back.out(1.6)"}},{st});')
            if l.get('sub'): A.append(f'tl.fromTo("#pl{i}",{{opacity:0,x:-220}},{{opacity:1,x:0,duration:.45,ease:"power3.out"}},{st + .45});')
            A.append(f'tl.to("#bb{i}",{{y:-18,duration:{max(.5, d - .5)},ease:"sine.inOut"}},{st + .5});')
        elif t == 'stat':
            rings = ''.join(f'<div class="ring r{i}" style="width:{s}px;height:{s}px"></div>' for s in (520, 760, 1000, 1240))
            inner = (f'{rings}<div class="ctr"><div class="num" id="n{i}">0</div><div class="sub">{e(l.get("sub", ""))}</div></div>')
            v = float(l['value']); pre, suf = l.get('prefix', ''), l.get('suffix', '')
            A.append(f'(function(){{const o={{v:0}};tl.to(o,{{v:{v},duration:{min(1.4, d * .6)},ease:"power2.out",onUpdate:()=>{{document.getElementById("n{i}").textContent="{pre}"+Math.round(o.v).toLocaleString("en-IN")+"{suf}"}}}},{st});}})();'
                     f'tl.fromTo(".r{i}",{{scale:.6,opacity:0}},{{scale:1,opacity:1,duration:.9,stagger:.1,ease:"power2.out"}},{st});')
        elif t == 'echo':
            tiles = ''.join(f'<div class="{"hot" if j == 7 else ""} t{i}" style="background-image:url(a/f{i}.jpg)"></div>' for j in range(15))
            inner = f'<div class="grid">{tiles}</div><div class="ctr"><div class="giant" id="g{i}" style="font-size:120px">{e(l.get("text", ""))}</div></div>'
            A.append(f'tl.fromTo(".t{i}",{{opacity:0,scale:.8}},{{opacity:1,scale:1,duration:.4,stagger:{{each:.04,from:"center"}}}},{st});'
                     f'tl.fromTo("#g{i}",{{opacity:0}},{{opacity:1,duration:.3}},{st + .5});')
        S.append(f'<div class="scene clip" id="sc{i}" data-start="{st}" data-duration="{d}">{inner}</div>')
    doc = f"""<!doctype html><html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;600;800&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script><style>{CSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{T}" data-width="1080" data-height="1920">
<audio src="mix.wav" data-start="0" data-duration="{T}" data-volume="1"></audio>{''.join(S)}
<div class="tag clip" data-start="0" data-duration="{T}">STERLING NEWS</div></div>
<script>const tl=gsap.timeline({{paused:true}});{''.join(A)}window.__timelines["main"]=tl;tl.seek(0);</script></body></html>"""
    open(f'{wd}/index.html', 'w').write(doc); json.dump({"name": "reel"}, open(f'{wd}/meta.json', 'w'))
    if not os.path.exists(f'{wd}/hyperframes.json'): json.dump({}, open(f'{wd}/hyperframes.json', 'w'))
    hf = os.environ.get('HF_BIN', 'npx --yes hyperframes@0.9.106')
    r = subprocess.run(f'{hf} render --output "{os.path.abspath(out_mp4)}"', shell=True, cwd=wd, capture_output=True, text=True)
    if r.returncode or not os.path.exists(out_mp4): raise RuntimeError('render failed:\n' + (r.stdout + r.stderr)[-3000:])
    return out_mp4, T

if __name__ == '__main__':
    print(build(json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None))

"""Sterling 'Cinematic documentary' reel (HyperFrames).
Letterbox, film grain, teal-orange grade, slow push-ins, dissolves, one massive serif word per shot,
tracked small-caps captions, chapter cards, serif numbers, deep narrator, dark cinematic score.
spec = {"seed":1,"lines":[{"type":"chapter|shot|figure|quote|end","say":..,"text":..,"sub":..,"media":..,"ss":..,"value":..,"prefix":..,"suffix":..}]}
"""
import os, sys, json, subprocess, tempfile, html, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reel import sh
from hf_build import fetch
from gtts import gTTS

W, H, X = 1080, 1920, 0.0   # X = dissolve overlap (s)

def narrate(text, out):
    raw = out + '.mp3'
    for tld in ('co.uk', 'com', 'co.in'):
        try: gTTS(text, lang='en', tld=tld).save(raw); break
        except Exception: continue
    # deeper documentary voice: pitch down ~12%, keep pace natural, warm EQ, trim silence
    sh(f'ffmpeg -y -i "{raw}" -af "asetrate=24000*0.88,aresample=44100,atempo=1.34,bass=g=4:f=140,equalizer=f=3000:t=q:w=1:g=2,'
       f'silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse" -ac 1 "{out}"')
    with wave.open(out) as w: return w.getnframes() / w.getframerate()

def score(T, cuts, L, out, seed=3):
    """Original dark cinematic bed: low drone + slow strings swell + sub booms on chapters/figures + soft risers."""
    sr = 44100; t = np.arange(int(sr * T)) / sr; rng = np.random.default_rng(seed); s = np.zeros_like(t)
    roots = [55.0, 49.0, 43.65, 51.91]
    for k, f in enumerate(roots * 10):
        a, b = k * 6.0, (k + 1) * 6.0 + 2
        if a > T: break
        m = (t >= a) & (t < b); tt = t[m] - a; env = np.minimum(1, tt / 2.5) * np.minimum(1, (b - a - tt) / 2.5)
        for h, g in ((1, .16), (2, .07), (3, .04), (1.5, .05)):
            for dt in (-.4, .4): s[m] += env * g * np.sin(2 * np.pi * (f * h + dt) * tt)
    s *= 0.6 + 0.4 * np.sin(2 * np.pi * t / 12) ** 2
    for i, l in enumerate(L):
        c = cuts[i]
        if l.get('type') in ('chapter', 'figure', 'end'):
            x = np.arange(int(sr * 2.2)) / sr; st = int(c * sr); e = min(len(s), st + len(x))
            s[st:e] += (np.sin(2 * np.pi * 38 * np.exp(-x * .6) * x * 2) * np.exp(-x * 1.8) * .9)[:e - st]
        if False:
            x = np.arange(int(sr * .9)) / sr; st = int(max(0, c - .45) * sr); e = min(len(s), st + len(x))
            s[st:e] += (np.convolve(rng.standard_normal(len(x)), np.ones(40) / 40, 'same') * np.sin(np.pi * x / .9) * .18)[:e - st]
    s *= np.minimum(1, t / 2) * np.minimum(1, (T - t) / 2.5); s = np.tanh(s * 1.3) * .7
    with wave.open(out, 'w') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((s * 32767).astype(np.int16).tobytes())

CSS = """*{margin:0;padding:0;box-sizing:border-box}html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
#root{position:relative;width:1080px;height:1920px;color:#f5efe4;font-family:'Inter',sans-serif}
.scene{position:absolute;inset:0;overflow:hidden;background:#07080a}
.scene video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;filter:contrast(1.14) saturate(.92) brightness(.96)}
.grade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.6) 0%,rgba(0,0,0,0) 20%,rgba(0,0,0,0) 34%,rgba(0,0,0,.55) 52%,rgba(0,0,0,.9) 100%)}
.vig{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 45%,rgba(0,0,0,0) 55%,rgba(0,0,0,.55) 100%)}
#grain{position:absolute;inset:-200px;z-index:60;opacity:.09;pointer-events:none;
 background-image:url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='300' height='300'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3' stitchTiles='stitch'/></filter><rect width='300' height='300' filter='url(%23n)'/></svg>")}
.lt{position:absolute;left:76px;right:76px;bottom:560px}
.kick{margin-bottom:18px;text-shadow:0 2px 10px rgba(0,0,0,.8);font-weight:600;font-size:28px;letter-spacing:.32em;text-transform:uppercase;color:#e3c48a;display:flex;align-items:center;gap:20px}
.kick i{display:inline-block;height:2px;width:0;background:#e3c48a}
.serif{font-family:'Playfair Display',serif;font-weight:700;letter-spacing:-.025em;line-height:.95}
.mask{overflow:hidden;padding-bottom:12px}
.mask>div{transform:translateY(105%)}
.ctr{position:absolute;left:76px;right:76px;top:50%;transform:translateY(-55%);text-align:center}
.chap{font-weight:600;font-size:26px;letter-spacing:.55em;color:#e3c48a;margin-bottom:30px}
.quote{font-family:'Playfair Display',serif;font-style:italic;font-weight:500;font-size:92px;line-height:1.1}
.cap{position:absolute;left:90px;right:90px;bottom:300px;text-align:center;font-weight:500;font-size:40px;line-height:1.3;color:#fff;text-shadow:0 2px 14px rgba(0,0,0,.9);z-index:55;opacity:0}
.cap b{color:#e3c48a;font-weight:600}
#prog{position:absolute;top:0;left:0;height:6px;width:0;background:#e3c48a;z-index:70}
.brand{position:absolute;top:120px;left:76px;z-index:70;font:600 24px 'Inter';letter-spacing:.5em;color:rgba(245,239,228,.85)}
.brand span{color:#e3c48a}"""

def build(spec, out_mp4, wd=None):
    wd = wd or tempfile.mkdtemp(); os.makedirs(f'{wd}/a', exist_ok=True); L = spec['lines']; vf = []
    for i, l in enumerate(L):
        p = f'{wd}/a/v{i}.wav'; l['vd'] = narrate(l['say'], p) if l.get('say') else 0
        l['dur'] = round(max(l.get('min', 1.6), l['vd'] + 0.22), 3); vf.append(p)
    cuts = np.cumsum([0] + [l['dur'] for l in L])[:-1].tolist(); T = round(sum(l['dur'] for l in L) + 1.0, 3)
    ins = ''.join(f'-i "{v}" ' for v, l in zip(vf, L) if l['vd']); fl, k = [], 0
    for i, l in enumerate(L):
        if l['vd']: ms = int((cuts[i] + 0.08) * 1000); fl.append(f'[{k}]adelay={ms}|{ms}[a{k}]'); k += 1
    sh(f'ffmpeg -y {ins} -filter_complex "{";".join(fl)};{"".join(f"[a{j}]" for j in range(k))}amix=inputs={k}:normalize=0,aecho=0.8:0.5:40:0.12[o]" -map "[o]" -t {T} -ar 44100 "{wd}/a/voice.wav"')
    score(T, cuts, L, f'{wd}/a/score.wav', spec.get('seed', 3))
    sh(f'ffmpeg -y -i "{wd}/a/voice.wav" -i "{wd}/a/score.wav" -filter_complex "[0]asplit[v1][v2];[1]volume=0.75[m];'
       f'[m][v1]sidechaincompress=threshold=0.025:ratio=6:attack=30:release=500[d];[d][v2]amix=inputs=2:normalize=0,loudnorm=I=-14:TP=-1.5[o]" -map "[o]" -t {T} -ar 44100 "{wd}/mix.wav"')
    S, A = [], []; e = html.escape
    for i, l in enumerate(L):
        st, d, t = round(cuts[i], 3), l['dur'], l.get('type', 'shot'); inner = ''; dd = d + (0.03 if i < len(L) - 1 else 1.0)
        if l.get('media'):
            raw = f'{wd}/a/src{i}'; fetch(l['media'], raw)
            sh(f'ffmpeg -y -ss {l.get("ss", 1)} -i "{raw}" -t {dd + .2} -an -vf "scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30" -c:v libx264 -preset veryfast -crf 19 -pix_fmt yuv420p "{wd}/a/c{i}.mp4"')
            inner += f'<video id="v{i}" src="a/c{i}.mp4" muted playsinline data-start="{st}" data-duration="{dd}"></video><div class="grade"></div><div class="vig"></div>'
            A.append(f'tl.fromTo("#v{i}",{{scale:1.06}},{{scale:1.0,duration:{dd},ease:"none"}},{st});')
        if t == 'chapter':
            inner += (f'<div class="ctr"><div class="chap" id="h{i}">{e(l.get("sub", "CHAPTER ONE"))}</div>'
                      f'<div class="mask"><div class="serif" id="t{i}" style="font-size:132px">{e(l["text"])}</div></div></div>')
            A.append(f'tl.fromTo("#h{i}",{{opacity:0}},{{opacity:1,duration:.5}},{st});tl.to("#t{i}",{{y:0,duration:.6,ease:"expo.out"}},{st + .1});')
        elif t in ('shot', 'end', 'figure'):
            if t == 'figure':
                v = float(l['value']); pre, suf = l.get('prefix', ''), l.get('suffix', '')
                fmt = 'Math.round(o.v)' if (not pre and not suf and 1000 <= v <= 2100) else 'Math.round(o.v).toLocaleString("en-IN")'
                big = f'<div class="serif" id="n{i}" style="font-size:250px;transform:none">{e(pre)}0{e(suf)}</div>'
                if fmt == 'Math.round(o.v)':
                    big = f'<div class="mask"><div class="serif" id="n{i}" style="font-size:250px">{int(v)}</div></div>'
                    A.append(f'tl.to("#n{i}",{{y:0,duration:.6,ease:"expo.out"}},{st + .05});')
                else: A.append(f'(function(){{const o={{v:0}};tl.to(o,{{v:{v},duration:{min(1.2, d * .5)},ease:"expo.out",onUpdate:()=>{{document.getElementById("n{i}").textContent="{pre}"+{fmt}+"{suf}"}}}},{st});}})();')
                fs = 250
            else:
                w = l['text']; fs = int(max(120, min(230, 930 / max(1, len(w)) / .5)))
                big = f'<div class="mask"><div class="serif" id="t{i}" style="font-size:{fs}px">{e(w)}</div></div>'
                A.append(f'tl.to("#t{i}",{{y:0,duration:.55,ease:"expo.out"}},{st + .05});')
            kick = f'<div class="kick" id="k{i}"><i id="r{i}"></i>{e(l.get("sub", ""))}</div>' if l.get('sub') else ''
            pos = 'ctr' if (t == 'end' or not l.get('media')) else 'lt'
            inner += f'<div class="{pos}">{kick if pos == "lt" else ""}{big}{kick if pos == "ctr" else ""}</div>'
            if kick: A.append(f'tl.fromTo("#k{i}",{{opacity:0}},{{opacity:1,duration:.35}},{st + .25});tl.to("#r{i}",{{width:70,duration:.45,ease:"power2.out"}},{st + .25});')
        elif t == 'quote':
            inner += f'<div class="ctr"><div class="mask"><div class="quote" id="q{i}">“{e(l["text"])}”</div></div></div>'
            A.append(f'tl.to("#q{i}",{{y:0,duration:.7,ease:"expo.out"}},{st + .05});')
        # burned-in captions (most viewers watch muted): 2 chunks max, key words gold
        if l.get('say') and t != 'end':
            words = l['say'].split(); n = 2 if len(words) > 9 else 1; per = (len(words) + n - 1) // n
            for j in range(n):
                chunk = ' '.join(words[j * per:(j + 1) * per])
                for kw in l.get('gold', []): chunk = chunk.replace(kw, f'<b>{kw}</b>')
                cs = st + .08 + j * (l['vd'] / n); ce = cs + l['vd'] / n
                S.append(f'<div class="cap clip" id="cp{i}_{j}" data-start="{cs:.3f}" data-duration="{max(.3, ce - cs):.3f}">{chunk}</div>')
                A.append(f'tl.set("#cp{i}_{j}",{{opacity:1}},{cs:.3f});tl.set("#cp{i}_{j}",{{opacity:0}},{ce:.3f});')
        S.append(f'<div class="scene clip" id="s{i}" data-start="{st}" data-duration="{dd}" style="z-index:{i + 1}">{inner}</div>')
    A.append(f'tl.to("#prog",{{width:1080,duration:{T},ease:"none"}},0);')
    doc = f"""<!doctype html><html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920">
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,700;1,500&family=Inter:wght@500;600&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script><style>{CSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{T}" data-width="1080" data-height="1920">
<audio src="mix.wav" data-start="0" data-duration="{T}" data-volume="1"></audio>{''.join(S)}
<div id="grain" class="clip" data-start="0" data-duration="{T}"></div><div id="prog" class="clip" data-start="0" data-duration="{T}"></div><div class="brand clip" data-start="0" data-duration="{T}">STERLING <span>·</span> DOCS</div></div>
<script>const tl=gsap.timeline({{paused:true}});{''.join(A)}tl.to("#grain",{{x:-180,y:-120,duration:{T},ease:"steps({int(T * 12)})"}},0);window.__timelines["main"]=tl;tl.seek(0);</script></body></html>"""
    open(f'{wd}/index.html', 'w').write(doc); json.dump({"name": "reel"}, open(f'{wd}/meta.json', 'w'))
    if not os.path.exists(f'{wd}/hyperframes.json'): json.dump({}, open(f'{wd}/hyperframes.json', 'w'))
    hf = os.environ.get('HF_BIN', 'npx --yes hyperframes@0.9.106')
    r = subprocess.run(f'{hf} render --output "{os.path.abspath(out_mp4)}"', shell=True, cwd=wd, capture_output=True, text=True)
    if r.returncode or not os.path.exists(out_mp4): raise RuntimeError('render failed:\n' + (r.stdout + r.stderr)[-3000:])
    return out_mp4, T

if __name__ == '__main__':
    print(build(json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None))

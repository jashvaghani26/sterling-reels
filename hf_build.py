"""Build a HyperFrames project (sei-style reel) from a spec, then `npx hyperframes render`.
Spec same as reel2: {"seed":1,"lines":[{"say","text":"small|BIG","media":"url|path|card:#hex","card_fg","ss"}]}
"""
import os, sys, json, shutil, subprocess, tempfile, urllib.request, html
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reel import music, sh, FFM
from reel2 import tts, sfx_hits

W, H = 1080, 1920
CSS = """*{margin:0;padding:0;box-sizing:border-box}html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
#root{position:relative;width:1080px;height:1920px;font-family:'Poppins',sans-serif}
.scene{position:absolute;inset:0;overflow:hidden}
.scene video,.scene img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.shade{position:absolute;inset:0;background:radial-gradient(ellipse at center,rgba(0,0,0,.45),rgba(0,0,0,.2) 70%)}
.cap{position:absolute;left:60px;right:60px;top:50%;transform:translateY(-50%);text-align:center;color:#fff}
.sm{font-weight:500;font-size:62px;letter-spacing:-.01em;line-height:1.1;text-shadow:0 4px 24px rgba(0,0,0,.6)}
.bg{font-weight:700;letter-spacing:-.035em;line-height:1;text-shadow:0 6px 30px rgba(0,0,0,.55)}
.card .sm,.card .bg{text-shadow:none}
.tag{position:absolute;bottom:120px;left:0;right:0;text-align:center;font:500 30px 'Poppins';color:rgba(255,255,255,.75);letter-spacing:.08em}"""

def fetch(src, dst):
    if os.path.exists(src): shutil.copy(src, dst)
    else: urllib.request.urlretrieve(src, dst)

def build(spec, out_mp4, workdir=None):
    wd = workdir or tempfile.mkdtemp(); os.makedirs(f'{wd}/a', exist_ok=True); L = spec['lines']
    vf = []
    for i, l in enumerate(L):
        p = f'{wd}/a/v{i}.wav'; l['vd'] = tts(l['say'], p) if l.get('say') else 0; l['dur'] = round(max(0.9, l['vd'] + 0.08), 3); vf.append(p)
    T = round(sum(l['dur'] for l in L), 3); cuts = np.cumsum([0] + [l['dur'] for l in L])[:-1].tolist()
    # audio mix (voice + original music + whoosh SFX)
    ins = ''.join(f'-i "{v}" ' for v, l in zip(vf, L) if l['vd']); fl, k = [], 0
    for i, l in enumerate(L):
        if l['vd']: ms = int(cuts[i] * 1000); fl.append(f'[{k}]adelay={ms}|{ms}[a{k}]'); k += 1
    sh(f'ffmpeg -y {ins} -filter_complex "{";".join(fl)};{"".join(f"[a{j}]" for j in range(k))}amix=inputs={k}:normalize=0[o]" -map "[o]" -t {T} -ar 44100 "{wd}/a/voice.wav"')
    music(T + .5, f'{wd}/a/music.wav', seed=spec.get('seed', 7)); sfx_hits(T, cuts, f'{wd}/a/sfx.wav')
    sh(f'ffmpeg -y -i "{wd}/a/voice.wav" -i "{wd}/a/music.wav" -i "{wd}/a/sfx.wav" -filter_complex '
       f'"[0]asplit[v1][v2];[1]volume=0.5[m];[m][v1]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[d];[d][v2][2]amix=inputs=3:normalize=0,loudnorm=I=-14:TP=-1.5[o]" '
       f'-map "[o]" -t {T} -ar 44100 "{wd}/mix.wav"')
    scenes, anims = [], []
    for i, l in enumerate(L):
        st, d = round(cuts[i], 3), l['dur']; media = l.get('media', 'card:#0E1A3A'); card = media.startswith('card:')
        txt = l.get('text') or ' '.join(l['say'].split()[-3:])
        small, big = (txt.split('|') + [''])[:2] if '|' in txt else (' '.join(txt.split()[:-1]), txt.split()[-1])
        fs = 150 if len(big) <= 8 else 120 if len(big) <= 12 else 96 if len(big) <= 16 else 80
        if card:
            bgc, fg = media[5:], l.get('card_fg', '#FFFFFF'); inner = ''; cls = 'scene card'; style = f'background:{bgc};color:{fg}'
        else:
            raw = f'{wd}/a/src{i}'; fetch(media, raw); ext = 'mp4'
            is_vid = any(x in media.lower() for x in ('.mp4', '.mov', '.webm', 'video'))
            if is_vid:  # pre-cut vertical, silent, exact length -> reliable playback
                sh(f'ffmpeg -y -ss {l.get("ss", 0.5)} -i "{raw}" -t {d + 0.3} -an -vf "scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30" -c:v libx264 -preset veryfast -crf 20 -pix_fmt yuv420p "{wd}/a/c{i}.mp4"')
                inner = f'<video src="a/c{i}.mp4" muted playsinline data-start="{st}" data-duration="{d}" data-media-start="0"></video>'
            else:
                sh(f'ffmpeg -y -i "{raw}" -vf "scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}" "{wd}/a/c{i}.jpg"')
                inner = f'<img id="im{i}" src="a/c{i}.jpg">'
                anims.append(f'tl.fromTo("#im{i}",{{scale:1}},{{scale:1.08,duration:{d},ease:"none"}},{st});')
            inner += '<div class="shade"></div>'; cls = 'scene'; style = 'color:#fff'
        cap = (f'<div class="sm" id="s{i}">{html.escape(small)}</div>' if small else '') + f'<div class="bg" id="b{i}" style="font-size:{fs}px">{html.escape(big)}</div>'
        scenes.append(f'<div class="{cls} clip" id="sc{i}" data-start="{st}" data-duration="{d}" style="{style}">{inner}<div class="cap" style="color:inherit">{cap}</div></div>')
        if small: anims.append(f'tl.fromTo("#s{i}",{{opacity:0,y:24}},{{opacity:1,y:0,duration:.22,ease:"power3.out"}},{st});')
        anims.append(f'tl.fromTo("#b{i}",{{opacity:0,y:40,scale:.94,filter:"blur(6px)"}},{{opacity:1,y:0,scale:1,filter:"blur(0px)",duration:.28,ease:"power4.out"}},{st + (0.08 if small else 0)});')
    doc = f"""<!doctype html><html lang="en" data-resolution="portrait"><head><meta charset="UTF-8"><meta name="viewport" content="width=1080, height=1920">
<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@500;700&display=swap" rel="stylesheet">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script><style>{CSS}</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{T}" data-width="1080" data-height="1920">
<audio src="mix.wav" data-start="0" data-duration="{T}" data-volume="1"></audio>
{''.join(scenes)}<div class="tag clip" data-start="0" data-duration="{T}">@STERLING.INSIGHTS</div></div>
<script>const tl=gsap.timeline({{paused:true}});{''.join(anims)}window.__timelines["main"]=tl;tl.seek(0);</script></body></html>"""
    open(f'{wd}/index.html', 'w').write(doc)
    json.dump({"name": "reel"}, open(f'{wd}/meta.json', 'w'))
    if not os.path.exists(f'{wd}/hyperframes.json'): json.dump({}, open(f'{wd}/hyperframes.json', 'w'))
    hf = os.environ.get('HF_BIN', 'npx --yes hyperframes@0.9.106')
    r = subprocess.run(f'{hf} render --output "{os.path.abspath(out_mp4)}"', shell=True, cwd=wd, capture_output=True, text=True)
    if r.returncode or not os.path.exists(out_mp4):
        raise RuntimeError('hyperframes render failed:\n' + (r.stdout + r.stderr)[-3000:])
    return out_mp4, T

if __name__ == '__main__':
    print(build(json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None))

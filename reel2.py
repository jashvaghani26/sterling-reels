"""Sterling 'sei-style' reel engine.
Fast b-roll cuts (video clips or photos), free voiceover, captions centred mid-frame
(small lead words + one big bold key word), occasional solid word-cards, music + SFX.
spec = {"seed":1, "lines":[{"say":"...", "text":"small words|BIG", "media":"url|card:#hex", "card_fg":"#hex"}]}
Each line is one cut. 'text' omitted -> uses last 3 words of 'say' with last word big.
"""
import os, sys, json, subprocess, tempfile, wave, math, urllib.request
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from gtts import gTTS
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from reel import F, music, sh, dur, FFM, W, H, FPS, ease

def tts(text, out, speed=1.22):
    raw = out + '.mp3'
    for tld in ('com', 'co.in', 'co.uk'):
        try: gTTS(text, lang='en', tld=tld).save(raw); break
        except Exception: continue
    sh(f'ffmpeg -y -i "{raw}" -af "atempo={speed},silenceremove=start_periods=1:start_threshold=-45dB,areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse" -ar 44100 -ac 1 "{out}"')
    return dur(out)

def hexrgb(h): h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def clip_frames(src, n, tmp, i, ss=0.5):
    """Return a generator of n PIL frames 1080x1920 from a video (cover-cropped) or a photo (slow push-in)."""
    if src.startswith('card:'):
        col = hexrgb(src[5:]); im = Image.new('RGB', (W, H), col)
        for _ in range(n): yield im
        return
    local = src if os.path.exists(src) else f'{tmp}/m{i}'
    try:
        if local != src: urllib.request.urlretrieve(src, local)
    except Exception:
        for _ in range(n): yield Image.new('RGB', (W, H), (12, 14, 20))
        return
    is_vid = any(x in src.lower() for x in ('.mp4', '.mov', '.webm', 'video'))
    if is_vid:
        cmd = [FFM, '-v', '0', '-ss', str(ss), '-i', local, '-vf', f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}',
               '-frames:v', str(n), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE); last = None; k = 0
        while k < n:
            b = p.stdout.read(W * H * 3)
            if len(b) < W * H * 3: break
            last = Image.frombytes('RGB', (W, H), b); k += 1; yield last
        p.kill()
        for _ in range(n - k): yield last or Image.new('RGB', (W, H))
    else:
        im = Image.open(local).convert('RGB')
        r = max(W * 1.15 / im.width, H * 1.15 / im.height); im = im.resize((int(im.width * r) + 1, int(im.height * r) + 1), Image.LANCZOS)
        for k in range(n):
            z = 1 + 0.08 * k / max(1, n); cw, ch = int(im.width / z), int(im.height / z)
            x, y = (im.width - cw) // 2, (im.height - ch) // 2
            yield im.crop((x, y, x + cw, y + ch)).resize((W, H), Image.BILINEAR)

def draw_text(im, small, big, lt, card, fg):
    d = ImageDraw.Draw(im); a = ease(lt / 0.18)
    fs, fb = F('Medium', 62), F('Bold', 150 if len(big) <= 8 else 118 if len(big) <= 12 else 92)
    col = fg if card else (255, 255, 255)
    # shrink big word until it fits
    while d.textlength(big, font=fb) > W - 120 and fb.size > 60: fb = F('Bold', fb.size - 8)
    hs = fs.size + 10 if small else 0; hb = fb.size; y0 = H // 2 - (hs + hb) // 2 + int(20 * (1 - a))
    layer = Image.new('RGBA', (W, H), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer); al = int(255 * a)
    def put(t, f, y):
        x = (W - d.textlength(t, font=f)) / 2
        if not card:
            ld.text((x, y), t, font=f, fill=(0, 0, 0, int(al * 0.55)), stroke_width=6, stroke_fill=(0, 0, 0, int(al * 0.35)))
        ld.text((x, y), t, font=f, fill=col + (al,))
    if small: put(small, fs, y0)
    put(big, fb, y0 + hs - 12)
    im.paste(layer, (0, 0), layer)

def sfx_hits(T, cuts, out):
    sr = 44100; sig = np.zeros(int(sr * T)); rng = np.random.default_rng(5)
    for c in cuts[1:]:
        L = int(.3 * sr); tt = np.arange(L) / sr; s = int(max(0, c - .12) * sr)
        x = np.convolve(rng.standard_normal(L), np.ones(8) / 8, 'same') * np.exp(-((tt - .12) / .07) ** 2) * .22
        sig[s:s + L] += x[:len(sig) - s]
    with wave.open(out, 'w') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(sig, -1, 1) * 32767).astype(np.int16).tobytes())

def build(spec, out_mp4):
    tmp = tempfile.mkdtemp(); L = spec['lines']; vf = []
    for i, l in enumerate(L):
        p = f'{tmp}/v{i}.wav'; l['vd'] = tts(l['say'], p) if l.get('say') else 0; l['dur'] = max(0.9, l['vd'] + 0.08); vf.append(p)
    T = sum(l['dur'] for l in L); cuts = np.cumsum([0] + [l['dur'] for l in L])[:-1].tolist()
    ins = ''.join(f'-i "{v}" ' for v, l in zip(vf, L) if l['vd']); fl, k = [], 0
    for i, l in enumerate(L):
        if l['vd']: ms = int(cuts[i] * 1000); fl.append(f'[{k}]adelay={ms}|{ms}[a{k}]'); k += 1
    sh(f'ffmpeg -y {ins} -filter_complex "{";".join(fl)};{"".join(f"[a{j}]" for j in range(k))}amix=inputs={k}:normalize=0[o]" -map "[o]" -t {T} -ar 44100 "{tmp}/voice.wav"')
    music(T + .5, f'{tmp}/music.wav', seed=spec.get('seed', 7)); sfx_hits(T, cuts, f'{tmp}/sfx.wav')
    sh(f'ffmpeg -y -i "{tmp}/voice.wav" -i "{tmp}/music.wav" -i "{tmp}/sfx.wav" -filter_complex '
       f'"[0]asplit[v1][v2];[1]volume=0.5[m];[m][v1]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[d];[d][v2][2]amix=inputs=3:normalize=0,loudnorm=I=-14:TP=-1.5[o]" '
       f'-map "[o]" -t {T} -c:a aac -b:a 192k "{tmp}/audio.m4a"')
    p = subprocess.Popen([FFM, '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', f'{tmp}/audio.m4a',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', '-c:a', 'copy', '-shortest', '-movflags', '+faststart', out_mp4],
                         stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    for i, l in enumerate(L):
        n = int(round(l['dur'] * FPS)); media = l.get('media', 'card:#0E1A3A'); card = media.startswith('card:')
        fg = hexrgb(l.get('card_fg', '#FFFFFF'))
        txt = l.get('text') or ' '.join(l['say'].split()[-3:])
        small, big = (txt.split('|') + [''])[:2] if '|' in txt else (' '.join(txt.split()[:-1]), txt.split()[-1])
        for k, fr in enumerate(clip_frames(media, n, tmp, i, l.get('ss', 0.5))):
            fr = fr.copy()
            if not card: fr = ImageEnhance.Brightness(fr).enhance(0.78)
            draw_text(fr, small.strip(), big.strip(), k / FPS, card, fg)
            p.stdin.write(fr.tobytes())
    p.stdin.close(); p.wait(); return out_mp4, T

if __name__ == '__main__':
    print(build(json.load(open(sys.argv[1])), sys.argv[2]))

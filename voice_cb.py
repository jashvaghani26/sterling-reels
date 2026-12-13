"""Sterling narrator voice (Chatterbox, MIT) cloned from ref_voice.wav. Usage: python voice_cb.py jobs.json
jobs.json = [["text", "out.wav"], ...]. Runs in its own venv (CB_PY) so torch never clashes with the render env."""
import sys, json, os
import torch, torchaudio as ta
from chatterbox.tts import ChatterboxTTS
torch.manual_seed(7)
src = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ref_voice.ogg'); ref = '/tmp/ref_voice.wav'
os.system(f'ffmpeg -loglevel error -y -i "{src}" -ar 24000 -ac 1 {ref}')
m = ChatterboxTTS.from_pretrained(device='cpu')
m.prepare_conditionals(ref, exaggeration=0.25)
for text, out in json.load(open(sys.argv[1])):
    try:
        w = m.generate(text, exaggeration=0.25, cfg_weight=0.35)
        ta.save(out, w, m.sr); print('ok', out, round(w.shape[-1] / m.sr, 2), flush=True)
    except Exception as ex:
        print('fail', out, ex, flush=True)

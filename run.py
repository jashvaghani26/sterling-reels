"""One-call executor helpers for the Composio workbench.
Load with:  exec(requests.get('https://raw.githubusercontent.com/jashvaghani26/sterling-reels/main/run.py').text)
  reel_submit(date, key, media)            -> spec id     (media = {line_index: licensed_url})
  reel_publish(date, key, spec_id)         -> dict | 'WAIT' (call again until dict)
  post_publish(date, key, photo_url=None)  -> dict
`slot_override` (a full slot dict) can replace the plan's slot for breaking news.
"""
import json, time, base64, os, requests, datetime, io, contextlib
if '_RCT0' not in globals(): _RCT0 = run_composio_tool
def run_composio_tool(slug, args):  # silence schema dumps to save tokens
    with contextlib.redirect_stdout(io.StringIO()): return _RCT0(slug, args)
OWNER, REPO = 'jashvaghani26', 'sterling-reels'
RAW = f'https://raw.githubusercontent.com/{OWNER}/{REPO}/main/'

def _gh_read(path):
    r, e = run_composio_tool('GITHUB_GET_REPOSITORY_CONTENT', {'owner': OWNER, 'repo': REPO, 'path': path})
    if e or not r: return None
    c = (r.get('data') or {}).get('content') or {}
    return base64.b64decode(c.get('content', '')).decode() if isinstance(c, dict) and c.get('content') else None

def _gh_write(files, msg):
    r, e = run_composio_tool('GITHUB_COMMIT_MULTIPLE_FILES', {'owner': OWNER, 'repo': REPO, 'branch': 'main', 'message': msg,
                             'upserts': [{'path': p, 'content': c} for p, c in files.items()]})
    if e: raise RuntimeError(f'github commit failed: {e}')

def get_slot(date, key, slot_override=None):
    if slot_override: return slot_override
    t = _gh_read(f'plans/{date}.json')
    if not t: raise RuntimeError('NO_PLAN')
    s = json.loads(t)['slots'].get(key)
    if not s: raise RuntimeError('NO_SLOT')
    return s

def _caption(s):
    tags = ' '.join(s.get('hashtags', []))
    return (s.get('caption', '').strip() + ('\n\n' + tags if tags else ''))[:2200]

def _log(entry):
    t = _gh_read('log.json') or '[]'
    try: L = json.loads(t)
    except Exception: L = []
    L.append(entry); _gh_write({'log.json': json.dumps(L[-200:], indent=1, ensure_ascii=False)}, f"log {entry.get('slot')}")

def _finish(media_id, s, date, key, kind):
    if s.get('first_comment'):
        try: run_composio_tool('INSTAGRAM_POST_IG_MEDIA_COMMENTS', {'ig_media_id': media_id, 'message': s['first_comment'][:290]})
        except Exception: pass
    r, e = run_composio_tool('INSTAGRAM_GET_IG_MEDIA', {'ig_media_id': media_id, 'fields': 'permalink'})
    pl = ((r or {}).get('data') or {}).get('permalink')
    _log({'date': date, 'slot': key, 'kind': kind, 'topic': s.get('topic'), 'media_id': media_id, 'permalink': pl})
    return {'kind': kind, 'topic': s.get('topic'), 'permalink': pl}

def _publish(creation_id):
    for k in range(3):
        r, e = run_composio_tool('INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH', {'ig_user_id': 'me', 'creation_id': creation_id, 'max_wait_seconds': 150})
        mid = ((r or {}).get('data') or {}).get('id')
        if mid: return mid
        time.sleep(20)
    raise RuntimeError(f'publish failed: {e}')

# ---------------- REELS ----------------
def reel_submit(date, key, media, slot_override=None):
    s = get_slot(date, key, slot_override); lines = []
    for i, l in enumerate(s['lines']):
        l = dict(l); url = media.get(i) or media.get(str(i)) or l.get('media')
        l.pop('visual_query', None); l.pop('asset', None)
        if s.get('engine') == 'edit':  # editorial engine: photos become B&W cut-outs; 'q:<query>' = auto public-domain search
            if url: l['img'] = url
            l.pop('img_query', None); lines.append(l); continue
        if l.get('type') in ('shot', 'figure', 'quote', 'chapter', 'end'):
            if url: l['media'] = url  # doc engine centres text on dark bg when no footage
        elif l.get('type') in ('word', 'cap', 'echo'):
            if url: l['media'] = url
            else:  # no footage -> keep the beat as a clean title card (no broken frame)
                txt = l.get('text', '').replace('|', ' ').strip() or l.get('say', '')
                l = {'type': 'title', 'say': l.get('say', ''), 'text': txt}
        lines.append(l)
    sid = f"{date.replace('-', '')}-{key}-{datetime.datetime.now(datetime.timezone.utc).strftime('%H%M%S')}"
    _gh_write({f'specs/{sid}.json': json.dumps({'engine': s.get('engine') or ('doc' if any(x.get('type') in ('shot', 'figure', 'quote') for x in s['lines']) else 'story'), 'seed': s.get('seed', 7), 'lines': lines}, ensure_ascii=False)}, f'spec {sid}')
    return sid

def reel_publish(date, key, sid, slot_override=None, wait=160):
    t0 = time.time(); log = None
    while time.time() - t0 < wait:
        log = _gh_read(f'logs/{sid}.txt')
        if log: break
        time.sleep(15)
    if not log: return 'WAIT'
    if 'FAILED' in log and 'reels/' not in log.split('FAILED')[-1]: raise RuntimeError('RENDER_FAILED: ' + log[-400:])
    s = get_slot(date, key, slot_override)
    r, e = run_composio_tool('INSTAGRAM_POST_IG_USER_MEDIA', {'ig_user_id': 'me', 'media_type': 'REELS', 'video_url': RAW + f'reels/{sid}.mp4',
                             'share_to_feed': True, 'thumb_offset': 1500, 'caption': _caption(s)})
    cid = ((r or {}).get('data') or {}).get('id')
    if not cid: raise RuntimeError(f'container failed: {e}')
    return _finish(_publish(cid), s, date, key, 'reel')

# ---------------- POSTS ----------------
def _renderer():
    p = '/mnt/files/sterling/render_v3.py'
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w').write(requests.get(RAW + 'render_v3.py', timeout=30).text)
    ns = {'__name__': 'render_v3', '__file__': p}
    try:
        import IPython.display as _d; _d.display = lambda *a, **k: None
    except Exception: pass
    exec(open(p).read(), ns); return ns['render']

def _upload(path):
    r, e = upload_local_file(path)
    if e: raise RuntimeError(f'upload failed: {e}')
    d = r.get('data', r) if isinstance(r, dict) else {}
    return {'name': os.path.basename(path), 'mimetype': 'image/jpeg', 's3key': d.get('s3key') or r.get('s3key')}

def post_publish(date, key, photo_url=None, slot_override=None, dry_run=False):
    s = get_slot(date, key, slot_override); spec = dict(s['spec']); spec.setdefault('id', f'{date}-{key}')
    if photo_url:
        try:
            fp = f'/tmp/photo_{key}.jpg'; open(fp, 'wb').write(requests.get(photo_url, timeout=60).content); spec['photo'] = fp
        except Exception: spec['photo'] = None
    if s.get('format') != 'carousel': spec.pop('slides', None)
    _renderer(); sp = f'/tmp/spec_{key}.json'; json.dump(spec, open(sp, 'w'))
    import subprocess, sys  # render in a subprocess so no images stream into the model context
    code = ("import json,sys;ns={'__name__':'r','__file__':'/mnt/files/sterling/render_v3.py'};"
            "exec(open(ns['__file__']).read(),ns);print(json.dumps(ns['render'](json.load(open(sys.argv[1])),sys.argv[2])))")
    pr = subprocess.run([sys.executable, '-c', code, sp, f'/tmp/out_{key}'], capture_output=True, text=True, timeout=170)
    if pr.returncode: raise RuntimeError('render failed: ' + pr.stderr[-500:])
    paths = json.loads(pr.stdout.strip().split('\n')[-1])
    if dry_run: return paths
    files = [_upload(p) for p in paths]; cap = _caption(s); alt = s.get('alt_text', s.get('topic', ''))[:990]
    cid = None
    if len(files) > 1:
        r, e = run_composio_tool('INSTAGRAM_CREATE_CAROUSEL_CONTAINER', {'ig_user_id': 'me', 'child_image_files': files, 'caption': cap})
        cid = ((r or {}).get('data') or {}).get('id')
    if not cid:  # single image (or carousel fallback -> cover only)
        r, e = run_composio_tool('INSTAGRAM_POST_IG_USER_MEDIA', {'ig_user_id': 'me', 'image_file': files[0], 'caption': cap, 'alt_text': alt})
        cid = ((r or {}).get('data') or {}).get('id')
        if not cid: raise RuntimeError(f'container failed: {e}')
    return _finish(_publish(cid), s, date, key, 'post')

# Sterling executor (short): run the slot from today's plan

1. Work out the IST date D (YYYY-MM-DD) and the slot key K by IST hour:
   - posts: 06, 09, 15, 19, and 23 (key "23p")
   - reel: 18 only (ONE reel per day; never publish a reel in any other slot)
   - any other hour (e.g. 08, 12, 16): there is no slot; stop without publishing
   - a late run (within 45 min of a slot hour): that slot
2. In `COMPOSIO_REMOTE_WORKBENCH`, run:
   `import requests; exec(requests.get('https://raw.githubusercontent.com/jashvaghani26/sterling-reels/main/run.py').text); s=get_slot(D,K)`
   Print ONLY `s['kind'], s['topic']`, plus `[(i,l.get('visual_query')) for i,l in enumerate(s.get('lines',[])) if l.get('visual_query')]` for reels, or `s.get('photo_query')` for posts.
   - If it raises NO_PLAN or NO_SLOT: follow PROMPT.md (reel) or POSTS.md (post) in full instead, then stop.
3. Breaking-news check: one web search ("India business breaking news today"). Replace the slot ONLY for huge news, such as a top CEO exit, a market crash or a major policy shock.
   To replace it, write a new slot dict in the same shape as PLAN.md, with depth and checked facts, and pass it as `slot_override=` in step 5.
4. Visuals: call `adobe_mandatory_init` once. For each visual_query (or the photo_query), run Adobe `asset_search` on StockAsset with `{pricing:"free", contentType:"Video"}` (or `"Photo"`), `limit:3`.
   Pick the closest match, with no identifiable faces or logos, then call `asset_license_and_download_stock` (size "1080" for video, "1600" for photo).
   - The same query appearing twice means reuse the clip with a different `ss`.
   - If nothing fits, skip that line: the engine turns it into a clean title card.
5. Workbench calls:
   - Reel: `sid=reel_submit(D,K,{i:url,...})`, then `print(reel_publish(D,K,sid))`. Repeat only the `reel_publish` call while it prints `WAIT` (up to 5 times).
   - Post: `print(post_publish(D,K,photo_url))`.
6. Errors:
   - Retry once.
   - Post: then retry with `photo_url=None`.
   - Reel `RENDER_FAILED`: resubmit with fewer clips (drop the failing ones).
   Never stop without publishing (except at an hour with no slot, see step 1).
7. Reply with one line: K, topic, permalink.

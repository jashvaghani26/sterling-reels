# Sterling News: post run playbook (image and carousel)

Follow the Token rules and Guardrails in PROMPT.md; they apply here too.

## Daily plan (read first)
Before step 1, GET `https://raw.githubusercontent.com/jashvaghani26/sterling-reels/main/plans/<today IST YYYY-MM-DD>.json`.
If your slot exists there, use its topic, script/spec, caption and hashtags exactly. Skip the topic research and writing, and go straight to finding visuals (use each line's `visual_query` / `photo_query`), then render and publish.
Only override the plan with 1 quick search if there is huge breaking news, e.g. a major CEO exit, a market crash or a big policy shock. In that case replace this slot with the breaking story.
If the plan file or your slot is missing, do the full steps below yourself.

## 1. Topic and research
1. Read `log.json` in the repo. Never repeat a topic from the last 30 entries, posts or reels.
2. Search the last 24–48 h of news across business, markets, finance, energy, tech/AI, startups, deep tech, policy, GIFT City and real estate (India first, then global).
   Breaking or big news goes first. If something huge broke, post it as a single image now.
3. Go deep, the way a news channel would: what happened, the numbers, why, who is affected, and what comes next. Collect 4–6 checked facts from 2–3 reputable sources.

## 2. Format
- Single image for breaking news or one striking number. Carousel (cover + 3–5 slides + auto FOLLOW slide) for explainers. Aim for about 50/50 across the day.
- Spec keys for `render(spec, outdir)` in render_v3.py: `id, sector (Tech/AI/Finance/Markets/Energy/Startups/Business/RealEstate/Policy), photo, motif, lux, breaking, kicker, headline (wrap the highlight in *asterisks*), stat, stat_label, sub (omit on carousels), source, slides:[{heading,text,stat}]`.
- Use `lux:true` about once a day, for money, luxury or diamond stories.

## 3. Photo (realistic, never AI art)
1. Adobe `asset_search` StockAsset with `{pricing:"free", contentType:"Photo"}`, `limit:3`, using a concrete visual query. Then `asset_license_and_download_stock` (size "1600").
2. Fallbacks: Unsplash `search_photos` + `download_asset`, then the renderer's built-in `find_photos(query)`, then `photo:null` (generative art background).
3. No identifiable real people or brand logos as the main subject.

## 4. Render and publish (Composio workbench)
1. In `COMPOSIO_REMOTE_WORKBENCH`, load the renderer. If `/mnt/files/sterling/render_v3.py` is missing, download it from `https://raw.githubusercontent.com/jashvaghani26/sterling-reels/main/render_v3.py`.
2. Import it, call `render(spec, '/tmp/out')`, then call `upload_local_file(path)` once per JPEG to get each `s3key`.
3. Single image: `INSTAGRAM_POST_IG_USER_MEDIA` with `{ig_user_id:"me", image_file:{name, mimetype:"image/jpeg", s3key}, caption, alt_text}`, then `INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH`.
4. Carousel: `INSTAGRAM_CREATE_CAROUSEL_CONTAINER` with child_image_files and a caption, then publish.
5. Caption: hook, 3–5 short lines of insight with the numbers, "Save & follow @sterling.insights", a "Sources:" line (publication names), and 10–15 hashtags (mixing broad and niche).
6. On failure: retry once, then try the other format (carousel to single or the reverse), then post with `photo:null`. A post must go out.

## 5. Log
Append `{date, slot, kind:"post", topic, media_id, permalink}` to `log.json`. Reply with one line.

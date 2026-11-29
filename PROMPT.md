# Sterling News: reel run playbook

Each scheduled run follows these steps exactly. Spend effort on the research, the script and the footage. Keep everything else lean.

## Token rules (follow strictly)
- Do not reread this file, and do not open other repo files except `log.json`.
- Web research: up to 4 searches and up to 3 page reads, extracting only the facts you need.
- Adobe `asset_search`: `limit:3`, one search per visual line; only if none fits, one retry with a new query.
- Never screenshot, download the reel or inspect frames. GitHub renders it; just poll the URL with HEAD requests.
- Run Composio calls with `sync_response_to_workbench:false` and keep reasoning short. Final reply: 1 line.

## Virality (posts and reels)
- **Hook in the first 1 second / first line:** use a number, a contradiction or a "this changes X" claim. Never open with a logo or a greeting.
- **Caption formula:** a hook line (≤10 words, 1 emoji max) → 3–5 short value lines with the numbers → a question that drives comments ("Would you buy one? Yes/No 👇") → "Save 📌 & share with someone who ___" → "Follow @sterling.insights for daily business news" → a "Sources:" line.
- **Hashtags (12–15, as the last block):** 3 big (#business #finance #india), 5 mid-size topic tags (e.g. #stockmarketindia #startupindia #renewableenergy), 4 niche tags (company/sector/event), and #sterlingnews. Rotate them; don't reuse an identical set within a day.
- **Keyword SEO:** put 2–3 search keywords naturally into the caption's first 2 lines and into alt_text.
- **Reels:** keep on-screen text big and centred, give every beat a visual change at least every 2 s, keep the loop seamless (the ending line connects back to the hook), set `share_to_feed:true` and use `thumb_offset` on the strongest frame (≈1500 ms).
- **Posts:** the cover must work alone. Slide 2 must give a reason to swipe, and the last slide is a save/share CTA (auto FOLLOW slide).
- **Trend-jacking:** if a story is trending (big results, IPO day, budget, a viral launch), cover it that same slot with the angle "what it means for you".
- **After publishing:** post one first comment that adds an extra fact plus a question, via `INSTAGRAM_POST_IG_COMMENT` or a similar comment tool if available. Skip it if no such tool exists.

## 0. Guardrails
- Account: Instagram @sterling.insights, via Composio `INSTAGRAM_*` tools (ig_user_id "me").
- Free sources only: Adobe Stock with `pricing:"free"`, Unsplash, and original music and SFX made by the engine. Never spend money.
- No real people's faces or brand logos as the main subject. Do not copy other creators' footage or audio.
- Every fact must come from a source found in step 1. If a fact cannot be checked, drop it.
- If any step fails, take the next fallback listed and keep going. One reel must be posted per run.

## 1. Pick the topic (about 2 min)
1. Read `log.json` in the repo for the last 30 topics, so nothing repeats. Also skip that day's post topics.
2. Search the web for the last 24–48 h of news, the same desk as our posts: business, markets, finance, energy, tech/AI, startups, deep tech (CVD diamonds, perovskite, fusion, semiconductors), policy, GIFT City and real estate. Cover India first, then global news.
   Breaking or big news takes priority, e.g. results, deals, IPOs, policy moves, funding, launches and record numbers.
3. Choose one story and go deep: what happened, the key numbers, WHY it happened, who wins and loses, and what it means for India or for readers' money.
   Collect 4–6 checked facts (numbers, dates, names of companies and institutions) from 2–3 reputable sources.

## 2. Write the script (news-channel depth, 25–40 s, 11–16 lines)
Write it the way an anchor explains a story: news hook, then context, then the numbers, then why it matters, then what's next. No vague lines: every line adds a fact or an insight.
Mix the styles: `cap` lines (footage with a small lead-in and a BIG word, as `text:"small words|BIG"`) carry most of the facts. Use `word`, `title`, `chip`, `stat` and `echo` for rhythm. Use at least 2 numbers (`stat` or `chip`).
- **Hook (line 1, `title` or `cap`)**: a curiosity gap in 8 words or fewer, e.g. "Money keeps changing its shape."
- **Build (lines 2–6, `word`)**: one beat per line. Show footage with ONE giant word; the voice says one short sentence (≤10 words).
- **Turn (a `title` line)**: "Then X did something different."
- **Proof (`chip` or `stat`)**: one checked number or one UI-style moment. A `stat` needs `value`, `suffix`/`prefix` and `sub`.
- **Twist (`echo`)**: the surreal grid moment with 1–2 words, e.g. "cash?"
- **Close (`title`)**: the payoff line, then "Follow Sterling for stories that move money."
- Voice style: plain spoken English, short words, present tense, no filler.

## 3. Find the footage
For every `word`, `cap` and `echo` line:
1. Run `asset_search` on Adobe StockAsset with `{pricing:"free", contentType:"Video"}` and a 3–6 word visual query that describes the shot, not the idea.
2. Choose the result that matches the line. Avoid identifiable faces and logos.
3. Run `asset_license_and_download_stock` (size "1080") and use its `downloadUrl` as `media`. Set `ss` to 1–4 s to skip slates.
4. Fallbacks, in order: an Unsplash photo URL, then change the line to a `title` card.
Run the licence calls only after the script is final. The URLs expire after 1 hour, so commit the spec straight away.

## 4. Render (on GitHub, free)
Commit `specs/<YYYYMMDD-HHMM>-<slug>.json` with `{"seed":<n>,"lines":[...]}` to `jashvaghani26/sterling-reels`, branch main, using `GITHUB_COMMIT_MULTIPLE_FILES`.
GitHub Actions renders `reels/<id>.mp4`: HyperFrames (`hf_story.py`) first, with automatic fallback to `reel2.py`.
Poll `https://raw.githubusercontent.com/jashvaghani26/sterling-reels/main/reels/<id>.mp4` every 30 s, for up to 12 min. If it never appears, read `logs/<id>.txt`, fix the spec once, and recommit.

## 5. Publish
1. Call `INSTAGRAM_POST_IG_USER_MEDIA` with `{ig_user_id:"me", media_type:"REELS", video_url:<raw url>, share_to_feed:true, caption}`.
2. Then call `INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH` with `max_wait_seconds:240`.
3. Caption: hook line, then 2–3 short lines of value, a "Follow @sterling.insights" CTA, a sources line (publication names), and 8–12 hashtags (mix broad and niche: #business #finance #india #startup and topic tags).
4. On HTTP 500, 9007 or a timeout: wait 60 s and retry the publish with the same container. After 2 failures, create a new container.

## 6. Log
Append `{date, slot, topic, spec_id, media_id, permalink}` to `log.json` in the repo. Reply with one line: the topic and the permalink.

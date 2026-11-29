# Sterling News: daily PLANNER (Opus, runs once at 05:15 IST)

Your job is planning only. Write high-quality content for TODAY's 10 slots into one JSON file. Do not render or publish anything.
Follow the Token rules, Guardrails and Virality sections of PROMPT.md. Research budget for the whole day: up to 12 searches and up to 8 page reads.

## Steps
1. Read `log.json`: no topic may repeat anything from the last 30 entries.
2. Research the last 24–48 h of news, India first then global: business, markets, finance, energy, tech/AI, startups, deep tech (CVD diamonds, perovskite, fusion, semiconductors), policy, GIFT City, real estate.
   Pick 10 DIFFERENT stories, the strongest ones (breaking first). Spread the sectors across the day.
3. For each story, collect 4–6 checked facts with source names, plus the angle: what happened, why, who wins or loses, and what it means for India or for readers' money.
4. Write every slot completely, so the executor only has to find visuals, render and publish:
   - POST slots: format (single or carousel), the render_v3 spec (no `photo`), a `photo_query` (concrete, visual, no people or logos), caption, hashtags (12–15), alt_text.
   - Every slot also needs `first_comment` (≤280 chars: one extra fact + a question).
   - Make every `visual_query` a precise, filmable stock shot ("aerial solar farm desert", "stock ticker screen close up") so the executor's first Adobe search hits.
   - REEL slots: 11–16 `lines` (see PROMPT.md step 2 for the types and arc; 25–40 s). Give each footage line a `visual_query` (3–6 words describing the shot) in place of `media`. Add the caption, hashtags (12–15) and `seed`.
5. Commit `plans/<YYYY-MM-DD>.json` to `jashvaghani26/sterling-reels` (branch main) with `GITHUB_COMMIT_MULTIPLE_FILES`. Reply with 1 line.

## File shape
{"date":"YYYY-MM-DD","slots":{
 "06":{"kind":"post","topic":"..","sources":[".."],"format":"carousel","spec":{..},"photo_query":"..","caption":"..","hashtags":["#.."],"alt_text":".."},
 "08":{"kind":"reel","topic":"..","sources":[".."],"seed":3,"lines":[{"type":"cap","say":"..","text":"small|BIG","visual_query":"..","ss":2}, ...],"caption":"..","hashtags":["#.."]},
 ... "09" post, "12" reel, "15" post, "16" reel, "18" reel, "19" post, "23p" post, "23r" reel }}

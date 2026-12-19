# Tarpitha — instructions for Claude

tarpitha.com is a static GitHub Pages site. `index.html` renders every lesson in
`lessons.json`, sorted newest date first. GitHub Pages serves the `main` branch,
so a lesson is live 1–2 minutes after it lands on `main`.

## The usual request: "add this lesson"

The owner sends one lesson a day, often from their phone, sometimes loosely
formatted, e.g.:

```
Title: …
Theme: …          (optional)
Lesson: …
Date: …           (optional)
Image: …          (optional URL)
```

To add it:

1. Insert a new object at the **top** of the array in `lessons.json`:
   ```json
   {
     "id": <highest existing id + 1>,
     "date": "<YYYY-MM-DD>",
     "theme": "<one of the themes below>",
     "title": "<title>",
     "image": "<image URL>",
     "body": "<paragraphs separated by \n\n>"
   }
   ```
2. **id** — highest existing `id` + 1. Never reuse or renumber ids.
3. **date** — the date the owner gives; otherwise today's date (owner's
   local time, US Pacific). Every lesson must have a **unique** date — never
   give two lessons the same date. If today is already taken (several lessons
   sent in one day), re-date the most recent lessons one day apart counting
   back from today (newest = today), never earlier than the day after the last
   older lesson; if that's impossible, use the next free future day. Mention
   any re-dating in your reply.
4. **theme** — exactly one of: `Equanimity`, `Attention`, `Belonging`,
   `Impermanence`, `Character`. If none is given, pick the best fit and say
   which you chose.
5. **title / body** — English only. If the owner sends a translation
   (e.g. Malayalam) alongside the English, drop the translation entirely;
   if they send only a non-English lesson, translate it to English.
   - Check grammar, spelling, punctuation and completeness; fix anything off.
   - Keep the owner's message, voice and structure. You may add a little
     detail that deepens the meaning — a clarifying sentence, a concrete
     everyday example, or a short reflection — but don't overdo it: roughly
     one or two added sentences, no new themes, no preaching, no clichés.
   - Keep a closing "In essence: …" line if the owner gives one.
   - If they send only a quote with no body, write a short body (2–3 short
     paragraphs) in the same style as existing lessons.
   - In your reply, say briefly what you added or changed.
   - Split paragraphs with `\n\n`.
6. **image** — use the URL the owner sends if any. Otherwise choose a calm,
   fitting Unsplash photo in the same format as existing entries
   (`https://images.unsplash.com/photo-…?w=1200&q=80&auto=format&fit=crop`),
   check it returns HTTP 200 with `curl -sI`, and don't reuse one already in the
   file. If you can't verify a URL, leave out the `image` field (the page has a
   fallback picture).
7. Validate: `python3 -m json.tool lessons.json > /dev/null`.
8. Commit with the message `Add lesson <id>: <short title>` and push to `main`.
   If pushing to `main` is refused, push a branch, open a pull request, and tell
   the owner it must be merged before the lesson goes live.
9. Reply briefly: id, date, theme, title, and that it will be live at
   https://tarpitha.com in 1–2 minutes.

Several lessons in one message → add each as its own entry, oldest first, so
the newest ends up at the top.

## Other rules

- Don't edit `index.html`, `CNAME` or `README.md` unless asked.
- Keep `lessons.json` as valid JSON, 2-space indentation, non-ASCII characters
  (—, ’, etc.) kept as they are.

## "Wisdom in practice" stories

Occasional true stories (a company or a well-known person) that illustrate a theme. Owner approves every draft before it is published; never publish one unasked.

- Same entry format in `lessons.json`, plus `"type": "story"` and `"subject": "<Company or person> · <year>"`. Same id/date/image rules as lessons.
- Images: `image` plus `"images": [<url>, <url>]` — 2–3 different verified Unsplash photos in all, matching the story's paragraphs.
- The site labels them "Wisdom in practice · <theme>". `make_video.py` renders the WHOLE story (title card, every paragraph in readable chunks, the "In essence" line) over those images, one per paragraph, crossfading; length follows the text (~60–90 s, fine for TikTok and YouTube Shorts). Owner requires the full story in every story video.
- Only settled, well-documented events. Verify every fact; no unverifiable quotes, no named suspects, no private lives of living people, nothing still unfolding or politically divisive. End with an "In essence:" line.

## Social posting (TikTok + YouTube via Buffer)

- A daily scheduled task ("tarpitha-social-queue", 9 pm Pacific, on the owner's
  computer) queues the next day's posts: TikTok at 8 am and 8 pm, YouTube at
  8 am only (Buffer allows YouTube one post a day). 8 am = newest unposted
  lesson; 8 pm = next older lesson from the backlog.
- Videos: `python3 -I social/make_video.py <id>` → `social/out/` (not committed).
- `social/posts.json` tracks scheduled Buffer post ids and published URLs.
- Published video URLs go into the lesson's `tiktok` / `youtube` fields; the
  lesson popup on the site shows "Watch this lesson" links for them.

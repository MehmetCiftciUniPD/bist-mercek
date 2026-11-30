---
name: site-gelistir
description: One unattended improvement round for the Mercek site (bist-mercek). Use when a scheduled task or the owner says "siteyi geliştirmeye devam et", "site-gelistir", or asks to keep improving the site while they are away. Picks the next open item from docs/BACKLOG.md, implements it, tests it on desktop/phone/dark/light with Playwright and axe, has it reviewed by the tasarim-elestirmeni agent, publishes, and logs the round.
---

# Site geliştirme turu

One round = at most one backlog item (or one small batch of related fixes),
finished, tested and published. Leave the site better or unchanged, never broken.

## 0. Ground rules

**Since 2026-11-30 (owner: "onay almana gerek yok, sadece geri dönülebilir yap"):**
work on `feature/mercek-research-upgrade`; take the next item from
`docs/IMPLEMENTATION_STATUS.md` → "Next actions" (financial correctness before UI);
test (`pytest`, browser checks below); then release only with
`bash research/release.sh` (pushes `rollback/main-*` and `rollback/pages-*`
branches first, never force-pushes main). Never run `publish-site.sh` by hand
and never push main directly. Record the round and its rollback stamp in
`docs/IMPLEMENTATION_STATUS.md`. Steps 1 and 5 below are replaced by this.

- Read `AGENTS.md` and the top three entries of `docs/HANDOVER.md` first.
  Another agent (Codex, other Claude sessions) may have pushed: `git pull`
  before starting and do not rewrite their work without reading their note.
- Never commit secrets. Never call private/authenticated APIs (Foreks backend,
  Telegram user sessions); public, crawl-allowed sources only.
- The owner's standing choices: Turkish UI, dark terminal look (design plan in
  the "terminal redesign" handover entry), save Claude usage (no subagent
  unless the step below asks for one), Cloudflare and Telegram setup wait for
  the owner.
- Do not trigger `workflow_dispatch` (it spends the free OpenRouter quota).

## 1. Health check (always, 2 minutes)

```bash
cd <repo> && git pull -q --ff-only origin main
gh run list --workflow analyses.yml -L 6 --json conclusion,createdAt
python3 research/health.py | tail -3
```
If a run failed or a source is late, fixing that IS this round's item
(read the step log with `gh run view <id> --log | grep -E "Traceback|Error"`).

## 2. Pick the item

Open `docs/BACKLOG.md`. Take the first unchecked item under "Sıradaki" that
fits in one round; split it in the file if it is too big. Mark it
`- [~]` (in progress) and commit that one-line change so a parallel round
does not take it too.

## 3. Build

- UI lives in `site/page.html` (single file: CSS, markup, JS). Data builders
  are in `research/`; `python3 research/site.py` writes `site/dist/`.
- Keep the design plan: tokens in `:root` / `[data-theme="dark"]`, IBM Plex,
  amber accent, no shadows/gradients, short plain Turkish copy.
- After editing JS run:
  `node -e "const s=require('fs').readFileSync('site/page.html','utf8');new Function(s.match(/<script>([\s\S]*)<\/script>/)[1])"`

## 4. Test (all must pass before publishing)

Serve `site/dist` with `python3 -m http.server <port>` and use Playwright
(`require('playwright')`, already installed; screenshots go to the scratchpad,
never into the repo):
- 1440×900 dark and light, 1024×768, 390×844: no console errors,
  `document.documentElement.scrollWidth` equals the viewport width.
- Every left-column screen: the count next to it equals `#count` after clicking.
- Every view link (`#/akis`, `#/haftalik`, `#/faktorler`, `#/portfoy-lab`,
  `#/sektorler`, `#/karsilastir`) renders; a stock link (`#THYAO`) opens.
- axe-core (`npm pack axe-core@4.10.2` into the scratchpad, inject
  `axe.min.js`): 0 violations in dark, light and phone.
- Look at the screenshots yourself. For layout or colour changes, run the
  `tasarim-elestirmeni` agent once (model sonnet) and fix what it reports
  that is in scope.

## 5. Publish and log

```bash
git add <files> && git commit -m "<what changed>"   # attribution lines as the session requires
git fetch -q origin main && git merge -q -X ours origin/main
for f in data/*.json; do python3 -c "import json,sys;json.load(open(sys.argv[1]))" $f; done
git push origin HEAD:main
GIT_AUTHOR_NAME=Claude bash research/publish-site.sh
```
Then tick the item `- [x]` in `docs/BACKLOG.md` with the date, add a short
`docs/HANDOVER.md` entry (what, why, how tested), commit and push.
If the round could not finish, revert to the last good state
(`git checkout -- <files>`), set the item back to `- [ ]` with a note on what
blocked it, and stop.

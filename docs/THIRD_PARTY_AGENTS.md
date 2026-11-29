# Third-party agent definitions

These files in `.claude/agents/` are adapted from
https://github.com/ademakdogan/claude-finance-subagent (commit 36b2820, MIT):
`earnings-analyst.md`, `financial-statement-analyst.md`, `macro-economist.md`,
`sector-analyst.md`, `valuation-expert.md`.

Changes: tools limited to read-only, model set to `sonnet`, and a
"Mercek kuralları" section appended.

## Added 2026-11-29

From https://github.com/VoltAgent/awesome-claude-code-subagents (commit
ed74d11, MIT, Copyright (c) 2025 VoltAgent): `quant-analyst.md`,
`risk-manager.md`, `accessibility-tester.md`, `ux-microcopy-reviewer.md`
(the last one credits https://github.com/Clagoss/claude-code-para-disenadores,
MIT).

From https://github.com/wshobson/agents (commit c96b5f6, MIT, Copyright (c)
2024 Seth Hobson): `ui-visual-validator.md`.

Same changes as above: read-only tools (Read, Glob, Grep, Bash where a check
needs to run), model `sonnet`, and a "Mercek kuralları" section. The MIT
license text below applies to these files with their own copyright lines.


## Skill: frontend-design

`.claude/skills/frontend-design/` is copied unchanged from
https://github.com/anthropics/skills (commit e4bb5d9, `skills/frontend-design`),
Apache License 2.0; the license text is in `LICENSE.txt` next to it. The
`tasarim-elestirmeni` agent (written for this repo) reviews the site against it.

## License

MIT License

Copyright (c) 2025 Claude Finance Subagent Contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Third-party code (not agents)

- `research/vendor/quantdinger/indicators/`: 130 indicator scripts copied
  unchanged from https://github.com/MrRakun35/NovaTrade (a copy of
  QuantDinger, Apache License 2.0). License text, attribution and selection
  criteria in `research/vendor/quantdinger/LICENSE` and `NOTICE.md`. Used only
  by `research/signal-lab.py`. Before adding files from there, check them for
  file, network and process access (they are executed in CI).

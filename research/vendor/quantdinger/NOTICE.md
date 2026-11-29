# Third-party code: QuantDinger indicator library

The files in `indicators/` are copied unchanged from the `library/indicators`
folder of https://github.com/MrRakun35/NovaTrade (commit 8af87e2, 2026-11-28),
a public copy of QuantDinger by Open Byte Inc. and QuantDinger contributors.

- License: Apache License 2.0 (full text in `LICENSE` next to this file).
  SPDX-FileCopyrightText: 2025-2026 Open Byte Inc. and QuantDinger contributors.
- "QuantDinger" is a trademark of Open Byte Inc.; Mercek uses the name only to
  credit the source and does not imply endorsement.
- Selection: the 130 indicators that emit buy signals, ran without error on
  BIST daily data with default parameters, gave 5-150 buy signals over five
  years on THYAO, and contain no file, network or process access.
- Use: `research/signal-lab.py` executes each file with a pandas OHLCV frame
  (`df`) and `params`, reads the `output["signals"]` buy/sell marks, and tests
  them on BIST. Nothing in these files is modified.

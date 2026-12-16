# Print edition

`export/report.pdf` is built from these files: one topic per A4 page, 10.5 pt body text and
vector charts drawn at their printed size with d3.

```sh
python3 prepare.py                          # print/data.json from data/, export/data/perf_index.csv and raw/
python3 build_print.py report-print.html    # self-contained HTML (d3 and data inline)
node render_print.js report-print.html report.pdf   # A4 PDF; fails if a page overflows
```

`prepare.py` reads the charted datasets, the blocker groups at v0.7.0-alpha.2, v0.8.0, v0.10.0 and the
latest commit (`raw/groups-*.txt`), the progress since the third edition (`raw/progress-prev-to-head.json`,
`raw/progress-steps.json`), the changed-line shares, the re-timings of the benchmarks that moved
(`raw/retime-*.json`), the idle-machine bootstraps and self-compilations, the weekly CI runs, the DWARF
section sizes, the check of the rebuilt earlier commits (`raw/verify-old.json`), the probes at the latest
commit (`raw/probes.json`) and the agreement with the third edition's timing run. `text.json` holds the
one paragraph written by hand after the re-timings; every number it quotes is in `raw/retime-*.json`.
The fonts are Inter (SIL Open Font License 1.1) converted to TrueType outlines with `otf2ttf.py` into
`fonts/` (not committed), so Chromium embeds them as TrueType rather than Type 3. Paths in the scripts
point at the session's scratch directory, as in `scripts/`.

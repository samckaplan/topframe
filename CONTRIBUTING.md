# Contributing

Small project, small surface area. Most changes are one of three things:

1. **A new rewrite rule.** Add a `(phrase, replacement)` pair to
   `REPLACEMENTS` in `ai_humanizer/lexicons.py`. Rules are applied in order, so
   put longer, more specific phrases above shorter ones. If the phrase ends in
   a comma it is treated as a sentence opener and only fires at the start of a
   sentence. Add a test in `tests/test_humanize.py`.
2. **A new detection feature.** Compute it in `ai_humanizer/features.py`, then add
   an entry to `RAMPS` in `ai_humanizer/detect.py` with a weight and two anchor
   values: what a human typically writes, and what a model typically writes.
   Keep the weights summing to 1.0 (there is a test for this).
3. **A bug fix.** Reproduce it in a test first, then fix it.
4. **A UI change.** `ai_humanizer/ui/` is plain HTML, CSS and JS with no build step
   and no framework. Keep it that way: no CDN links, no web fonts, no bundler.
   Add a screenshot to `assets/` if you change the layout meaningfully.

## Rules of the road

- **Stdlib only.** Every new dependency is a few MB of RSS. This project's
  selling point is that it stays tiny.
- **No network calls, no model downloads.** The tool must work on a plane, in
  a container with no egress, and on a machine with no GPU.
- **Deterministic.** Any randomness must come from `random.Random(seed)` so the
  same input plus the same seed gives the same bytes.
- **Never invent content.** A rewrite may delete, reorder, split or contract.
  It may not add facts, names, numbers or claims that were not in the input.

## Running things

```sh
make test     # unit + server + CLI tests
make bench    # score movement + peak RSS
make serve    # the web UI on http://127.0.0.1:8765
```

## Pull requests

Keep them focused, explain the before/after score in the description if the
change touches scoring, and make sure `make check` passes.
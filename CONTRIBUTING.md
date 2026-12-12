# Contributing

Small project, small surface area. Most changes are one of three things:

1. **A new rewrite rule.** Add a `(phrase, replacement)` pair to
   `REPLACEMENTS` in `ai_humanizer/lexicons.py`. Rules are applied in order, so
   put longer, more specific phrases above shorter ones. If the phrase ends in
   a comma it is treated as a sentence opener and only fires at the start of a
   sentence. Add a test in `tests/test_humanize.py`.
2. **A local model change.** Use a publisher-provided Humanizer model.
   Verify its prompt and settings against the model card. Test a local rewrite
   before adding it to the picker. Keep weights out of the repository.
3. **A bug fix.** Reproduce it in a test first, then fix it.
4. **A UI change.** `ai_humanizer/ui/` is plain HTML, CSS and JS with no build step
   and no framework. Keep it that way: no CDN links, no web fonts, no bundler.
   Add a screenshot to `assets/` if you change the layout meaningfully.

## Rules of the road

- **Stdlib only.** Every new dependency is a few MB of RSS. This project's
  selling point is that it stays tiny.
- **Quick rules run offline with no downloads.** Optional inference uses
  locally installed Ollama models with cloud features disabled.
- **Deterministic rules.** Any rule randomness must come from `random.Random(seed)` so the
  same input plus the same seed gives the same bytes.
- **Preserve facts.** Test rule edits for changes in meaning. Model prompts
  must ask to preserve facts, names, numbers, and claims from the draft.

## Running things

```sh
make test     # unit + server + CLI tests
make bench    # score movement + peak RSS
make serve    # the web UI on http://127.0.0.1:8765
```

## Pull requests

Keep them focused, explain the before/after score in the description if the
change touches scoring, and make sure `make check` passes.

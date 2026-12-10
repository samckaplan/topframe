# ai-humanizer

**Deterministic rewriting for machine-shaped prose. No model, no network, ~11 MB.**

`ai-humanizer` takes text that reads like a model wrote it and edits the surface
patterns: clichés, inflated vocabulary, uniform rhythm, em-dash soup, missing
contractions. Every change is a rule you can read in `ai_humanizer/lexicons.py`, so
it cannot invent a fact, a name, or a citation.

![ai-humanizer's rewrite view with the clean text, change chips and diff tab](assets/ui-rewrite.png)

Detection is deliberately **not** part of this repo. A rewriter should not be
graded by the logic it optimises, so scoring lives in a separate project:
[topframe-detect](https://github.com/samckaplan/topframe-detect).

## Install

No dependencies. Run it from a checkout, from any directory:

```sh
git clone https://github.com/samckaplan/ai-humanizer
cd ai-humanizer
./bin/ai-humanizer --version
./bin/ai-humanizer serve          # web UI on 127.0.0.1:8765
```

Or install the command:

```sh
python3 -m venv ~/.venvs/ai-humanizer && ~/.venvs/ai_humanizer/bin/pip install .
~/.venvs/ai_humanizer/bin/ai-humanizer humanize draft.txt
```

On macOS there is a double-clickable app:

```sh
./packaging/macos/install-app.sh     # installs /Applications/AI Humanizer.app
```

## Use

```sh
ai-humanizer humanize draft.txt                 # rewrite to stdout
ai-humanizer humanize draft.txt --level light   # lighter touch
ai-humanizer humanize draft.txt --level strong  # more surgery
ai-humanizer humanize draft.txt -o clean.txt    # write to a file
ai-humanizer humanize draft.txt --json          # rewrite + change counts
cat draft.txt | ai-humanizer humanize - -q      # stdin
ai-humanizer bench                              # timing + peak RSS
ai-humanizer serve                              # local web UI
```

The UI is one flow: paste, pick a strength, hit **Humanize**. You get the clean
version, a word-level diff, and chips counting what each pass changed. Copy,
download, or push the result back into the editor.

## What it actually does

A fixed pipeline of string passes, applied in order. No generation.

1. **Contractions.** `it is → it's`, `do not → don't`, `would have → would've`, 49 rules.
2. **Plain words.** ~185 substitutions: `delve into → dig into`, `leverage → use`, `serves as → is`, `prior to → before`.
3. **Cliché removal.** `Furthermore, → And`, `In conclusion, → So,`, `It is important to note that → Note that`. Comma-suffixed rules fire only at sentence start, so they cannot mangle a clause.
4. **Tightening.** Drops the optional "that" after 21 reporting verbs; deletes 14 over-used intensifiers, never after "a"/"an".
5. **Dash handling.** A short em-dash aside becomes a parenthetical; a dash introducing a clause becomes a semicolon.
6. **Sentence surgery** (medium/strong). Splits long compounds at `, and`, `, so`, `; ` and participial tails. Split points prefer leaving a *short* clause, and are skipped when either half wouldn't be a clause — so lists and compound subjects stay intact. Paragraphs over ~110 words get broken in two.
7. **Joins and openers** (strong). Two very short sentences starting with a pronoun get folded into one; a few sentences get a human discourse marker.

Levels: `light` = 1–5, `medium` = + splits, `strong` = + joins and openers.
Everything is seeded: same input and seed produce byte-identical output.

The reasoning and sources behind each rule are in
[docs/HOW-HUMANS-WRITE.md](docs/HOW-HUMANS-WRITE.md).

## Performance

Peak RSS is the whole process, interpreter included; a bare `python3 -c pass`
is 7.8 MB, so the tool adds about 3 MB.

| Input | Words | humanize | Peak RSS |
| --- | ---: | ---: | ---: |
| 1.2 KB article | 155 | 7.7 ms | 10.6 MB |
| 9.3 KB essay | 1,240 | 20.7 ms | 10.8 MB |
| 69.5 KB long read | 9,300 | 128 ms | 13.0 MB |
| 695 KB book | 93,000 | 1.27 s | 35.8 MB |

## Honest limits

- **This is a rewriting tool, not a detector and not a guarantee.** It changes
  style, not substance. Whether any particular detector's verdict changes is
  outside its control; the literature on why is reviewed in the sibling project
  at [topframe-detect/docs](https://github.com/samckaplan/topframe-detect/blob/main/docs/DETECTION-RESEARCH.md).
- **Rule-based edits can produce stiff phrasing.** Read the output; the rulebook
  is small enough to audit, and if a rule makes bad text you can delete it.
- **It cannot make a text yours.** Specifics, opinions and choices are content,
  and this tool does not invent them.
- **Do not use it to misrepresent authorship.** Cleaning up your own draft is
  fine. Submitting AI text as your own is not, and no rewriter fixes that.
- English only. Not for code.

## Project layout

```
ai_humanizer/
  text.py        segmentation, tokenising, contraction matching
  humanize.py    the rewrite pipeline and change counters
  lexicons.py    every word list and rule, in plain data
  server.py      stdlib http.server, loopback only, one JSON endpoint
  ui/            index.html, app.css, app.js — no framework, no build step
  cli.py         argparse front end, JSON mode, colours
tests/           37 unit, server and CLI tests
docs/            HOW-HUMANS-WRITE.md — the research behind the rules
packaging/macos/ install-app.sh builds /Applications/AI Humanizer.app
```

Roughly 2,400 lines including tests, UI and docs.

## Development

```sh
make test    # python3 -m unittest discover -s tests -v
make bench   # timing + peak RSS
make serve   # local UI on 127.0.0.1:8765
make app     # build and install AI Humanizer.app
```

## Related

- [topframe-detect](https://github.com/samckaplan/topframe-detect) — the
  explainable detector, now its own project.

## Contributors

- [@samckaplan](https://github.com/samckaplan)
- [@ollama123](https://github.com/ollama123)

## License

MIT.
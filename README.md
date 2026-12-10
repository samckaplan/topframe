# topframe

**A tiny AI-text detector and rule-based humanizer. No model, no GPU, no network, no 4 GB download.**

Every detector and "humanizer" I looked at ships a fine-tuned transformer: gigabytes of weights, a long model download, and a few gigs of RAM before it reads a single word. `topframe` does the job with a readable, dependency-free Python package: it measures 16 stylometric features, explains its score signal by signal, and rewrites the surface patterns with an explicit rulebook you can read in one sitting.

It runs in **~11 MB of RAM** and scores a normal article in **under 5 milliseconds**. There is a local web UI and a CLI, both offline.

![topframe's web UI showing a score of 87.2, the signal breakdown and suspect sentences](assets/ui-detect.png)

## Two ways to run it

```sh
topframe serve          # opens a local web UI at 127.0.0.1:8765
topframe detect draft.txt
topframe humanize draft.txt --level strong
```

## Install

There are **no dependencies**. Pick whichever line fits your machine.

**Run it from a checkout, no install, works from any directory:**

```sh
git clone https://github.com/samckaplan/topframe
cd topframe
./bin/topframe --version
./bin/topframe serve
```

**Or install the `topframe` command:**

```sh
python3 -m venv ~/.venvs/topframe && ~/.venvs/topframe/bin/pip install .
~/.venvs/topframe/bin/topframe serve
```

If `topframe` is not found after `pip install .`, you are either outside a
virtualenv or `~/.local/bin` / `~/Library/Python/*/bin` is not on `PATH`. The
`./bin/topframe` launcher above has no such problem.

## macOS app

There is a double-clickable launcher for the UI:

```sh
./packaging/macos/install-app.sh     # installs /Applications/Topframe.app
```

Or just `make app`. It starts the server on the first free port and opens the
browser; if the server is already up it only opens a tab. Quit the server with
`pkill -f "topframe serve"`.

## The web UI

```sh
topframe serve            # or: topframe ui
topframe serve --port 9000 --no-open
```

It binds to **127.0.0.1 only**, serves four static files from the package, and never makes an outbound request. The page shows the score ring, the full signal table with weights, the sentences doing the most damage (click one to jump to it in the editor), and — after a rewrite — a clean view plus a word-level diff with the score delta.

<table>
<tr>
<td width="50%"><img src="assets/ui-rewrite.png" alt="Rewrite view with a score delta of 52.8 points"></td>
<td width="50%"><img src="assets/ui-diff.png" alt="Word-level diff of the rewrite"></td>
</tr>
</table>

Deep links for demos or screenshots: `/?demo=detect`, `/?demo=rewrite`, `/?demo=rewrite&tab=diff`. Keyboard: `⌘↵` / `ctrl↵` to analyze, add `shift` to rewrite.

## CLI

```sh
topframe detect draft.txt                 # human-readable report
topframe detect draft.txt --json          # everything above, as JSON
cat draft.txt | topframe detect -         # stdin works everywhere

topframe humanize draft.txt               # rewrite to stdout
topframe humanize draft.txt --level light # lighter touch
topframe humanize draft.txt -o clean.txt  # write to a file
topframe humanize draft.txt --json        # rewrite + change counts + before/after scores

topframe bench                            # timing and peak RSS on a built-in sample
```

For CI, `detect` can gate on the score:

```sh
topframe detect draft.txt --fail-over 60  # exit 1 if the text reads too machine-like
```

## The numbers

Measured on a 2020 MacBook Air (Python 3.9, one process per row). "Peak RSS" is the whole process, interpreter included. A bare `python3 -c pass` is 7.8 MB, so the CLI adds about **3 MB**.

| Input | Words | `detect` | `humanize` | Peak RSS |
| --- | ---: | ---: | ---: | ---: |
| 1.2 KB article | 155 | 1.1 ms | 7.7 ms | **10.6 MB** |
| 9.3 KB essay | 1,240 | 4.3 ms | 20.7 ms | **10.8 MB** |
| 69.5 KB long read | 9,300 | 26.5 ms | 128 ms | **13.0 MB** |
| 695 KB book | 93,000 | 263 ms | 1.27 s | **35.8 MB** |

The server process holding the UI open is **~16 MB** idle. Reproduce the table with `python3 bench/measure.py`.

For comparison, a single `transformers` pipeline with a small detector checkpoint is several hundred MB of weights plus a PyTorch runtime; a GGUF model in Ollama is 2–8 GB resident. This is a CLI you can run on a Raspberry Pi, inside a 32 MB container, or over SSH on a machine that is already swapping.

## How detection works

No classifier, no embeddings. Sixteen statistics, each mapped onto a 0–1 axis between a **typical human value** and a **typical model value**, then averaged with fixed weights and squashed through a logistic.

| Signal | Human anchor | Model anchor | Weight |
| --- | ---: | ---: | ---: |
| Sentence-length variance (CV) | 0.70 | 0.35 | 16% |
| Cliché phrases per 100 words | 0.08 | 1.50 | 15% |
| Contractions per 100 words | 2.40 | 0.15 | 10% |
| Transition openers per 100 words | 0.40 | 1.90 | 10% |
| Mean sentence length | 17 words | 27 words | 8% |
| Sentences within ±2 words of the mean | 0.18 | 0.38 | 5% |
| Em dashes per 1k chars | 0.30 | 2.20 | 5% |
| Commas per sentence | 1.30 | 2.60 | 5% |
| Sentence-opener variety | 0.60 | 0.30 | 5% |
| Punctuation variety, mean word length, paragraph variance, 3-item lists, questions, uniform starts | — | — | 31% |

Why these? Model output is *rhythmically flat*: same-length sentences, same openers, one punctuation mark, few contractions, a stable vocabulary of "delve / tapestry / furthermore / robust / comprehensive". Human writing is lumpy. That lumpiness is most of the score.

`detect` prints every signal with its measured value, which direction it points, and its weight, plus the three sentences doing the most damage. If you disagree with a verdict you can see exactly why it happened and open an issue with the numbers.

## How humanizing works

A fixed pipeline of string passes, applied in order. No generation, so it cannot invent a fact, a name, or a citation.

1. **Contractions.** `it is → it's`, `do not → don't`, `would have → would've`, and 49 in total.
2. **Plain words.** ~185 phrase rules: `delve into → dig into`, `leverage → use`, `serves as → is`, `prior to → before`, `utilize → use`.
3. **Cliché removal.** `Furthermore, → And`, `In conclusion, → So,`, `It is important to note that → Note that`, `In today's fast-paced world, → (gone)`. Comma-suffixed rules only fire at the start of a sentence, so they cannot mangle a clause.
4. **Tightening.** Drops the optional "that" after reporting verbs (`shows that the plan works` → `shows the plan works`) and deletes 14 over-used intensifiers (`significantly`, `highly`, `notably`), never after "a"/"an".
5. **Dash cleanup.** A short em-dash aside becomes a parenthetical (`workflows — from emails to reports — has` → `workflows (from emails to reports) has`); a dash introducing a clause becomes a semicolon.
6. **Sentence surgery** (medium/strong). Long compound sentences split at `, and`, `, so`, `; ` and participial tails (`, making` → `. That makes`). Split points are chosen to leave a *short* clause where possible, because that is what creates rhythm. Splits that would leave a fragment (`And being honest…`) are skipped. Paragraphs over ~110 words get broken in two.
7. **Short-sentence joins** (strong). Two very short sentences starting with a pronoun get folded into one compound sentence, then openers are varied with markers the detector does not count as machine transitions.

The reasoning behind each pass, and the research it comes from, is in
[docs/HOW-HUMANS-WRITE.md](docs/HOW-HUMANS-WRITE.md). The wider detector and
humanization literature — what attacks work, what has been defended against,
and why rule-based rewriting is the weak end of the curve — is reviewed in
[docs/DETECTION-RESEARCH.md](docs/DETECTION-RESEARCH.md).

Levels: `light` = passes 1–4, `medium` = + splits, `strong` = + joins and openers. Everything is seeded and deterministic: the same input and seed produce byte-identical output. `--json` returns a count of what each pass actually changed, and the UI renders it as chips.

The humanizer is honest about its own effect: it re-scores the result, and both the CLI and UI show `before → after`. On the sample in the screenshots: **87.2 → 34.4** at medium.

## Honest limits

This is the part that matters most, so read it twice.

- **A score is a style hint, not an authorship verdict.** Detectors disagree with each other constantly. This tool, GPTZero, Turnitin, and a language model's own guess can hand you four different answers on the same paragraph. Any tool claiming 99% accuracy on AI detection is selling something.
- **This is not built to beat a specific detector, and it won't.** The
  [research review](docs/DETECTION-RESEARCH.md) summarises why: the only
  technique with published success against commercial detectors is
  sequence-level paraphrase by a large language model, and even that is being
  closed off by adversarial training and watermarks. GPTZero's public documentation describes a deep-learning sentence classifier plus a "Paraphraser Shield" trained against exactly this kind of rewriting. A rules engine changes surface style; it does not change another model's probability score for the text. If a detector still says "AI" after a rewrite, that is expected, and [docs/HOW-HUMANS-WRITE.md](docs/HOW-HUMANS-WRITE.md) explains what it is reacting to and what a rewriter can't reach.
- **No invisible-character games.** Zero-width spaces, homoglyphs and similar steganography are not implemented here and will not be. They are detection evasion rather than writing improvement, they break copy-paste, and they are exactly what the `[hidden]`-style hacks deserve.
- **Rewrite quality is bounded by the rules.** It preserves meaning, but rule-based edits can produce stiff or slightly odd phrasing. Read the output. The rulebook is small enough to audit; if a rule makes bad text, delete the rule.
- **Do not use it to misrepresent authorship.** Cleaning up your own draft, tightening your tone, or checking whether your writing *looks* machine-generated are all fine. Submitting work that claims an author it does not have is not, and the tool is not designed to be good at that.
- Not for: code detection, non-English text (the lexicons are English), or anything where "78% AI" would be treated as evidence.

## Project layout

```
topframe/
  text.py        segmentation, tokenising, contraction matching
  features.py    the 16 statistics
  detect.py      anchors, weights, logistic, per-sentence explanations
  humanize.py    the rewrite pipeline and change counters
  lexicons.py    every word list and rule, in plain data
  server.py      stdlib http.server, loopback only, two JSON endpoints
  ui/            index.html, app.css, app.js — no framework, no build step
  cli.py         argparse front end, JSON mode, colours, exit codes
docs/            HOW-HUMANS-WRITE.md — the research behind the rules
packaging/macos/ install-app.sh builds /Applications/Topframe.app
tests/           49 unit, server and CLI tests, run with the stdlib
bench/           measure.py reproduces the memory table
assets/          screenshots used above
```

Roughly 3,600 lines including tests, UI and docs. Most of the Python is `lexicons.py`, which is data.

## Development

```sh
make test    # python3 -m unittest discover -s tests -v
make bench   # score movement + peak RSS
make serve   # local UI on 127.0.0.1:8765
make app     # build and install Topframe.app
```

The tests check the range the scores land in, that a rewrite cuts at least 25 points, that no cliché survives a strong pass, that paragraph and bullet structure is preserved, that output is deterministic and idempotent, that split points never produce fragments, that the HTTP API validates input, and that the CLI flag contract holds.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the kinds of change this project wants.

## Contributors

- [@samckaplan](https://github.com/samckaplan)
- [@ollama123](https://github.com/ollama123)

## License

MIT. Do what you like; attribution is nice.
# topframe

**A tiny AI-text detector and rule-based humanizer. No model, no GPU, no network, no 4 GB download.**

Every detector and "humanizer" I looked at ships a fine-tuned transformer: gigabytes of weights, a long model download, and a few gigs of RAM before it reads a single word. `topframe` does the job with a readable, dependency-free Python package. It measures 16 stylometric features, explains its score signal by signal, and rewrites the surface patterns with an explicit rulebook you can read in one sitting.

It runs in **~11 MB of RAM** and finishes a normal article in **under 5 milliseconds**.

```
$ topframe detect essay.txt
████████████████████████░░░░   87.2 / 100  likely AI
155 words · 8 sentences · confidence 0.70

signals
  sentence-length variance         0.18 cv       ai       16%
  cliche phrases                   6.45 /100w    ai       15%
  transition openers               4.52 /100w    ai       10%
  contractions                     0.65 /100w    ai       10%
  sentences near mean length       0.50 share    ai        5%
  mean sentence length            19.38 words    human     8%
  punctuation variety              2.00 kinds    ai        4%
  uniform sentence starts          1.00 share    ai        4%
  ...

suspect sentences
  1. "Moreover, it is important to note that a comprehensive understanding of these tools is essent..."
     cliche: it is important to note, comprehensive understanding · formulaic opener: moreover · no contractions
```

Then:

```
$ topframe humanize essay.txt --level strong
Artificial intelligence has become a key force in reshaping how companies approach writing. And the
integration of these systems into everyday workflows, from drafting emails to summarizing reports, has
unlocked huge levels of efficiency. Plus, note that a full picture of these tools is key to building
collaboration and pushing new ideas across teams.
...
```

Same document, re-scored: **87.2 → 34.7**.

---

## Install

Nothing to install, if you have Python 3.9+:

```sh
git clone https://github.com/samckaplan/topframe
cd topframe
python3 -m topframe --version
```

Or install the `topframe` command:

```sh
pip install .
topframe --version
```

There are **no dependencies**. `pip install` pulls down one small pure-Python package and nothing else.

## Use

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

Measured on a 2020 MacBook Air (Python 3.9, one process per row). "Peak RSS" is the whole process, interpreter included. A bare `python3 -c pass` is 7.8 MB, so the tool itself adds about **3 MB**.

| Input | Words | `detect` | `humanize` | Peak RSS |
| --- | ---: | ---: | ---: | ---: |
| 1.2 KB article | 155 | 1.1 ms | 7.7 ms | **10.6 MB** |
| 9.3 KB essay | 1,240 | 4.3 ms | 20.7 ms | **10.8 MB** |
| 69.5 KB long read | 9,300 | 26.5 ms | 128 ms | **13.0 MB** |
| 695 KB book | 93,000 | 263 ms | 1.27 s | **35.8 MB** |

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

1. **Contractions.** `it is → it's`, `do not → don't`, and about 30 more.
2. **Plain words.** 120+ phrase rules: `delve into → dig into`, `leverage → use`, `a myriad of → a lot of`, `underscore → show`, `utilize → use`, `in order to → to`.
3. **Cliché removal.** `Furthermore, → And`, `In conclusion, → So,`, `It is important to note that → Note that`, `In today's fast-paced world, → (gone)`.
4. **Dash cleanup.** Em dashes become commas, which also removes a well-known model tell.
5. **Sentence surgery** (medium/strong). Long compound sentences are split at `, and`, `, so`, `; ` and participial tails (`, making` → `. That makes`), which raises sentence-length variance without breaking grammar.
6. **Opener variation** (strong). Short sentences get a human discourse marker (`Honestly,`, `That said,`) — only markers that the detector does *not* count as machine transitions, so the rewrite never scores worse.

Levels: `light` = passes 1–4, `medium` = + splits, `strong` = + openers. Everything is seeded and deterministic: the same input and seed produce byte-identical output. `--json` returns a count of what each pass actually changed.

The humanizer is honest about its own effect: it re-scores the result, and the CLI prints `before → after`.

## Honest limits

This is the part that matters most, so read it twice.

- **A score is a style hint, not an authorship verdict.** Detectors disagree with each other constantly. GPTZero, Turnitin, a language model's own guess and this tool can hand you four different answers on the same paragraph. Any tool claiming 99% accuracy on AI detection is selling something.
- **"Beats ChatGPT's detector" is not a stable claim, for anyone.** Commercial detectors are retrained against rewriters. Today's trick is tomorrow's training example. `topframe` reduces the surface tells that show up in this kind of analysis; it does **not** guarantee a pass against any specific product, and it never will.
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
  cli.py         argparse front end, JSON mode, colours, exit codes
tests/           30 unit + CLI tests, run with the stdlib
bench/           measure.py reproduces the table above
```

Roughly 1,700 lines including tests and docs. Most of it is `lexicons.py`, which is data.

## Development

```sh
make test    # python3 -m unittest discover -s tests -v
make bench   # score movement + peak RSS
```

The tests check the range the scores land in (AI fixture > 70, human fixture < 25), that a rewrite cuts at least 25 points, that no cliché survives a strong pass, that paragraph and bullet structure is preserved, that output is deterministic and idempotent, and that the CLI flag contract holds.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the three kinds of change this project wants.

## Contributors

- [@samckaplan](https://github.com/samckaplan)
- [@ollama123](https://github.com/ollama123)

## License

MIT. Do what you like; attribution is nice.
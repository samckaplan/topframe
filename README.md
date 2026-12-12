# ai-humanizer

**Local rewriting with lightweight rules and optional Hugging Face Humanizer models.**

`ai-humanizer` takes text that reads like a model wrote it and edits the surface
patterns: clichés, inflated vocabulary, uniform rhythm, em-dash soup, missing
contractions. Every change is a rule you can read in `ai_humanizer/lexicons.py`, so
Quick rules do not use a model or network.

![ai-humanizer showing a local Open Humanizer 4B rewrite with the Clean and Diff tabs](assets/ui-rewrite.png)

Detection is deliberately **not** part of this repo. A rewriter should not be
graded by the logic it optimises, so scoring lives in a separate project:
[topframe-detect](https://github.com/samckaplan/topframe-detect).

## Install

Quick rules need only Python 3.9+. Model mode needs a recent Ollama install.

```sh
git clone https://github.com/samckaplan/ai-humanizer
cd ai-humanizer
./bin/ai-humanizer --version
./bin/ai-humanizer serve          # web UI on 127.0.0.1:8765
```

Or install the command:

```sh
python3 -m venv ~/.venvs/ai-humanizer && ~/.venvs/ai-humanizer/bin/pip install .
~/.venvs/ai-humanizer/bin/ai-humanizer humanize draft.txt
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

Paste a draft, select **Quick rules** or **Local model**, then select **Humanize**.
Review the clean rewrite or word-level diff. Copy the result, download it, or
use it as the next draft. Quick rules also count the edits from each pass.

## Local models

1. Install [Ollama](https://ollama.com/download). Set
   [local-only mode](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features)
   and restart Ollama. For a terminal-started server, use `OLLAMA_NO_CLOUD=1 ollama serve`.
2. Pull one model from the table. The pull downloads weights. Rewrites run on your machine.
3. In the editor, choose **Local model**. Supported installed models appear automatically.
   Use **Refresh** after installing one. For the CLI, run `ai-humanizer models` and
   `ai-humanizer humanize draft.txt --model NAME`.

| Model | Download | Install |
| --- | ---: | --- |
| [Open Humanizer 4B](https://huggingface.co/akhaliq/open-humanizer-4b) (Q4_K_M) | ~2.5 GB | `ollama pull hf.co/akhaliq/open-humanizer-4b:Q4_K_M` |
| [GoHumanize 4B](https://huggingface.co/gohumanize/gohumanize-open-humanizer) (Q4_K_M) | ~2.5 GB | `ollama pull hf.co/gohumanize/gohumanize-open-humanizer:Q4_K_M` |
| [Original Humanizer 12B](https://huggingface.co/jialinyyzz/humanizer) (Q4_K_M) | ~7.6 GB | `ollama pull hf.co/jialinyyzz/humanizer:Q4_K_M` |

For an existing Feather GGUF, put `FROM ./humanizer-12b-Q8_0.gguf` (or the path
to another 12B quantization) in a `Modelfile`. Run
`ollama create feather-humanizer:12b -f Modelfile`. Select **Humanizer 12B · Feather** to use the original completion prompt and
sampling settings. See [NOTICE.feather](NOTICE.feather) for attribution.

The app checks that Ollama reports cloud features disabled before listing models
or sending drafts. The picker accepts the publisher repos above and the Feather
import alias. The default Ollama address is `127.0.0.1:11434`. For another local
port, start ai-humanizer with `AI_HUMANIZER_OLLAMA_PORT=YOUR_PORT`.
Model mode accepts drafts up to 6 KB (UTF-8) and flags detectable changes to
numbers, URLs, email addresses, or quotations. Review model output for
changes in meaning. The 4B options are English-focused. GoHumanize recommends
short passages and reports occasional dropped numbers in its own evaluation.
Quick rules remain available for longer drafts.

The compact picks use publisher-provided GGUF files. On December 11, 2026,
Hugging Face showed about 4,600 monthly downloads for Open Humanizer and 8,600
for GoHumanize. Download counts measure usage. The publishers report their
results on different test sets.

### Free-tier provider config

Run `ai-humanizer providers` for preconfigured endpoints for the publishers'
free Hugging Face demos, [Open Humanizer 4B](https://huggingface.co/spaces/akhaliq/open-humanizer-4b-demo)
and [Humanizer 12B](https://huggingface.co/spaces/jialinyyzz/humanizer). The
command detects `HF_TOKEN` without reading account data or printing credentials.
Demo availability and quotas depend on Hugging Face. Drafts are rewritten locally
even when a cloud token is present.

## What Quick rules do

A fixed pipeline of string passes, applied in order.

1. **Contractions.** `it is → it's`, `do not → don't`, `would have → would've`, 49 rules.
2. **Plain words.** ~185 substitutions: `delve into → dig into`, `leverage → use`, `serves as → is`, `prior to → before`.
3. **Cliché removal.** `Furthermore, → And`, `In conclusion, → So,`, `It is important to note that → Note that`. Comma-suffixed rules fire only at sentence start, so they cannot mangle a clause.
4. **Tightening.** Drops the optional "that" after 21 reporting verbs; deletes 14 over-used intensifiers, never after "a"/"an".
5. **Dash handling.** A short em-dash aside becomes a parenthetical; a dash introducing a clause becomes a semicolon.
6. **Sentence surgery** (medium/strong). Splits long compounds at `, and`, `, so`, `; ` and participial tails. Split points prefer leaving a *short* clause, and are skipped when either half wouldn't be a clause — so lists and compound subjects stay intact. Paragraphs over ~110 words get broken in two.
7. **Joins and openers** (strong). Two very short sentences starting with a pronoun get folded into one; a few sentences get a human discourse marker.

Levels: `light` = 1–5, `medium` = + splits, `strong` = + joins and openers.
Quick rules are seeded: same input and seed produce byte-identical output.

The reasoning and sources behind each rule are in
[docs/HOW-HUMANS-WRITE.md](docs/HOW-HUMANS-WRITE.md).

## Performance

Run `python3 bench/measure.py` to time medium-strength Quick Rules on the
sample fixture. This run used Python 3.14.3 on Apple Silicon. Peak RSS includes
the interpreter.

| Input | Words | Rewrite time | Peak RSS |
| --- | ---: | ---: | ---: |
| 1.2 KB | 155 | 2.6 ms | 25.0 MB |
| 9.3 KB | 1,240 | 20.4 ms | 25.0 MB |
| 69.5 KB | 9,300 | 154.8 ms | 25.1 MB |
| 694.9 KB | 93,000 | 1.46 s | 27.8 MB |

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
  server.py      stdlib http.server and editor endpoints
  local_models.py  local Ollama discovery, inference, and checks
  providers.py   cloud config discovery
  ui/            index.html, app.css, app.js — no framework, no build step
  cli.py         argparse front end, JSON mode, colours
tests/           unit, server and CLI tests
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

MIT. Feather completion prompt: Apache 2.0 ([notice](NOTICE.feather)).

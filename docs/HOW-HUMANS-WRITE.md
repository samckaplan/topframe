# How humans write, and what a rewriter can and cannot do about it

Notes behind the rules in `ai_humanizer/lexicons.py`. This is why the tool works
the way it does, and why it is not a detector bypass.

## What the detectors actually look at

The commercial ones are not reading for "delve" or em dashes. GPTZero's own
documentation describes:

- an **end-to-end deep learning** model trained on web, education and
  AI-generated corpora;
- a **sentence-by-sentence classifier** that returns a probability per sentence;
- a text run through a model to produce a **style fingerprint** (a list of
  numbers), after which a **decision boundary** separates the human and machine
  clusters — and those distributions *overlap*, which is why false positives and
  false negatives both exist;
- a **"Paraphraser Shield"** that explicitly defends against "tools looking to
  exploit AI detectors", including paraphrasing and homoglyph attacks.

So the thing being measured is mostly *a model's internal surprise at the
text* plus a learned style representation. A rule-based rewriter can change
surface style. It cannot change how a different model scores the text's
predictability, and it is the exact category the shield was trained against.

Two independent findings worth keeping in mind:

- GPT detectors **misclassify non-native English writing as AI** at high rates,
  and simple prompting strategies can bypass them (Liang et al., 2023). A
  "detected" result is not evidence of authorship.
- The HC3 study (Guo et al., 2023) collected human and ChatGPT answers to the
  same questions and found measurable linguistic differences — but also that
  detection accuracy varies heavily by domain, length and prompt.

## What is actually different about human writing

These are the differences that are robust enough to be worth encoding as rules.
Each one maps to something in this repo.

| Human trait | Machine tendency | What ai-humanizer does |
| --- | --- | --- |
| **Bursty sentence lengths** — a 4-word sentence next to a 34-word one | even 15–20 word march | prefers split points that leave a short clause; joins very short pairs; keeps some long sentences |
| **Contractions** — `it's`, `don't`, `would've` | almost none in formal output | 49 contraction rules, applied first |
| **Small, plain vocabulary** for ordinary ideas | `utilize`, `leverage`, `facilitate` | ~185 phrase substitutions |
| **Optional "that" dropped** — "shows the plan works" | "shows *that* the plan works" | drops "that" after 21 reporting verbs |
| **Fewer intensifiers** — "better", not "significantly better" | `highly`, `significantly`, `notably` | deletes 14 of them (never after "a"/"an") |
| **Irregular paragraph sizes** | uniform blocks | splits paragraphs over ~110 words at a sentence break |
| **Mixed punctuation** — parentheses, semicolons, colons | mostly commas and full stops | em-dash asides become parentheses; clause dashes become semicolons |
| **Stock phrases avoided** | "delve", "tapestry", "furthermore", "a testament to" | 60+ cliché patterns removed |
| **Specific examples, names, numbers, opinions** | generic claims, no specifics | **not implemented** — this needs facts, not rules |
| **Selection and judgement** — what to leave out | covers everything evenly | **not implemented** — this is authorship |

The last two are the important ones. A rules engine can rearrange the surface
of a text. It cannot add the specific detail, the opinion, the thing left out,
or the risk taken that make a piece feel written by a person.

## Why more rules will not flip a model-based detector

Two results from the detection literature make the ceiling explicit.

**Paraphrase, not word swaps, is what moves detectors.** Krishna et al. built
DIPPER, an 11B-parameter paraphrase model, and used it on output from three
LLMs. It evaded watermarking, **GPTZero**, DetectGPT and OpenAI's classifier —
for example dropping DetectGPT's detection accuracy from 70.3% to 4.6% at a 1%
false-positive rate. Their conclusion is the important part: the effective
attack is *sequence-level paraphrase by a large language model*, not
substituting individual words. Their defense is retrieval of previously
generated sequences, which caught 80–97% of paraphrased output.

**The detectors themselves are not reliable either.** OpenAI's own classifier
caught 26% of AI text at a 9% false-positive rate, and was withdrawn in July
2023 "due to its low rate of accuracy." Their limitations section says plainly
that AI-written text can be edited to evade classifiers and that neural
classifiers are poorly calibrated outside their training data.

Put together: a rules engine that changes a few percent of tokens is not the
mechanism that moves these models, and the mechanism that does move them is a
large paraphrase model. `ai-humanizer` deliberately contains no such model. It
cleans up prose; it does not produce an adversarial paraphrase, and it will not
beat GPTZero's paraphraser shield.

## What this means in practice

- Run the sibling detector, `topframe-detect`, and it will tell you which
  *measurable* patterns are still machine-like. That is a real, explainable
  signal, and it is kept separate so the rewriter is not grading itself.
- `ai-humanizer humanize` will meaningfully reduce those patterns on the page:
  clichés, inflated vocabulary, uniform rhythm, dash soup.
- It will **not** reliably flip a specific commercial detector, because that
  detector is a different model trained against this class of rewriting. If
  someone tells you their tool guarantees it, ask them what happens when the
  detector is retrained next month.
- The only reliable way to make a text read as yours is to actually work on it:
  cut a paragraph, add a specific example, disagree with something, remove the
  summary sentence. The tool can do the cleanup around that; it cannot do that.

## Sources

- GPTZero, *AI Detection Technology* — deep learning, sentence classifier,
  paraphraser shield: <https://gptzero.me/technology>
- GPTZero, *How AI Detection Works* — tokens, style fingerprints, overlapping
  distributions, decision boundary: <https://gptzero.me/how-it-works>
- Liang et al., *GPT detectors are biased against non-native English writers*
  (Patterns, 2023): <https://arxiv.org/abs/2304.02819>
- Guo et al., *How Close is ChatGPT to Human Experts? Comparison Corpus,
  Evaluation, and Detection* (HC3, 2023): <https://arxiv.org/abs/2301.07597>
- Krishna et al., *Paraphrasing evades detectors of AI-generated text, but
  retrieval is an effective defense* (NeurIPS 2023):
  <https://arxiv.org/abs/2303.13408>
- OpenAI, *New AI classifier for indicating AI-written text* — 26% true
  positives, 9% false positives, withdrawn July 2023:
  <https://openai.com/index/new-ai-classifier-for-indicating-ai-written-text/>
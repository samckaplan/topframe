# The detection / humanization research landscape

A review of the primary literature on how machine-text detectors work, what
attacks have been studied against them, and what the numbers actually say.
Written to inform the detector's design, not to serve as a bypass recipe.

## Three families of detectors

1. **Statistical / zero-shot.** Score text by how *surprising* it is to a
   language model. DetectGPT uses the curvature of log-probability around a
   passage; Binoculars compares perplexity under two models. No training data
   needed, but they need model access and are expensive to run.
2. **Trained classifiers.** Fine-tuned encoders (RoBERTa, DeBERTa, T5) on
   human/AI pairs. GPTZero describes an end-to-end deep model with a
   sentence-level classifier and a style-embedding "fingerprint";
   Ghostbuster chains several weak models into a feature vector and trains a
   classifier on top.
3. **Provenance / watermarking.** Alter generation so the output carries a
   statistical signature (token-sampling watermarks, semantic watermarks like
   SemField). Requires the generator's cooperation and survives less well than
   classifiers under editing.

Commercial products are usually hybrids, with a learned threshold tuned to
prefer false negatives (missing AI) over false positives (accusing humans).

## Attack classes, and what the evidence says

| Attack | Examples in the literature | Reported effect |
| --- | --- | --- |
| Surface perturbation | punctuation, spacing, synonyms, sentence splitting | Small. Detectors trained on RAID-style perturbations mostly absorb it. |
| Character injection | zero-width spaces, homoglyphs | Historically effective, now largely dead: normalising input at inference took zero-width detection from ~1% to ~97% TPR in one 2026 study. |
| Model paraphrase | DIPPER (11B), HIP, round-trip translation | The strongest published attack. DIPPER dropped DetectGPT from 70.3% to 4.6% accuracy at 1% FPR and also evaded GPTZero and OpenAI's classifier. A retrieval defense recovered 80–97%. |
| Human–AI hybrid editing | span-level rewrites, "AI polishing" | Detectors are weakest here; one 2026 dataset (SPEAR) found models "ineffective at identifying AI-generated spans". |

Two consistent results sit underneath that table:

- **Detectors are fragile in general.** RAID (ACL 2024) evaluated 12 open and
  closed detectors across 6M generations, 11 models, 8 domains and 11 attacks,
  and found they are "easily fooled by adversarial attacks, variations in
  sampling strategies, repetition penalties, and unseen generative models".
- **Detectors are also unreliable in the other direction.** OpenAI's own
  classifier caught only 26% of AI text at a 9% false-positive rate and was
  withdrawn in 2023 for low accuracy. GPT detectors have been shown to
  misclassify non-native English writers as AI at high rates (Liang et al.).

## Why a rule-based humanizer is the weak link

The numbers above separate two very different things:

- changing a few percent of tokens (this repo, and most "AI humanizer" apps);
- regenerating the whole sequence with another large model (DIPPER, HIP).

Detectors that beat the first class are easy to find; the second class is the
only one with published success against commercial detectors — and even it is
being closed off by adversarial training, input normalisation, contrastive
style regularisation and semantic watermarks.

There is also a result that undercuts the whole premise. In an ACL 2025 study,
five people who write with LLMs regularly classified 299 of 300 articles
correctly — **better than most commercial detectors, and robust to paraphrasing
and humanization**. The cues those readers described were not vocabulary lists
but "formality, originality, clarity". A rewriter that fools a classifier can
still read as machine-written to the person marking it.

## What follows from this

- A local, rule-based tool cannot reliably flip a model-based detector. That is
  a property of the attack class, not of the implementation.
- The only published technique with broad success is paraphrase by a large
  model, which is explicitly the thing this project does not implement.
- Detectors should not be treated as authorship evidence: their error rates,
  domain sensitivity and bias against non-native writers are documented.
- Writing that reads as a specific person — with specifics, opinions, omissions
  and risk — is what people actually recognise. That is not a rewriting
  operation.

## Sources

- Dugan et al., *RAID: A Shared Benchmark for Robust Evaluation of
  Machine-Generated Text Detectors* (ACL 2024): <https://arxiv.org/abs/2405.07940>
- Krishna et al., *Paraphrasing evades detectors of AI-generated text, but
  retrieval is an effective defense* (NeurIPS 2023):
  <https://arxiv.org/abs/2303.13408>
- Mitchell et al., *DetectGPT* (ICML 2023): <https://arxiv.org/abs/2301.11305>
- Verma et al., *Ghostbuster* (NAACL 2024): <https://arxiv.org/abs/2305.15047>
- Russell et al., *People who frequently use ChatGPT for writing tasks are
  accurate and robust detectors of AI-generated text* (ACL 2025):
  <https://arxiv.org/abs/2501.15654>
- Xu et al., *Base Models Look Human To AI Detectors* (2026):
  <https://arxiv.org/abs/2605.19516>
- Mady et al., *DeBERTa-ConPara* (AACL 2026): <https://arxiv.org/abs/2610.00883>
- Gumma et al., *SemField* (2026): <https://arxiv.org/abs/2610.11848>
- Shportko & Verbitsky, *Paraphrasing Attack Resilience of Various AI-Generated
  Text Detection Methods* (NAACL 2025 SRW): <https://arxiv.org/abs/2605.14240>
- Liang et al., *GPT detectors are biased against non-native English writers*
  (Patterns, 2023): <https://arxiv.org/abs/2304.02819>
- OpenAI, *New AI classifier for indicating AI-written text* (withdrawn):
  <https://openai.com/index/new-ai-classifier-for-indicating-ai-written-text/>
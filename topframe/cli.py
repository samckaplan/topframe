"""Command line interface for topframe."""

import argparse
import importlib
import json
import os
import resource
import sys
from typing import Optional

from . import __version__
from . import text as tx

# importlib rather than "from . import detect" because the package deliberately
# shadows the module names with the public functions in __init__.py.
detector = importlib.import_module(".detect", __package__)
humanizer = importlib.import_module(".humanize", __package__)

BANNER = "topframe"

_SAMPLE = (
    "In today's fast-paced world, leveraging AI tools has become a pivotal "
    "aspect of modern productivity. Furthermore, these solutions seamlessly "
    "integrate into existing workflows — enabling teams to unlock their full "
    "potential. Moreover, it is important to note that a comprehensive "
    "understanding of these systems plays a crucial role in fostering "
    "collaboration across departments. Additionally, organizations that "
    "embrace this transformative technology often experience a robust "
    "improvement in operational efficiency. In conclusion, the adoption of "
    "such cutting-edge platforms represents a testament to the ever-evolving "
    "landscape of digital transformation, and it is worth noting that early "
    "adopters consistently report significant gains in both velocity and "
    "alignment, which underscores the importance of a holistic approach."
)


class Style:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def _wrap(self, code: str, text: str) -> str:
        if not self.enabled:
            return text
        return "\x1b[%sm%s\x1b[0m" % (code, text)

    def dim(self, t: str) -> str:
        return self._wrap("2", t)

    def bold(self, t: str) -> str:
        return self._wrap("1", t)

    def green(self, t: str) -> str:
        return self._wrap("32", t)

    def yellow(self, t: str) -> str:
        return self._wrap("33", t)

    def red(self, t: str) -> str:
        return self._wrap("31", t)

    def cyan(self, t: str) -> str:
        return self._wrap("36", t)


def _use_colour() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _read_source(path: Optional[str]) -> str:
    if path in (None, "-"):
        return sys.stdin.read()
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def _bar(score: float, width: int = 28) -> str:
    filled = int(round(score / 100 * width))
    return "\u2588" * filled + "\u2591" * (width - filled)


def _score_colour(style: Style, score: float) -> str:
    if score < 40:
        return style.green
    if score < 60:
        return style.yellow
    return style.red


def _print_report(report: dict, style: Style) -> None:
    paint = _score_colour(style, report["score"])
    head = "%s  %s / 100" % (paint(_bar(report["score"])), paint("%5.1f" % report["score"]))
    print(head + "  " + style.bold(report["verdict"]))
    print(
        style.dim(
            "%d words · %d sentences · confidence %.2f"
            % (report["words"], report["sentences"], report["confidence"])
        )
    )

    if report["signals"]:
        print()
        print(style.bold("signals"))
        for signal in report["signals"]:
            ness = signal["ai_ness"]
            tag = style.red("ai") if ness >= 0.6 else style.green("human") if ness <= 0.4 else style.yellow("mixed")
            print(
                "  %-26s %10.2f %-8s %-6s %4.0f%%"
                % (
                    signal["label"],
                    signal["value"],
                    signal["unit"],
                    tag,
                    signal["weight"] * 100,
                )
            )

    if report["suspects"]:
        print()
        print(style.bold("suspect sentences"))
        for i, suspect in enumerate(report["suspects"], 1):
            snippet = suspect["text"]
            if len(snippet) > 96:
                snippet = snippet[:93] + "..."
            print('  %d. "%s"' % (i, snippet))
            print("     " + style.dim(" · ".join(suspect["reasons"])))

    if report["confidence"] < 0.5 and report["words"] >= 40:
        print()
        print(style.yellow("  note: under ~110 words the score is noisy. Feed it a page, not a tweet."))


def cmd_detect(args: argparse.Namespace) -> int:
    style = Style(_use_colour() and not args.json)
    text = _read_source(args.file)
    report = detector.detect(text)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        _print_report(report, style)
    if args.fail_over is not None and report["score"] >= args.fail_over:
        return 1
    return 0


def cmd_humanize(args: argparse.Namespace) -> int:
    text = _read_source(args.file)
    result = humanizer.humanize(text, level=args.level, seed=args.seed)

    if args.json:
        payload = dict(result)
        payload["before"] = detector.detect(text)["score"]
        payload["after"] = detector.detect(str(result["text"]))["score"]
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(str(result["text"]) + "\n")
    else:
        print(str(result["text"]))

    if not args.quiet and not args.json:
        changes = result["changes"]
        label = ", ".join("%s=%d" % (k, v) for k, v in sorted(changes.items())) or "no rules fired"
        print(
            "[topframe] level=%s  %s" % (args.level, label),
            file=sys.stderr,
        )
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    import time

    sample = _SAMPLE * args.repeat
    words = tx.word_count(sample)

    started = time.perf_counter()
    report = detector.detect(sample)
    detect_ms = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    rewritten = humanizer.humanize(sample, level="medium")["text"]
    humanize_ms = (time.perf_counter() - started) * 1000

    after = detector.detect(str(rewritten))["score"]

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_mb = peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024

    print("input        %d words (%d repeats)" % (words, args.repeat))
    print("detect       %.1f ms" % detect_ms)
    print("humanize     %.1f ms" % humanize_ms)
    print("score        %.1f -> %.1f after humanize" % (report["score"], after))
    print("peak RSS     %.1f MB" % peak_mb)
    print("python       %s" % sys.version.split()[0])
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from .server import serve

    return serve(
        host=args.host,
        port=args.port,
        open_browser=not args.no_open,
        verbose=args.verbose,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=BANNER,
        description="Tiny AI-text detector and rule-based humanizer. No models, no network.",
    )
    parser.add_argument("--version", action="version", version="topframe " + __version__)
    subs = parser.add_subparsers(dest="command", required=True)

    d = subs.add_parser("detect", help="score text for machine-writing signals")
    d.add_argument("file", nargs="?", help="path to a text file, or - for stdin")
    d.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    d.add_argument("--fail-over", type=float, default=None, metavar="N",
                   help="exit 1 when the score is >= N (for CI)")
    d.set_defaults(func=cmd_detect)

    h = subs.add_parser("humanize", help="rewrite text with deterministic rules")
    h.add_argument("file", nargs="?", help="path to a text file, or - for stdin")
    h.add_argument("--level", choices=sorted(humanizer.LEVELS), default="medium")
    h.add_argument("--seed", type=int, default=7, help="seed for the few randomised choices")
    h.add_argument("-o", "--output", help="write the result to a file")
    h.add_argument("--json", action="store_true", help="emit the rewrite and change counts as JSON")
    h.add_argument("-q", "--quiet", action="store_true", help="suppress the stderr summary")
    h.set_defaults(func=cmd_humanize)

    b = subs.add_parser("bench", help="show score movement and peak RSS on a sample")
    b.add_argument("--repeat", type=int, default=6, help="scale the built-in sample")
    b.set_defaults(func=cmd_bench)

    s = subs.add_parser(
        "serve",
        aliases=["ui"],
        help="open the local web UI (loopback only, no upload)",
    )
    s.add_argument("--host", default="127.0.0.1", help="interface to bind (default: loopback)")
    s.add_argument("--port", type=int, default=8765, help="port, 0 picks a free one")
    s.add_argument("--no-open", action="store_true", help="do not launch a browser")
    s.add_argument("-v", "--verbose", action="store_true", help="log every request")
    s.set_defaults(func=cmd_serve)

    return parser


def main(argv: Optional[list] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except FileNotFoundError as exc:
        print("topframe: cannot read %s" % exc.filename, file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
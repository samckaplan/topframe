"""Command line interface for ai-humanizer."""

import argparse
import importlib
import json
import os
import resource
import sys
from typing import Optional

from . import LocalModelError, __version__
from . import text as tx

# importlib rather than "from . import humanize" because the package shadows
# the module name with the public function in __init__.py.
humanizer = importlib.import_module(".humanize", __package__)

BANNER = "ai-humanizer"

_SAMPLE = (
    "In today's fast-paced world, leveraging AI tools has become a pivotal "
    "aspect of modern productivity. Furthermore, these solutions seamlessly "
    "integrate into existing workflows \u2014 enabling teams to unlock their full "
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


def _read_source(path: Optional[str]) -> str:
    if path in (None, "-"):
        return sys.stdin.read()
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def cmd_humanize(args: argparse.Namespace) -> int:
    text = _read_source(args.file)
    if args.model is not None:
        from .local_models import rewrite_with_model

        result = rewrite_with_model(text, args.model, level=args.level, seed=args.seed)
    else:
        result = humanizer.humanize(text, level=args.level, seed=args.seed)

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(str(result["text"]) + "\n")
    else:
        print(str(result["text"]))

    if not args.quiet and not args.json and args.model is not None:
        for warning in result["warnings"]:
            print("[ai-humanizer] " + warning, file=sys.stderr)
    elif not args.quiet and not args.json:
        changes = result["changes"]
        label = ", ".join("%s=%d" % (k, v) for k, v in sorted(changes.items())) or "no rules fired"
        print("[ai-humanizer] level=%s  %s" % (args.level, label), file=sys.stderr)
    return 0


def cmd_bench(args: argparse.Namespace) -> int:
    import time

    sample = _SAMPLE * args.repeat
    words = tx.word_count(sample)

    started = time.perf_counter()
    result = humanizer.humanize(sample, level="medium")
    elapsed = (time.perf_counter() - started) * 1000

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_mb = peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024

    print("input        %d words (%d repeats)" % (words, args.repeat))
    print("humanize     %.1f ms" % elapsed)
    print("changes      %d" % sum(result["changes"].values()))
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


def cmd_models(args: argparse.Namespace) -> int:
    from .local_models import installed_models

    for name in installed_models():
        print(name)
    return 0


def cmd_providers(args: argparse.Namespace) -> int:
    from .providers import cloud_presets

    print(json.dumps(cloud_presets(), indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=BANNER,
        description="Local rewriting with quick rules or a dedicated Humanizer model.",
    )
    parser.add_argument("--version", action="version", version="ai-humanizer " + __version__)
    subs = parser.add_subparsers(dest="command", required=True)

    h = subs.add_parser("humanize", help="rewrite text with quick rules or a local Humanizer model")
    h.add_argument("file", nargs="?", help="path to a text file, or - for stdin")
    h.add_argument("--model", metavar="NAME", help="use an installed Hugging Face Humanizer model")
    h.add_argument("--level", choices=sorted(humanizer.LEVELS), default="medium")
    h.add_argument("--seed", type=int, default=7, help="seed for the few randomised choices")
    h.add_argument("-o", "--output", help="write the result to a file")
    h.add_argument("--json", action="store_true", help="emit the rewrite and change counts as JSON")
    h.add_argument("-q", "--quiet", action="store_true", help="suppress the stderr summary")
    h.set_defaults(func=cmd_humanize)

    subs.add_parser("models", help="list supported local Humanizer models").set_defaults(func=cmd_models)
    subs.add_parser("providers", help="show free-tier cloud config without making requests").set_defaults(
        func=cmd_providers
    )

    b = subs.add_parser("bench", help="timing and peak RSS on a sample")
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
    except LocalModelError as exc:
        print("ai-humanizer: %s" % exc, file=sys.stderr)
        return 2
    except FileNotFoundError as exc:
        print("ai-humanizer: cannot read %s" % exc.filename, file=sys.stderr)
        return 2
    except BrokenPipeError:
        return 0
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())

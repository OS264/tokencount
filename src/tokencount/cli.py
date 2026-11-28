"""tokencount CLI – count lines, words, characters, estimate tokens and cost."""

import argparse
import json
import math
import pathlib
import sys
import unittest


# ---------------------------------------------------------------------------
# Token/cost helpers
# ---------------------------------------------------------------------------

DEFAULT_MODEL_RATES = {
    "gpt-4o-mini": 0.15,   # USD per 1M input tokens
    "claude-sonnet": 3.00,
    "gemini-flash": 0.75,
}

DEFAULT_MAX_CONTEXT = {
    "gpt-4o-mini": 128_000,
    "claude-sonnet": 200_000,
    "gemini-flash": 1_000_000,
}


def estimate_tokens(text: str) -> int:
    """Estimate token count using the heuristic: max(1, ceil(len(text) / 4)) for non-empty text, 0 for empty."""
    if not text:
        return 0
    return math.ceil(len(text) / 4)


def compute_cost(token_count: int, model: str, cost_per_1m: float | None = None) -> float:
    """Calculate estimated cost in USD for the given token count."""
    if cost_per_1m is not None:
        rate = cost_per_1m
    elif model in DEFAULT_MODEL_RATES:
        rate = DEFAULT_MODEL_RATES[model]
    else:
        rate = DEFAULT_MODEL_RATES["gpt-4o-mini"]
    return (token_count / 1_000_000) * rate


def get_max_context(model: str) -> int:
    """Return the default max context tokens for the given model."""
    return DEFAULT_MAX_CONTEXT.get(model, DEFAULT_MAX_CONTEXT["gpt-4o-mini"])


# ---------------------------------------------------------------------------
# File / stdin reading
# ---------------------------------------------------------------------------

def read_input(path: pathlib.Path | None, use_stdin: bool) -> str:
    """Read text from a file or stdin."""
    if use_stdin:
        return sys.stdin.read()
    if path is None:
        raise SystemExit("Error: no input provided")
    return path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# Directory scanning
# ---------------------------------------------------------------------------

def scan_directory(root: pathlib.Path, extensions: tuple[str, ...] | None) -> list[pathlib.Path]:
    """Recursively scan root for files, optionally filtering by extensions."""
    files: list[pathlib.Path] = []
    for entry in root.rglob("*"):
        if entry.is_file():
            if extensions is None:
                files.append(entry)
            else:
                suffix = entry.suffix.lower()
                if suffix in extensions:
                    files.append(entry)
    return sorted(files)


# ---------------------------------------------------------------------------
# Core counting
# ---------------------------------------------------------------------------

def count_text(text: str, model: str, cost_per_1m: float | None, max_context: int | None) -> dict:
    """Count lines, words, chars, tokens, and cost for a piece of text. Check context limit."""
    token_count = estimate_tokens(text)

    if max_context is not None and token_count > max_context:
        warning = {
            "warning": f"Token count ({token_count}) exceeds max context ({max_context}) for model {model}"
        }
        return {**warning, "error": True}

    lines = text.splitlines()
    line_count = len(lines)
    # If text is non-empty and doesn't end with newline, the last line is still a line
    # splitlines() already handles this correctly for our purposes
    word_count = sum(len(line.split()) for line in lines)
    char_count = len(text)

    rate = DEFAULT_MODEL_RATES.get(model, DEFAULT_MODEL_RATES["gpt-4o-mini"])
    if cost_per_1m is not None:
        rate = cost_per_1m
    cost = compute_cost(token_count, model, cost_per_1m)

    return {
        "lines": line_count,
        "words": word_count,
        "characters": char_count,
        "tokens": token_count,
        "cost_usd": round(cost, 6),
        "model": model,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="tokencount",
        description="Count lines, words, characters, estimate token count and cost for input files or stdin.",
    )
    parser.add_argument("paths", nargs="*", help="File paths or directories to process; use '-' for stdin")
    parser.add_argument(
        "--model",
        default="gpt-4o-mini",
        choices=list(DEFAULT_MODEL_RATES.keys()) + ["custom"],
        help="Model name for rate lookup (default: gpt-4o-mini)",
    )
    parser.add_argument(
        "--cost-per-1m",
        type=float,
        default=None,
        help="Override USD per 1M input tokens (default uses model preset)",
    )
    parser.add_argument(
        "--max-context",
        type=int,
        default=None,
        help="Maximum token limit; if exceeded, warning and exit code 1",
    )
    parser.add_argument(
        "--ext",
        type=str,
        default=None,
        help="Comma-separated file extensions to include when scanning directories (e.g. .py,.ts,.md)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output structured JSON report",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    # Determine max context
    max_context = args.max_context
    if max_context is None:
        max_context = get_max_context(args.model)

    # Parse extensions
    extensions: tuple[str, ...] | None = None
    if args.ext is not None:
        extensions = tuple(e.strip() for e in args.ext.split(",") if e.strip())

    # Handle input paths
    has_error = False

    # If there are paths arguments, process them; otherwise read from stdin if no paths
    if args.paths:
        for path_str in args.paths:
            path = pathlib.Path(path_str)

            if path_str == "-":
                # stdin
                try:
                    text = read_input(None, use_stdin=True)
                except KeyboardInterrupt:
                    print("\nOperation cancelled.", file=sys.stderr)
                    return 1
                result = count_text(text, args.model, args.cost_per_1m, max_context)
                if result.get("error"):
                    print(result["warning"], file=sys.stderr)
                    return 1
                if args.json:
                    print(json.dumps(result, ensure_ascii=False))
                else:
                    print(f"Lines: {result['lines']}")
                    print(f"Words: {result['words']}")
                    print(f"Characters: {result['characters']}")
                    print(f"Tokens: {result['tokens']}")
                    print(f"Cost (USD): {result['cost_usd']}")
                continue

            if not path.exists():
                print(f"Error: path does not exist: {path_str}", file=sys.stderr)
                has_error = True
                continue

            if path.is_file():
                try:
                    text = path.read_text(encoding="utf-8")
                except Exception as e:
                    print(f"Error reading {path_str}: {e}", file=sys.stderr)
                    has_error = True
                    continue
                result = count_text(text, args.model, args.cost_per_1m, max_context)
                if result.get("error"):
                    print(result["warning"], file=sys.stderr)
                    return 1
                if args.json:
                    print(json.dumps(result, ensure_ascii=False))
                else:
                    print(f"File: {path_str}")
                    print(f"Lines: {result['lines']}")
                    print(f"Words: {result['words']}")
                    print(f"Characters: {result['characters']}")
                    print(f"Tokens: {result['tokens']}")
                    print(f"Cost (USD): {result['cost_usd']}")

            elif path.is_dir():
                files = scan_directory(path, extensions)
                if not files:
                    print(f"No files found in {path} (matching extensions: {args.ext or 'all'})")
                    continue
                for f in files:
                    try:
                        text = f.read_text(encoding="utf-8")
                    except Exception as e:
                        print(f"Error reading {f}: {e}", file=sys.stderr)
                        has_error = True
                        continue
                    result = count_text(text, args.model, args.cost_per_1m, max_context)
                    if result.get("error"):
                        print(result["warning"], file=sys.stderr)
                        return 1
                    if args.json:
                        print(json.dumps(result, ensure_ascii=False))
                    else:
                        print(f"File: {f}")
                        print(f"Lines: {result['lines']}")
                        print(f"Words: {result['words']}")
                        print(f"Characters: {result['characters']}")
                        print(f"Tokens: {result['tokens']}")
                        print(f"Cost (USD): {result['cost_usd']}")
    else:
        # No paths given — read from stdin
        try:
            text = read_input(None, use_stdin=True)
        except KeyboardInterrupt:
            print("\nOperation cancelled.", file=sys.stderr)
            return 1
        result = count_text(text, args.model, args.cost_per_1m, max_context)
        if result.get("error"):
            print(result["warning"], file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(result, ensure_ascii=False))
        else:
            print(f"Lines: {result['lines']}")
            print(f"Words: {result['words']}")
            print(f"Characters: {result['characters']}")
            print(f"Tokens: {result['tokens']}")
            print(f"Cost (USD): {result['cost_usd']}")

    return 0 if not has_error else 1


# ---------------------------------------------------------------------------
# Unittest support
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    sys.exit(main())
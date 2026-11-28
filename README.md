# tokencount

A Python CLI tool to count lines, words, characters, estimate token count and cost for input files or stdin.

## Installation

```bash
pip install -e .
```

## Usage

```bash
tokencount [paths...] [options]
```

### Options

| Option | Description |
|---|---|
| `--model <name>` | Model name for rate lookup. Default: `gpt-4o-mini`. Choices: `gpt-4o-mini`, `claude-sonnet`, `gemini-flash`. |
| `--cost-per-1m <float>` | Override USD per 1M input tokens. |
| `--max-context <int>` | Maximum token limit. Exceeding it produces a warning and exit code 1. |
| `--ext <extensions>` | Comma-separated file extensions to include when scanning directories (e.g. `.py,.ts,.md`). |
| `--json` | Output structured JSON report. |

### Input

- File paths or directories (recursively scanned)
- Use `-` to read from stdin

### Output (default human-readable)

```
Lines: 7
Words: 42
Characters: 298
Tokens: 75
Cost (USD): 0.011250
```

### Output (`--json`)

```json
{
  "lines": 7,
  "words": 42,
  "characters": 298,
  "tokens": 75,
  "cost_usd": 0.011250,
  "model": "gpt-4o-mini"
}
```

## License

MIT
# Canary build spec: `wordkit`

A tiny pure-Python 3 package (stdlib only, Python 3.8+) built from scratch in an
empty folder. It has three independent modules plus a CLI, so the work can be
split across parallel workers, each owning separate files.

Files to create (nothing else):

- `wordkit/__init__.py`  re-exports the public functions
- `wordkit/tokens.py`    `tokenize`, `sentences`
- `wordkit/stats.py`     `word_count`, `top_words`, `avg_word_length`
- `wordkit/fmt.py`       `as_table`, `as_json`
- `wordkit/__main__.py`  the CLI

## Interfaces

```
wordkit/tokens.py:  def tokenize(text: str) -> list[str]
wordkit/tokens.py:  def sentences(text: str) -> list[str]
wordkit/stats.py:   def word_count(tokens: list[str]) -> int
wordkit/stats.py:   def top_words(tokens: list[str], n: int = 3) -> list[tuple[str, int]]
wordkit/stats.py:   def avg_word_length(tokens: list[str]) -> float
wordkit/fmt.py:     def as_table(pairs: list[tuple[str, int]]) -> str
wordkit/fmt.py:     def as_json(report: dict) -> str
```

`wordkit/__init__.py` must export all seven names above (`from .tokens import ...`
etc.) and define `__all__` with exactly those seven names.

## tokens.py

### tokenize(text)

- A **word character** is any character `c` with `c.isalnum()` true, or `c == "'"`.
- A **word** is a maximal run of word characters. Every other character
  (spaces, punctuation, hyphens, underscores, dots) separates words.
- Each word is lowercased with `str.lower()`.
- Leading and trailing apostrophes are stripped from each word.
- Words that become empty are dropped.
- Result is in text order, duplicates kept.

Worked examples:

- `tokenize("Hello, World!")` -> `["hello", "world"]`
- `tokenize("Don't stop")` -> `["don't", "stop"]` (inner apostrophe kept)
- `tokenize("'quoted' rock 'n' roll")` -> `["quoted", "rock", "n", "roll"]`
- `tokenize("'' ' a")` -> `["a"]` (apostrophe-only runs become empty and drop)
- `tokenize("room101 well-known 3.14")` -> `["room101", "well", "known", "3", "14"]`
- `tokenize("Café NAÏVE")` -> `["café", "naïve"]`
- `tokenize("")` -> `[]`; `tokenize("  \n\t ")` -> `[]`

### sentences(text)

- A **boundary** is a position immediately after one or more of `.` `!` `?`
  where the next character is whitespace or the end of the text.
  A run such as `!!!` is one terminator; a `.` followed by a digit is not a boundary.
- Split the text at boundaries. The whitespace run at a boundary is consumed.
- Each piece keeps its own terminator characters.
- Each piece is stripped with `str.strip()`. Pieces that are empty afterwards are dropped.
- Internal whitespace (including newlines) is kept as-is.

Worked examples:

- `sentences("Hi there. How are you? Fine!")` -> `["Hi there.", "How are you?", "Fine!"]`
- `sentences("Wow!!! Really?")` -> `["Wow!!!", "Really?"]`
- `sentences("Pi is 3.14 exactly.")` -> `["Pi is 3.14 exactly."]` (no split at `3.14`)
- `sentences("no end here")` -> `["no end here"]` (no terminator: one sentence)
- `sentences("  First one.\n\n  Second one.  ")` -> `["First one.", "Second one."]`
- `sentences("")` -> `[]`; `sentences("   ")` -> `[]`

## stats.py

### word_count(tokens)

- Returns `len(tokens)`. `word_count([])` -> `0`.
- Example: `word_count(["a", "b", "a"])` -> `3`.

### top_words(tokens, n=3)

- Count occurrences of each distinct token.
- Sort by count descending, then by word ascending (plain string order).
- Return the first `n` as `(word, count)` tuples.
- If there are fewer than `n` distinct words, return all of them.
- `n <= 0` returns `[]`.

Worked examples (tokens `["b","a","c","a","b","d"]`):

- `top_words(tokens)` -> `[("a", 2), ("b", 2), ("c", 1)]`
- `top_words(["x", "y"], n=10)` -> `[("x", 1), ("y", 1)]`
- `top_words(["a"], n=0)` -> `[]`
- `top_words([])` -> `[]`

### avg_word_length(tokens)

- Mean of `len(word)` (character count) over all tokens, rounded with `round(x, 2)`.
- Empty input returns `0.0` (a float).

Worked examples:

- `avg_word_length(["a", "bb", "ccc"])` -> `2.0`
- `avg_word_length(["abc", "de"])` -> `2.5`
- `avg_word_length(["a", "b", "cc"])` -> `1.33` (4/3 rounded)
- `avg_word_length([])` -> `0.0`

## fmt.py

### as_table(pairs)

- Empty list -> `""`.
- Otherwise one line per pair, joined with `"\n"`. No trailing newline.
- Each line is `word.ljust(W) + " " + str(count).rjust(C)` where
  `W` is the longest word's length and `C` is the widest count's string length.

Worked example: `as_table([("cat", 3), ("a", 10)])` -> `"cat  3\na   10"`
(W = 3, C = 2).

### as_json(report)

- Returns `json.dumps(report, sort_keys=True, indent=2)` with default `ensure_ascii=True`.
  No trailing newline.

Worked example: `as_json({"b": 1, "a": [1, 2]})` returns the 2-space-indented text
`{`, `  "a": [`, `    1,`, `    2`, `  ],`, `  "b": 1`, `}` joined with `"\n"`.

## __main__.py (CLI)

Invocation: `python3 -m wordkit FILE [--top N] [--json]`

- `FILE` is read as UTF-8 text in full. `N` defaults to `3` and is an integer `>= 0`.
- Let `text` be the file contents, `tokens = tokenize(text)`, `top = top_words(tokens, N)`.
- **Table mode** (default): let `out = as_table(top)`. If `out` is non-empty, print it
  followed by one `"\n"`. If it is empty, print nothing. Exit code 0.
- **JSON mode** (`--json`): build the report
  `{"words": word_count(tokens), "sentences": len(sentences(text)),
    "avg_word_length": avg_word_length(tokens), "top": [[word, count], ...]}`
  (each `top` entry is a two-element list), print `as_json(report)` followed by one
  `"\n"`. Exit code 0.
- **Missing file**: if `FILE` does not exist, write a message containing the `FILE`
  argument exactly as given to stderr, write nothing to stdout, exit with code `2`.

Worked example. File content `The cat and the hat and the bat.\n`:

- Table mode with default N prints exactly `"the 3\nand 2\nbat 1\n"`.
- `--top 1` prints exactly `"the 3\n"`.
- `--json` prints the JSON of `{"words": 8, "sentences": 1, "avg_word_length": 3.0,
  "top": [["the", 3], ["and", 2], ["bat", 1]]}` (via `as_json`) plus `"\n"`.

Empty file (zero bytes): table mode prints nothing and exits 0; `--json` reports
`words` 0, `sentences` 0, `avg_word_length` 0.0, `top` [].

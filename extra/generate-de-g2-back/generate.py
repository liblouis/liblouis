#!/usr/bin/env python3
#
# Copyright (C) 2026 basilp
#
# Copying and distribution of this file, with or without modification,
# are permitted in any medium without royalty provided the copyright
# notice and this notice are preserved. This file is offered as-is,
# without any warranty.
"""Generate tables/de-g2-back.cti, the backward rules for German contracted braille.

See README.md for how it works, the sources and their licences.
"""

import argparse
import ctypes
import hashlib
import re
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
TEXTS = HERE / "texts"

MAX_CELLS = 6      # longest word part, in cells
MIN_WORDS = 2      # a word part must occur in this many different words ...
PURITY = 0.7       # ... and stand for the same letters in this share of them,
KNOWN = 0.3        # or in this share, if it is a contraction in de-g2-core.cti
PRIOR = 3          # words to add in favour of the contractions in de-g2-core.cti
MIN_COUNT = 2      # a whole word gets its own rule if it occurs this often
MIN_QUOTE = 100    # test a word before “ (dots 236, like "te") if it occurs this often

WORD = re.compile(r"[a-zäöüß]+(?:'[a-zäöüß]{1,2}(?![a-zäöüß]))?", re.I)

# The same with an opening or a closing mark, for words that look like one
MARKED = re.compile(r"""(?<![^\s])(?:["(][a-zäöüß]+(?=\s)|[a-zäöüß]+[.,;:?!)"]{1,2}(?=\s))""", re.I)
WORD_MARKS = re.compile(r"""([a-zäöüß]+)([.,;:?!)"]+)""")
OPENING = {'"': "⠦", "(": "⠶"}
CLOSING = {".": "⠄", ",": "⠂", ";": "⠆", ":": "⠒", "?": "⠢", "!": "⠖", ")": "⠶", '"': "⠴"}

# The cells that header.txt marks with virtual dots
VIRTUAL = {"\\s\\x2013": "36d", "/": "2d", "]": "6d-2356", "\\x2019": "6d-356", "\\x2018": "6d-236"}

MARKS = {cell: mark for mark, cell in CLOSING.items()}

# Cells that are closing punctuation at the end of a word. liblouis looks past
# them when it decides whether a word ends, see isEndWord().
PUNCT = frozenset("⠂⠄⠒⠆⠢⠖⠴⠶⠦")
# Cells that are only used in the lower part of the cell
LOW = PUNCT | frozenset("⠤⠠")

TE = "⠦"   # "te", the only one that is common at the end of a word

LETTERS = {}
for _line in ("a1 b12 c14 d145 e15 f124 g1245 h125 i24 j245 k13 l123 m134 n1345 "
              "o135 p1234 q12345 r1235 s234 t2345 u136 v1236 w2456 x1346 y13456 "
              "z1356 ä345 ö246 ü1256 ß2346").split():
    LETTERS[chr(0x2800 + sum(1 << int(d) - 1 for d in _line[1:]))] = _line[0]
DIGITS = "⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚"
NUMBER_SIGN = "⠼"
CAPITALS = "⠨⠘"   # indicators in de-g2-detailed.ctb, "ck" and "ig" after a letter


def log(message):
    print(message, file=sys.stderr)


def with_marks(cells, marks):
    """The ways to write a word with these closing marks after it."""
    ways = [cells]
    for mark in marks:
        # “ becomes dots 236, although it is the closing mark in German
        ways = [w + c for w in ways for c in (("⠴", "⠦") if mark == '"' else CLOSING[mark])]
    return ways


def dots(cells):
    return "-".join("".join(str(i + 1) for i in range(6) if ord(c) - 0x2800 >> i & 1)
                    for c in cells)


class Louis:
    """The few liblouis calls that are needed, without the Python bindings."""

    def __init__(self, library, tables):
        self.lib = ctypes.CDLL(str(library))
        self.lib.lou_setLogLevel(40000)
        self.width = self.lib.lou_charSize()
        self.encoding = {2: "utf-16-le", 4: "utf-32-le"}[self.width]
        self.tables = tables

    def forward(self, text, table="de-g2.ctb"):
        """Return the braille and, for each cell, the letter it came from."""
        n, size = len(text), 6 * len(text) + 40
        inlen, outlen = ctypes.c_int(n), ctypes.c_int(size)
        out = ctypes.create_string_buffer(size * self.width)
        outpos, inpos = (ctypes.c_int * (n + 2))(), (ctypes.c_int * (size + 2))()
        if not self.lib.lou_translate(
                f"{self.tables}/unicode.dis,{self.tables}/{table}".encode(), text.encode(self.encoding) + b"\0" * 4,
                ctypes.byref(inlen), out, ctypes.byref(outlen),
                None, None, outpos, inpos, None, 0):
            sys.exit(f"liblouis could not translate {text!r}")
        cells = out.raw[:outlen.value * self.width].decode(self.encoding)
        return cells, list(inpos[:outlen.value])


def at_end(rest):
    """Whether liblouis thinks the word is over when these cells follow."""
    return all(c in PUNCT for c in rest)


class Decoder:
    """The part of the backward rule selection that matters inside a word.

    liblouis prefers the rule with the most cells plus letters, louis-rs the one
    with the most cells. A rule is only good if it wins in both.
    """

    def __init__(self):
        # position ("begin", "middle", "end", "word") -> cells -> letters
        self.rules = {k: {} for k in ("begin", "middle", "end", "word")}
        self.fallback = dict(LETTERS)
        self.exact = set()   # words that need a space or punctuation after them

    def step(self, cells, x, by_cells, part=None):
        """Return the letters of the rule that applies at x, and where it ends.

        part: cells are only the "begin", "middle" or "end" of a word.
        """
        n, best, rank = len(cells), None, None
        for y in range(x + 1, n + 1):
            last = part in (None, "end") and at_end(cells[y:])
            first = x == 0 and part in (None, "begin")
            kind = ("word" if last else "begin") if first else "end" if last else "middle"
            letters = self.rules[kind].get(cells[x:y])
            if letters is None:
                continue
            size = y - x
            r = (0, 0) if size == 1 else (size, 0) if by_cells else (size + len(letters), size)
            if rank is None or r > rank:
                best, rank = (letters, y), r
        if best:
            return best
        if part in (None, "end") and cells[x] in MARKS and at_end(cells[x + 1:]):
            return MARKS[cells[x]], x + 1
        return self.fallback.get(cells[x], "\ufffd"), x + 1

    def reads(self, cells, text, part=None):
        """Whether both programs read these cells as this text."""
        for by_cells in (False, True):
            x, out = 0, ""
            while x < len(cells):
                if out and out[-1] in CLOSING and at_end(cells[x:]):
                    letters, x = '"' if cells[x] == TE else MARKS[cells[x]], x + 1
                else:
                    letters, x = self.step(cells, x, by_cells, part)
                out += letters
            if out != text:
                return False
        return True


def get_books():
    """Download the books in books.tsv, unless they are there already."""
    TEXTS.mkdir(exist_ok=True)
    for line in (HERE / "books.tsv").read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        number, checksum = line.split("\t")[:2]
        path = TEXTS / f"pg{number}.txt"
        if not path.exists():
            log(f"downloading {path.name}")
            url = f"https://gutenberg.pglaf.org/cache/epub/{number}/pg{number}.txt"
            request = urllib.request.Request(url, headers={"User-Agent": "liblouis-tables"})
            with urllib.request.urlopen(request, timeout=60) as response:
                data = response.read()
            path.write_bytes(data)
            time.sleep(5)
        text = path.read_text(encoding="utf-8-sig")
        # leave out the Project Gutenberg header and licence, they change
        start = re.search(r"\*\*\* ?START OF.*?\*\*\*", text)
        stop = re.search(r"\*\*\* ?END OF", text)
        if not start or not stop:
            sys.exit(f"{path}: not a Project Gutenberg text")
        text = text[start.end():stop.start()].strip()
        if hashlib.sha256(text.encode()).hexdigest()[:16] != checksum:
            log(f"warning: {path.name} has changed, the result will differ a little")
        yield text.replace("_", "").replace("=", "")


def count_words():
    """Count the words, and the words with punctuation, ignoring case."""
    counts, marked = Counter(), Counter()
    for text in get_books():
        text = re.sub("[„“”»«]", '"', text.replace("’", "'"))
        counts.update(w.lower() for w in WORD.findall(text))
        marked.update(w.lower() for w in MARKED.findall(text))
    for text in own_words():
        for word in WORD.findall(text):
            counts[word.lower()] += MIN_COUNT
    return counts, marked


def own_words():
    lines = (HERE / "words.txt").read_text(encoding="utf-8").splitlines()
    return [word for line in lines if not line.startswith("#") for word in line.split()]


def abbreviations(louis):
    """Rules for the words in words.txt that have capitals, points or digits inside.

    They are spelled out, and "CDU" has other cells in de-g2-detailed.ctb.
    """
    for text in own_words():
        if not re.search(r"\w[A-Z0-9]|\.\w", text):
            continue
        for source, word, table in ((text.lower(), text.lower(), "de-g2.ctb"),
                                    (text, text.lower(), "de-g2.ctb"),
                                    (text, text, "de-g2-detailed.ctb")):
            cells = dots(louis.forward(source, table)[0])
            # see "letter and number" in header.txt
            cells = re.sub(r"(?<![0-9])6-3456", "6b-3456", cells)
            yield f"nofor word {word} {cells}"
            if "." not in text:   # before “
                yield f"nofor word {word}\\x0022 {cells}-236"


def core_rules(tables):
    """The contractions of de-g2-core.cti as (opcode, letters, cells)."""
    for line in (tables / "de-g2-core.cti").read_text(encoding="utf-8").splitlines():
        m = re.match(r"(?:noback )?(?:nocross )?(word|always|begword|midword|endword|"
                     r"midendword|begmidword|sufword|prfword)\s+([a-zäöüß]+)\s+([0-9ab-]+)\s", line)
        if m:
            cells = "".join(chr(0x2800 + sum(1 << int(d) - 1 for d in c if d.isdigit()))
                            for c in m[3].split("-"))
            yield m[1], m[2], cells


def spellings(lexicon):
    """The cells of each word, without the extra ones for "auf-"."""
    spelling = {}
    for cells, (word, _) in lexicon.items():
        spelling.setdefault(word, cells)
    return spelling


def collect(lexicon, marked):
    """Count what every sequence of cells stands for at each place in a word."""
    stats = {k: defaultdict(Counter) for k in ("begin", "middle", "end")}
    for cells, (word, starts) in lexicon.items():
        if "'" in word:
            continue
        n = len(cells)
        bounds = dict(starts)
        bounds[n] = len(word)
        for x in starts:
            for y in range(x + 1, min(n, x + MAX_CELLS) + 1):
                end = at_end(cells[y:])
                if x == 0 and end:
                    continue
                kind = "begin" if x == 0 else "end" if end else "middle"
                # None: the sequence ends inside a contraction
                stats[kind][cells[x:y]][
                    word[bounds[x]:bounds[y]] if y in bounds else None] += 1
    # Words with closing punctuation, so that "t?" is not taken for "tor"
    spelling = spellings(lexicon)
    for text in marked:
        m = WORD_MARKS.fullmatch(text)
        if not m or m[1] not in spelling:
            continue
        starts = lexicon[spelling[m[1]]][1]
        for cells in with_marks(spelling[m[1]], m[2]):
            for x in starts:
                if 0 < x and len(cells) - x <= MAX_CELLS:
                    stats["end"][cells[x:]][text[starts[x]:]] += 1
    return stats


def induce(lexicon, marked, tables, banned):
    """Find the word parts that are needed, shortest first."""
    stats = collect(lexicon, marked)
    decoder = Decoder()
    core = defaultdict(list)
    for opcode, text, cells in core_rules(tables):
        core[cells].append((opcode, text))
        if opcode == "always" and len(cells) > 1:
            for kind in stats:
                if kind != "end" or not set(cells) <= PUNCT:
                    stats[kind][cells][text] += PRIOR

    # Single cells: what they stand for most often in that place.
    totals = Counter()
    for kind in stats:
        for cells, meanings in stats[kind].items():
            if len(cells) == 1:
                for text, n in meanings.items():
                    if text:
                        totals[cells, text] += n
    for cell in {c for c, _ in totals}:
        text = max((n, t) for (c, t), n in totals.items() if c == cell)[1]
        # For a single cell liblouis takes the longest text first, whatever the
        # opcode. So this can only be a fallback if it is the shortest.
        others = [max((n, t) for t, n in stats[k][cell].items() if t)[1]
                  for k in stats if any(stats[k][cell])]
        others += [lexicon[cell][0]] if cell in lexicon else []
        if cell not in PUNCT and cell not in NUMBER_SIGN + CAPITALS + DIGITS and \
                all(len(t) >= len(text) for t in others):
            decoder.fallback[cell] = text
        else:
            decoder.fallback.pop(cell, None)

    shadowed = set()
    for length in range(1, MAX_CELLS + 1):
        for kind in stats:
            rules = decoder.rules[kind]
            new = {}
            candidates = {c: m for c, m in stats[kind].items() if len(c) == length}
            for cells, meanings in candidates.items():
                if (kind, cells) in banned or kind == "end" and set(cells) <= PUNCT and cells != TE:
                    continue
                if kind == "begin" and cells[0] == NUMBER_SIGN and \
                        (length == 1 or cells[1] in DIGITS):
                    continue   # this is a number
                total = sum(meanings.values())
                text, n = max(((t, n) for t, n in meanings.items() if t),
                              key=lambda i: (i[1], i[0]), default=(None, 0))
                for _, t in core.get(cells, ()):
                    if length > 1 and meanings[t] / total >= KNOWN:
                        text, n = t, meanings[t]   # spelled out is safer
                if not text:
                    continue
                known = any(t == text for _, t in core.get(cells, ()))
                if length > 1 and n / total < PURITY and not (known and n / total >= KNOWN):
                    continue
                if length > 1 and not known and n < MIN_WORDS:
                    continue
                if length == 1:
                    if decoder.fallback.get(cells) != text:
                        new[cells] = text
                    continue
                # not needed if the shorter rules get it right
                if not decoder.reads(cells, text, kind):
                    new[cells] = text
            rules.update(new)
    # rules that lose against a shorter one with more letters (liblouis only)
    for kind in ("begin", "middle", "end"):
        for cells, text in decoder.rules[kind].items():
            for y in range(2, len(cells)):
                k = kind if kind != "end" else "middle"
                other = decoder.rules[k].get(cells[:y])
                if other and y + len(other) >= len(cells) + len(text):
                    shadowed.add((k, cells[:y]))
    return decoder, shadowed


def add_words(decoder, lexicon, counts, marked):
    """Add a rule for each word that the other rules get wrong."""
    for cells, (word, _) in lexicon.items():
        if set(cells) <= LOW or cells[0] == NUMBER_SIGN and cells[1:2] and cells[1] in DIGITS:
            continue
        if counts[word] < MIN_COUNT and len(cells) > 2:
            continue
        if not decoder.reads(cells, word):
            decoder.rules["word"][cells] = word
    # "sonst!" is not "sonstan"
    spelling = spellings(lexicon)
    quoted = Counter({w + '"': 1 for w in spelling if counts[w] >= MIN_QUOTE and "'" not in w})
    for text, n in sorted((marked + quoted).items(), key=lambda i: len(i[0])):
        m = WORD_MARKS.fullmatch(text)
        if not m or m[1] not in spelling or n < MIN_COUNT and text not in quoted:
            continue
        cells = spelling[m[1]]
        if set(cells) <= LOW or cells[0] == NUMBER_SIGN and len(cells) > 1:
            continue
        for whole in with_marks(cells, m[2]):
            if any(whole[:k] in lexicon for k in range(len(cells) + 1, len(whole) + 1)) or \
                    decoder.reads(whole, text):
                continue
            if whole[-1] != "⠦":
                decoder.rules["word"][cells] = m[1]
            begin = decoder.rules["begin"]
            if not decoder.reads(whole, text) and \
                    not any(y + len(begin.get(whole[:y], "")) >= len(whole) + len(text)
                            for y in range(2, len(whole)) if whole[:y] in begin):
                decoder.rules["word"][whole] = text


def drop_rare(lexicon, counts, marked):
    """Drop words in "te" if the word without it before “ is more likely ("rte", "der“")."""
    share = sum(n for t, n in marked.items() if t[-1] == '"' and t[-2].isalpha()) / counts.total()
    for cells in [c for c in lexicon if c[-1] == TE and c[:-1] in lexicon]:
        stem = lexicon.get(cells[:-1], ("",))[0]
        if stem and max(marked[stem + '"'], share * counts[stem]) > counts[lexicon[cells][0]]:
            del lexicon[cells]


def build(lexicon, counts, marked, tables):
    banned = set()
    while True:
        decoder, shadowed = induce(lexicon, marked, tables, banned)
        if not shadowed - banned:
            break
        banned |= shadowed
    log(f"word parts: {sum(map(len, decoder.rules.values()))}, given up: {len(banned)}")

    # Whole words that the parts get wrong. A word rule can itself lose against
    # a shorter rule with more letters; then that one has to go.
    while True:
        words = decoder.rules["word"]
        words.clear()
        lost, before = set(), None
        # a new rule can spoil a word that was right before it, so look again
        while before != len(words):
            before = len(words)
            add_words(decoder, lexicon, counts, marked)
        for cells, word in decoder.rules["word"].items():
            for y in range(2, len(cells)):
                other = decoder.rules["begin"].get(cells[:y])
                if other and y + len(other) >= len(cells) + len(word):
                    lost.add(("begin", cells[:y]))
                other = decoder.rules["word"].get(cells[:y], "")
                if at_end(cells[y:]) and y + len(other) >= len(cells) + len(word):
                    decoder.exact.add(cells[:y])
        if not lost - banned:
            break
        banned |= lost
        decoder, shadowed = induce(lexicon, marked, tables, banned)
    log(f"whole words: {len(decoder.rules['word'])}")
    return decoder


def emit(decoder, lexicon, marked):
    yield "# Whole words"
    # Words made of low cells only: they look like punctuation, so they count
    # only after a space or an opening bracket or quotation mark.
    low = sorted((w, c) for c, (w, _) in lexicon.items() if set(c) <= LOW)
    either = defaultdict(list)   # "ihm." and '"des' have the same cells
    for word, cells in low:
        either[cells].append((float("inf"), word))
        for char, cell in OPENING.items():
            either[cell + cells].append((marked[char + word], char + word))
        for char, cell in CLOSING.items():
            either[cells + cell].append((marked[word + char], word + char))
    for cells, texts in either.items():
        text = max(texts)[1]
        # word and punctuation come out right without a rule, if nothing else fits
        if text[-1].isalpha() or len(texts) > 1:
            yield f"nofor after space word {text} {dots(cells)}".replace('"', "\\x0022")
    for word, cells in sorted((w, c) for c, w in decoder.rules["word"].items()):
        if cells in decoder.exact:
            # "gegenüber" would win against the longer "güte", as it has more letters
            yield f"nofor before space word {word} {dots(cells)}"
            for char, cell in CLOSING.items():
                # but not "besonderheit:" for "behalte"
                if not any(c.startswith(cells + cell) and at_end(c[len(cells):]) and w.isalpha()
                           for c, w in decoder.rules["word"].items()):
                    yield f"nofor word {word}{char} {dots(cells + cell)}".replace('"', "\\x0022")
            for char, cell in VIRTUAL.items():
                yield f"nofor word {word}{char} {dots(cells)}-{cell}"
        else:
            yield f"nofor word {word} {dots(cells)}".replace('"', "\\x0022")

    yield "\n# Parts of words"
    where = defaultdict(set)
    for kind in ("begin", "middle", "end"):
        for cells, text in decoder.rules[kind].items():
            where[text, cells].add(kind)
    names = {("begin",): "begword", ("middle",): "midword", ("end",): "endword",
             ("begin", "middle"): "begmidword", ("end", "middle"): "midendword"}
    for (text, cells), kinds in sorted(where.items()):
        kinds = sorted(kinds)
        if len(cells) == 1 and cells in DIGITS and "begin" in kinds:
            # not begword: that would also apply right after a number sign
            yield f"nofor sufword {text} {dots(cells)}"
            kinds.remove("begin")
        opcodes = [names[tuple(kinds)]] if tuple(kinds) in names else [names[(k,)] for k in kinds]
        for opcode in opcodes:
            yield f"nofor {opcode} {text} {dots(cells)}"

    yield "\n# Contractions where nothing above fits"
    for cell, text in sorted(decoder.fallback.items(), key=lambda i: i[1]):
        if len(text) > 1:
            yield f"nofor always {text} {dots(cell)}"


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--library", type=Path,
                   default=ROOT / "liblouis/.libs/liblouis.so", help="built liblouis")
    p.add_argument("--tables", type=Path, default=ROOT / "tables")
    p.add_argument("-o", "--output", type=Path, default=ROOT / "tables/de-g2-back.cti")
    args = p.parse_args()

    header = (HERE / "header.txt").read_text(encoding="utf-8")
    if not args.output.exists():   # de-g2.ctb does not load without it
        args.output.write_text(header, encoding="utf-8")
    counts, marked = count_words()
    log(f"words: {sum(counts.values())}, different: {len(counts)}")
    louis = Louis(args.library, args.tables)
    lexicon = {}
    for word in sorted(counts, key=lambda w: (-counts[w], w)):
        cells, origin = louis.forward(word)
        if "\u2800" in cells or any(not "\u2800" < c < "\u2840" for c in cells):
            continue
        if cells not in lexicon:   # homographs: the most frequent word wins
            starts = {i: o for i, o in enumerate(origin) if i == 0 or o > origin[i - 1]}
            lexicon[cells] = word, starts
    log(f"different braille words: {len(lexicon)}")
    drop_rare(lexicon, counts, marked)
    # "auf-" is written with the cells for "auf" in the middle of a word, and
    # "im-" is spelled out
    for opcode, text, cells in core_rules(args.tables):
        if opcode == "word":
            cells = louis.forward(text + "-")[0][:-1]
            if len(cells) > 1 and counts[lexicon.get(cells, ("",))[0]] < counts[text] / 1000:
                lexicon.pop(cells, None)   # "ihrm"
        if opcode in ("always", "word") and len(cells) > 1 and cells not in lexicon:
            lexicon[cells] = text, {0: 0}
            counts[text] += MIN_COUNT
    decoder = build(lexicon, counts, marked, args.tables)
    lines = ["# Abbreviations", *dict.fromkeys(abbreviations(louis)), ""]
    lines += emit(decoder, lexicon, marked)
    args.output.write_text(header + "\n" + "\n".join(lines) + "\n", encoding="utf-8")
    log(f"{args.output}: {sum(l.startswith('nofor') for l in lines)} rules")


if __name__ == "__main__":
    main()

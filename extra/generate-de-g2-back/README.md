# Backward rules for German contracted braille

`generate.py` makes `tables/de-g2-back.cti`, which `de-g2.ctb` and
`de-g2-detailed.ctb` use for back-translation. To run it, build liblouis and then:

    python3 extra/generate-de-g2-back/generate.py

It needs Python 3.8 or later and nothing else. If the built library is not
`liblouis/.libs/liblouis.so`, give its path with `--library`. The first run downloads the books
to `texts/` (about 65 MB, 15 minutes). After that it takes about two minutes.
The same books and the same forward rules give the same file.

The books come from https://gutenberg.pglaf.org, a mirror listed by Project
Gutenberg, with a pause of five seconds after each. Please don't change this to
www.gutenberg.org, which does not allow automated downloads.

Run it again after a change to the forward rules in `de-g2-core.cti`.

## How it works

1. Count the words in the books and translate each of them with `de-g2.ctb`.
2. For every sequence of up to six cells, count what it stands for at the
   beginning, in the middle and at the end of a word. If that is nearly always the
   same and the shorter rules get it wrong, it becomes a `begword`, `midword` or
   `endword` rule.
3. Words that are still read wrongly get a `word` rule.
4. Do the same for words with closing punctuation. The closing mark `“` is written
   with the cell for "te", so common words get a rule for that too (`der“`, not "derte").
5. Words in `words.txt` with capitals, points or digits inside (`GmbH`, `z.B.`,
   `CO2`) are spelled out and get a rule for each of the two tables.

liblouis and louis-rs choose between overlapping rules in different ways. A
rule is only taken if it gives the right result in both.

Two-letter contractions such as `zl` (zahl) and `mt` (mittel) look like plain
letters. In an unknown word they are spelled out when that is a likely reading.
Otherwise they stay as they are (`sz` instead of `satz`), and the word looks as if
letters are missing. A table cannot mark such places, as the cells are the same.

Rules for punctuation, numbers and abbreviations are written by hand, in
`header.txt`.

## Sources

| File | Contents | Licence |
| --- | --- | --- |
| `books.tsv` | List of 135 German books from [Project Gutenberg](https://www.gutenberg.org), used for word counts | Public domain. All named authors, translators and illustrators died in 1955 or earlier. |
| `words.txt` | About 350 modern words and abbreviations | Written for this purpose, same licence as liblouis |
| `../../tables/de-g2-core.cti` | The contractions | LGPL-2.1+ |

The books are not included here. `books.tsv` has a checksum of each text without
the Project Gutenberg header, and the script warns if one has changed.

`tests/braille-specs/de-g2-dictionary.yaml` was not used to make the rules, so
it can be used to test them.

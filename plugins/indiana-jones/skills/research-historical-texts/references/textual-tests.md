# Tests for historical readings

## Line beginnings and endings

1. Transcribe the actual verse lines. Remove titles, page numbers and editorial
   notes. Join the wrapped continuation of a verse only when layout or an
   edition supports that division. Keep an unresolved boundary in a separate
   version. Compare the results across versions.
2. Keep one verse per line in a UTF-8 file. A blank line separates poems.
   Use `[...]` on its own line for a wholly missing verse. A gap must retain
   its place. Keep a source locator and untouched copy beside the working text.
3. From the repository root, run
   `python3 plugins/indiana-jones/skills/research-historical-texts/scripts/verse_edges.py verses.txt`.
   From an installed skill directory, use `python3 scripts/verse_edges.py verses.txt`.
   Review the original text and the first and last letters together. A null
   marks uncertainty and interrupts a proposed sequence. A period, ellipsis,
   question mark, underdot or bracketed passage at an edge can cause a null.
   Balance editorial brackets within each poem. The helper does not split a
   physical line into verses or parse markup.
4. Read the resulting word in its language. Does it match an independently
   visible name, title or instruction? Does it start and finish with the
   poem? Look for unrelated matches in similar lengths of ordinary prose.
   Count all directions, offsets and spellings tried before calling a hit rare.

From outside the checkout, set `SKILL_DIR` to the absolute path of the
historical text skill. Run `python3 "$SKILL_DIR/scripts/verse_edges.py" verses.txt`.
For example, the first letter of `[I]n patria` is unknown in the witness.
In a separate copy that accepts the supplied I, `In patria` yields I.
If a full stop is known to be editorial punctuation, remove it only in a
labelled working copy before testing the last letters. Record both results.

In [Aringhi’s 1651 printing, p. 288](https://archive.org/download/gri_33125006584250/page/n307.jpg),
every verse of Urbica’s poem wraps onto an indented continuation. Compare it
with [the seven lines on Marucchi’s p. 13](https://archive.org/download/bullettino-di-archeologia-cristiana_1908_14/page/13.jpg).
Three lines of burial information follow. The six letters of the name have
an external check within the same inscription. Reading the initial O makes
the address complete. A scan of the edition verifies the printed arrangement.

## Words that look alike

For Egyptian texts, distinguish the language from the script. A hieratic
papyrus may be printed in hieroglyphs in a modern edition. Record the
transcription system, script of the witness, reading direction and any
rearrangement of signs. Distinguish the spelling of a noun from its suffixes.
An unreadable stroke, missing code point or classification sign can matter.

To test a claim that a spelling forces a meaning, find occurrences whose
referents can be identified without that spelling. Record corpus revision,
lemma, exact sign order and exclusions. Compare the entries with the physical
witness or a cited edition. Separate tokens from distinct texts and lineages.

- [Ebers 27.11](https://oraec.github.io/corpus/oraec54-72.html) puts the word
  for seed beside a plant and its oil.
- [Tutankhamun, line 3](https://oraec.github.io/corpus/oraec70-4.html) places
  the same six encoded signs among titles of descent.
- [Merneptah, line 27](https://archive.org/download/sixtemplesattheb00petruoft/sixtemplesattheb00petruoft_bw.pdf#page=71)
  has a shorter spelling. The first pair tests how much the sign can tell us.
  To choose a translation here, move back to contemporary usage, parallel
  victory texts and the surrounding poem.

A search designed after the first hit is a replication check. Keep its limits
visible. To estimate predictive performance, freeze the rule and test it on a
separate collection, with duplicates and editorial descendants grouped.

## A line that changes across editions

Record the object, the source of each edition and the exact passage each
translator could have read. Keep these questions separate.

- Are the same strokes divided into words differently?
- Did somebody supply a word or silently regularize a name?
- Does the translation consistently follow an alternative edition elsewhere?
- Does punctuation alone decide who speaks or what the next clause modifies?

Read past the page break. A list of names in one Egyptian text can be read as
the end of a lament or the start of the next sentence. A second passage
mentions children explicitly. Let the less ambiguous parallel carry more
weight, while checking period, genre and speaker.

# 5. The file that changed its mind

On Christmas evening Astra had a short recommendation for the person about to ship the native export checker. Hold it.

The file that settled the issue had eight lines. A little definition, `basicDef`, said its body was `Prop`. Its declared type was too high by one universe. The default checker accepted it at one worker. It accepted it at eight. The reference path rejected it. Lean rejected it. Gruszka rejected it.

Astra switched the order of two fields in a single JSON object. Now everybody rejected it.

## The eight lines

The exact [fixture and controls](https://github.com/querygraph/blean/blob/beabaa8/tests/test_native.py) are in the repository. This is its shape, with the metadata on line 1 and the final record on line 8 abbreviated for the page. The six middle lines are literal.

```text
1   header for Lean 4.38.0-rc1, format 3.2.0
2   {"in":1,"str":{"pre":0,"str":"basicDef"}}
3   {"il":1,"succ":0}
4   {"ie":0,"sort":1}
5   {"ie":1,"sort":0}
6   {"il":2,"succ":1}
7   {"sort":2,"ie":2}
8   define name 1, type 2, value 1
```

The letters after `i` keep several sequences of numbers apart. Line 2 introduces a name, 3 a universe level, 4 an expression. Level zero is available at the start. Line 3 makes its successor, level one. Line 6 adds the successor of one.

Three expressions suffice to understand the whole case.

| Expression | Spelling | Lean name |
| ---: | --- | --- |
| 0 | `Sort 1` | `Type` |
| 1 | `Sort 0` | `Prop` |
| 2 | `Sort 2` | `Type 1` |

A sort has the next sort as its type. The value on line 8 is expression 1. Its type is expression 0. The definition demands expression 2. There is nothing to unfold, no unproved premise to dispute, no great natural number whose normalization might exceed our patience. We are asking whether one equals two.

Try it on the repaired version.

```sh
python3 guide/lab/readers.py
./blean native build/readers/control.ndjson
./blean native build/readers/wrong.ndjson
./blean native build/readers/swapped.ndjson
```

The last two invocations should fail. The first file asks for the right type. In `wrong`, line 7 starts with the expression id. In `swapped`, it starts with the sort. If the official Lean toolchains are present, add `--official` to the Python command. The script checks the two paths, each with one and eight workers.

## Two owners of zero

How would you debug a disagreement between two type checkers? You might start in conversion and follow the unfolding rules. Astra kept the fast evaluator and changed just the reader in a temporary build. The bad theorem was rejected. That saved us a long tour of the wrong part of the program.

The parallel reader has a division of labour. Some workers recognize the regular forms emitted in enormous numbers by the exporter. A builder turns the expression records into rows. A coordinator handles other kinds of records and puts the pieces together in order.

In the broken version, the first two expressions went to the row builder. The unfamiliar spelling on line 7 went to a general record handler on the coordinator. This handler could make expressions too. Its own vector of expressions was empty. Where does your first expression go in an empty vector?

Zero.

| Moment | Row builder | Coordinator |
| --- | --- | --- |
| After line 5 | 0 means `Type`, 1 means `Prop` | No local terms |
| After line 7 | Same two rows | Local 0 means `Type 1` |
| Reading line 8 | Same two rows | Wire 2 translates to local 0 |
| At the join | Builder's rows become final | Saved type id remains 0 |

The final graph now said `basicDef : Type := Prop`, a perfectly good declaration. We had asked the checker an easier question on its way to the exam.

The embarrassing part is that a range check on the result would pass. Row zero exists. The declaration points backwards. Its type has no loose variables. The graph is internally plausible. The property that failed was the correspondence between the input and the graph.

Turning down the number of parser workers left the builder and coordinator in charge of their respective tables. One parser still meant two owners of zero. If a race is your first explanation for every failure of a parallel program, this is a good file to keep nearby.

## A narrow agreement

The repair gave the fast path a narrower job. Recognize exact regular records, list the exceptional records the coordinator is entitled to handle and turn down the whole fast reading if something else appears. The strict parser is quite capable of reading JSON objects with their keys in another order.

There was also a problem with relying on a second pass to save us. If another declaration had been left for retry and the bad one already accepted, checking only that other declaration on the new graph would still miss the mistake. Now, when a strict reread is necessary after a regular parallel read, the two interpretations must agree before an earlier success can count.

The program exposes an especially useful diagnostic.

```sh
BLEAN_COMPARE_READERS=1 ./blean native -j 2 build/ticket.ndjson
```

That option asks about the graph. It is not an extra proof check. On regular inputs we compared names, levels, expressions, declarations, blocks and the order of tasks. A reader declining an unusual line is a performance cost. A reader confidently building a different graph is a reason to stop a release.

## A blank that looked like zero

A day later Opus had an excellent reason to work on the same file again. Mathlib contains over a hundred million expression rows. Save fifty instructions a row and the arithmetic is attractive even before we start checking theorems.

Take a binder. There is a little number after `"body":`. A helper called `short` looked at several bytes at once, located the end of the digits and converted the leading part to an integer. What happens if the next character is already a comma?

In a development version the helper returned zero and left the cursor where it was. The next test wanted a comma. There it was. And, as we have just learnt, zero can be a very useful expression.

Astra tried *removing* digits. Earlier trials had changed digits. If the generator always leaves a number in place it will run for a very long time before it discovers what no number at all means.

The fix in [`load_fast.blood`](https://github.com/querygraph/blean/blob/beabaa8/kernel/load_fast.blood) gives absence a value outside the range of a reference, `2^63 − 1`. The existing tests on body and type then fail. The name gets an explicit check too. A real zero continues to work. And because `short` can consume only a limited number of digits, the test for the very next delimiter is part of the check. A ninth digit must never be taken for punctuation.

The small lab also writes `missing.ndjson` with a missing body number. It must be refused. In the larger development sweep the repaired reader rejected all 112 malformed binder runs. A separate comparison of the application, binder, integer and plain declaration paths covered 1,015,618 trials. No further discrepancy turned up in that sweep. The number I would put on the wall is still eight, the length of the earlier file.

## At the end of a chunk

The reader divides the input into pieces of two MiB. A record is not obliged to end at such a boundary. A worker may have to read farther to find a newline. A later piece may start in a line it must skip. The design has to say which piece owns the line and what happens if the necessary overlap runs out.

Our tests put repeated ids on either side of boundaries, tried a declaration spanning more than two chunks, carried decimal text through powers of ten and arranged for unrelated terms to hit the same small table of recently seen ids. A hash collision in that table can spoil a hint about how often a term will be needed. A collision must never choose the meaning of a reference.

In the later 0.0.25 experiments the fast application parser uses the positions of commas to choose a likely layout. Think of a form with two blanks. If you know how many digits belong in each blank, you can check a great deal of fixed text in one vector comparison. But a layout suggestion is a guess. The chosen form must verify the punctuation, the digit spans, the backward references and the expected output number, right through the line ending. This is the same rule we will meet in the evaluator. Use a cheap guess to find the candidate. Spend enough to find out whether it is the right one.

The cost of the strict reader is easiest to bear when we remember what we bought. We can ask for the meaning of an unfamiliar but legal file. We also have a second way to find out what an optimization did to an ordinary one.

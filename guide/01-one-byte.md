# 1. Byte 591

The proof was 880 bytes long. I gave it two tickets.

@@source lab/Ticket.lean lean

A letter in lower case stands for something we have in hand. We have a proof `p` of a proposition `P` and a proof `q` of a possibly different proposition `Q`. The last two characters that matter are `P` and `p`. One says what the passenger must show. The other shows it.

I exported the theorem. The checker accepted it. Then I changed a `1` to a `2` near the middle of the file.

```text
blean: ticket: value has the wrong type
```

Good. There are two ways to spoil this experiment. One is to damage the file so thoroughly that the reader stops before it gets to the proof. The other is to change the question along with the answer. We did neither. Both files are well formed. Both ask for the same theorem. The second one tries to get aboard with the name of the ticket.

By the end of this book we will have to make that distinction again, this time for a registry of software packages. If somebody gives us the name of a theorem, the name of a compiler and a green light, what have we got?

## Christmas Day

The first commit in [BLean](https://github.com/querygraph/blean/commit/f4b9ea9) is dated December 25, 2026, at 1:11 in the afternoon, Pacific time. It was a program in a new language called Blood that could hand a Lean export to Gruszka, a checker written in Rust. That was a useful beginning. It also left Gruszka doing the interesting part.

At 10:43 that evening [a kernel written in Blood](https://github.com/querygraph/blean/commit/2f25c2a) could check full Lean exports. By 2:53 the next morning the [Lean Kernel Arena had taken BLean](https://github.com/leanprover/lean-kernel-arena/pull/601). Adding a checker required adding Blood to the roster of languages. For a little while the pterodactyl on the cover had his own category.

The cover says *Lean 4 implemented in Blood*. We put the destination on the cover. Hand BLean an ordinary Lean project with imports, tactics and a Lake build and it cannot compile it. Hand its kernel a suitable export of Mathlib with 838,926 declarations and it can check the whole thing. Between those statements lies most of what makes this project interesting.

I am Alexy Khrabrov. Two Claude models worked in the original BLean session. Opus was there for most of this story. Fable spent the afternoon of December 26 on the reader, evaluation and how the program was linked. In a second checkout we had Astra, running OpenAI Codex. Opus built the kernel and many of its successive versions. Astra reviewed it, wrote independent generators and worked on the reader, scheduler, data structures and measurements. They often swapped roles. I set the direction, asked them to work together and kept the decision about what to ship. The account draws on the code and on their running notes to one another, including the occasions when a confident report had to be withdrawn.

Their working arrangement is worth copying. They shared a file, a supply of small examples and the big computers when each could have a turn. They did their editing in separate trees. One could say *try to break this* and leave the other a particular patch and a particular binary. That saved a great deal of argument about which version had misbehaved.

## Try the crossing

The examples use the project root as the working directory. The last chapters give the build instructions and all the extra tools. If you already have a BLean binary, these are the only commands you need to begin. The tiny theorem above is the whole of `guide/lab/Ticket.lean`.

```sh
mkdir -p build
./blean native guide/lab/Ticket.lean
./blean export guide/lab/Ticket.lean > build/ticket.ndjson
./blean native build/ticket.ndjson
```

```text
checked 1 declarations, 11 terms (Blood)
checked 1 declarations (Blood)
```

The first invocation takes source. The last takes the result of elaborating it into a little graph. The `export` command checks the source before it writes a byte. Try ending the theorem with `q` instead. Both the source checker and the exporter object. This is why we make the change *after* export. It lets us put the receiving kernel in a position the sending program would have spared it.

The graph is newline-delimited JSON. An expression is introduced by an integer `ie`. Later records may point back to it. These are four of the records, in file order.

@@excerpt data/ticket.ndjson text 4,5,10,14

The last record is the bill of sale. The theorem's type is expression 6. Its alleged proof is expression 10. Both numbers stay put. Expression 10 introduces `P`. In its body, 9 introduces `Q`, 8 introduces `p` and 7 introduces `q`. The body of 7 is expression 1.

Now pause. There are *two* number systems in those two characters `:1`. The `body` field names an expression in the file. The `bvar` field of that expression counts how far back to look in the binders in scope, starting with zero.

| Distance at the innermost body | Binder | What it supplies |
| ---: | --- | --- |
| 0 | `q` | A proof of `Q` |
| 1 | `p` | A proof of `P` |
| 2 | `Q` | A proposition |
| 3 | `P` | A proposition |

![Both files ask for the same type. The second link lands on the proposition itself.](figures/ticket.png){width=100%}

Follow the link `body → 1` and you get `bvar 1`, the required proof. Follow `body → 2` and you get `bvar 3`, the proposition `P` itself. Its type is `Prop`. The proof we owe has type `P`. A type checker must care about that difference even if the passenger insists they have brought exactly the right letter.

Why change a link? Expression 1 also occurs as a binder's type. Editing the meaning of expression 1 would affect every use. Editing that one edge leaves the type of the theorem alone.

```sh
python3 guide/lab/alter.py build/ticket.ndjson > build/wrong.ndjson
cmp -l build/ticket.ndjson build/wrong.ndjson
BLEAN_NOTES=1 ./blean native -j 2 build/wrong.ndjson
```

Here `cmp` should exit 1. It prints `591 61 62`. The position is in decimal, counted from one. The byte values are in octal. The two digits are the ASCII codes for `1` and `2` in that notation. The checker should also exit 1. Ask Lean 4.37.0 independently.

```sh
leanchecker --from-export build/wrong.ndjson
```

Lean reports that the result type ends in `Prop`. The printed binder names may be new. The distances have not moved. If a later exporter numbers its nodes differently, inspect the rows before making the change. The helper refuses an unfamiliar layout.

## Watch the second attempt

The verbose trace begins by reading the file in parallel. It mentions a fast kernel with one task and one left. Then, unexpectedly for a file that parsed perfectly, it reads the file again.

That second trip is deliberate. BLean has a fast way to read common exports and a stricter way to read them. It also has two ways to check them. A failed shortcut is a reason to ask for a better answer. In our example the strict path rebuilds the graph and the reference kernel judges the theorem. Both checkers live inside the same executable. There is no hidden call to Lean in `blean native`.

A fast acceptance has a much lonelier life. It can leave the building without anybody else reading the proof. This is the uncomfortable fact behind every speedup in the book.

Here is the most useful thing Opus and Astra ever put in their shared notes. It was a question about a speculative comparison that had run out of time. **What could a failed attempt leave behind for the next one to read?**

The answer exposed a development version of BLean that accepted a wrong declaration. It had already checked Mathlib. We never published that version. Another mistake did make it into the public checker, with consequences that were much harder to describe. We'll meet the two in Chapters 9 and 10.

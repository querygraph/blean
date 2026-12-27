# 12. Two functions, one seat

Consider these two instructions for building a pair.

```text
first function      take variable 1, then variable 4
second function     take variable 31, then variable 61
```

In the first place we find a name and a ticket in positions 1 and 4. In the second we find that very same name and ticket at 31 and 61. Supply each function with just the two things it asks for, in increasing order of variable number. Their instructions now read identically. Take the first, then the second.

The change of numbers can come from a very ordinary piece of mathematics. A copy of the same expression sits under several more binders. Lean writes the indices appropriate there. Our worker gets to see both expressions. It would be a pity to do everything about the first function over again for the second.

Here are two almost identical sets of instructions to which the idea does **not** apply.

```text
third function      take variable 61, then variable 31
fourth function     take variable 31, then variable 31
```

The third function hands you the ticket first. The fourth gives you the name twice. Knowing how many places to reserve, or which variables are used, will detect some of these mistakes. We have to check what happens at every use.

## Writing a test before there was code

Opus wrote down the rule and went away to implement it. Astra wrote a generator and a second, deliberately different way to decide the answer. We fixed the test files by their digests before the candidate implementation was ready.

Start with 512 little expressions with between two and seven named holes. Use every hole. On the way down through a binder keep track of the depth so that filling a hole still refers to the same outside variable. Try the following changes.

1. Rename the variables in increasing order.
2. Exchange two in the renaming.
3. Give two different variables the same name.
4. Exchange two within the original set of numbers.

Build the examples twice, once sharing identical pieces of the expression and once without that help. We get 4,096 pairs. The seed was 20261226. Test both directions. A table remembering a previous comparison can introduce a disagreement on the second visit that no fresh run would show.

Our independent reader walked the trees and wrote a sequence of tokens. For a bound occurrence it wrote the original index. For a loose one it removed the depth and substituted the position of that number in the sorted list of loose variables. Compare the resulting sequences.

The implementation in the checker could be clever about skipping work. The independent reader could take its time. In particular it could avoid looking at the very masks we wanted to check.

The reader had one more job. Give every incoming variable a different value and ask where each occurrence actually reads it out of the saved environment.

## Two answers from the same test

Here is a real pair from that second job. Count positions from zero. The mark `#` introduces a de Bruijn index. The domains of the lambdas are closed.

```text
L = λ.λ.((λ.λ.#64) #63)
R = λ.λ.((λ.λ.#62) #64)
```

The first occurrence in L is under four lambdas. Its loose number is 64 minus four, or 60. The second occurrence is under two. Its loose number is 61. For R the two answers are 58 and 62. Both rows use the smaller one first. Both are good copies in our expression test.

| What we measured | L | R |
|:--|:--|:--|
| Loose numbers used | 60, 61 | 58, 62 |
| Positions recorded in the root mask | 59, 60, 61 | 58, 61, 62 |
| Slots actually read | 1, 2 | 0, 2 |

Why the extra bit? The high bit of the mask covers a whole region of indices. Moving a mask across a binder has to allow for more than one possibility. By the time we get to the root, the high bit can have disappeared and a conservative extra bit can remain. Both root masks in our example have three bits set. They even agree in having bit 63 clear.

Give the three slots the values red, green and blue. L reads green and blue. R reads red and blue. There is no way I would let the worker substitute one for the other over that same environment.

![The two white spaces are unused. Moving one of them changes the first value read.](figures/slots.png){width=100%}

A copy of the expression could be used if we repacked the environment appropriately. To use the environment as it stands we compare the rank of each occurrence in the **whole** mask. We also have to check that the values supplied in the two frames agree. The code can always decline to use a copy.

One of the quieter pleasures of this work was finding a counterexample to a tempting simpler rule before there was a program that depended on it.

## Where to look for a copy

Opus tried finding candidates by computing information while reading the export. It cost enough in the reader to eat the saving. We already had a very good place to look. For a new function to be useful as a copy with no rearrangement, it had to be over the same environment.

In the source edition a chain links the closures over that environment. We look through at most sixteen. A fact about the shapes of two **terms** can survive the end of a session. The identifying numbers for those terms belong to the store. A machine carrying that information must serve just that store.

The [Diesis](https://github.com/michaelreaton/Diesis) and [lojok](https://github.com/pmatos/lojok) checkers also make use of identifying terms by their first copy. It is worth reading the notes at the top of `kernel/copies.blood` alongside their approaches. The price of finding a candidate can be quite different even for people who agree on what makes a good candidate.

We had to put an asymmetry into our tests. If two values have the same identifier, they had better mean the same thing. Different identifiers leave the question open. Missing a copy can cost time. Taking a wrong copy can cost a theorem.

## How many entries are older than sixteen?

In a later experiment one table looked after exact identities older than the part of the chain we searched. We built thirty-five functions over one environment. After each insertion we asked again for the identifier of every function made so far.

Picture a chain of exactly sixteen. Walk sixteen links and the cursor becomes empty. There are no older closures to look up in the table. Now insert one at the front.

The old sixteenth is already seventeenth. The time to move it to the table was during the walk in which we quite correctly concluded that there was nothing in the table to look up. One test recorded the number 262145 coming back as 262162. The second number is a useful clue if you subtract the first from it.

We changed the moment of transfer and ran the exercise with both open and closed values. We had demonstrated a loss of identity reuse. We never demonstrated a changed proof verdict from that example. It was worth fixing because the new table was meant to preserve exact identities.

## Just the field we need

Here is a related saving that came from asking what we could avoid building. Imagine a function that takes the name of a passenger and a ticket number and immediately constructs a record with five fields. Our comparison only needs the ticket number. Why build the other four fields?

Astra's change can look through a saturated definition whose body immediately builds the right constructor. We count the lambdas against the supplied arguments, check the universe parameters, the constructor family, the number of parameters and fields, and the requested index. We leave possible native operations to their own path. We bound both walks through an application. If the shape does not fit, ordinary reduction is still available.

The interesting field is itself a function. Suppose its body needs the passenger's name. The selected expression has to retain the values it needs when the temporary frame carrying the arguments goes away. Delaying the field under that frame makes a closure. Recording the field as the reduced value of the entire structure would make the next person who asks for a different field very unhappy.

Here is the end of `project_body`. Look for the stack cleanup and the moment at which we ask for the field to be delayed.

@@root kernel/value_reduce.blood blood 231-242

The field change accounted for roughly one percent of the instructions in one Mathlib comparison. The earlier change to share functions had saved about five percent in its own comparison. There is no sound way to add all the percentages in this book. Once we stop building the other four fields, there are fewer functions to share.

Now consider the end of that listing as a Blood programmer. How many places do we need on the stack? What should happen if we run out between two writes?

# 11. What a worker forgets

Place a mark on every sixteenth value the worker makes. Give it a fingerprint that will survive the numbering of the next session. Keep a private book of the fingerprints the worker has seen before. Run four workers through Mathlib.

Opus did something like this on December 26. Here are the estimates in our notebook. The two numbers in the last column were the reason we changed the way BLean stores almost everything it knows about a proof.

| Kind of value | Made | Made before by this worker |
|:--|--:|--:|
| Closed | 59.8 million | 46.6 million |
| Open | 129.2 million | 24.7 million |

Seventy-eight percent of the closed values had been made before by the worker making them now. Nearly half of the repeats had been made in the immediately preceding session. We were a good deal too tidy.

## An afternoon at the desk

A worker has a desk of its own. At the beginning of a session its tables are small. Looking something up is cheap. As the desk fills with old calculations, the tables occupy more of the memory close to the processor. Eventually some useful entries have to be fetched from further away. The worker gives up and clears the desk.

Our ordinary threshold was thirty thousand values. A session can span many declarations. Ending one is a choice about memory and it is important to distinguish it from the logical boundary between two declarations. We need that distinction to make sense of the previous chapter. Keeping a table in memory is never in itself a licence to use every answer it contains.

Some things on the desk are good for exactly one discussion. A local variable introduced while checking this declaration belongs to that discussion. The natural number three has a more promising career. Even a function with a body that mentions a great many variables can have a closed value, provided all the bindings it needs are accounted for and none of the resulting values depend on the worker's temporary locals.

The scheme we tried was to leave the first part of an array alone at the end of a session. Give the closed values small numbers and put the open values beyond a fixed boundary. Use the same distinction for their environments. Now the worker can decide a great deal by looking at a number it already has.

In the edition that accompanies this book the boundary for values is 262,144. We start the very first session without the large reservation. Very small files go through without paying for a storage scheme designed for Mathlib. When the closed area fills up we can always throw the whole lot away and start again.

## Follow every arrow

Draw a line across a piece of paper. Above it put everything you mean to keep. Below it put everything you mean to forget. Draw an arrow from each fact to each of the things it needs. An arrow down across the line means you have more work to do.

This exercise took longer than implementing the first version.

* A type inferred for a value can be stored with it. The mark that the value has been checked promises that the type is there. You cannot erase the type and keep the promise.
* The number of a local variable can be used again. Structural keys containing that number and the tables that compare those keys must go together.
* The first entry of an environment describes its universe context. A sufficiently large context number could look like an open value number. The worker has to stop for a full reset before it gets there.
* A function may have captured a variable from some distance away. Remembering the value of the variable and forgetting *which* variable it is turns out to be surprisingly easy.

Opus instrumented a build to follow references at every session end. Then Opus made the areas ridiculously small. At production sizes we would have had to wait a very long time for the right combination of tables to be full at once. Small sizes made the experiment routine.

## The sixty-fourth passenger

The worker uses a word of 64 bits as a map of the variables a term needs. Bits zero through 62 can speak for themselves. Bit 63 means we have to consult a list. This is a pleasant arrangement until we clear the list.

Here is the heart of Astra's test for that last arrow. The small Python functions at the beginning of `guide/lab/wide.py` emit expressions into an export. Read `many` as adding a succession of binders.

@@excerpt lab/wide.py python 49-60

Imagine a function of sixty-five arguments that chooses the first. Give it sixty-four. We supply proposition A in the first position and B in all the others. What remains is a function of one more argument. We can give it A now or B later and we should get A both times. After the applications so far, the value for A is a long way back.

We first give the worker a large declaration to get it past its initial session. We use the chooser once. Another large declaration fills the lists of distant variables. The worker ends a session. Then we apply the already familiar chooser to B. For evidence that the result is A we supply a proof of A.

The development version reported an unbound variable in the last theorem of a valid ten-declaration export. The reference checker recovered the right answer. A reference retry can hide a great deal of unhappiness in the fast checker.

To see the repair in operation, run this in the checkout.

```sh
mkdir -p build
python3 guide/lab/wide.py > build/choose.ndjson
BLEAN_NOTES=1 ./blean native -j 1 build/choose.ndjson
```

Look for ten tasks and zero left. Now pass `2120 --wrong` to the generator and try again. This time we have supplied a proof of B. Expect a rejection at `afterReset`. The run with `1400` alone is a control with a shorter list. Both builds and official Lean 4.38.0-rc1 agreed on all three. A fresh build with a different threshold might no longer turn over its tables at just this point. A test of the internal rule belongs alongside the export.

Here is part of the decision at a session boundary in the source edition.

@@root kernel/value.blood blood 473-482

The worker can keep a short list with the function. Above the permitted space it starts all over again. It is the combination of the two choices that matters.

## A promise made by a constructor

There was another way to be too liberal with numbers. An application is the value of a function applied to a sequence of arguments. It has a head, an environment and an arity. A general routine for interning a value could be asked to take an already existing application and give it a number. In a direct test this gave us another application with arity zero.

We had no evidence at the time that the ordinary native checker reached that particular call. The interface allowed it. We changed the routine to find the application through the record for the arguments, or to store a complete one, and to refuse arguments belonging to another head. A worker should be able to rely on an application having been made by somebody who knows how to make one.

## How much did we get back?

In the early comparison with the previous checker on the Mac, the change and its companions cut the instructions for Init by 20.1 percent and for Std by 15.3 percent with one worker. The eight-worker Mathlib figure was 4.6 percent. On x86 a one-worker Init count went from 27.92 to 22.11 billion. The cycle counts on the busy Mac for Mathlib actually went up. These were useful leads for the next experiment. We needed a quieter host to make a claim about elapsed time.

There were more repeated values still to find. For some of them the most conspicuous difference was the number of the variable.

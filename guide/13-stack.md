# 13. The last sixteen places

Astra pushed the number one onto the value stack. The number that came back was 101.

Imagine keeping an array in which you have room for 262,144 values. A hot loop puts little groups of values on the stack. Almost every group has sixteen members or fewer. Modern processors can move eight 32-bit words at once quite handily. Two such moves can be a good way of getting even five words where they belong. Just advance the height by five. The other eleven places are free to be written over.

This works very well when there are sixteen places left.

## The last fifteen

Suppose the current height is 262,140. A group of three comes along. It fits. A move of sixteen does not.

![A short push fits even when the usual pair of eight-word moves would run past the end.](figures/stack.png){width=100%}

An early experiment with a fixed stack got this case exactly backwards. It refrained from making the big move and advanced the height. To the caller it looked as if the three values had arrived. Their seats were still occupied by the previous passengers.

One test deliberately left recognisable numbers behind. Another left the number of a local value from a previous session. That local had been number 262144. After a reset the table contained 262144 records numbered from zero. In other words the old number pointed one place past the end.

We had been quite careful about what to do when the stack filled up. The stack had room.

There are two questions to ask whenever we make a bulk copy like this.

1. Are there sixteen readable places at the source and sixteen writable ones at the destination?
2. If the bulk operation is unavailable, do all the places we actually need fit?

We arranged the storage for the ordinary path and used a small routine for the tail. Here it is from our Blood 0.0.25 checkpoint. The file `guide/data/tail.blood.txt` preserves the exact lines from that experiment.

@@source data/tail.blood.txt blood

The test precedes the first write. Suppose we pushed the three values that fit and discovered that a fourth didn't. If a caller caught the failure and tried another approach, it might start with three new values in its frame. We have been in this situation before, with a stack of sorts.

We also keep a record of having run out of stack. Even if somebody catches the failure of a guess and comes up with a wonderful answer by a different route, this declaration will have to go to the reference checker. The record is cleared at a fresh start.

## A very tall function

It is one thing to call the routine directly with three little numbers. Can we bring the checker to the same boundary with actual mathematics?

Introduce a large number of variables of type `Prop` and a last variable `f` of type `Prop → Prop`. Ask for `f` applied to the first variable. Try the nearest variable instead. Finally try `f f`. That last one is wrong. We can add a quarter of a million binders while keeping the reason it is wrong perfectly legible.

For the first tests we turned the capacity down to 128. There were 312 comparisons including the different programs and both Lean versions. Then we tried the neighbourhood of 16,384 and of 262,144. At those larger depths we compared with the earlier checker and the expected answers from the construction. We did not claim to have run the official Lean checkers on all those large cases.

We tried a stack that could grow. The first 16,384 places were always there. Above that, a vector took care of the rest. It decided examples directly that the fixed-size version sent to the reference checker. The price showed up on the first hundred thousand tasks of Mathlib.

| One-worker build | Billions of x86-64 instructions |
|:--|--:|
| Earlier version | 25.542 |
| Small array with room to grow | 25.485 |
| Large array with tail repair | 24.895 |

These counts came from the same instrumented execution environment. There was a separate comparison between setting a flag on a failed push and stopping immediately. Against a later baseline with several improvements combined, those numbers were 24.211 and 24.213. Two million instructions may sound like a lot until you notice the other twenty-four billion. We chose to stop at the failed push. A failure bit that somebody examines at the end gives the intervening code an opportunity to read places that were never filled.

## A method with a one-word answer

And then a test crashed.

Blood 0.0.25 was new to us. On the Apple Silicon Mac a native test of recovery from an interrupted operation ended with a bus error. Running that test by itself had the same result.

We took out almost everything that made it BLean. The reproduction had one large field. Its array, with 262,144 entries, occupied a mebibyte. We asked for the height on the way down through 256 recursive calls and checked a sum on the way out. The thread had 64 MiB of stack. There are no universes here. There isn't even an application of a Lean function.

The expression of interest was `k.stack.len()`. The inline method returned `p.height`. Here is an excerpt from `guide/lab/height.blood.txt`. It includes the method and the version of the walk in which both reads use the field directly. The complete file also starts the thread and checks the sum.

@@excerpt lab/height.blood.txt blood 3-28

Why should anyone care whether a simple method or a field spells the height? A compiler has to decide how to pass the receiver of a method, how to represent a large nested record, how to inline a call and what to keep in a stack frame. A one-word answer says very little about the cost of asking the question.

We established a rather precise set of observations.

| Form | Native test on the Mac | Development executable | Release executable |
|:--|:--|:--|:--|
| Inline method on the nested record | Bus error | Completed | Completed |
| Direct field | Passed | Completed | Completed |

The details of code generation that produced the difference were still an open question. It would be wrong to diagnose a particular compiler pass from this table. It would be equally wrong to demand that the author of the language investigate a six-gigabyte mathematics library to find out what we meant.

For BLean we read the height directly in the affected places and made the machine the receiver of the single-element accessor. We kept the large array. We used the released compiler unchanged.

A different surprise turned up as we finished the book. On the same Mac, `make test` passed all 97 Blood tests. The very command it printed, `sh tools/blood.sh test`, crashed fifteen of them when I ran it from the shell. What had changed?

`ulimit -s` printed 8,176 in the shell. We made a tiny Makefile with that one command as a recipe. It printed 65,520. Those are kibibytes of stack. Every one of the fifteen tests asked a helper to return an entire `Machine` by value. In a separate copy we made the caller allocate its machine and asked the helper to initialise it in place. All 97 passed under the smaller limit. The change touched only test code. We kept the submitted checker fixed while doing the experiment.

## At the speed of a new language

I had imagined one pleasure of an AI-written toolchain would be asking it to add something the previous evening and finding it there at breakfast. An equally valuable pleasure turned out to be getting a troublesome interaction down to a program that fits on one page before breakfast is over.

There are several distinct accomplishments here. One is making the production program fast. Another is turning a failure into a small question about a language that its implementers can answer. A third is being able to move forward while the answer is pending, with a test that describes what must continue to work.

In a proving environment this last one matters particularly. The compiler belongs in the account of how we obtained an answer. Even the difference between its test runner and the program it builds can be important evidence.

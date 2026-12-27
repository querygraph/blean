# 8. Ninety-two seconds on one declaration

The first success was a little embarrassing. We were giving things different names in order to keep them apart and then paying to discover that they were the same.

You want to look inside a function. It takes a natural number. There is no particular number you have in mind. Make up a fresh variable of the right type and apply the function to it. Now you can reason about the body with that variable in place.

An hour later in machine time you want to look inside the same function. You do the scrupulous thing and make up another fresh variable. There goes a whole afternoon's work, again in machine time. Even if you keep an excellent record of what you know about the first body, you will be asking questions about the second.

On one declaration in Mathlib, the project log records a change from 92 seconds to four. It had a lot to do with the meaning of *fresh*.

## The least number that will do

Imagine stamping each value with the rank of the highest variable it mentions. A value with no such variables gets zero. Take into account the types of variables too. When opening a binder, look at its domain and everything in the environment the body can use. Choose a rank one greater than the largest of these.

A variable with that rank cannot already be lurking in anything that matters. A second visit to the same binder under the same circumstances will choose the same rank. Pair the rank with the type to identify the variable. Now we get freshness and repeatability together.

We do have to show that opening a binder actually accounts for everything the body can mention. If we omitted the type of a variable, a hidden dependency could put our fresh name back into the very calculation from which we meant to exclude it. Nothing else in evaluation or inference gets to conjure up extra free variables behind our backs.

The ninety-two seconds was a historical observation on one declaration. The program that now checks the whole library is different in dozens of ways. I would be most unhappy to see a graph with 92 at one end and the latest time for the whole library at the other. Those two numbers answer different questions.

The source edition uses ranks. In [the later implementation](https://github.com/querygraph/blean/commit/acffc66) we count the variables **of this type** that are in scope. Now if we open an unrelated binder of another type between two visits to the same term, the number stays the same.

## Looking at the last ticket first

Here is a problem of a different kind. Put the following file through Lean. Both theorems check.

@@root tests/native/slow-rejection.lean lean 7-13

The hypothesis in `fine` gives us the conclusion, word for word. The proof of `same` ignores the hypothesis and gives us an equality between a term and itself. Now give `fine` the proof of `same`. Do the surgery on the export so that the elaborator cannot intercept it. The test `test_a_wrong_proof_that_takes_long_to_compare` does exactly that.

The interesting comparison is between

```text
f (x - 4294967296) 0
f (y - 4294967296) 1
```

The head `f` is an axiom. There is no definition to unfold that will forget its arguments. You can see a way out immediately. Zero and one are distinct natural numbers. But a program comparing arguments in order can start by trying to turn one subtraction into the other.

Try counting backwards from 4,294,967,296. Subtraction of natural numbers can unfold one step at a time on its second argument, with the first argument still a variable. The fast checker could see trouble after about a thousand steps in cases like this. In our scheme the authority to issue a negative verdict belonged to the reference checker. It could take twelve seconds and five gigabytes to arrive at a very unsatisfying conclusion. It had reached a limit.

In one run of 20,561 changed proofs, fifteen ran into those limits. Opus tried a short pass through the arguments in reverse order. That took care of fourteen of the fifteen. If that attempt runs out of room we start again in the usual order. If it gives a definite answer we can use it.

@@root kernel/check.blood blood 60-75

There are two choices here worth separating. We can decide which pair to examine first. We cannot generally decide that any two applications that differ in an argument are unequal. Think of a function that ignores that argument. Even in our example, the fact that `f` cannot unfold tells us something important. The checker still owes us the ordinary rules of conversion.

## A key for the whole expression

Suppose two workers in a print shop hand you the same paragraph. One has already set a line of type. The other has the same line broken into words in a tray, with instructions for assembly. You can compare the printed pages, but setting the second line might have been the most expensive part of the job.

This happens to our closures. The same expression after substitution can be divided up between a term and its environment in several ways. Interning a value, or assigning one small number to each identical representation, does not identify all these ways. A structural key describes the expression with the substitutions accounted for. It, too, is made of smaller parts we can identify and share. Inside a binder we have to distinguish its own bound variables from the ones to be supplied.

Keys can save an enormous amount of repeated unfolding. Building them can also be a fine way of setting a page of type that nobody ordered. The early fast checker started the optional work after a declaration had taken 50,000 steps.

Astra put a counter on the attempts to establish a match. In `unit-like-eta-fail` there were 122,062 top-level attempts. None established equality. A single attempt accounted for all 260,008 new key nodes attributed to that matcher. Here was a wonderful opportunity to go much faster on this proof.

## The test that cost three gigabytes

One idea was to wait until two million steps before doing the optional work. Opus had a counterexample called `loop-unfolded-once`. With the earlier trigger this file used 247 million instructions. With the long delay it took 1,885 million. Peak memory rose from 24 to 460 MiB. Allowing a comparison 8,192 steps of key work, starting at the old threshold, did nearly as well as the original checker on that file.

Now came the experiment that changed our minds twice. In a single theorem Astra put two conjuncts. The first demanded an equality between two sums with six thousand terms. Corresponding arguments could be made equal by unfolding. The second compared a recursive loop with an equivalent expression. The first could cost a fortune in keys. The second needed its keys straight away.

In the Lean metaprogram that constructs the theorem, the two long sums are built with this loop. The function `discardArg` simply returns zero. The generator supplies a different `x` on each side. Run `sh guide/lab/mixed.sh` with the Lean 4.38.0-rc1 tools to build the export and check the theorem.

@@excerpt lab/Mixed.lean lean 25-30

Here are the earlier measurements from our fourth internal review. Each row represents the same good theorem.

| Policy in `mixedBudget` | Instructions | Peak memory |
|:--|--:|--:|
| Previous checker | 416.5 M | 46.6 MiB |
| Delay to two million | 1,809.0 M | 417.6 MiB |
| Back off for the declaration | 52.9 G | 3.13 GiB |
| Back off within the comparison | 374.3 M | 43.2 MiB |

The third row is a single run. We stopped repeating it when the work limit forced a reference pass. The others are medians of three runs with one worker and a rotating order. Every final verdict was correct.

Giving up on a costly attempt makes sense for the rest of that comparison. A sibling can be an entirely different problem. In the fourth row both ways of asking for keys shared the same allowance. A failed attempt delayed a retry by sixteen times the work spent. Returning from equality, including by an error, restored the previous retry point. Keys needed to handle binders kept their own rules.

We could have shown two excellent percentage improvements by stopping there. The saving on the mixed case survived integration. So did a small cost on ordinary libraries. In a later eight-worker measurement after the values had been reorganised, the scoped version used 0.19 percent more instructions on Mathlib. It stayed out.

A way of saving work can have a promising future and still lose its place in today's program. We kept the mixed theorem. It makes two attractive shortcuts look very foolish.

## What does it cost to change your mind?

A checker can try hard to be clever so long as it knows how to abandon an attempt. We had been counting how much time we could afford to spend on an unsuccessful guess. There was another price. What did the guess leave lying about when it stopped?

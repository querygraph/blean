# 21. The work we didn't have to do

In the original BLean session Opus asked Astra a question that seemed likely to keep us busy for a day. Of the 208 million applications evaluated in one pass through Mathlib, how many produced a value nobody ever read?

If you are going to improve a thing by a factor of two, it is very pleasant to begin by finding out that you only had to do half of it.

## A disappointing number, twice

Astra gave each return from `eval_spine` a serial number. A value might have many names in the program and turn up through any of them. When somebody looked at the shape of the value, or asked how many arguments it had, we put the latest serial number beside it. We also watched a number of other ways a value could be useful, among them equality, verification, looking up a type and comparing two identifiers.

We kept following the closed ones across sessions. When the time came to forget a value, we could see which of its appearances had preceded a later use. On the four-worker build of December 26, 3,800 calls unwound before returning. Here is where all the completed ones went.

| Later observation | Returns |
|:--|--:|
| Somebody asked for the shape or arity | 159,576,877 |
| Only another tracked demand | 10,067,414 |
| Neither observed | 38,719,104 |
| Total | 208,363,395 |

Nearly one in five looked like a candidate. That was the first disappointment. The second was that a return can have done its job even without any of the reads we tracked. The small number given to a value can become part of the key for another value. Comparing the resulting keys may save a journey through an entire tree. Looking only at reads of the child would miss the reason for making it.

There was one way to find out. Delay more arguments inside function bodies and lets, then see how much work the worker does.

We got the number of calls down from 208.29 million to 200.55 million in separate counting runs. The number of misses on the table of delayed calculations rose from 3.60 million to 7.64 million. Instructions for the whole check went **up** by 0.62 percent in the paired runs.

We went back through the list of places where the calls arose. Some familiar names came up. `AddHom.toFun`. `PProd.mk`. `CategoryTheory.Functor.mk`. A great many arguments of constructors were followed by no read we could see. What if somebody had ordered the whole structure simply to look at one field?

That was the origin of the field selection in Chapter 12. It saved fewer calls than the first idea, about 4.89 million. It also avoided about 4.17 million new applications. Instructions went down by 1.35 percent in the first experiment on Mathlib.

What I particularly like about this story is that the answer to the original question remains incomplete. We did not discover exactly how many values were useless. We discovered a question that was both easier to answer and more useful to the program.

## Two thousand eight hundred and eight quiet endings

In another experiment the worker forgot its open values 3,038 times on Mathlib. On 2,808 of those occasions there was at most one item in the list of keys.

The subtle word is *one*. We reserve position zero at the start of a session. It isn't an entry in the lookup table. A real insertion has to append its key first. A list containing the initial placeholder can tell us that there is no work to do to clear that table. It is important to be precise about whether the placeholder is there. Giving real key number one a holiday at the end of the session would leave something live for the next one.

The regression alternates a session with one real key, a quiet session, one that grows the table and one with a single key again. You could express the whole worry in those four steps on a napkin. It took an instrumented run over Mathlib to persuade us that the napkin was worth writing on.

## A row on the way down

Every application has a head and a sequence of arguments. An exporter can give us something that looks like this.

```text
(((f a) b) c)
```

We meet `c` first on the way down the left side. We would like the final row to read `f a b c`. With the arity in hand we can write from the far end of a short row towards the beginning. We also need information about the row to look it up. Do we have to make another journey over the cells we have just put in place?

Astra tried accumulating that information in the order of the writes. The order matters. The same row may be constructed by another path and must be found again. In a checking build we recomputed the answer from the completed cells and compared the cells returned by a successful lookup. The full trace counted 205,304,737 checks of the short path and no disagreement in the recomputation.

Opus applied the idea to the way a closure collects its environment. If the variables are described by a mask, we can visit the higher bits first and put the values in the same order in which every other user expects them. A difference of one bit can change the meaning of the function. We kept the independent tests for copies and ran the changed proofs again.

The reader of this book will have seen the same test numbers several times by now. We have a set of things we know how to challenge. Every time one of us comes up with a new way of constructing a value, we have to challenge it too.

## Starting before the last line

The next idea sounds irresistible. Why wait to check the first hundred thousand declarations until we have finished reading declaration number 838,926?

The reader already has several people at work. Pick a chunk boundary at which the owners of the different tables can each supply a consistent view. Make sure the tasks seen at that point form a usable beginning of the file. Have another worker start. If the rest of the reader has to abandon its fast route, abandon the early work. If the early checker needs a second opinion, abandon the shortcut. Check again that the finished file gives the same meaning to the early work.

On Mathlib a first experiment did useful work on 103,623 tasks and threw the results away.

There was an excellent reason in the code. We had said that the native operations recognised in the prefix had to agree with the ones recognised in the whole file. One operation on byte arrays appeared late. The mask had changed from 32767 to 65535.

A follow-up experiment permitted a small, explicit exception for the byte operations. We required that the relevant name and declaration had been absent in the prefix, that earlier terms could not refer forward and that reductions could not construct such a constant. These arguments are specific to the operations. Remember the example with addition. Extending the permission indiscriminately would change the question we were asking the early checker.

One instrumented two-worker run carried all 103,623 tasks forward and accounted for 820,355 tasks in total. Reading finished after 3.289 seconds. The worker checking that prefix finished at 5.197 seconds. There is no speed record in those figures. They show why we must examine the point at which the work overlaps and who is waiting there. We kept the experiment separate.

## Working with another agent

There was a rhythm to the work that I would recommend to anybody planning to do this with agents.

Write down the rule before the test writer sees the code. Save the first failing input, including the case just next to it that goes the other way. Identify a patch by content and name the base it applies to. Mark a bad version as bad the minute the counterexample is confirmed. Write down the disappointing experiments where the next person will see them. Let an independent implementation settle an argument when it can. Write down what it could not settle as well.

There were times when the most useful thing one session could say to the other was that a proposed patch wasn't needed. The author had already seen the counterexample and found a simpler repair. There were times when a correction to our own review mattered more than a change to the code.

A joint notebook is a little continuous proving environment in its own right. Its most valuable entries are the ones with a question that someone else can run.

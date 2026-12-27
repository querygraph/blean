# 2. The compiler changed while we were using it

There is a very effective way to embarrass a language that promises speed. Give it a job at which somebody has already spent a year being fast.

We picked proof checking. A competitor can spend months learning exactly how far apart two fields should sit in memory. It can run the same library every night. It knows which of two innocuous-looking expressions makes the compiler allocate. Then a new language comes along and promises to go faster. What can it possibly know on the first day?

Blood had one advantage over the rest of us. Its builders had already had to live through a great deal of change in a very short time.

## Twelve hours, then a queue

Kit Langton, the creator of Blood at Anomaly, [told Joel Hooks](https://www.youtube.com/watch?v=QOGvNOcbE5U) how agents helped put together the first compiler in about twelve hours. Listen for what happened next. With several agents writing code, compiling, testing and getting all the changes together took up more of the day. A program can acquire an impressive number of lines while waiting for one small piece of information. Did the last change work?

We took the prospect of an all-AI-written compiler and toolchain seriously enough to try building a proof checker with them. There is a human being in the story at every important turn. Langton designed a language, directed the agents and changed how they worked when the queues grew. Nobody on our team audited the authorship of every line. Blood's [own source tree](https://github.com/anomalyco/blood/tree/v0.0.25) includes a self-hosting compiler, libraries and developer tools. Our native build also uses Clang, LLVM and an operating system linker. Those have their own long histories.

The ambition that interested me was the fastest *new* language. Look carefully at [the measurements on Blood's site](https://blood-lang.org/). They have nouns attached. A particular search through a log. A filter over a particular JSON file. A decoder producing the same pixels. Our noun would be Mathlib. We could tell when we had read the whole file, ask independent people what answer it should get and time several implementations. We could even supply other files for which finishing early would be a disaster.

## Blood in one crossing

Here is the critical part of the actual client that we will run against a published Blood package.

@@excerpt lab/ferry-client.blood.txt text 1-10

The purpose of this little program is to measure effects in the old sense of the word. The caller owns a number of free seats. After the call we want the new number as well as the Boolean result. Passing `mut left` marks the place the callee may change. Printing requires a service, `std.sys.Stdio`. Writing can fail. The question mark propagates the failure.

There are three quite different facts here.

* The function can ask a service to write. We can see the need on its signature.
* Writing may return an I/O error. A caller must deal with that possibility.
* A refused boarding should leave `left` alone. Neither of the first two facts tells us whether the program meets that obligation.

Now replace the seats by the stack of a type checker. Pass `mut k` into a comparison. The comparison gets part of the way through an argument, changes the stack and fails. Its caller catches that failure and tries unfolding a definition instead. The program has dealt with the possibility of failure. Did anybody put the stack back?

We learned to look for this distinction in every function that used both mutation and a fallible call. Blood made the search pleasant. It could not tell us which of a dozen changes the algorithm meant to keep after an unsuccessful guess.

## Names for a result

A traditional build can lose track of a test because a timestamp changed or a directory was copied. [Blood's compiler workflow](https://github.com/anomalyco/blood/blob/v0.0.25/docs/compiler-workflow.md) gives definitions and their dependencies identities that the tools can reuse. Change one function and it may be possible to reuse the answer for an unrelated test. If you are employing several agents to change a compiler, the number of tests that *do not need to run* matters.

For a reviewer this creates a small trap. Suppose a test flashes green in no time. You might have asked the compiler whether it already knows the result. You meant to ask the new backend to execute a recursion deep enough to exercise the machine stack. BLean's release experiments included fresh runs with the Blood test verdict cache disabled.

```sh
BLOOD_NO_VERDICT_CACHE=1 make test
```

For that command we also recorded how many tests actually executed. The distinction matters again in chapter 13. On one Mac we could make a native test crash even though two builds of the equivalent command-line program returned normally.

There are at least three places in this book where an old answer can come back. Blood can remember a test. BLean can remember a value. A package registry can remember a proof. At each place, ask to see the key. By the end of the second day the agents had spent more time discussing when it was safe to forget an answer than how to compute it.

## Three versions of a young compiler

The Blood package at BLean's [December 27 checkout](https://github.com/querygraph/blean/blob/beabaa8/package.blood) was simple enough to put on a card.

@@root package.blood text 1-6

A compiler release, a package version and the version of the Lean export format can all change independently. BLean `0.1.0` can be built with Blood `0.0.23` and emit a file marked `3.1.0` describing Lean `4.37.0`. Four numbers, four questions. We eventually had to write all four down for the same experiment.

The project's [kernel notes](https://github.com/querygraph/blean/blob/beabaa8/docs/kernel-design.md) give an unusually concrete reason for a minimum compiler version. In a triangular loop the inner loop might visit every earlier item for each new item. This is how you compare each pair once. The notes record a code generation fix for that pattern in 0.0.23. An innocent transformation in the compiler could otherwise change which pairs we considered.

Blood 0.0.24 was the compiler in the first edition of the [Blood Guide](https://firstpair.org/read/blood-guide/) that we had on hand. The ferry package was checked with it. While we were working, [0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25) arrived. Its release notes mention temporary views in loops, a slowdown during cold checking, capabilities for tests, ThinLTO and the work of finding type layouts. We had loops, large records, a test suite and a build using ThinLTO. Here was a patch release worth trying at once.

We kept the two versions alongside one another. The new bootstrap checked the archive for the host, kept the executable with the standard library it came with and selected both tools together. The Mac build printed the following.

```text
blood 0.0.25 (store vintage #e480e909)
```

A version in a manifest is a request. The version printed by the executable is an observation. A digest of that executable gives the next experiment something still more precise to compare.

## A publisher broke the build

This incident had nothing to do with logic. The main checkout had acquired a published article. A link in the publication directory pointed to a versioned artifact. Blood encountered the symbolic link as it examined the package and declined to build. An old `blean` binary could still sit in the very directory where the build failed.

Consider how persuasive a comparison of two old binaries can be. Both pass all the tests. Their speed barely differs. The proposed change looks harmless. An afternoon goes by.

The 0.0.25 worktree acquired a small build wrapper. It copied the top-level Blood sources and the kernel sources into a fresh directory. It preserved links in the source set so that Blood itself would still decide whether to accept them. Its callers passed the output and profile paths in full. The [wrapper](https://github.com/querygraph/blean/blob/dc7cb61/tools/blood.sh) ran Blood in that directory and removed the copy on the way out. The publisher could keep its link. The build had a much shorter list of inputs.

This is one reason a book about proof checking has to spend time on tools. A kernel could be entirely right about the file in front of it and we could be entirely wrong about which kernel ran.

## A bet we can settle

Our working bet was that a language developed at this pace could already express an independent kernel competitive with carefully tuned systems programs. A more extravagant bet was that it would beat all of them on Mathlib. The first bet paid for a surprising variety of investigations. The second one still had a number attached to it on the evening we recorded the race.

To understand why the last few seconds are so expensive, we need to see where the program gets a proof in the first place.

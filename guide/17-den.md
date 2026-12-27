# 17. One Den, two front doors

In [The Brattle Ferry](https://firstpair.org/books/brattle/) we have five seats left and three parties, of three, three and two. The first three get on. What should happen to the people at the end of the line?

There are several excellent answers to this question. Boarding a party that fits, stopping at the first refusal, selling every ticket in a charter together and filling all the seats are four different requirements. The little programs in that book have proved remarkably good at separating them.

I want to make another use of the ferry here. We published the examples. We can go back and ask a question about a release after the people who wrote it have gone on to build a proof checker and the compiler has gone on to a new version.

## The two tickets at the registry

The package manager is [rat](https://github.com/querygraph/rat/tree/348167cdf7302783169dddb4696ce5cccf2baab7). The registry is the Den. Visit [den.rattle.fast](https://den.rattle.fast/) and [den.blood.fast](https://den.blood.fast/). They are two views of the same Den. The language at the front of the shelf changes. This matters particularly if you translate a library and give both versions the same name.

Use rat 0.3.0 for the following commands. We give the precise source revision in the lab notes.

```sh
rat search brattle_ferry
rat info brattle_ferry
rat info blood:brattle_ferry
```

At the time of the experiment each of those last two inquiries turned up version 0.1.0. You might like to repeat them with `--json` and compare with `guide/data/rat-scute.json` and `guide/data/rat-drop.json` in this edition. These files record what we saw. A new release tomorrow should be a cause for celebration, even if it changes what you see on your screen.

A Rattle package is a *scute*. A Blood package is a *drop*. The names are useful little warnings that a package has its own way of being built, installed and checked.

| Ask rat about | Language | Where the program gets it |
|:--|:--|:--|
| `brattle_ferry` | Rattle | rat |
| `blood:brattle_ferry` | Blood | `blood pkg` |
| `rox:percent-encoding` | Rust | Cargo |
| `vox:tally` | OxCaml | opam |

The last row illustrates the name scheme. It makes no promise about the availability of a public release. There is a useful [chapter on the four families](https://github.com/querygraph/rat/blob/348167cdf7302783169dddb4696ce5cccf2baab7/guide/10-other-languages.md) in the rat book. The names let us find the report written by the tool that understands each language. They also tell us something about the limits of the report. For example, a result obtained under OxCaml may depend on assumptions that do not apply to stock OCaml.

## An entry in a lock file

Here is the substance of the lock file for our Rattle client. The compiler revision and the identity of the package are particularly important.

@@excerpt data/client.rat.lock text 2-5,8-13

The Den supplies the archive of the release. The package manager checks the archive against the recorded hash. It also records which state of the registry it saw. A later checkout can tell that a server is showing it an older state. The signed registry and the project's own lock file play different parts here. One describes the keeper's statement. The other records what the project relied on.

```sh
rat lock --check
rat audit
rat test --locked
rat prove --locked
```

Run these in a Rattle project. The first checks that the lock still fits the project's request and the required grants are in place. The second tells you what is on record. When we asked about our client it reported a proof by the Den with Rattle `3237c1496`. A test runs code. The last command puts questions to the prover about the locked packages. For the tests' own proof obligations there is `rat test --prove`.

There are more choices. A developer asking the prover to work on one particular function can get an answer quickly without proving the whole library. A build seeking the Rattle verdict on the finished program has the Bazel route described in [rat's build guide](https://github.com/querygraph/rat/blob/348167cdf7302783169dddb4696ce5cccf2baab7/guide/7-bazel-and-ci.md). A proof of the theorems in the packages and a verified executable are two claims worth spelling differently.

There is an excellent practical reason to keep these distinctions visible. A program that accepts a library with foreign code, extra axioms or a permission to skip proof has made a choice. Rat asks projects to grant such powers explicitly. A grant four levels down is as interesting as one on the first line of your own manifest.

## What Blood told us

The release record for `blood:brattle_ferry` contains three observations in our capture. Two were made with Blood 0.0.24 and one with 0.0.25. Each reports five proved overflow and bounds checks, six tests, one precondition and three postconditions. Read that last sentence again. The word *proved* modifies five checks.

Look closely at the two observations for 0.0.24. The numbers agree. The reports have different identities, beginning `f6e3bb2d` and `793d72cc`. The record for a Blood drop preserves the compiler, the counts and the identity of the report. A count of five in both reports cannot tell us whether every byte of the two reports was the same, or why it differed. The record for a Rattle proof in Chapter 19 answers a different question.

Here is a function in the drop.

@@excerpt data/ferry.blood.txt blood 11-17

The caller of `reserve` should have checked that the party fits. The result plus the party size should be precisely the number of free places before the reservation. In this release the contract clauses are checked during execution. The proof report about bounds and overflow is an answer to a different set of questions. We would be misrepresenting Blood if we advertised the whole boarding policy as a theorem on the strength of that report.

We fetched that release and ran `blood profile --prove .` with Blood 0.0.25. Here are the actual obligations. Keep the last line with the number above it.

@@excerpt data/profile25.txt text 3-15

The subtraction in `reserve` and the addition in its contract both have arithmetic obligations. Showing that we can evaluate the expression safely is different from showing that the equality it expresses always holds. The six tests in the drop passed under both the native and the virtual machine test engines.

The installer supplied by Blood takes a Git source, a release and a content hash. Our client actually used the source at `den.blood.fast/brattle_ferry.git`. The record includes a link back to the source of the book. The release commit in the Den and the source commit in the book can have different identifiers. Pin the thing you built.

## A line with a hole in it

Try a Rust package too.

```sh
rat info rox:percent-encoding --functions
```

When we asked about revision 2 of version 2.3.2, with alloc, default and std enabled, we got 12 proved and 13 partial. Compare these two neighbours in the report.

@@excerpt data/rox.txt text 2-6

Look for the name of the function your application calls. Read any remaining obligations and the assumptions introduced by `given`. A finding that the implementation is safe in one respect can coexist with an unanswered question about panic. A report about one choice of Cargo features does not automatically apply to another. An engineer selecting a dependency needs a way to find the obligation that is still open in the code they will actually use.

Rattle, Blood, Rust and OxCaml can now occupy the same page without pretending they have a common unit of proof. A number like five out of five is most informative when one can see all five questions.

## Where does BLean belong?

In [Continuous Proving](https://firstpair.org/books/continuous-proving/) we argued that a proof belongs with the code, its dependencies, the prover and the build. Each can move. The person maintaining a package should be able to discover which of yesterday's answers still apply today.

A kernel made in Blood can read the result of work done in Lean. Rat can find releases in more than one language. The Den can keep the history of checks performed after publication. These are three useful capabilities even before the three programs know one another's names.

Here is our proposal for employing them together. Give a property a precise mathematical statement. Have an independent checker replay the proof of the statement. Then provide an explicit, separately checkable account of the relation between the statement and each implementation. Keep both results. If the second part consists of running examples, say how many and which ones. If it is itself a proof, let us have the theorem and its assumptions.

There is no automatic Lean-to-Blood or Lean-to-Rattle correspondence in the tools used here. We are going to build a small, working example of the arrangement with the public packages and a temporary Den. It will be possible to see all the way across the gap.

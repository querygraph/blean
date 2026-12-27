# 7. How much is two plus three?

We ran this experiment while writing the book. It produced the first table in which you might reasonably want a red pencil for both columns.

Take the definitions shipped with Lean. At the end of the file put a theorem `sum` stating `Nat.add 2 3 = 5`. Offer as evidence the very short proof that five is equal to five. We trust the kernel to do the arithmetic. Make another file in which both appearances of five have been changed to zero.

So far there is nothing to write home about. Both official Lean checkers and both BLean kernels accept the first theorem and reject the second.

Now change the body of the definition of `Nat.add` to `fun _ _ => Nat.zero`. Leave its name, its type, the two lambdas, the rest of the environment and the theorem alone. Do this in **copies** of our fixtures. Nothing in your installation changes.

| Definition in the file | Answer offered | BLean | Lean |
|:--|--:|:--|:--|
| Usual | 5 | yes | yes |
| Usual | 0 | no | no |
| Return zero | 5 | no | yes |
| Return zero | 0 | yes | no |

These are observations. For each row we made an export of forty declarations for 4.37.0 and another for 4.38.0-rc1. For each export we ran the matching official `leanchecker`. We ran BLean in ordinary and reference modes with one, two and eight workers, in two builds, one on Blood 0.0.23 and one on 0.0.25. No verdict in that table depends on the worker count, the BLean mode or which one of those versions you choose.

## What did you mean by plus?

The regular Lean installation has an excellent reason to know how to add two numerals. We observed its built-in answer when we replaced the definition in a little artificial prelude. We did not alter the installed prelude. You cannot get the two bottom rows by casually defining a second `Nat.add` in a file that imports the original.

Our promise in BLean was to check a piece of mathematics expressed in the declarations in the file. We let the file tell us how to add. Under that convention, in the last two rows two plus three **is** zero. There is no theorem here about ordinary addition giving the wrong result. The two procedures differ over when they can take the ordinary meaning of addition for granted.

This is an important qualification to any claim that the checkers agree. A service that promises agreement with a particular Lean release needs a policy for a substituted prelude. It might require the standard prelude by identity, or decline a case where an expected primitive cannot be established. Reporting the two verdicts separately also preserves what the two runs taught us. Silently translating one into the other would lose information.

You can run the comparison independently.

```sh
python3 guide/lab/addition.py --blean ./blean
```

Here is the part of the generator that makes the change. The export helpers number expressions for us. We work within the original row so that even a reader that requires consecutive numbers will see the same sequence.

@@excerpt lab/addition.py python 11-28

Read the last two arguments of `e.decl` carefully. The type contains the application. The proof contains only the offered answer. That small asymmetry makes the kernel actually check a conversion.

## A licence to use the machine

Try implementing addition by giving one ticket to the successor of zero, two tickets to its successor, and so on. Now do a multiplication that way. A machine instruction looks very attractive indeed.

In `kernel/admit.blood` there is an examination that a function has to pass before we give it that privilege. For addition, introduce fresh variables `x` and `y`. Ask whether the file's definition, called `f` here, computes according to both equations.

```text
f x zero       ≡ x
f x (succ y)   ≡ succ (f x y)
```

Fresh variables make this a much better examination than a page of additions of small numbers. There is no particular value of `x` to peek at. The terms have to compare by the kernel's ordinary rules of reduction and equality. Our changed definition gives zero in the first line. A fresh `x` cannot be identified with zero.

One small line of Blood makes the examination worth giving.

@@root kernel/admit.blood blood 242-247

A bit in the mask is cleared. During the examination the machine cannot answer the very question we are trying to settle by invoking the shortcut under consideration. The declaration has to have the required type as well. If the examination doesn't succeed, ordinary unfolding is still available.

We once considered the examination of multiplication by itself. Suppose the step takes a smaller product and adds another copy of the first factor. This sounds like multiplication. But now use the changed addition from our table. The recursive equations can be impeccable with respect to this addition, and native multiplication can give the wrong result for the definitions in the file. The licence has to extend to the operations that the equations rely on. In the code, multiplication waits on addition and exponentiation waits on multiplication.

A checker ought to be especially careful when it comes to a conclusion that makes the rest of its work easier.

## A string from another year

There is a second way to earn a shortcut. For operations for which we do not have the small examination, we can recognise a specific known definition together with its dependencies. The checker stores a list of fingerprints, called pins. It includes the statement of a theorem on a dependency path. This is how it handles, among others, division, remainder, several bit operations and the types of strings and byte arrays.

The list is finite. During the second review a file called `reachability` was supposed to pass. It had been written by Lean 4.34.1. BLean reported a string literal without `String`. The type was sitting right there in the file.

The list of fingerprints lacked this version. In memory, the place where we recorded a recognised string type was also being used to decide whether a string type was there at all. That saved a distinction we needed.

Here is a particularly small example of the third answer from Chapter 4.

@@root tests/native/unknown-string.lean lean

The test file we feed to the checker is the corresponding export. It has a place to hold data. We have no reason to read that field as the representation of a Lean string from a known release. Run it and look at the exit status.

```sh
./blean native tests/native/unknown-string.ndjson
echo "$?"
```

Expect 2. A complete absence of the required type, or a proposed representation that cannot hold the data, can instead lead to a rejection. For a genuine new version we obtain the fingerprint from an independently built official `Init` export. `tools/pins.py` prints the candidate lines. Taking the answer from the file whose status is in dispute would turn the examination into a formality. A pin identifies a particular input to the implementation. It supplies no proof of the correctness of the implementation.

## The largest zero

A different arithmetic test asks us to compare a huge power with zero. Computation can be too expensive to carry out. There is a perennial temptation, especially where the convenient return type of a helper is an integer, to give back zero if the calculation fails.

Zero is a perfectly good answer to an arithmetic question. Using it for failure can prove a false statement. The regression called `nat-pow-huge` expects a rejection at the theorem `natPowTwoHuge`. BLean charges work for the sizes of the numbers before operating on them. The two checkers also have different resource policies. One documented difference concerns Lean's limit on computing numbers over 128 MB. BLean can sometimes establish an equality without ever computing the enormous number.

But why spend billions of steps comparing the first arguments of two applications if the last arguments already tell us what we need to know?

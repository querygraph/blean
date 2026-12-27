# BLean

slug: blean
shelf: formal-verification, programming, querygraph
default_edition: full

## Ownership

The `book` branch of `querygraph/blean` owns the book and pins the historical checker. This checkout brings the English book, lab, saved measurements and art together with the BLean source used for the listings. The book version is independent of any release of the compiler or checker. Do not replace the source in the archive with a newer kernel without updating and verifying every affected listing. Chapter 22 covers comparing newer kernels in separate trees.

## Build

Use the First Pair publishing toolchain and the instructions in the First Pair checkout. Use a clean, separate directory for compiling the historical checker. Blood 0.0.23 can refuse the versioned links in a publishing directory.

From the root of this source edition, run

```sh
python3 guide/verify.py
"$HOME/src/firstpair/publishing/scripts/build-library-book.sh" --repo-root "$PWD"
```

The prepare hook repeats the offline verification. Check the cover, title page, table of contents, tables and diagrams in the PDF. Check the image paths, proof examples, cross-references and navigation in the chapter reader, the complete HTML and the EPUB. The approved pair of Transylvania images lives under `cover`. The headboard is the wide image of the castle.

Every figure is embedded as a PNG. To redraw the figures after an editorial change, use `python3 guide/book/figures.py` with `rsvg-convert` installed. Review the underlying data before revising `guide/book/inputs.json`. Keep fresh experiment output under the root `build` directory.

## Publish

From this checkout, after the book has been built, preview its catalog entry with

```sh
source_dir="$PWD"
cd "$HOME/src/firstpair"
npm run library:publish -- "$source_dir" \
  --title "BLean" --kicker "Building a Lean proof checker in Blood" \
  --accent "#06314a" --lang en --full \
  --source "https://github.com/querygraph/blean/tree/book" \
  --tags "Blood,Lean,Formal verification,Proof checking,rat,Den,Continuous Proving" \
  --description "One changed byte, a checker that accepted too much, and a race across 838,926 Mathlib declarations. Build BLean, test a ferry rule in three languages and see what survives a compiler upgrade." \
  --dry-run --no-build --no-deploy --no-icloud --no-smoke
```

For a release, build again from the clean, pushed book branch. Commit and push any necessary shelf changes in First Pair before running the publisher. After checking the preview, invoke the same command with only `--no-deploy` in place of the five dry-run flags. The publisher commits the manifests, pushes them and delivers the versioned reading copies to `~/icloud/books`. The First Pair Git integration deploys the main branch. Verify the live catalog, the Formal Verification shelf, the book detail page and both readers. Compare the public PDF and EPUB and the iCloud copies byte for byte with this build.

---
name: blog-to-book
description: >-
  Turn an engineering blog corpus into a print-ready 7x10 Typst PDF, reflowable EPUB 3,
  KDP/IngramSpark wrap-around cover, and SHA-256 sovereign bundle — gated by an
  anti-forward-reference canon graph, runnable failure-mode seeds, exact citation
  verification, and visual pixel inspection of rendered pages. Use when distilling a
  large archive of engineering posts into a publishable technical book with zero stale
  or superseded claims.
---

# blog-to-book — turn an engineering blog into a verified print & digital book

A technical book built from a year of build logs fails in three predictable ways:
earlier posts contradict later architecture, numbers drift from live measurements, and
diagrams overflow print margins silently while `typst compile` exits 0. This skill
replaces manual copy-pasting with four hard gates.

## Before you start

Install two standalone binaries (no TeX Live bloat):

```bash
typst --version     # >= 0.13 (7x10 print PDF + KDP wrap-around cover)
pandoc --version    # >= 3.x  (reflowable EPUB 3 from Markdown twins)
```

## Procedure

1. **Index the full corpus before drafting a single paragraph.**
   Fetch all published post URLs, dates, categories, and IDs into a frozen JSON index.
   Establish one **canonical date cutoff** (e.g., December 2026) and list retired or
   superseded claims explicitly so no early post leaks back into a later chapter.

2. **Build the canon graph and failure-seed pack first.**
   - Author `canon/<book>.saga.json`: every core architecture concept gets an ID and
     `introduced_in` chapter number. Any mention in an earlier chapter fails the
     anti-forward-reference gate.
   - Author `canon/prometheus_seed.json`: attach 2–3 runnable failure-mode counterfactual
     seeds per chapter, each citing its source post ID.

3. **Keep matching `.typ` and `.md` twins sharing one `figures/*.svg` directory.**
   - Compile the 7"×10" print interior with `typst compile --root <workspace>` (needed
     whenever relative SVG paths cross sibling directories).
   - Escape literal `//` inside Typst content brackets (use backticks `` `//` ``) and
     escape `<` before digits (`\<3h`) so Typst never parses them as comments or labels.
   - Build the EPUB 3 via `pandoc` referencing the exact same vector SVGs.

4. **Compute exact KDP/IngramSpark wrap-around cover geometry.**
   - White-paper spine width: `pages * 0.002252"` (e.g., 102 pp → `0.2297"`).
   - Full cover width: `(2 * trim_w) + spine + (2 * 0.125" bleed)`.
   - Reserve a clean `2.0" × 1.2"` barcode safe zone on the lower-right back cover.
   - Wrap inner cover grids in explicit `box(width: ...)` containers so cards never
     overhang the border.

5. **Package as a byte-verified sovereign bundle.**
   Include print PDF, EPUB 3, print wrap cover, 1600×2560 digital cover, canon graph,
   failure seeds, `README-EDITION.md`, and `SHA256SUMS.txt` — or publish via `awshare`:

   ```bash
   awshare publish ./dist --out ./release --name field-manual-v1
   awshare fetch ./release/field-manual-v1.awshare.json --dest /tmp/verify
   ```

## The check that proves it worked

Never ship on a green `typst compile` exit code alone. Run all four gates and watch each
one fail on a mutated fixture at least once:

```bash
# 1. Canon & anti-forward-reference gate (0 forward refs, 0 retired claims)
python3 canon/verify_canon.py

# 2. Citation & stale-claim verifier (100% of E###/J### IDs resolve in frozen index)
python3 tests/e2e_verify.py --tier all

# 3. Visual pixel audit (render every PDF page + cover to PNG and check margins/overlap)
typst compile --format png --ppi 144 cover-print-wrap.typ build/cover-preview.png
python3 tests/visual_audit.py

# 4. Byte-verified distribution bundle
sha256sum -c build/SHA256SUMS.txt
```

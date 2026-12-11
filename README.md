# CS311 Phase 2 - Computing all covers of a string

My CS311 project. The program takes a string and computes **all its covers**,
following the algorithm of the paper

> Jakub Radoszewski and Wiktor Zuba,
> **"Computing String Covers in Sublinear Time"**,
> *Theory of Computing Systems*, volume 70, article 6 (2026).
> DOI: [10.1007/s00224-025-10258-3](https://doi.org/10.1007/s00224-025-10258-3)
> Authors' version: [arXiv:2409.14559](https://arxiv.org/abs/2409.14559)

Everything is written in plain Python 3 with the standard library only.

---

## 1. What a cover is

A string `C` is a **cover** (the paper also calls it a **quasiperiod**) of a
string `T` when every position of `T` lies inside some occurrence of `C` in `T`.

Example: `T = "abaababa"` and `C = "aba"`.

```
positions   0 1 2 3 4 5 6 7
T           a b a a b a b a
"aba" at 0  [0 1 2]
"aba" at 3          [3 4 5]
"aba" at 5              [5 6 7]
```

The three occurrences together touch positions 0 to 7, so `aba` is a cover of
`abaababa`. Every position is covered, and no position is left out.

Two facts that the whole program relies on:

* A cover is always a **prefix** of the string. Position 0 has to be covered,
  so some occurrence has to start at position 0. A string of length `n` has at
  most `n` covers, and we can describe the answer by the list of their lengths.
* A cover is always a **border** of the string (a prefix that is also a
  suffix). So the candidates are only the borders.

A cover is **proper** when it is shorter than the string. A string with no
proper cover is **superprimitive**. This project reports proper covers. The
whole string always covers itself, but that is trivial, so it is left out and
mentioned separately in the output.

---

## 2. Files

| File | What it is |
| --- | --- |
| `covers.py` | The implementation, one commented function per step. |
| `test_covers.py` | The tests. Run it with `python test_covers.py`. |
| `sample_outputs.txt` | Real output captured from running both files. |
| `requirements.txt` | No external libraries are used; see the note inside. |

---

## 3. How to run it

You need Python 3.8 or newer. Nothing to install.

```
python covers.py                      # built-in demo with several examples
python covers.py abaababa             # covers of one string
python covers.py abcabcabc ababab     # covers of several strings
python covers.py --file input.txt     # one string per line in the file
python test_covers.py                 # run the tests
```

The tests finish in about two seconds and print `All tests passed.` at the end.

Example run:

```
$ python covers.py abaababa
String      : abaababa
Length n    : 8
Alphabet    : 2 different character(s)
Threshold c : floor(log_2(8) / 6) = 0
Short covers (length <= c) : none
Long covers  (length >  c) : [3]
All proper covers          : 1
As progressions            : 3
Cover strings              : 'aba' (length 3)
Shortest cover             : 'aba' (length 3)
Trivial cover (whole string) : length 8
```

---

## 4. How the algorithm works

The paper (Section 3) chooses a threshold

```
c = floor( log_sigma(n) / 6 )
```

where `n` is the length of the string and `sigma` is the number of different
characters in it. Then it splits all cover lengths into two groups and computes
each group separately.

### 4.1 Short covers, length at most c (Lemma 3)

For a candidate length `i <= c`, the prefix `C = T[0..i)` is a cover of `T` if
and only if

1. `C` is a border of `T`, and
2. inside every window of `3c` consecutive characters of `T`, the occurrences
   of `C` that lie in the window cover the middle `c` characters of the window.

The point of the window is that `3c` characters fit in one machine word in the
paper's model, so each window is checked in constant time there. In my code
`middle_block_is_covered()` walks the windows and paints the middle block.

### 4.2 Long covers, length greater than c (Lemma 4)

Every cover is a border, so the only candidates are the borders longer than
`c`. I take them from the KMP failure chain (`border_lengths()`) and test each
one with `is_cover()`.

The paper tests them much faster. It asks a period query for the borders of `T`
as `O(log n)` arithmetic progressions, and inside each progression the covers
form a prefix of the progression, so only a cut-off value has to be found. I
use that shape of the argument (a cover is a border, longer than `c`), but I
test the candidates directly. See section 6.

### 4.3 Putting the two halves together

`compute_covers()` returns the two lists, and their union is the answer. The
demo prints the same string with `c = 0, 2, 6, 20, 54` to show that the merged
answer never changes; the threshold only decides which half finds each cover.
The test suite checks this for every possible `c` on thousands of strings.

### 4.4 The output form

The paper reports the answer as `O(log n)` disjoint arithmetic progressions
instead of a plain list, because the list of cover lengths can be long while
the progressions are short. `group_into_progressions()` builds that
representation, for example `[3, 4, 5, 9]` becomes `3, 4, 5 (step 1)` and `9`.
`expand_progressions()` turns it back into the list.

### 4.5 The cover array

`cover_array()` computes `Cov_T[l]` for every prefix length `l`, that is, the
length of the shortest cover of `T[0..l)`. A value equal to `l` means the
prefix is superprimitive. This is the array studied in Section 4 of the paper.

---

## 5. Results

All numbers below are from `sample_outputs.txt`, produced on this machine.
Timings are not part of the algorithm, they are just what my computer did.

### 5.1 Some strings and their covers

| String | Length | Proper covers |
| --- | --- | --- |
| `aba` | 3 | none (superprimitive) |
| `aaaa` | 4 | `a`, `aa`, `aaa` (lengths 1, 2, 3) |
| `ababab` | 6 | `ab`, `abab` (lengths 2, 4) |
| `abcabcabc` | 9 | `abc`, `abcabc` (lengths 3, 6) |
| `aabaa` | 5 | none |
| `abaababa` | 8 | `aba` (length 3) |
| `abaababaabaababaababa` (Fib7) | 21 | `aba`, `abaababa` (lengths 3, 8) |
| `abc` repeated 300 times | 900 | all multiples of 3 below 900 |

The Fib7 row is Figure 1 of the paper, which shows exactly these two covers
(`aba` and `abaababa`) for a Fibonacci string. `test_paper_figure_1` checks it.

### 5.2 The tests

`python test_covers.py` runs ten tests and they all pass:

| Test | What it checks |
| --- | --- |
| `test_hand_checked_examples` | 13 strings with answers worked out by hand |
| `test_building_blocks` | failure function, borders, Z-function, `is_cover` |
| `test_exhaustive_binary` | all 8190 binary strings of length 1..12 |
| `test_exhaustive_ternary` | all 29523 strings over `abc` of length 1..9 |
| `test_split_does_not_change_answer` | 26839 (string, threshold) pairs, every `c` from 0 to n+1 |
| `test_paper_figure_1` | the covers of Fib7 are exactly `aba` and `abaababa` |
| `test_paper_theorem_5_cover_array` | cover array of Fib3..Fib14 against Theorem 5 of the paper |
| `test_progressions` | the arithmetic progression form expands back to the same list |
| `test_shortest_cover_and_threshold` | shortest cover, superprimitive test, formula for `c` |
| `test_larger_inputs` | 65 medium strings against brute force, plus timed large inputs |

The important one is the comparison with `all_cover_lengths_brute_force()`.
That function is written in the most obvious possible way (try every prefix,
paint the positions it covers, check that nothing is unpainted), so it is a
completely independent check of the fast code.

In `test_split_does_not_change_answer`, 999 of the 26839 cases had a cover
found by the short-cover code, so the Lemma 3 part is really being used, not
skipped.

### 5.3 Timings

```
random string of length 200000 over 4 letters : 0 proper covers, 0.03 s
periodic string "abc" * 400 (length 1200)     : 399 proper covers, 0.39 s
cover array of Fib14 (length 610)             : 610 values, 0.25 s
```

A random string is fast because it has almost no borders, so the long-cover
part has almost nothing to do. A periodic string is the slow case for my
version: it has `n - 1` borders and almost all of them are covers, so the
direct test is called many times. That is the cost of the simplification
described next.

---

## 6. Simplifications and differences from the paper

I did not change the algorithm. The differences are in the data structures and
in how each candidate is checked, and they are listed here honestly.

1. **No packed representation.** The paper works in the word RAM model where
   the string is packed into machine words, which is where the
   `O(n / log_sigma n)` bound comes from. Python strings are not packed, so my
   program does not have that complexity. What I implemented is the structure
   of the algorithm: the split at `c`, the window test for short covers, and
   the border based test for long covers.

2. **Short covers, the set F is built by slicing.** The paper builds the set of
   `3c`-length factors starting at multiples of `c` and treats each factor as
   an integer, using a Boolean array of size `sigma^(3c)`. I just slice the
   window and search for occurrences of `C` inside it with the Z-function.
   Same condition, simpler and slower data structure.

3. **Windows are cut at the ends of the string, and there is one extra
   window.** The paper pads the string to a multiple of `c`. I cut each window
   at the ends of the string and I also check the block that starts at
   position 0. The reason this is safe: `|C| <= c`, so any occurrence of `C`
   that contains a position of a block starts at least `c-1` characters before
   the block and ends at least `c-1` characters after it, which means it always
   fits inside the window. The blocks tile the whole string, so checking every
   block covers every position. `test_split_does_not_change_answer` checks this
   against the brute force version for every threshold, on 26839 cases.

4. **Borders come from the KMP failure chain, not from a period query.** The
   paper uses a period query that returns all border lengths of `T` as
   `O(log n)` arithmetic progressions after `O(n / log_sigma n)` preprocessing.
   `border_lengths()` walks the failure chain instead, which gives the same
   set of lengths in `O(n)` time.

5. **Each long candidate is tested directly.** The paper finds a cut-off value
   per arithmetic progression using internal pattern matching (IPM) queries,
   which is the step that keeps the whole algorithm sublinear. My `is_cover()`
   checks one candidate in `O(n)` with the Z-function and the greedy covering
   scan. So the long-cover part costs `O(n)` per candidate border instead of
   `O(n / d)` per progression.

6. **The cover array is computed directly.** The paper gives a data structure
   of size `o(n)` that answers `Cov_T[l]` in `O(1)`. My `cover_array()` builds
   the whole array in `O(n)` per prefix, which is fine for the sizes in the
   tests but is not the point of Section 4. To show the values are right, the
   tests compare them with Theorem 5 of the paper for Fib3 to Fib14.

7. **No lower bound work.** Theorem 3 of the paper (the shortest cover cannot
   be computed with `o(n / log n)` operations in the PILLAR model) is a
   theoretical result. Nothing in the code relates to it.

8. **`sigma` is the number of different characters in the string.** The paper
   assumes an integer alphabet of size `sigma`. I use `len(set(T))`, which is
   the smallest alphabet the string fits in. For small strings the formula
   gives `c = 0`, so there are no short covers, and the program says so in the
   output. That is expected: `c` only becomes positive for large `n`.

9. **Proper covers only.** `cover_lengths()` leaves out the whole string. The
   trivial cover is reported on its own line.

The numbering of lemmas and theorems in this README follows the authors'
version of the paper (arXiv:2409.14559). The journal version may number the
results differently.

---

## 7. Complexity of what is in this repository

| Function | Time | Notes |
| --- | --- | --- |
| `failure_function`, `border_lengths` | `O(n)` | standard KMP |
| `z_function`, `occurrences` | `O(n + m)` | `m` is the pattern length |
| `is_cover` | `O(n)` | border check plus greedy covering |
| `covers_short` | `O(n * c)` | `c` candidates, each checked in `O(n)` |
| `covers_long` | `O(n * b)` | `b` is the number of borders longer than `c` |
| `cover_array` | `O(n^2)` or worse | one shortest cover computation per prefix |
| brute force (tests only) | `O(n^3)` | only for short strings |

---

## 8. Reference

Radoszewski, J., Zuba, W.: *Computing String Covers in Sublinear Time*.
Theory of Computing Systems **70**, article 6 (2026).
DOI: [10.1007/s00224-025-10258-3](https://doi.org/10.1007/s00224-025-10258-3)

An earlier version appeared at SPIRE 2024, and the authors' version is on arXiv
as [2409.14559](https://arxiv.org/abs/2409.14559).

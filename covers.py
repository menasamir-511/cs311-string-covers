#!/usr/bin/env python3
"""
covers.py - computing all covers of a string.

This is my implementation of the main algorithm of the paper

    Jakub Radoszewski and Wiktor Zuba,
    "Computing String Covers in Sublinear Time",
    Theory of Computing Systems, volume 70, article 6 (2026).
    DOI: 10.1007/s00224-025-10258-3

Only the Python standard library is used.

---------------------------------------------------------------
What a cover is (paper, Section 1)
---------------------------------------------------------------
A string C is a *cover* (also called a *quasiperiod*) of a string T when every
position of T lies inside some occurrence of C in T.

Example:  T = "abaababa",  C = "aba"
    "aba" occurs in T at positions 0, 3 and 5:
        a b a a b a b a
        0 1 2 3 4 5 6 7
        [0..2]  [3..5]
                  [5..7]
    Every position 0..7 is inside one of these occurrences, so "aba" is a
    cover of "abaababa".

A cover of T is always a *prefix* of T (position 0 has to be covered, so some
occurrence must start at 0). Therefore a string of length n has at most n
covers, and we can describe the answer just by the list of their lengths.

A cover is *proper* if it is shorter than T. A string with no proper cover is
called *superprimitive*. This file reports proper covers; the whole string T
is a cover of itself but it is not interesting.

---------------------------------------------------------------
How the algorithm works
---------------------------------------------------------------
The paper picks a threshold

        c = floor( log_sigma(n) / 6 )

where n is the length of T and sigma is the size of the alphabet (Section 3).
It then splits all cover lengths into two groups:

  SHORT covers have length <= c.
      Lemma 3 in the paper handles them. The idea is local checking: a prefix
      C of length i <= c is a cover of T if and only if
        (a) C is a border of T (that is, C is both a prefix and a suffix), and
        (b) inside every window of 3c consecutive characters of T, the
            occurrences of C that lie in the window cover the middle c
            characters of the window.
      Every window has length 3c, which in the paper fits in one machine word,
      so each check is very cheap there.

  LONG covers have length > c.
      Lemma 4 in the paper handles them. Every cover is a border, so it is
      enough to look at the borders of T that are longer than c, and to test
      those one by one. The paper tests them much faster with internal
      pattern matching and period queries; here the test is done directly
      (see README.md, "Differences from the paper").

The two lists together are exactly all the covers of T. The output of the
paper is a representation of the cover lengths as O(log n) arithmetic
progressions; function group_into_progressions() builds that representation.

---------------------------------------------------------------
How to run
---------------------------------------------------------------
    python covers.py                     # run the built-in demo
    python covers.py abaababa            # covers of one string
    python covers.py aba aaaa ababab     # covers of several strings
    python covers.py --file input.txt    # one string per line
"""

import math
import random
import sys
import time


# =====================================================================
# Part 1. Small string tools
#
# These are standard stringology tools that the main algorithm needs.
# Everything else in the file is built on top of them.
# =====================================================================

def failure_function(text):
    """KMP failure function.

    fail[i] is the length of the longest proper border of text[0..i].
    A border of a string is a prefix that is also a suffix, and "proper"
    means it is shorter than the whole string.

    Example: text = "ababa"
        fail = [0, 0, 1, 2, 3]
        fail[4] = 3 because "aba" is both a prefix and a suffix of "ababa".

    Time: O(len(text)).
    """
    n = len(text)
    fail = [0] * n
    for i in range(1, n):
        # k = length of the best border candidate for text[0..i]
        k = fail[i - 1]
        # Follow the failure links until the next character matches or k = 0.
        while k > 0 and text[i] != text[k]:
            k = fail[k - 1]
        if text[i] == text[k]:
            k += 1
        fail[i] = k
    return fail


def border_lengths(text):
    """All lengths L with 1 <= L < len(text) such that text[:L] == text[-L:].

    Returned in increasing order. We get them by walking the chain of
    failure links of the last position: every border of the whole string
    appears in that chain.

    Example: "ababa" -> [1, 3]   ("a" and "aba")
    """
    if not text:
        return []
    fail = failure_function(text)
    lengths = []
    k = fail[-1]
    while k > 0:
        lengths.append(k)
        k = fail[k - 1]
    lengths.reverse()
    return lengths


def z_function(s):
    """Z-array: z[i] is the length of the longest common prefix of s and s[i:].

    Example: s = "aabaa"
        z = [0, 1, 0, 2, 1]
        z[3] = 2 because s[3:] = "aa" matches the prefix "aa".

    Time: O(len(s)).
    """
    n = len(s)
    z = [0] * n
    left = right = 0          # [left, right] is the rightmost matched segment
    for i in range(1, n):
        if i <= right:
            # We are inside a known match, so reuse what we already know.
            z[i] = min(right - i + 1, z[i - left])
        # Try to extend the match character by character.
        while i + z[i] < n and s[z[i]] == s[i + z[i]]:
            z[i] += 1
        if i + z[i] - 1 > right:
            left, right = i, i + z[i] - 1
    return z


# A character that is not allowed in the input, used to glue two strings
# together so that a match can never cross the glued point.
SEPARATOR = "\x00"


def occurrences(pattern, text):
    """Start positions of all occurrences of pattern in text, increasing.

    Trick: run the Z-function on pattern + SEPARATOR + text. A position where
    the Z-value is at least len(pattern) is an occurrence of the pattern.

    Example: occurrences("aba", "abaababa") -> [0, 3, 5]

    Time: O(len(pattern) + len(text)).
    """
    if not pattern or len(pattern) > len(text):
        return []
    if SEPARATOR in pattern or SEPARATOR in text:
        # Extremely unlikely; fall back to a plain scan so we stay correct.
        return [i for i in range(len(text) - len(pattern) + 1)
                if text[i:i + len(pattern)] == pattern]
    combined = pattern + SEPARATOR + text
    z = z_function(combined)
    m = len(pattern)
    offset = m + 1                       # where text starts in combined
    return [i - offset for i in range(offset, len(combined)) if z[i] >= m]


def is_cover(text, length):
    """True if text[:length] is a cover of text.

    Three steps:
      1. length must be valid.
      2. text[:length] must be a border of text (prefix == suffix).
      3. the occurrences of text[:length] must leave no gap.

    Step 3 uses the classic greedy interval covering: walk over the
    occurrences from left to right and keep `covered` = the end of the
    rightmost covered position. If an occurrence starts after `covered`
    there is a hole, and the prefix is not a cover.

    Example: is_cover("abaababa", 3) -> True
    """
    n = len(text)
    if length <= 0 or length > n:
        return False
    cover = text[:length]
    # A cover must touch both ends of the string.
    if text[n - length:] != cover:
        return False
    covered = 0
    for start in occurrences(cover, text):
        if start > covered:
            return False          # hole between `covered` and `start`
        if start + length > covered:
            covered = start + length
            if covered >= n:
                return True
    return covered >= n


def all_cover_lengths_brute_force(text):
    """Reference version: try every prefix length and paint the covered cells.

    This is deliberately written in the most obvious way possible, so it can
    be used in the tests as an independent check of the fast code.

    Time: O(n^3) in the worst case. Only used for short strings.
    """
    n = len(text)
    result = []
    for length in range(1, n):        # proper covers only
        cover = text[:length]
        painted = [False] * n
        for start in range(0, n - length + 1):
            if text[start:start + length] == cover:
                for position in range(start, start + length):
                    painted[position] = True
        if all(painted):
            result.append(length)
    return result


# =====================================================================
# Part 2. The threshold c and the two halves of the algorithm
# =====================================================================

def short_threshold(n, sigma):
    """The paper's split point c = floor(log_sigma(n) / 6), Section 3.

    n     = length of the text
    sigma = size of the alphabet (number of different characters)

    For small strings the formula gives 0, which simply means "there are no
    short covers, use the long-cover part only". That is expected: the
    threshold comes from a word-RAM analysis and only becomes interesting for
    large n. The functions below accept an explicit c so that both halves can
    still be exercised on small inputs (the tests do exactly that).
    """
    if n < 2 or sigma < 2:
        return 0
    return int(math.floor(math.log(n) / math.log(sigma) / 6.0))


def middle_block_is_covered(text, cover, i, c):
    """Lemma 3 check: are the middle c characters of every 3c window covered?

    The windows are the substrings of T of length at most 3c that are centred
    on a block of c characters. Block j is text[j*c .. (j+1)*c), so the window
    for block j is text[j*c - c .. (j+1)*c + c), cut off at the ends of T.

    Why cutting the window is safe: |cover| = i <= c, so any occurrence of the
    cover that contains a position of block j starts at least at j*c - c + 1
    and ends at most at (j+1)*c + c - 1. Such an occurrence therefore always
    lies completely inside the window, so nothing is lost by ignoring
    characters outside it.

    The blocks tile the whole string, so if every block is covered, every
    position of T is covered.
    """
    n = len(text)
    i_len = i
    block = 0
    while block * c < n:
        block_start = block * c
        block_end = min(block_start + c, n)
        window_start = max(0, block_start - c)
        window_end = min(n, block_end + c)
        window = text[window_start:window_end]

        # Position of the block inside the window.
        need_from = block_start - window_start
        need_to = block_end - window_start

        # Greedy covering of [need_from, need_to) with occurrences of cover.
        covered = need_from
        for start in occurrences(cover, window):
            if start > covered:
                return False              # hole inside the block
            if start + i_len > covered:
                covered = start + i_len
                if covered >= need_to:
                    break
        if covered < need_to:
            return False                  # ran out of occurrences
        block += 1
    return True


def covers_short(text, c):
    """Lemma 3: all cover lengths that are at most c.

    For each candidate length i = 1..c:
        C = text[:i]
        if C is a border of T and the middle c characters of every 3c window
        are covered by occurrences of C, then i is a cover length.

    Time: O(n * c) with the direct checks used here.
    """
    n = len(text)
    result = []
    if n == 0 or c <= 0:
        return result
    c = min(c, n - 1)                     # a proper cover is shorter than T
    for i in range(1, c + 1):
        cover = text[:i]
        # Condition (a): a cover has to be a border.
        if text[n - i:] != cover:
            continue
        # Condition (b): the local window test.
        if middle_block_is_covered(text, cover, i, c):
            result.append(i)
    return result


def covers_long(text, c):
    """Lemma 4: all cover lengths that are greater than c.

    Every cover is a border, so the only candidates are the borders of T that
    are longer than c. Each candidate is checked directly with is_cover().

    Time: O(n) per candidate border.
    """
    n = len(text)
    result = []
    for length in border_lengths(text):
        if length > c and length < n and is_cover(text, length):
            result.append(length)
    return result


def compute_covers(text, c=None):
    """Run the whole algorithm on one string.

    Returns a tuple (short_covers, long_covers, c):
        short_covers = cover lengths <= c   (Lemma 3)
        long_covers  = cover lengths >  c   (Lemma 4)
        c            = the threshold that was used

    If c is None the paper's formula floor(log_sigma(n)/6) is used, where
    sigma is the number of different characters in text.
    """
    n = len(text)
    if c is None:
        sigma = len(set(text)) if text else 0
        c = short_threshold(n, sigma)
    c = max(0, min(c, max(n - 1, 0)))
    short = covers_short(text, c)
    long_ = covers_long(text, c)
    return short, long_, c


def cover_lengths(text, c=None):
    """All proper cover lengths of text, increasing."""
    short, long_, _ = compute_covers(text, c)
    return sorted(short + long_)


def shortest_cover(text):
    """Length of the shortest proper cover, or len(text) if there is none.

    Returning len(text) matches the cover array of the paper: Cov_T[l] = l
    exactly when the prefix of length l has no proper cover.
    """
    lengths = cover_lengths(text)
    return lengths[0] if lengths else len(text)


def is_superprimitive(text):
    """True if text has no proper cover."""
    return len(cover_lengths(text)) == 0


def cover_array(text):
    """Cov_T[l] for l = 1..n: shortest cover length of each prefix.

    Cov_T[l] = l means the prefix text[:l] is superprimitive.

    This is the array of the paper (Section 4, Theorem 2), computed here in
    the straightforward way: for every prefix, look at its borders from
    shortest to longest and take the first one that is a cover.

    Time: O(n) per prefix in the worst case, so O(n^2) overall. The paper
    builds a data structure of size o(n) that answers in O(1); that is not
    implemented here (see README.md).
    """
    result = []
    for length in range(1, len(text) + 1):
        prefix = text[:length]
        answer = length                     # superprimitive by default
        for border in border_lengths(prefix):
            if is_cover(prefix, border):
                answer = border
                break
        result.append(answer)
    return result


# =====================================================================
# Part 3. Output helpers
# =====================================================================

def group_into_progressions(lengths):
    """Represent a sorted list of lengths as arithmetic progressions.

    The paper shows that the cover lengths of a string of length n can always
    be written as O(log n) disjoint arithmetic progressions, and that is how
    the answer is reported there. This function builds that representation.

    Returns a list of (start, difference, count) triples. A single length is
    returned as (length, 0, 1).

    Example: [3, 4, 5, 9] -> [(3, 1, 3), (9, 0, 1)]
    """
    progressions = []
    for length in lengths:
        if progressions:
            start, difference, count = progressions[-1]
            step = difference if count > 1 else None
            # The previous progression has one element: it can grow into a
            # progression of two if the new length is larger.
            if count == 1:
                progressions[-1] = (start, length - start, 2)
                continue
            if step is not None and length == start + step * count:
                progressions[-1] = (start, difference, count + 1)
                continue
        progressions.append((length, 0, 1))
    return progressions


def expand_progressions(progressions):
    """Inverse of group_into_progressions: back to a plain list of lengths."""
    lengths = []
    for start, difference, count in progressions:
        if count == 1:
            lengths.append(start)
        else:
            lengths.extend(start + difference * k for k in range(count))
    return lengths


def describe_progressions(progressions):
    """Human readable form, e.g. "3, 4, 5 (step 1)"."""
    parts = []
    for start, difference, count in progressions:
        if count == 1:
            parts.append(str(start))
        else:
            last = start + difference * (count - 1)
            parts.append("%d, %d, ..., %d (step %d)" % (start, start + difference, last, difference))
    return "; ".join(parts) if parts else "none"


def format_report(text):
    """Build a readable report for one string."""
    n = len(text)
    sigma = len(set(text)) if text else 0
    short, long_, c = compute_covers(text)
    lengths = sorted(short + long_)
    progressions = group_into_progressions(lengths)

    lines = []
    lines.append("String      : %s" % (text if text else "(empty)"))
    lines.append("Length n    : %d" % n)
    lines.append("Alphabet    : %d different character(s)" % sigma)
    if n >= 2 and sigma >= 2:
        lines.append("Threshold c : floor(log_%d(%d) / 6) = %d" % (sigma, n, c))
    else:
        lines.append("Threshold c : %d (too short for the formula)" % c)
    lines.append("Short covers (length <= c) : %s" % (short if short else "none"))
    lines.append("Long covers  (length >  c) : %s" % (long_ if long_ else "none"))
    lines.append("All proper covers          : %d" % len(lengths))
    if lengths:
        lines.append("As progressions            : %s" % describe_progressions(progressions))
        lines.append("Cover strings              : %s"
                     % ", ".join("%r (length %d)" % (text[:l], l) for l in lengths))
        lines.append("Shortest cover             : %r (length %d)" % (text[:lengths[0]], lengths[0]))
    else:
        lines.append("Shortest cover             : none - the string is superprimitive")
    lines.append("Trivial cover (whole string) : length %d" % n)
    return "\n".join(lines)


# =====================================================================
# Part 4. Demo and command line
# =====================================================================

def fibonacci_string(m):
    """The m-th Fibonacci string: Fib0 = "b", Fib1 = "a", Fibm = Fib(m-1)Fib(m-2)."""
    previous, current = "b", "a"
    for _ in range(2, m + 1):
        previous, current = current, current + previous
    return current


def run_demo():
    """Print the covers of a few strings, then show the timing on big inputs."""
    print("=" * 70)
    print("CS311 Phase 2 - all covers of a string")
    print("Radoszewski & Zuba, Computing String Covers in Sublinear Time")
    print("Theory of Computing Systems 70, article 6 (2026)")
    print("DOI: 10.1007/s00224-025-10258-3")
    print("=" * 70)

    examples = [
        ("aba", "no proper cover: the letter b appears only once"),
        ("aaaa", "every prefix is a cover"),
        ("ababab", "ab and abab"),
        ("abcabcabc", "abc and abcabc"),
        ("aabaa", "no proper cover"),
        ("abaababa", "the example from the definition of a cover"),
        (fibonacci_string(7), "Fib7: the two covers shown in Figure 1 of the paper"),
        ("aabaab", "aab is a cover: it occurs at positions 0 and 3"),
    ]

    for text, note in examples:
        print()
        print("-" * 70)
        print("Example: %s" % note)
        print("-" * 70)
        print(format_report(text))

    print()
    print("-" * 70)
    print("Both halves of the algorithm on one string")
    print("-" * 70)
    text = fibonacci_string(9)          # length 55
    for c in (0, 2, 6, 20, 54):
        short, long_, _ = compute_covers(text, c=c)
        merged = sorted(short + long_)
        print("c = %2d -> short %s, long %s, merged %s"
              % (c, short if short else "[]", long_ if long_ else "[]", merged))
    print("The merged answer is the same for every c: the split only decides")
    print("which half of the algorithm finds each cover.")

    print()
    print("-" * 70)
    print("Timing")
    print("-" * 70)
    generator = random.Random(20261210)

    # A long random string over a small alphabet: few borders, so the border
    # based part is cheap.
    big = "".join(generator.choice("acgt") for _ in range(200000))
    start = time.perf_counter()
    short, long_, c = compute_covers(big)
    elapsed = time.perf_counter() - start
    print("random string of length %d over 4 letters: %d proper covers, "
          "c = %d, %.3f s" % (len(big), len(short) + len(long_), c, elapsed))

    # A periodic string: many borders, and every border is a cover.
    periodic = "abc" * 400
    start = time.perf_counter()
    short, long_, c = compute_covers(periodic)
    elapsed = time.perf_counter() - start
    print("periodic string 'abc' * 400 (length %d): %d proper covers, "
          "c = %d, %.3f s" % (len(periodic), len(short) + len(long_), c, elapsed))

    # Cover array of a Fibonacci string, compared with the paper's Theorem 5.
    fib = fibonacci_string(14)
    start = time.perf_counter()
    array = cover_array(fib)
    elapsed = time.perf_counter() - start
    print("cover array of Fib14 (length %d): %d values, %.3f s"
          % (len(fib), len(array), elapsed))
    print("  first 20 values: %s" % array[:20])
    print("  last 20 values : %s" % array[-20:])


def read_strings_from_file(path):
    """One string per line; empty lines are skipped."""
    with open(path, "r", encoding="utf-8") as handle:
        return [line.rstrip("\n") for line in handle if line.strip()]


def main(argv):
    """Command line entry point."""
    arguments = argv[1:]

    if not arguments:
        run_demo()
        return 0

    if arguments[0] in ("-h", "--help"):
        print(__doc__)
        return 0

    if arguments[0] == "--file":
        if len(arguments) < 2:
            print("error: --file needs a path", file=sys.stderr)
            return 2
        strings = read_strings_from_file(arguments[1])
    else:
        strings = arguments

    for index, text in enumerate(strings):
        if index:
            print()
        print(format_report(text))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

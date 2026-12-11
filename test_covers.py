#!/usr/bin/env python3
"""
test_covers.py - tests for covers.py

Run it with:

    python test_covers.py

Every test prints one line. At the end you get a summary, and the script exits
with code 0 if everything passed and 1 otherwise.

The tests check the fast algorithm in two independent ways:
  * against all_cover_lengths_brute_force(), which paints every covered
    position in the most obvious way, and
  * against two concrete results from the paper itself: Figure 1 (covers of a
    Fibonacci string) and Theorem 5 (the cover array of Fibonacci strings).

They also check that the short/long split of the paper does not change the
answer: for every possible threshold c the union of the two halves must be the
same set of cover lengths.
"""

import itertools
import random
import sys
import time

from covers import (
    all_cover_lengths_brute_force,
    border_lengths,
    compute_covers,
    cover_array,
    cover_lengths,
    expand_progressions,
    fibonacci_string,
    group_into_progressions,
    is_cover,
    is_superprimitive,
    occurrences,
    short_threshold,
    shortest_cover,
)

# ---------------------------------------------------------------------
# Tiny test harness: no external libraries, one line per test.
# ---------------------------------------------------------------------

RESULTS = []


def check(name, condition, detail=""):
    """Record and print the result of one test."""
    RESULTS.append((name, bool(condition)))
    status = "PASS" if condition else "FAIL"
    print("[%s] %s%s" % (status, name, ("  " + detail) if (detail and not condition) else ""))
    return condition


def run_test(function):
    """Run one test function; an exception counts as a failure."""
    name = function.__name__
    started = time.perf_counter()
    try:
        ok, detail = function()
    except Exception as error:                      # noqa: BLE001 - report and continue
        check(name, False, "%s: %s" % (type(error).__name__, error))
        return
    elapsed = time.perf_counter() - started
    check(name, ok, detail or "")
    print("       (%.2f s)" % elapsed)


# ---------------------------------------------------------------------
# Test 1. Small examples worked out by hand.
# ---------------------------------------------------------------------

def test_hand_checked_examples():
    """Cases I checked by hand before writing the code."""
    expected = {
        "a": [],                      # length 1, no proper cover
        "ab": [],
        "aa": [1],
        "aba": [],
        "abab": [2],
        "aaaa": [1, 2, 3],
        "ababab": [2, 4],
        "abcabcabc": [3, 6],
        "aabaa": [],
        "abaababa": [3],
        "aabaabaa": [5],
        "abababa": [3, 5],
        "abcab": [],
    }
    problems = []
    for text, want in expected.items():
        got = cover_lengths(text)
        if got != want:
            problems.append("%r: got %s, want %s" % (text, got, want))
    return not problems, "; ".join(problems)


# ---------------------------------------------------------------------
# Test 2. Every binary string up to a given length.
# ---------------------------------------------------------------------

def test_exhaustive_binary():
    """All binary strings of length 1..12 against the brute force version."""
    checked = 0
    problems = []
    for length in range(1, 13):
        for letters in itertools.product("ab", repeat=length):
            text = "".join(letters)
            want = all_cover_lengths_brute_force(text)
            got = cover_lengths(text)
            checked += 1
            if got != want:
                problems.append("%r: got %s, want %s" % (text, got, want))
                if len(problems) > 5:
                    break
        if problems:
            break
    print("       %d strings checked" % checked)
    return not problems, "; ".join(problems)


# ---------------------------------------------------------------------
# Test 3. Every ternary string up to a given length.
# ---------------------------------------------------------------------

def test_exhaustive_ternary():
    """All strings over {a,b,c} of length 1..9 against the brute force version."""
    checked = 0
    problems = []
    for length in range(1, 10):
        for letters in itertools.product("abc", repeat=length):
            text = "".join(letters)
            want = all_cover_lengths_brute_force(text)
            got = cover_lengths(text)
            checked += 1
            if got != want:
                problems.append("%r: got %s, want %s" % (text, got, want))
                if len(problems) > 5:
                    break
        if problems:
            break
    print("       %d strings checked" % checked)
    return not problems, "; ".join(problems)


# ---------------------------------------------------------------------
# Test 4. The split threshold does not change the answer.
# ---------------------------------------------------------------------

def test_split_does_not_change_answer():
    """For every threshold c the two halves together give the same covers.

    The paper's formula picks c = floor(log_sigma(n)/6), which is 0 for small
    strings. Here we force every possible c from 0 to n so that the short-cover
    code of Lemma 3 is really exercised, and check that
        covers_short(c) + covers_long(c) == brute force
    for all of them.
    """
    generator = random.Random(7)
    texts = ["".join(letters) for length in range(1, 11)
             for letters in itertools.product("ab", repeat=length)]
    texts += ["".join(generator.choice("abc") for _ in range(generator.randint(1, 40)))
              for _ in range(200)]
    texts += ["a" * 15, "ab" * 12, "abc" * 9, "aab" * 10]

    checked = 0
    short_hits = 0          # how often the Lemma 3 code found a cover
    problems = []
    for text in texts:
        want = all_cover_lengths_brute_force(text)
        for c in range(0, len(text) + 2):
            short, long_, used = compute_covers(text, c=c)
            got = sorted(short + long_)
            checked += 1
            if got != want:
                problems.append("%r with c=%d: got %s, want %s" % (text, c, got, want))
                break
            # Every length must be in exactly one half.
            if set(short) & set(long_):
                problems.append("%r with c=%d: length in both halves" % (text, c))
                break
            if any(length > used for length in short):
                problems.append("%r with c=%d: short list too long" % (text, c))
                break
            if short:
                short_hits += 1
        if problems:
            break
    print("       %d (string, threshold) pairs checked, %d of them with a"
          " cover found by the short-cover code" % (checked, short_hits))
    return not problems, "; ".join(problems)


# ---------------------------------------------------------------------
# Test 5. Figure 1 of the paper: covers of a Fibonacci string.
# ---------------------------------------------------------------------

def test_paper_figure_1():
    """Figure 1 of the paper: Fib7 has exactly the two covers aba and abaababa.

    Fib0 = b, Fib1 = a, Fibm = Fib(m-1) + Fib(m-2), so
    Fib7 = "abaababaabaababaababa" (length 21) with proper covers of
    length 3 and 8.
    """
    fib7 = fibonacci_string(7)
    if fib7 != "abaababaabaababaababa":
        return False, "Fib7 built wrong: %r" % fib7
    got = cover_lengths(fib7)
    if got != [3, 8]:
        return False, "got %s, want [3, 8]" % got
    covers = [fib7[:length] for length in got]
    if covers != ["aba", "abaababa"]:
        return False, "cover strings %s" % covers
    # Also check that Fib5 = "abaababa" has "aba" as its only proper cover.
    if cover_lengths(fibonacci_string(5)) != [3]:
        return False, "Fib5 covers are wrong"
    return True, ""


# ---------------------------------------------------------------------
# Test 6. Theorem 5 of the paper: the cover array of Fibonacci strings.
# ---------------------------------------------------------------------

def fibonacci_cover_array_by_theorem(m):
    """CovFib[l] for l = 1..F_m, computed with the rules of Theorem 5.

    Theorem 5 (paper, Section 4.1), with F_k = |Fib_k|:
      - CovFib[l] = l              if l <= 2
      - CovFib[l] = 3              if l = F_k for odd  k >= 3
      - CovFib[l] = 5              if l = F_k for even k >= 4
      - CovFib[l] = l              if l = F_k - 1 or l = 2F_k - 1 for k >= 4
      - CovFib[l] = CovFib[l - F_(k-1)]   when F_k < l < F_(k+1)
    """
    # Lengths of the Fibonacci strings: F_0 = 1, F_1 = 1, F_2 = 2, ...
    lengths = [1, 1]
    while len(lengths) <= m + 2:
        lengths.append(lengths[-1] + lengths[-2])
    n = lengths[m]

    corner_small = {1, 2}
    corner_three = set()
    corner_five = set()
    corner_identity = set()
    for k in range(3, m + 1):
        if k % 2 == 1:
            corner_three.add(lengths[k])
        elif k >= 4:
            corner_five.add(lengths[k])
    for k in range(4, m + 1):
        corner_identity.add(lengths[k] - 1)
        corner_identity.add(2 * lengths[k] - 1)

    memo = {}

    def value(position):
        if position in memo:
            return memo[position]
        if position in corner_small:
            answer = position
        elif position in corner_three:
            answer = 3
        elif position in corner_five:
            answer = 5
        elif position in corner_identity:
            answer = position
        else:
            # Find k with F_k < position < F_(k+1).
            k = 1
            while not (lengths[k] < position < lengths[k + 1]):
                k += 1
            answer = value(position - lengths[k - 1])
        memo[position] = answer
        return answer

    return [value(position) for position in range(1, n + 1)]


def test_paper_theorem_5_cover_array():
    """Our cover array must match Theorem 5 of the paper for Fib3..Fib14."""
    problems = []
    for m in range(3, 15):
        fib = fibonacci_string(m)
        ours = cover_array(fib)
        theirs = fibonacci_cover_array_by_theorem(m)
        if len(ours) != len(theirs):
            problems.append("Fib%d: length %d vs %d" % (m, len(ours), len(theirs)))
            continue
        differences = [(index + 1, a, b) for index, (a, b) in enumerate(zip(ours, theirs)) if a != b]
        if differences:
            problems.append("Fib%d: first difference at l=%d (ours %d, theorem %d)"
                            % (m, differences[0][0], differences[0][1], differences[0][2]))
    # The paper's proof mentions CovFib[6] = 3; check that too.
    if cover_array(fibonacci_string(8))[5] != 3:
        problems.append("CovFib[6] is not 3")
    return not problems, "; ".join(problems)


# ---------------------------------------------------------------------
# Test 7. The building blocks on their own.
# ---------------------------------------------------------------------

def test_building_blocks():
    """Failure function, borders, Z-function and is_cover on known inputs."""
    problems = []
    if border_lengths("ababa") != [1, 3]:
        problems.append("borders of ababa")
    if border_lengths("aaaa") != [1, 2, 3]:
        problems.append("borders of aaaa")
    if border_lengths("abc") != []:
        problems.append("borders of abc")
    if occurrences("aba", "abaababa") != [0, 3, 5]:
        problems.append("occurrences of aba in abaababa: %s" % occurrences("aba", "abaababa"))
    if occurrences("aa", "aaaa") != [0, 1, 2]:
        problems.append("overlapping occurrences")
    if occurrences("xyz", "abc") != []:
        problems.append("missing pattern")
    if not is_cover("abaababa", 3):
        problems.append("aba should cover abaababa")
    if is_cover("abaababa", 2):
        problems.append("ab should not cover abaababa")
    # The whole string is a cover of itself; cover_lengths() leaves it out
    # because it only reports proper covers.
    if not is_cover("abaababa", 8):
        problems.append("the whole string should count as a cover of itself")
    if 8 in cover_lengths("abaababa"):
        problems.append("the whole string must not appear among the proper covers")
    # Random cross-check of is_cover against the painting version.
    generator = random.Random(11)
    for _ in range(300):
        text = "".join(generator.choice("ab") for _ in range(generator.randint(1, 25)))
        brute = all_cover_lengths_brute_force(text)
        for length in range(1, len(text) + 1):
            # brute holds proper covers only, and the whole string always
            # covers itself, so length == n is expected to be True.
            expected = (length == len(text)) or (length in brute)
            if is_cover(text, length) != expected:
                problems.append("is_cover(%r, %d)" % (text, length))
                break
        if problems:
            break
    return not problems, "; ".join(problems)


# ---------------------------------------------------------------------
# Test 8. The arithmetic progression representation.
# ---------------------------------------------------------------------

def test_progressions():
    """group_into_progressions() must describe exactly the same lengths."""
    generator = random.Random(5)
    problems = []
    if group_into_progressions([3, 4, 5, 9]) != [(3, 1, 3), (9, 0, 1)]:
        problems.append("fixed example")
    if group_into_progressions([]) != []:
        problems.append("empty list")
    for _ in range(300):
        lengths = sorted(generator.sample(range(1, 200), generator.randint(0, 12)))
        if expand_progressions(group_into_progressions(lengths)) != lengths:
            problems.append("round trip failed for %s" % lengths)
            break
    # The real check: covers of a random string, through the progression form.
    for _ in range(100):
        text = "".join(generator.choice("abc") for _ in range(generator.randint(1, 60)))
        lengths = cover_lengths(text)
        progressions = group_into_progressions(lengths)
        if expand_progressions(progressions) != lengths:
            problems.append("covers of %r" % text)
            break
        if len(progressions) > 4 * max(1, len(text).bit_length()):
            problems.append("too many progressions for %r" % text)
            break
    return not problems, "; ".join(problems)


# ---------------------------------------------------------------------
# Test 9. Shortest cover, superprimitive strings, and the threshold formula.
# ---------------------------------------------------------------------

def test_shortest_cover_and_threshold():
    """shortest_cover(), is_superprimitive() and short_threshold()."""
    problems = []
    if shortest_cover("abaababa") != 3:
        problems.append("shortest cover of abaababa")
    if shortest_cover("aba") != 3:
        problems.append("superprimitive string should return its own length")
    if not is_superprimitive("aba"):
        problems.append("aba should be superprimitive")
    if is_superprimitive("aaaa"):
        problems.append("aaaa should not be superprimitive")
    # The formula of the paper, Section 3.
    cases = [(21, 2, 0), (1000000, 2, 3), (1000000, 4, 1), (64, 2, 1), (1, 2, 0)]
    for n, sigma, want in cases:
        got = short_threshold(n, sigma)
        if got != want:
            problems.append("short_threshold(%d, %d) = %d, want %d" % (n, sigma, got, want))
    return not problems, "; ".join(problems)


# ---------------------------------------------------------------------
# Test 10. Larger inputs, timed.
# ---------------------------------------------------------------------

def test_larger_inputs():
    """Bigger strings: compare with brute force where possible, and time it."""
    generator = random.Random(2026)
    problems = []

    # Medium strings of several shapes, still compared with the brute force.
    shapes = []
    for _ in range(60):
        shapes.append("".join(generator.choice("ab") for _ in range(generator.randint(30, 120))))
    shapes += ["a" * 120, "ab" * 60, "abc" * 40, "aab" * 40, "abaab" * 24]
    for text in shapes:
        want = all_cover_lengths_brute_force(text)
        got = cover_lengths(text)
        if got != want:
            problems.append("%r: got %s, want %s" % (text[:30], got, want))
            break

    # A large random string: the answer is usually empty, but it must be fast.
    big = "".join(generator.choice("acgt") for _ in range(200000))
    started = time.perf_counter()
    got = cover_lengths(big)
    elapsed = time.perf_counter() - started
    print("       random string of length 200000: %d covers in %.2f s" % (len(got), elapsed))
    if got:
        problems.append("random string of length 200000 has covers: %s" % got[:5])

    # A long periodic string: every multiple of 3 is a cover.
    periodic = "abc" * 300
    started = time.perf_counter()
    got = cover_lengths(periodic)
    elapsed = time.perf_counter() - started
    print("       'abc' * 300: %d covers in %.2f s" % (len(got), elapsed))
    if got != [3 * k for k in range(1, 300)]:
        problems.append("'abc' * 300 covers are wrong")
    return not problems, "; ".join(problems)


# ---------------------------------------------------------------------

def main():
    print("Testing covers.py")
    print("=" * 70)
    tests = [
        test_hand_checked_examples,
        test_building_blocks,
        test_exhaustive_binary,
        test_exhaustive_ternary,
        test_split_does_not_change_answer,
        test_paper_figure_1,
        test_paper_theorem_5_cover_array,
        test_progressions,
        test_shortest_cover_and_threshold,
        test_larger_inputs,
    ]
    for test in tests:
        run_test(test)

    passed = sum(1 for _, ok in RESULTS if ok)
    total = len(RESULTS)
    print("=" * 70)
    print("%d of %d tests passed" % (passed, total))
    if passed != total:
        print("FAILED: %s" % ", ".join(name for name, ok in RESULTS if not ok))
        return 1
    print("All tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

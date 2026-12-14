"""Run the unit tests in several processes at once (the owner, Nov 2026: the Windows build spent
55 of its 62 minutes running them one after another).

    python tools/run_tests.py [-j N]

Every tests/test_*.py runs, in groups handed out to N processes (default: the number of
processors, at most 4) as each finishes its last group. The groups are about the same size in
bytes of test files (a rough guess at how long they take), each a mix of big and small files: up
to 0.37.1 each group was a run of neighbours by size, so the first held the 28 biggest files and
took as long as all the others together (1,073 of 1,077 s on Linux, 4,732 of 4,739 s on Windows,
the other processes waiting). Each process is an ordinary `python -m unittest tests.test_a tests.test_b ...`
(tests/__init__.py tears Qt down at its exit and gives it its own settings file, library and
recovery folder), so nothing is shared between them. It fails when any group fails, and when the
groups together ran fewer tests than unittest discover finds (a file whose import failed).

A group still running after --limit minutes (default LIMIT) is stopped and fails, naming the
test it was in (the owner, Dec 14 2026, of a build whose quick battery waited two hours on a
window no step answered: "Is it even possible?" to give the tests a time limit). Each group runs
with -v for that: unittest writes and flushes a test's name before running it."""

import argparse
import os
import re
import subprocess
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMIT = 40          # minutes a group may run (a group takes up to about 20 on Windows today)
_STARTED = re.compile(r"^(\S+ \(\S+\)) \.\.\. ", re.M)


def test_modules():
    """[(tests.test_* module name, its file's size in bytes)], the biggest file first."""
    folder = os.path.join(ROOT, "tests")
    names = [f[:-3] for f in os.listdir(folder) if f.startswith("test_") and f.endswith(".py")]
    sized = [("tests." + n, os.path.getsize(os.path.join(folder, n + ".py"))) for n in names]
    sized.sort(key=lambda m: (-m[1], m[0]))
    return sized


def groups(mods, jobs):
    """mods [(name, size)] in about four groups per process, of about the same total size: each
    file, the biggest first, goes to the group with the least so far. The group with the most
    comes first."""
    n = max(1, min(len(mods), jobs * 4))
    bins = [[0, k, []] for k in range(n)]
    for name, size in mods:
        least = min(bins)
        least[0] += size
        least[2].append(name)
    bins.sort(key=lambda b: (-b[0], b[1]))
    return [b[2] for b in bins if b[2]]


def discovered():
    """How many tests unittest discover finds, counted in a process of its own (loading them
    imports every test module)."""
    code = ("import unittest; print(unittest.defaultTestLoader.discover("
            "'tests', pattern='test_*.py', top_level_dir='.').countTestCases())")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    if out.returncode != 0:
        sys.stdout.write(out.stdout + out.stderr)
        raise SystemExit("couldn't count the tests")
    return int(out.stdout.strip().splitlines()[-1])


def run_group(mods, limit, cwd=ROOT):
    """One group of test modules in a process of its own, stopped after limit seconds:
    (exit code, tests run, seconds, its output, the test it was stopped in or None)."""
    start = time.time()
    try:
        out = subprocess.run([sys.executable, "-m", "unittest", "-v"] + mods, cwd=cwd,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             timeout=limit)
        code, text, hung = out.returncode, out.stdout, None
    except subprocess.TimeoutExpired as ex:
        # (the process is killed by subprocess.run; what it wrote so far is kept)
        text = ex.output or ""
        if isinstance(text, bytes):
            text = text.decode("utf-8", "replace")
        started = _STARTED.findall(text)
        hung = started[-1] if started else mods[0]
        code = 1
        took = "%g minutes" % round(limit / 60.0, 1) if limit >= 60 else "%g s" % limit
        text += "\n==== STOPPED after %s, in %s\n" % (took, hung)
    ran = re.findall(r"^Ran (\d+) tests? in", text, re.M)
    return code, int(ran[-1]) if ran else 0, time.time() - start, text, hung


def run(jobs, limit=LIMIT * 60):
    todo = groups(test_modules(), jobs)
    lock = threading.Lock()
    results = []

    def worker():
        while True:
            with lock:
                if not todo:
                    return
                mods = todo.pop(0)
            code, ran, secs, text, hung = run_group(mods, limit)
            with lock:
                results.append((mods, code, ran, secs, text))
                sys.stdout.write("%s %3d tests %6.1f s  %s ... (%d files)%s\n" % (
                    "ok  " if code == 0 else "FAIL", ran, secs, mods[0], len(mods),
                    "  STOPPED in %s" % hung if hung else ""))
                sys.stdout.flush()

    threads = [threading.Thread(target=worker) for _k in range(jobs)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-j", "--jobs", type=int, default=min(4, os.cpu_count() or 1))
    ap.add_argument("--limit", type=float, default=LIMIT,
                    help="minutes a group may run before it is stopped (default %d)" % LIMIT)
    args = ap.parse_args()
    start = time.time()
    expected = discovered()
    results = run(max(1, args.jobs), args.limit * 60)
    failed = [r for r in results if r[1] != 0]
    for mods, code, _ran, _secs, out in failed:
        sys.stdout.write("\n==== FAILED (exit %d): %s\n%s\n" % (code, " ".join(mods), out))
    ran = sum(r[2] for r in results)
    sys.stdout.write("\nRan %d tests (discover finds %d) in %d groups, %d processes, %.1f s\n"
                     % (ran, expected, len(results), args.jobs, time.time() - start))
    if failed:
        sys.stdout.write("FAILED: %d group(s)\n" % len(failed))
        return 1
    if ran != expected:
        sys.stdout.write("FAILED: %d test(s) ran, discover finds %d\n" % (ran, expected))
        return 1
    sys.stdout.write("OK\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

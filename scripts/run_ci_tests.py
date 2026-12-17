"""Run Windows CI's test suite without treating skipped tests as success."""

import sys
import unittest


def main():
    suite = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.testsRun:
        print("Windows CI requires a nonempty test suite.", file=sys.stderr)
        return 1
    if result.skipped:
        print(
            f"Windows CI requires all tests, including Tk GUI tests, to run; "
            f"{len(result.skipped)} skipped.",
            file=sys.stderr,
        )
        return 1
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())

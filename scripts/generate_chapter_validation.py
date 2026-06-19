from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

from optics_examples.chapter_validation import run_all_chapter_validations, write_reports


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    figures = root / "figures"
    validation = root / "validation"
    results = run_all_chapter_validations(figures)
    write_reports(results, validation)
    failed = [result for result in results if not result.passed]
    if failed:
        for result in failed:
            print(f"FAIL chapter {result.chapter:02d}: {result.title}")
        return 1
    print(f"Generated {sum(len(result.figures) for result in results)} figures.")
    print("Wrote reports to validation/.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

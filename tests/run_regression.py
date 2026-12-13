#!/usr/bin/env python3
"""Run BioScroll regression checks.

The checks are grouped by domain so failures stay easy to locate. Each module
appends human-readable failures to the shared list.
"""
from __future__ import annotations

import sys

from regression_config import check_configuration
from regression_content import check_content_and_version
from regression_core import check_records_and_plans
from regression_export import check_exports_and_word
from regression_knowledge import check_knowledge
from regression_project import check_project_and_update


def main() -> int:
    failures: list[str] = []
    for check in (
        check_records_and_plans,
        check_exports_and_word,
        check_configuration,
        check_project_and_update,
        check_knowledge,
        check_content_and_version,
    ):
        check(failures)

    if failures:
        print("\nRegression failures:")
        for item in failures:
            print(f"- {item}")
        return 1
    print("\nAll regression tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Run the LaunchScout crew from the command line.

Example:
  python main.py --idea "Healthy millet meal boxes delivered for lunch" \
                 --city Coimbatore --target "Office workers, age 25 to 40"
"""
from __future__ import annotations

import argparse
import logging
from pathlib import Path

from crew import REPORT_PATH, build_crew, key_problems, make_inputs
from report_utils import clean_report, markdown_to_pdf

logger = logging.getLogger("launchscout")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="LaunchScout competitor research crew")
    p.add_argument("--idea", required=True)
    p.add_argument("--city", required=True)
    p.add_argument("--target", required=True)
    p.add_argument("--competitors", default="", help="Optional known competitors, comma separated")
    p.add_argument("--hierarchical", action="store_true", help="Use a manager agent (stretch goal)")
    return p.parse_args(argv)


def run(args: argparse.Namespace) -> tuple[Path, Path]:
    """Run the crew, then save report.md and report.pdf. Returns both paths."""
    crew = build_crew(hierarchical=args.hierarchical)
    result = crew.kickoff(inputs=make_inputs(args.idea, args.city, args.target, args.competitors))

    report = clean_report(REPORT_PATH.read_text(encoding="utf-8") if REPORT_PATH.exists() else str(result.raw))
    REPORT_PATH.write_text(report, encoding="utf-8")
    pdf_path = REPORT_PATH.with_suffix(".pdf")
    pdf_path.write_bytes(markdown_to_pdf(report))
    return REPORT_PATH, pdf_path


def main(argv: list[str] | None = None) -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    problems = key_problems()
    if problems:
        for p in problems:
            logger.error(p)
        raise SystemExit(1)
    md_path, pdf_path = run(args)
    logger.info("Saved %s", md_path)
    logger.info("Saved %s", pdf_path)


if __name__ == "__main__":
    main()

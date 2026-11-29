"""Run the LaunchScout crew from the command line.

Example:
  python main.py --idea "Healthy millet meal boxes delivered for lunch" \
                 --city Coimbatore --target "Office workers, age 25 to 40"
"""
import argparse

from crew import REPORT_PATH, build_crew, make_inputs
from report_utils import clean_report, markdown_to_pdf


def main() -> None:
    p = argparse.ArgumentParser(description="LaunchScout competitor research crew")
    p.add_argument("--idea", required=True)
    p.add_argument("--city", required=True)
    p.add_argument("--target", required=True)
    p.add_argument("--competitors", default="", help="Optional known competitors, comma separated")
    p.add_argument("--hierarchical", action="store_true", help="Use a manager agent (stretch goal)")
    args = p.parse_args()

    crew = build_crew(hierarchical=args.hierarchical)
    result = crew.kickoff(inputs=make_inputs(args.idea, args.city, args.target, args.competitors))

    report = clean_report(REPORT_PATH.read_text(encoding="utf-8") if REPORT_PATH.exists() else str(result.raw))
    REPORT_PATH.write_text(report, encoding="utf-8")
    pdf_path = REPORT_PATH.with_suffix(".pdf")
    pdf_path.write_bytes(markdown_to_pdf(report))
    print(f"\nSaved {REPORT_PATH}\nSaved {pdf_path}")


if __name__ == "__main__":
    main()

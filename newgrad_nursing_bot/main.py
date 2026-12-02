"""yuh main"""

import argparse
import logging
import os
from pathlib import Path

from newgrad_nursing_bot.pipeline import run_once
from newgrad_nursing_bot.sources import (
    DemoSource,
    JobSpySource,
    NursingCareersCanadaSource,
    RnCareersSource,
    ScarboroughHealthNetworkSource,
    SickKidsSource,
    UhnSource,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATE_PATH = Path(
    os.environ.get(
        "SEEN_JOBS_PATH",
        str(PROJECT_ROOT / "data" / "seen_jobs.json"),
    )
)
if not STATE_PATH.is_absolute():
    STATE_PATH = PROJECT_ROOT / STATE_PATH


def main() -> int:
    parser = argparse.ArgumentParser(description="Find and announce new-grad RN jobs.")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="run fictional sample listings without contacting any job sites",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    if args.demo:
        sources = [DemoSource()]
        webhook_url = None
    else:
        # add sources here, for any future links
        sources = [
            JobSpySource(),
            RnCareersSource(),
            NursingCareersCanadaSource(),
            ScarboroughHealthNetworkSource(),
            SickKidsSource(),
            UhnSource(),
        ]
        if not sources:
            parser.error("No job sources are configured yet. Try --demo.")
        webhook_url = os.environ.get("DISCORD_WEBHOOK_URL")

    count = run_once(sources, STATE_PATH, webhook_url)
    if not webhook_url:
        logging.info("Dry run complete; no Discord messages were sent.")
    logging.info("Found %d new eligible listing(s).", count)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

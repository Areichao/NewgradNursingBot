"""Coordinate sources, matching, deduplication, and optional Discord delivery."""

import logging
from collections.abc import Iterable
from pathlib import Path

from newgrad_nursing_bot.discord_webhook import post_job
from newgrad_nursing_bot.matching import evaluate_listing
from newgrad_nursing_bot.sources import JobSource
from newgrad_nursing_bot.storage import load_seen_keys, save_seen_keys

logger = logging.getLogger(__name__)


def run_once(
    sources: Iterable[JobSource],
    state_path: Path,
    webhook_url: str | None,
) -> int:
    """Process one poll cycle and return the number of new eligible listings."""
    seen_keys = load_seen_keys(state_path)
    sent_count = 0

    for source in sources:
        for job in source.fetch_jobs():
            decision = evaluate_listing(job)
            if not decision.eligible:
                logger.info("Skipping %s: %s", job.url, "; ".join(decision.reasons))
                continue
            if job.dedupe_key in seen_keys:
                continue

            if webhook_url:
                post_job(
                    webhook_url,
                    job,
                    decision.positive_signals,
                    decision.review_flags,
                )
                seen_keys.add(job.dedupe_key)
                save_seen_keys(state_path, seen_keys)
                logger.info("Posted %s", job.url)
            else:
                # Dry-run output must not mark the listing as sent.
                print(f"{job.title} | {job.employer} | {job.location}\n{job.url}")
                if decision.positive_signals:
                    print(f"  Good signs: {', '.join(decision.positive_signals)}")
                if decision.review_flags:
                    print(
                        f"  Check before applying: "
                        f"{'; '.join(decision.review_flags)}"
                    )
            sent_count += 1

    return sent_count

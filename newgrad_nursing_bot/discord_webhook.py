"""Send a job alert through a Discord incoming webhook."""

import json
from urllib.request import Request, urlopen

from newgrad_nursing_bot.models import JobListing


def post_job(webhook_url: str, job: JobListing, signals: tuple[str, ...]) -> None:
    """Post one listing; HTTP failures are raised to make workflow errors visible."""
    embed = {
        "title": job.title[:256],
        "url": job.url,
        "description": f"**Employer:** {job.employer}\n**Location:** {job.location}",
        "color": 0x35D07F,
        "fields": [
            {"name": "Employment", "value": job.employment_type or "Not specified", "inline": True},
            {
                "name": "Good signs",
                "value": ", ".join(signals) if signals else "No extra signals found",
                "inline": True,
            },
        ],
    }
    if job.posted_at:
        embed["fields"].append({"name": "Posted", "value": job.posted_at, "inline": True})

    request = Request(
        webhook_url,
        data=json.dumps({"embeds": [embed]}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=15):
        pass

"""Send a job alert through a Discord incoming webhook."""

import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from newgrad_nursing_bot.models import JobListing


def _format_amount(amount: float) -> str:
    return f"{amount:,.2f}".rstrip("0").rstrip(".")


def _format_salary(job: JobListing) -> str | None:
    if job.salary_min is None and job.salary_max is None:
        return None

    currency = f"{job.salary_currency.strip()} " if job.salary_currency.strip() else ""
    if job.salary_min is None:
        salary = f"Up to {currency}{_format_amount(job.salary_max)}"
    elif job.salary_max is None:
        salary = f"From {currency}{_format_amount(job.salary_min)}"
    else:
        salary = (
            f"{currency}{_format_amount(job.salary_min)}"
            f"-{_format_amount(job.salary_max)}"
        )

    interval_labels = {
        "yearly": "year",
        "monthly": "month",
        "weekly": "week",
        "daily": "day",
        "hourly": "hour",
    }
    interval = job.salary_interval.strip()
    if interval:
        salary += f" per {interval_labels.get(interval.lower(), interval)}"
    return salary


def post_job(
    webhook_url: str,
    job: JobListing,
    signals: tuple[str, ...],
    review_flags: tuple[str, ...] = (),
) -> None:
    """Post one listing; HTTP failures are raised to make workflow errors visible."""
    embed = {
        "title": job.title[:256],
        "url": job.url,
        "description": f"**Employer:** {job.employer}\n**Location:** {job.location}",
        "color": 0xE0A100 if review_flags else 0x35D07F,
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
    salary = _format_salary(job)
    if salary:
        embed["fields"].append({"name": "Salary", "value": salary, "inline": True})
    if job.application_deadline:
        deadline = job.application_deadline.strftime("%b %d, %Y").replace(" 0", " ")
        embed["fields"].append(
            {"name": "Apply by", "value": deadline, "inline": True}
        )
    if review_flags:
        embed["fields"].append(
            {
                "name": "Check before applying",
                "value": "\n".join(review_flags)[:1024],
                "inline": False,
            }
        )
    request = Request(
        webhook_url,
        data=json.dumps({"embeds": [embed]}).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": "DiscordBot (https://github.com/Areichao/NewgradNursingBot, 0.1)",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=15):
            pass
    except HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Discord webhook returned HTTP {error.code}: {details}"
        ) from None

# NewgradNursingBot

A starter project for finding full-time, entry-level registered nurse jobs in
Toronto and posting matches to Discord.

## What is here

- A common job-listing model and source interface.
- Initial title, location, employment-type, and care-setting filters.
- Positive match signals such as NGG, BScN, BCLS, and sponsorship.
- Salary range and pay period in Discord when the source provides them.
- An application deadline when the description clearly states one.
- A review flag for postings that mention credentials or experience that may
  be disqualifying. The starter does not try to infer "required" versus
  "preferred" automatically.
- JSON-backed deduplication and an optional Discord webhook sender.
- A demo mode using fictional sample listings; it does not contact job sites.

No job-site connectors are configured yet. Add and test sources one at a time,
checking each site's terms and preferred access method before polling it.

## Run the demo

Python 3.11 or newer is recommended. The starter uses only the Python standard
library.

```powershell
python -m newgrad_nursing_bot.main --demo
python -m unittest discover -s tests
```

The demo is always dry-run: it prints matches and does not send Discord
messages or update the seen-jobs state.

## Discord

Create a Discord incoming webhook for the channel where alerts should appear,
then set its URL as `DISCORD_WEBHOOK_URL`. Keep the URL private; do not commit it.
The webhook sender is ready, but real notifications will not happen until a job
source is added.

## Adding a job source

Implement the `JobSource` protocol in `newgrad_nursing_bot/sources.py` (or a
separate module), return `JobListing` objects, and register the source in
`newgrad_nursing_bot/main.py`. Prefer documented/public feeds or APIs and
respect source-specific access rules and rate limits.

The location check accepts Toronto, North York, or Scarborough and rejects
Etobicoke, Brampton, Mississauga, Thornhill, Richmond Hill, Vaughan, Pickering,
Markham, Ajax, Oakville, Milton, and Oshawa. A vague GTA-only location remains
eligible with a warning; a GTA label that includes a specific unapproved place
is rejected.

Listings that mention ACLS, PALS, specialty/critical-care certificates, or
2+ years of experience are sent with a review warning when the wording does
not indicate that the qualification is preferred. Check the posting before
applying.

Seen listing keys are stored in `data/seen_jobs.json`. This file can later be
persisted between GitHub Actions runs; do not use the Actions cache as the
authoritative store.

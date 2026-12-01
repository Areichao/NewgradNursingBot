# NewgradNursingBot

ai written summary not revised.

A starter project for finding full-time, entry-level registered nurse jobs in
Toronto (catered to deni yayy)

## What is here

- A JobSpy connector that searches Indeed, LinkedIn, ZipRecruiter, Glassdoor,
  and Google Jobs.
- Board-specific JobSpy errors are logged when the scraper reports them.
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

Additional job sources and direct hospital career sites can be added, checking
each site's terms and preferred access method before polling it. Results and
coverage vary by board and location.

## Run the demo

Python 3.11 or newer is recommended. Install the project dependency first:

```powershell
python -m pip install -r requirements.txt
python -m newgrad_nursing_bot.main --demo
python -m unittest discover -s tests
```

The demo is always dry-run: it prints matches and does not send Discord
messages or update the seen-jobs state.

## Discord

Create a Discord incoming webhook for the channel where alerts should appear,
then set its URL as `DISCORD_WEBHOOK_URL` for local runs. Keep the URL private;
do not commit it.

## Production GitHub Actions

The workflow in `.github/workflows/production-job-alerts.yml` runs every 30
minutes on the repository's default branch and can also be started manually.
Scheduled runs can be delayed by GitHub.

1. In GitHub, open **Settings → Secrets and variables → Actions** and add a
   repository secret named `DISCORD_WEBHOOK_PROD` containing the production
   channel's webhook URL.
2. Under **Settings → Actions → General → Workflow permissions**, allow read
   and write access so the workflow can save its deduplication state.
3. Open the **Actions** tab and run **Production nursing job alerts** manually
   to test it.

Production uses `data/seen_jobs_prod.json`; local runs continue using
`data/seen_jobs.json`. The first production run can send matching postings from
the previous seven days because the search uses a 168-hour lookback.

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

Local seen listing keys are stored in `data/seen_jobs.json`. Production keys
are stored separately in `data/seen_jobs_prod.json`, which the workflow commits
after a run so scheduled executions can avoid repeat alerts.

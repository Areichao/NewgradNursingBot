# NewgradNursingBot

Prototype bot for scraping NG level nursing jobs with specific stuff

## What is here

- Indeed, LinkedIn, ZipRecruiter, Glassdoorc and Google Jobs (for now)
- Warning on non specific location (GTA) and certificates
- Stole the UI from the northern dev bot
- Initial title, location, employment-type, salary, maybe the apply by date
- Positive match signals like NGG, BScN, BCLS, and sponsorship. (idk what any of these mean)
- An application deadline when the description actually has that
- A review flag for postings that mention credentials or experience that may
  be disqualifying. The starter does not try to infer "required" versus
  "preferred" automatically.
- JSON-backed deduplication (too lazy to setup a db...)
- A demo mode using fictional sample listings... testinnnggg

need to add more specific hospitals and job boards still

## Run the demo

uh, just setup a discord webhook i think

## Production GitHub Actions

the workflow/action (the yml) is set to run every 30 mins, made this repo public so i dont have to worry about rate limiting

Manual Action Run (Info for Deni)

- Open the **Actions** tab and run **Production nursing job alerts** manually
   to test it.

![alt text](docs/images/image.png)
![alt text](docs/images/image-1.png)
![alt text](docs/images/image-2.png)

The first production run can send matching postings from
the previous seven days because the search uses a 168-hour lookback.

## Adding a job source

some claude shit about details n allat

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

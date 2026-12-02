"""Interfaces and demo data for job-board connectors."""
import html
import logging
import re
from collections.abc import Iterable
from datetime import date, datetime
from typing import Protocol
from xml.etree import ElementTree

import pandas as pd
import requests
from jobspy import scrape_jobs

from newgrad_nursing_bot.application_deadlines import parse_application_deadline
from newgrad_nursing_bot.models import JobListing

logger = logging.getLogger(__name__)


class JobSource(Protocol):
    """Shape that every job-board or hospital-site connector must follow."""

    name: str

    def fetch_jobs(self) -> Iterable[JobListing]:
        """Fetch listings and convert each result into a JobListing."""
        ...


# TO ADD A REAL SOURCE:
# 1. Make a class with a `name` and a `fetch_jobs()` method, like DemoSource.
# 2. In fetch_jobs(), get listings from that site's API/feed/client.
# 3. For each result, make a JobListing with the fields below. The source's
#    field names may differ, so translate them here; keep source_id stable.
class DemoSource:
    """A local-only source for exercising the pipeline without web requests."""

    name = "demo"

    def fetch_jobs(self) -> Iterable[JobListing]:
        return (
            JobListing(
                source=self.name,
                source_id="demo-rn-001",
                title="Registered Nurse - New Grad Talent Pool",
                employer="Example Toronto Hospital",
                location="Toronto, Ontario",
                employment_type="Full-time",
                url="https://example.invalid/jobs/demo-rn-001",
                description=(
                    "New grad opportunity. BScN and BCLS. Specialty course "
                    "completion preferred."
                ),
                posted_at="Demo listing",
            ),
            JobListing(
                source=self.name,
                source_id="demo-rn-002",
                title="Registered Practical Nurse - Long-Term Care",
                employer="Example Care Home",
                location="Toronto, Ontario",
                employment_type="Full-time",
                url="https://example.invalid/jobs/demo-rn-002",
                description="Example excluded listing.",
                posted_at="Demo listing",
            ),
        )

class JobSpySource:
    """Search North American job boards for recent full-time RN jobs near Toronto. so like 
    Scrapes LinkedIn, ZipRecruiter, Glassdoor, Google Jobs and Indeed """

    name = "jobspy"

    def fetch_jobs(self) -> Iterable[JobListing]:
        search_terms = ("Registered Nurse", "RN", "Critical Care Sponsorship")
        job_frames = []
        site_errors: dict[str, set[str]] = {}

        for search_term in search_terms:
            job_frame = scrape_jobs(
                site_name=[
                    "indeed",
                    "linkedin",
                    "zip_recruiter",
                    "glassdoor",
                    "google",
                ],
                search_term=search_term,
                location="Toronto, ON",
                distance=15,
                results_wanted=10,
                hours_old=168,
                job_type="fulltime",
                country_indeed="Canada",
                fetch_description=True,
                verbose=0,
            )
            for site, error in job_frame.attrs.get("errors", {}).items():
                site_name = getattr(site, "value", str(site))
                site_errors.setdefault(str(site_name), set()).add(str(error))
            job_frames.append(job_frame)

        for site_name, errors in sorted(site_errors.items()):
            logger.warning(
                "JobSpy site %s reported errors: %s",
                site_name,
                "; ".join(sorted(errors)),
            )

        jobs = pd.concat(job_frames, ignore_index=True).drop_duplicates(
            subset=["job_url"]
        )

        listings = []

        for _, row in jobs.iterrows():
            def text(column: str) -> str:
                value = row.get(column)
                return "" if pd.isna(value) else str(value).strip()

            def amount(column: str) -> float | None:
                value = row.get(column)
                return None if pd.isna(value) else float(value)

            title = text("title")
            url = text("job_url")
            if not title or not url:
                continue

            job_type = text("job_type").lower()
            employment_type = (
                "Full-time"
                if "fulltime" in job_type or "full-time" in job_type
                else job_type
            )
            description = text("description")

            listings.append(
                JobListing(
                    source=self.name,
                    source_id=text("id") or url,
                    title=title,
                    employer=text("company"),
                    location=text("location"),
                    employment_type=employment_type,
                    url=url,
                    description=description,
                    posted_at=text("date_posted"),
                    salary_min=amount("min_amount"),
                    salary_max=amount("max_amount"),
                    salary_currency=text("currency"),
                    salary_interval=text("interval"),
                    application_deadline=parse_application_deadline(description),
                )
            )

        return listings


_MADGEX_JOB_ID = re.compile(r"/job/(\d+)/")
_FULL_TIME_MENTION = re.compile(r"\bfull[\s-]?time\b", re.IGNORECASE)
_SALARY_RANGE = re.compile(
    r"\$([\d,]+(?:\.\d+)?)\s*-\s*\$([\d,]+(?:\.\d+)?)\s*(?:/\s*(hr|hour))?",
    re.IGNORECASE,
)


def _hourly_or_yearly(hourly_token: str | None) -> str:
    return "hourly" if hourly_token else "yearly"


class MadgexRssSource:
    """Base connector for RN job boards built on the Madgex platform.

    Both rncareers.ca and nursingcareerscanada.ca gate their HTML pages
    (including individual job pages) behind a bot challenge, but each
    exposes an unauthenticated RSS feed with the same item layout, so the
    feed is the only part of either site that's reliably scrapable.
    """

    name = "madgex"
    feed_url = ""

    def fetch_jobs(self) -> Iterable[JobListing]:
        response = requests.get(
            self.feed_url,
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=30,
        )
        response.raise_for_status()
        root = ElementTree.fromstring(response.content)

        listings = []
        for item in root.iter("item"):
            title_text = (item.findtext("title") or "").strip()
            url = (item.findtext("link") or "").strip()
            if not title_text or not url:
                continue

            employer, _, job_title = title_text.partition(": ")
            employer = employer.strip()
            job_title = job_title.strip() or title_text

            description_raw = item.findtext("description") or ""
            lines = [line.strip() for line in description_raw.splitlines() if line.strip()]
            location = lines[-1] if lines else ""
            description = "\n".join(lines)

            job_id_match = _MADGEX_JOB_ID.search(url)
            source_id = job_id_match.group(1) if job_id_match else url

            salary_min = salary_max = None
            salary_interval = ""
            range_match = _SALARY_RANGE.search(description_raw)
            if range_match:
                salary_min = float(range_match.group(1).replace(",", ""))
                salary_max = float(range_match.group(2).replace(",", ""))
                salary_interval = _hourly_or_yearly(range_match.group(3))

            listings.append(
                JobListing(
                    source=self.name,
                    source_id=source_id,
                    title=job_title,
                    employer=employer,
                    location=location,
                    employment_type=(
                        "Full-time" if _FULL_TIME_MENTION.search(description_raw) else ""
                    ),
                    url=url,
                    description=description,
                    posted_at=(item.findtext("pubDate") or "").strip(),
                    salary_min=salary_min,
                    salary_max=salary_max,
                    salary_currency="CAD" if salary_min is not None else "",
                    salary_interval=salary_interval,
                    application_deadline=parse_application_deadline(description),
                )
            )

        return listings


_HOURLY_RATE_LABEL = re.compile(r"hourly\s+rate", re.IGNORECASE)
_HTML_LINE_BREAK = re.compile(r"<br\s*/?>|</p>|</div>|</li>", re.IGNORECASE)
_HTML_TAG = re.compile(r"<[^>]+>")


def _clean_workday_html(raw: str) -> str:
    """Flatten Workday's double-escaped job description markup into text."""
    text = html.unescape(html.unescape(raw))
    text = _HTML_LINE_BREAK.sub("\n", text)
    text = _HTML_TAG.sub("", text)
    text = "\n".join(line.strip() for line in text.splitlines())
    return re.sub(r"\n{3,}", "\n\n", text).strip()


class WorkdaySource:
    """Base connector for hospital career sites hosted on Workday.
    """

    name = "workday"
    employer = ""
    api_base = ""
    city = ""
    search_terms: tuple[str, ...] = ("Registered Nurse",)
    results_per_term = 20

    def fetch_jobs(self) -> Iterable[JobListing]:
        headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

        external_paths: dict[str, None] = {}
        for search_term in self.search_terms:
            response = requests.post(
                f"{self.api_base}/jobs",
                headers=headers,
                json={
                    "appliedFacets": {},
                    "limit": self.results_per_term,
                    "offset": 0,
                    "searchText": search_term,
                },
                timeout=30,
            )
            response.raise_for_status()
            for posting in response.json().get("jobPostings", []):
                external_path = posting.get("externalPath")
                if external_path:
                    external_paths.setdefault(external_path, None)

        listings = []
        for external_path in external_paths:
            detail = requests.get(
                f"{self.api_base}{external_path}", headers=headers, timeout=30
            )
            detail.raise_for_status()
            posting = detail.json().get("jobPostingInfo", {})

            title = (posting.get("title") or "").strip()
            url = (posting.get("externalUrl") or "").strip()
            if not title or not url:
                continue

            description = _clean_workday_html(posting.get("jobDescription") or "")
            campus = (posting.get("location") or "").strip()
            location = ", ".join(part for part in (campus, self.city) if part)

            salary_min = salary_max = None
            salary_interval = ""
            range_match = _SALARY_RANGE.search(description)
            if range_match:
                salary_min = float(range_match.group(1).replace(",", ""))
                salary_max = float(range_match.group(2).replace(",", ""))
                line_start = description.rfind("\n", 0, range_match.start()) + 1
                label = description[line_start : range_match.start()]
                salary_interval = (
                    "hourly"
                    if range_match.group(3) or _HOURLY_RATE_LABEL.search(label)
                    else "yearly"
                )

            listings.append(
                JobListing(
                    source=self.name,
                    source_id=(posting.get("jobReqId") or url).strip(),
                    title=title,
                    employer=self.employer,
                    location=location,
                    employment_type=(posting.get("timeType") or "").strip(),
                    url=url,
                    description=description,
                    posted_at=(posting.get("startDate") or "").strip(),
                    salary_min=salary_min,
                    salary_max=salary_max,
                    salary_currency="CAD" if salary_min is not None else "",
                    salary_interval=salary_interval,
                    application_deadline=parse_application_deadline(description),
                )
            )

        return listings


class ScarboroughHealthNetworkSource(WorkdaySource):
    """Scarborough Health Network's Workday career site."""

    name = "scarborough-health-network"
    employer = "Scarborough Health Network"
    api_base = (
        "https://shn.wd10.myworkdayjobs.com/wday/cxs/shn/SHN_External_Career_Site"
    )
    city = "Scarborough, Ontario"


_SMARTRECRUITERS_STATUS = re.compile(r"^Status:\s*(.+)$", re.IGNORECASE | re.MULTILINE)
# companyDescription is identical boilerplate on every posting, so it is left
# out to keep the review-flag sentence scan focused on the role itself.
_SMARTRECRUITERS_SECTIONS = ("jobDescription", "qualifications", "additionalInformation")


class SmartRecruitersSource:
    """Base connector for employers hiring through SmartRecruiters.

    SmartRecruiters publishes an unauthenticated API for live postings. Its
    `typeOfEmployment` collapses "Temporary Full-Time" down to "Contract", so
    the `Status:` line in the posting body is preferred where it exists.
    """

    name = "smartrecruiters"
    company = ""
    search_terms: tuple[str, ...] = ("nurse",)

    @property
    def api_base(self) -> str:
        return f"https://api.smartrecruiters.com/v1/companies/{self.company}/postings"

    def fetch_jobs(self) -> Iterable[JobListing]:
        headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

        posting_ids: dict[str, None] = {}
        for search_term in self.search_terms:
            response = requests.get(
                self.api_base,
                headers=headers,
                params={"limit": 100, "q": search_term},
                timeout=30,
            )
            response.raise_for_status()
            for posting in response.json().get("content", []):
                if posting.get("id"):
                    posting_ids.setdefault(posting["id"], None)

        listings = []
        for posting_id in posting_ids:
            detail = requests.get(
                f"{self.api_base}/{posting_id}", headers=headers, timeout=30
            )
            detail.raise_for_status()
            posting = detail.json()

            title = (posting.get("name") or "").strip()
            url = (posting.get("postingUrl") or "").strip()
            if not title or not url:
                continue

            sections = posting.get("jobAd", {}).get("sections", {})
            description = "\n\n".join(
                text
                for key in _SMARTRECRUITERS_SECTIONS
                if (text := _clean_workday_html(sections.get(key, {}).get("text", "")))
            )

            status_match = _SMARTRECRUITERS_STATUS.search(description)
            employment_type = (
                status_match.group(1).strip()
                if status_match
                else (posting.get("typeOfEmployment") or {}).get("label", "")
            )

            location = posting.get("location") or {}
            place = ", ".join(
                part
                for part in (location.get("city"), location.get("region"))
                if part
            )

            compensation = posting.get("compensation") or {}
            period = str(compensation.get("period") or "").lower()

            listings.append(
                JobListing(
                    source=self.name,
                    source_id=str(posting_id),
                    title=title,
                    employer=(posting.get("company") or {}).get("name", ""),
                    location=place,
                    employment_type=employment_type,
                    url=url,
                    description=description,
                    posted_at=(posting.get("releasedDate") or "").strip(),
                    salary_min=compensation.get("min"),
                    salary_max=compensation.get("max"),
                    salary_currency=compensation.get("currency") or "",
                    salary_interval="yearly" if period == "annual" else period,
                    application_deadline=parse_application_deadline(description),
                )
            )

        return listings


class UhnSource(SmartRecruitersSource):
    """University Health Network, whose postings are hosted on SmartRecruiters."""

    name = "uhn"
    company = "UniversityHealthNetwork"


_PS_ROW_INDEX = re.compile(r"id='HRS_AGNT_RSLT_I\$0_row_(\d+)'")
_PS_NURSING_HINT = re.compile(r"nurs|\bRN\b|critical care", re.IGNORECASE)
_PS_DESCRIPTION_ANCHOR = "id='win0divHRS_SCH_PSTDSC$0'"


def _ps_grid_value(page: str, field: str, row: str) -> str:
    match = re.search(rf"id='{re.escape(field)}\${row}'[^>]*>([^<]*)<", page)
    return html.unescape(match.group(1)).strip() if match else ""


def _ps_labeled_value(page: str, field: str) -> tuple[str, str]:
    """Return the (label, value) pair PeopleSoft renders for a detail field."""
    match = re.search(
        rf"id='win0div{re.escape(field)}'[^>]*>\s*<DIV[^>]*class='ps_box-label'[^>]*>"
        rf"\s*<span[^>]*class='ps-label'>([^<]*)</span>\s*</DIV>\s*"
        rf"<span[^>]*class='ps_box-value'[^>]*>([^<]*)<",
        page,
    )
    if not match:
        return "", ""
    label, value = (html.unescape(part).strip() for part in match.groups())
    return label, ("" if value == "\xa0" else value)


def _ps_description(page: str) -> str:
    start = page.find(_PS_DESCRIPTION_ANCHOR)
    if start == -1:
        return ""
    text = page[page.rfind("<div", 0, start) :]
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", text, flags=re.S)
    text = re.sub(r"</(p|div|li|h\d)>|<br\s*/?>", "\n", text, flags=re.I)
    text = html.unescape(_HTML_TAG.sub("", text))
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _iso_date(value: str) -> date | None:
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


class SickKidsSource:
    """SickKids' Oracle PeopleSoft Candidate Gateway.

    PeopleSoft hands out a session cookieeee on first contact and errors without
    one, so every request shares a Session. Only nursing-looking rows get a
    detail request: each is its own round trip and the matching rules discard
    the rest regardless.
    """

    name = "sickkids"
    employer = "The Hospital for Sick Children (SickKids)"
    base_url = (
        "https://career.sickkids.ca:8001/psc/CRHCMPRD/CAREER/HRMS/c/"
        "HRS_HRAM_FL.HRS_CG_SEARCH_FL.GBL"
    )

    def _posting_url(self, job_id: str) -> str:
        return (
            f"{self.base_url}?Page=HRS_APP_JBPST_FL&Action=U&FOCUS=Applicant"
            f"&SiteId=1&JobOpeningId={job_id}&PostingSeq=1"
        )

    def fetch_jobs(self) -> Iterable[JobListing]:
        session = requests.Session()
        session.headers.update({"User-Agent": "Mozilla/5.0"})

        search = session.get(
            f"{self.base_url}?Page=HRS_APP_SCHJOB_FL&Action=U"
            f"&FOCUS=Applicant&SiteId=1",
            timeout=30,
        )
        search.raise_for_status()

        job_ids: dict[str, None] = {}
        for row in _PS_ROW_INDEX.findall(search.text):
            title = _ps_grid_value(search.text, "SCH_JOB_TITLE", row)
            family = _ps_grid_value(search.text, "JOB_FAMILY_LABEL", row)
            job_id = _ps_grid_value(
                search.text, "HRS_APP_JBSCH_I_HRS_JOB_OPENING_ID", row
            )
            if job_id and _PS_NURSING_HINT.search(f"{title} {family}"):
                job_ids.setdefault(job_id, None)

        listings = []
        for job_id in job_ids:
            url = self._posting_url(job_id)
            detail = session.get(url, timeout=30)
            detail.raise_for_status()
            page = detail.text

            title = _ps_labeled_value(page, "HRS_SCH_WRK2_POSTING_TITLE")[1]
            if not title:
                continue

            description = _ps_description(page)
            fte = _ps_labeled_value(page, "HSC_TAM001_WRK_FTE")[1]
            salary_label, salary_text = _ps_labeled_value(
                page, "HSC_TAM001_WRK_DESCR100"
            )

            salary_min = salary_max = None
            salary_interval = ""
            range_match = _SALARY_RANGE.search(salary_text)
            if range_match:
                salary_min = float(range_match.group(1).replace(",", ""))
                salary_max = float(range_match.group(2).replace(",", ""))
                salary_interval = (
                    "hourly" if _HOURLY_RATE_LABEL.search(salary_label) else "yearly"
                )

            deadline = _iso_date(
                _ps_labeled_value(page, "HSC_TAM001_WRK_HRS_JO_PST_CLS_DT")[1]
            )

            listings.append(
                JobListing(
                    source=self.name,
                    source_id=job_id,
                    title=title,
                    employer=self.employer,
                    location=_ps_labeled_value(page, "HRS_SCH_WRK_HRS_DESCRLONG")[1],
                    employment_type=_employment_type_from_fte(fte),
                    url=url,
                    description=description,
                    posted_at=_ps_labeled_value(
                        page, "HSC_TAM001_WRK_HRS_JO_PST_OPN_DT"
                    )[1],
                    salary_min=salary_min,
                    salary_max=salary_max,
                    salary_currency="CAD" if salary_min is not None else "",
                    salary_interval=salary_interval,
                    application_deadline=(
                        deadline or parse_application_deadline(description)
                    ),
                )
            )

        return listings


def _employment_type_from_fte(fte: str) -> str:
    """Translate a PeopleSoft FTE figure into a job type the rules understand.

    SickKids states no job type in words; FTE is the only signal, and 1.0 FTE
    is by definition full-time. A blank FTE stays blank so it is flagged for
    review rather than guessed at.
    """
    try:
        value = float(fte)
    except ValueError:
        return ""
    if value >= 1.0:
        return "Full-time"
    return "Part-time" if value > 0 else ""


class RnCareersSource(MadgexRssSource):
    """RNAO's RN job board for Ontario (rncareers.ca)."""

    name = "rncareers"
    feed_url = "https://www.rncareers.ca/jobsrss/?countrycode=CA"


class NursingCareersCanadaSource(MadgexRssSource):
    """Nursing Careers Canada, filtered to Ontario listings."""

    name = "nursingcareerscanada"
    feed_url = (
        "https://www.nursingcareerscanada.ca/jobsrss/"
        "?LocationId=4098798&countrycode=CA"
    )

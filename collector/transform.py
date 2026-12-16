"""Clean MOM open-data tables into the dashboard's wage and vacancy records.

The inputs are survey statistics, not job advertisements. Salary figures are
monthly percentiles. Vacancy figures are unfilled posts. Skill lists, company
names and posting URLs are not in these tables and stay null.
"""

from __future__ import annotations

import json
from typing import Iterable, Mapping

LICENCE_NAME = "Singapore Open Data Licence version 1.0"
LICENCE_URL = "https://data.gov.sg/open-data-licence"

# One occupational group, so the time series is not a mix of overlapping
# classifications (PMET versus the later PME / non-PME split).
PMET_GROUP = "professionals, managers, executives and technicians"

FAMILIES: tuple[tuple[str, str], ...] = (
    ("software", "Software"),
    ("data", "Data"),
    ("security", "Security"),
    ("infrastructure", "Infrastructure"),
    ("analysis", "Analysis"),
    ("leadership", "Leadership"),
    ("quality", "Quality"),
    ("support", "Support"),
)

# Official occupation text from Resident Occupational Wages. Display labels are
# derived so a title is never silently renamed into a different job.
CATALOGUE: tuple[tuple[str, str], ...] = (
    (
        "chief information officer/chief technology officer/chief information security officer",
        "leadership",
    ),
    ("software and applications manager", "leadership"),
    ("network/communications/infrastructure manager", "leadership"),
    ("software developer", "software"),
    ("web/mobile applications developer", "software"),
    ("applications/systems programmer", "software"),
    ("enterprise/solution/software architect", "software"),
    ("devops engineer", "software"),
    ("multimedia-games developer/designer", "software"),
    ("embedded systems engineer", "software"),
    ("data scientist", "data"),
    ("data engineer", "data"),
    ("artificial intelligence/machine learning engineer", "data"),
    ("data/database administrator", "data"),
    ("data/database architect", "data"),
    ("statistical officer/data analyst", "data"),
    ("systems designer/analyst", "analysis"),
    ("ict business process consultant/business analyst", "analysis"),
    ("cloud specialist", "infrastructure"),
    ("it infrastructure specialist", "infrastructure"),
    ("network/server/applications/computer systems administrator", "infrastructure"),
    ("data centre engineer", "infrastructure"),
    ("computer engineer", "infrastructure"),
    ("cyber risk specialist", "security"),
    ("security operations specialist", "security"),
    ("cybersecurity architect", "security"),
    ("ict quality assurance specialist", "quality"),
    ("it support technician", "support"),
    ("it infrastructure technician", "support"),
    ("computer systems operator", "support"),
    ("website administrator/webmaster", "support"),
)

# Stable industry labels from the quarterly vacancy table. `comparison` marks
# a set that can sit on one bar chart. The IT series is published beside
# information and communications and is not added to it.
VACANCY_SERIES: tuple[tuple[str, bool, str], ...] = (
    ("information and communications", True, ""),
    (
        "it and other information services",
        False,
        "Published beside information and communications. Do not add the two series together.",
    ),
    ("financial and insurance services", True, ""),
    ("professional services", True, ""),
    ("manufacturing", True, ""),
    ("wholesale and retail trade", True, ""),
)

DEFAULT_FAMILIES = ["software", "data"]
DEFAULT_VACANCY_FROM_YEAR = 2016

SPECIAL_TITLES = {
    "chief information officer/chief technology officer/chief information security officer": (
        "CIO / CTO / CISO"
    ),
    "devops engineer": "DevOps engineer",
}
ACRONYMS = {"ict": "ICT", "it": "IT", "ai": "AI"}
INDUSTRY_TOKENS = {"it": "IT", "ict": "ICT", "svcs": "services", "&": "&"}

WAGE_VALUE_FIELDS = (
    "mthly_gross_wage_25_pctile",
    "mthly_gross_wage_50_pctile",
    "mthly_gross_wage_75_pctile",
    "mthly_basic_wage_25_pctile",
    "mthly_basic_wage_50_pctile",
    "mthly_basic_wage_75_pctile",
)

_FAMILY_IDS = {family_id for family_id, _label in FAMILIES}
if any(family not in _FAMILY_IDS for _title, family in CATALOGUE):
    raise RuntimeError("Catalogue family is not listed in FAMILIES")
if len({title for title, _family in CATALOGUE}) != len(CATALOGUE):
    raise RuntimeError("Catalogue occupation titles must be unique")


def display_title(official: str) -> str:
    """Sentence-case an official occupation without turning it into another job."""
    if official in SPECIAL_TITLES:
        return SPECIAL_TITLES[official]
    words: list[str] = []
    started = False
    for word in official.replace("/", " / ").split(" "):
        if word == "/":
            words.append("/")
            continue
        lower = word.lower()
        if lower in ACRONYMS:
            words.append(ACRONYMS[lower])
            started = True
            continue
        if not started:
            words.append(word[:1].upper() + word[1:])
            started = True
        else:
            words.append(lower)
    return " ".join(words)


def display_industry(name: str) -> str:
    if name == "all":
        return "All industries"
    words: list[str] = []
    started = False
    for word in name.split(" "):
        if word in INDUSTRY_TOKENS:
            words.append(INDUSTRY_TOKENS[word])
            if word != "&":
                started = True
            continue
        if word == "and" and started:
            words.append("and")
            continue
        if not started:
            words.append(word[:1].upper() + word[1:])
            started = True
        else:
            words.append(word.lower())
    return " ".join(words)


def parse_count(value: object) -> int | None:
    """Parse a published count. Suppressed cells ('-', blank) become None."""
    if value is None:
        return None
    text = str(value).strip().replace(",", "")
    if text.lower() in {"", "-", "na", "n/a", "s", "*", "null"}:
        return None
    if not text.isdigit():
        return None
    number = int(text)
    if number < 0:
        return None
    return number


def _band(low: int | None, mid: int | None, high: int | None) -> dict[str, int] | None:
    if low is None or mid is None or high is None:
        return None
    if not (low > 0 and low <= mid <= high):
        return None
    return {"p25": low, "p50": mid, "p75": high}


def _wage_band(row: Mapping[str, object], basis: str) -> dict[str, int] | None:
    return _band(
        parse_count(row.get(f"mthly_{basis}_wage_25_pctile")),
        parse_count(row.get(f"mthly_{basis}_wage_50_pctile")),
        parse_count(row.get(f"mthly_{basis}_wage_75_pctile")),
    )


def catalogue_by_title() -> dict[str, str]:
    return {official: family for official, family in CATALOGUE}


def missing_titles(national_rows: Iterable[Mapping[str, object]]) -> list[str]:
    found = {str(row.get("occ_desc", "")).strip() for row in national_rows}
    return [official for official, _family in CATALOGUE if official not in found]


def clean_wages(
    national_rows: Iterable[Mapping[str, object]],
    industry_rows: Iterable[Mapping[str, object]],
    *,
    source_id: str,
    industry_source_id: str,
) -> tuple[list[dict], int]:
    """Return role records and a count of catalogue rows that were rejected."""
    catalogue = catalogue_by_title()
    records: list[dict] = []
    dropped = 0
    seen: set[tuple[str, str]] = set()

    def add(row: Mapping[str, object], industry: str, origin: str) -> None:
        nonlocal dropped
        official = str(row.get("occ_desc", "")).strip()
        family = catalogue.get(official)
        if family is None:
            return
        year_text = str(row.get("year", "")).strip()
        if not year_text.isdigit():
            dropped += 1
            return
        gross = _wage_band(row, "gross")
        if gross is None:
            dropped += 1
            return
        key = (official, industry)
        if key in seen:
            dropped += 1
            return
        seen.add(key)
        records.append(
            {
                "officialTitle": official,
                "displayName": display_title(official),
                "family": family,
                "year": int(year_text),
                "referenceMonth": f"{year_text}-06",
                "industry": industry,
                "industryLabel": display_industry(industry),
                "gross": gross,
                "basic": _wage_band(row, "basic"),
                "salaryPeriod": "monthly",
                "rangeKind": "percentile_25_75",
                "currency": "SGD",
                "skills": None,
                "company": None,
                "postingUrl": None,
                "sourceId": origin,
            }
        )

    for row in national_rows:
        add(row, "all", source_id)
    for row in industry_rows:
        industry = str(row.get("ind", "")).strip()
        if not industry:
            continue
        add(row, industry, industry_source_id)

    records.sort(key=lambda item: (item["industry"], item["family"], item["officialTitle"]))
    return records, dropped


def clean_vacancies(
    rows: Iterable[Mapping[str, object]],
    *,
    source_id: str,
) -> tuple[list[dict], int]:
    """Keep one PMET series per selected industry. Overlapping groups are left out."""
    allowed = {name: (comparison, note) for name, comparison, note in VACANCY_SERIES}
    records: list[dict] = []
    dropped = 0
    seen: set[tuple[str, str]] = set()
    for row in rows:
        industry = str(row.get("industry", "")).strip()
        occupation = str(row.get("occupation", "")).strip()
        if industry not in allowed or occupation != PMET_GROUP:
            continue
        quarter = str(row.get("quarter", "")).strip()
        parsed = _parse_quarter(quarter)
        count = parse_count(row.get("job_vacancy"))
        if parsed is None or count is None:
            dropped += 1
            continue
        key = (quarter, industry)
        if key in seen:
            dropped += 1
            continue
        seen.add(key)
        year, quarter_number = parsed
        records.append(
            {
                "quarter": quarter,
                "year": year,
                "q": quarter_number,
                "industry": industry,
                "industryLabel": display_industry(industry),
                "occupationGroup": occupation,
                "vacancies": count,
                "sourceId": source_id,
            }
        )
    records.sort(key=lambda item: (item["industry"], item["year"], item["q"]))
    return records, dropped


def _parse_quarter(value: str) -> tuple[int, int] | None:
    if len(value) != 7 or value[4:6] != "-Q":
        return None
    year_text, quarter_text = value.split("-Q")
    if not year_text.isdigit() or quarter_text not in {"1", "2", "3", "4"}:
        return None
    return int(year_text), int(quarter_text)


def vacancy_industries() -> list[dict]:
    items = []
    for name, comparison, note in VACANCY_SERIES:
        item = {
            "id": name,
            "label": display_industry(name),
            "comparison": comparison,
        }
        if note:
            item["note"] = note
        items.append(item)
    return items


def build_payload(
    roles: list[dict],
    vacancies: list[dict],
    sources: list[dict],
    *,
    generated_at: str,
    accessed_on: str,
) -> dict:
    """Assemble the JSON file the static dashboard reads."""
    national = [role for role in roles if role["industry"] == "all"]
    quarters = sorted({row["quarter"] for row in vacancies})
    families = [{"id": family_id, "label": label} for family_id, label in FAMILIES]
    notices = [
        (
            f"Contains information from {source['name']} accessed on {accessed_on} "
            f"from data.gov.sg which is made available under the terms of the "
            f"{LICENCE_NAME} {LICENCE_URL}"
        )
        for source in sources
    ]
    return {
        "generatedAt": generated_at,
        "accessedOn": accessed_on,
        "dataKind": "official_statistics",
        "jobPostingsCollected": 0,
        "currency": "SGD",
        "salaryPeriod": "monthly",
        "salaryBasisNote": (
            "Monthly gross wage is basic pay plus overtime, commissions, allowances "
            "and other regular cash payments, before employee CPF and income tax. "
            "Bonuses, employer CPF and stock options are excluded. The bar runs from "
            "the 25th to the 75th percentile. The marked value is the median."
        ),
        "vacancyNote": (
            "A job vacancy is an unfilled post the employer is recruiting for. "
            "Counts are the Labour Market Survey's published figures for professionals, "
            "managers, executives and technicians, and are often rounded. This group "
            "is broader than software and data roles."
        ),
        "disclaimer": (
            "The Ministry of Manpower and data.gov.sg do not endorse this dashboard. "
            "These are published survey statistics, not job advertisements."
        ),
        "skillNote": (
            "These tables do not list skills, employers or job-ad URLs. "
            "MyCareersFuture listings include those fields, and its terms do not "
            "allow this project to store or republish them."
        ),
        "defaultFamilies": list(DEFAULT_FAMILIES),
        "defaultVacancyIndustry": "information and communications",
        "defaultVacancyFromYear": DEFAULT_VACANCY_FROM_YEAR,
        "families": families,
        "vacancyIndustries": vacancy_industries(),
        "sources": sources,
        "attribution": notices,
        "summary": {
            "jobPostingsCollected": 0,
            "nationalRoles": len(national),
            "industryPayRows": len(roles) - len(national),
            "vacancyObservations": len(vacancies),
            "latestQuarter": quarters[-1] if quarters else None,
            "earliestQuarter": quarters[0] if quarters else None,
            "wageReferenceMonth": national[0]["referenceMonth"] if national else None,
        },
        "roles": roles,
        "vacancies": vacancies,
    }


def dumps_payload(payload: dict) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def require_columns(fieldnames: Iterable[str] | None, required: set[str], label: str) -> None:
    found = set(fieldnames or [])
    missing = required - found
    if missing:
        joined = ", ".join(sorted(missing))
        raise ValueError(f"{label} is missing columns: {joined}")

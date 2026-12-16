"""Download MOM open data and write the dashboard's SQLite database and JSON.

MyCareersFuture's terms grant a personal licence only and prohibit storing or
redistributing website content without written permission (checked 16 December
2026). This script does not call that site. It uses the public data.gov.sg
download API, which the Singapore Open Data Licence allows, and pauses between
calls so it stays inside the published unauthenticated rate limit.
"""

from __future__ import annotations

import csv
import json
import sqlite3
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from transform import (
    CATALOGUE,
    WAGE_VALUE_FIELDS,
    build_payload,
    clean_vacancies,
    clean_wages,
    dumps_payload,
    missing_titles,
    require_columns,
)

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
SQLITE_PATH = ROOT / "data" / "sg_tech.sqlite"
JSON_PATH = ROOT / "dashboard" / "public" / "data" / "dashboard.json"

API_ROOT = "https://api-open.data.gov.sg/v1/public/api/datasets"
USER_AGENT = "sg-job-salary-dashboard/1.0 (personal portfolio; public data.gov.sg open data)"
PAUSE_SECONDS = 6
DATA_PAGE = "https://data.gov.sg/datasets/{dataset_id}/view"

DATASETS = {
    "wages": {
        "id": "d_9917e751f7498502f70052a940a3f312",
        "name": "Resident Occupational Wages, June 2025",
        "publisher": "Ministry of Manpower",
        "filename": "occupational-wages.csv",
    },
    "wages_by_industry": {
        "id": "d_523d376ff1d501a338add925f3313fd1",
        "name": "Resident Occupational Wages by Industry, June 2025",
        "publisher": "Ministry of Manpower",
        "filename": "occupational-wages-by-industry.csv",
    },
    "vacancies": {
        "id": "d_d3f02543c4d0dd197c56637eefc32624",
        "name": "Number of Job Vacancy by Industry and Occupation - Quarterly",
        "publisher": "Ministry of Manpower",
        "filename": "job-vacancies-quarterly.csv",
    },
}


class DownloadError(RuntimeError):
    pass


def _request(url: str, timeout: int = 90) -> bytes:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json,text/csv,*/*"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")[:300]
        raise DownloadError(f"HTTP {error.code} for {url}: {body}") from error
    except urllib.error.URLError as error:
        raise DownloadError(f"Could not reach {url}: {error.reason}") from error


def _api_get(client_calls: list[int], url: str) -> dict:
    if client_calls[0]:
        time.sleep(PAUSE_SECONDS)
    client_calls[0] += 1
    for attempt in range(4):
        try:
            payload = json.loads(_request(url).decode("utf-8"))
        except DownloadError as error:
            if "HTTP 429" not in str(error) or attempt == 3:
                raise
            time.sleep(PAUSE_SECONDS * (attempt + 1))
            continue
        if payload.get("code") not in (0, None) and "data" not in payload:
            raise DownloadError(f"API error from {url}: {payload.get('errorMsg') or payload}")
        return payload
    raise DownloadError(f"Gave up requesting {url}")


def download_dataset(client_calls: list[int], dataset_id: str, destination: Path) -> None:
    """Initiate a public CSV download and save it. The signed URL is not stored."""
    initiated = _api_get(client_calls, f"{API_ROOT}/{dataset_id}/initiate-download")
    signed_url = (initiated.get("data") or {}).get("url")
    if not signed_url:
        polled = _api_get(client_calls, f"{API_ROOT}/{dataset_id}/poll-download")
        status = (polled.get("data") or {}).get("status")
        signed_url = (polled.get("data") or {}).get("url")
        if status not in (None, "DOWNLOAD_SUCCESS") or not signed_url:
            raise DownloadError(f"Download for {dataset_id} was not ready: {polled}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    temporary.write_bytes(_request(signed_url))
    temporary.replace(destination)


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fieldnames = list(reader.fieldnames or [])
        return fieldnames, list(reader)


def source_record(key: str, accessed_on: str) -> dict:
    dataset = DATASETS[key]
    return {
        "id": key,
        "name": dataset["name"],
        "publisher": dataset["publisher"],
        "datasetId": dataset["id"],
        "url": DATA_PAGE.format(dataset_id=dataset["id"]),
        "licence": "Singapore Open Data Licence version 1.0",
        "licenceUrl": "https://data.gov.sg/open-data-licence",
        "accessedOn": accessed_on,
    }


def write_sqlite(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".sqlite.part")
    if temporary.exists():
        temporary.unlink()
    connection = sqlite3.connect(temporary)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(
            """
            CREATE TABLE dataset_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE salary_observation (
                occupation TEXT NOT NULL,
                display_name TEXT NOT NULL,
                role_family TEXT NOT NULL,
                industry TEXT NOT NULL,
                industry_label TEXT NOT NULL,
                reference_month TEXT NOT NULL,
                salary_period TEXT NOT NULL,
                salary_low_sgd INTEGER NOT NULL,
                salary_mid_sgd INTEGER NOT NULL,
                salary_high_sgd INTEGER NOT NULL,
                basic_low_sgd INTEGER,
                basic_mid_sgd INTEGER,
                basic_high_sgd INTEGER,
                range_kind TEXT NOT NULL,
                currency TEXT NOT NULL,
                skills TEXT,
                company TEXT,
                posting_url TEXT,
                source_id TEXT NOT NULL,
                PRIMARY KEY (occupation, industry)
            );
            CREATE TABLE vacancy_observation (
                quarter TEXT NOT NULL,
                year INTEGER NOT NULL,
                quarter_number INTEGER NOT NULL,
                industry TEXT NOT NULL,
                industry_label TEXT NOT NULL,
                occupation_group TEXT NOT NULL,
                vacancies INTEGER NOT NULL,
                source_id TEXT NOT NULL,
                PRIMARY KEY (quarter, industry, occupation_group)
            );
            """
        )
        meta = {
            "generated_at": payload["generatedAt"],
            "accessed_on": payload["accessedOn"],
            "job_postings_collected": "0",
            "disclaimer": payload["disclaimer"],
            "skill_note": payload["skillNote"],
            "salary_basis_note": payload["salaryBasisNote"],
            "vacancy_note": payload["vacancyNote"],
        }
        connection.executemany(
            "INSERT INTO dataset_meta (key, value) VALUES (?, ?)",
            list(meta.items()),
        )
        connection.executemany(
            """
            INSERT INTO salary_observation (
                occupation, display_name, role_family, industry, industry_label,
                reference_month, salary_period, salary_low_sgd, salary_mid_sgd,
                salary_high_sgd, basic_low_sgd, basic_mid_sgd, basic_high_sgd,
                range_kind, currency, skills, company, posting_url, source_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    role["officialTitle"],
                    role["displayName"],
                    role["family"],
                    role["industry"],
                    role["industryLabel"],
                    role["referenceMonth"],
                    role["salaryPeriod"],
                    role["gross"]["p25"],
                    role["gross"]["p50"],
                    role["gross"]["p75"],
                    None if role["basic"] is None else role["basic"]["p25"],
                    None if role["basic"] is None else role["basic"]["p50"],
                    None if role["basic"] is None else role["basic"]["p75"],
                    role["rangeKind"],
                    role["currency"],
                    role["skills"],
                    role["company"],
                    role["postingUrl"],
                    role["sourceId"],
                )
                for role in payload["roles"]
            ],
        )
        connection.executemany(
            """
            INSERT INTO vacancy_observation (
                quarter, year, quarter_number, industry, industry_label,
                occupation_group, vacancies, source_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    row["quarter"],
                    row["year"],
                    row["q"],
                    row["industry"],
                    row["industryLabel"],
                    row["occupationGroup"],
                    row["vacancies"],
                    row["sourceId"],
                )
                for row in payload["vacancies"]
            ],
        )
        connection.commit()
    finally:
        connection.close()
    temporary.replace(path)


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.part")
    temporary.write_text(dumps_payload(payload), encoding="utf-8")
    temporary.replace(path)


def build_from_csv(
    wage_rows: list[dict[str, str]],
    industry_rows: list[dict[str, str]],
    vacancy_rows: list[dict[str, str]],
    *,
    generated_at: str,
    accessed_on: str,
) -> tuple[dict, list[str], int, int]:
    roles, dropped_roles = clean_wages(
        wage_rows,
        industry_rows,
        source_id="wages",
        industry_source_id="wages_by_industry",
    )
    vacancies, dropped_vacancies = clean_vacancies(vacancy_rows, source_id="vacancies")
    sources = [
        source_record("wages", accessed_on),
        source_record("wages_by_industry", accessed_on),
        source_record("vacancies", accessed_on),
    ]
    payload = build_payload(
        roles,
        vacancies,
        sources,
        generated_at=generated_at,
        accessed_on=accessed_on,
    )
    absent = missing_titles(wage_rows)
    return payload, absent, dropped_roles, dropped_vacancies


def main() -> None:
    calls = [0]
    for key, dataset in DATASETS.items():
        destination = RAW_DIR / dataset["filename"]
        print(f"Downloading {dataset['name']}")
        download_dataset(calls, dataset["id"], destination)
        print(f"  saved {destination.relative_to(ROOT)}")

    wage_fields, wage_rows = read_csv(RAW_DIR / DATASETS["wages"]["filename"])
    industry_fields, industry_rows = read_csv(RAW_DIR / DATASETS["wages_by_industry"]["filename"])
    vacancy_fields, vacancy_rows = read_csv(RAW_DIR / DATASETS["vacancies"]["filename"])
    require_columns(
        wage_fields,
        {"year", "occ_desc", *WAGE_VALUE_FIELDS},
        "occupational wages",
    )
    require_columns(
        industry_fields,
        {"year", "occ_desc", "ind", *WAGE_VALUE_FIELDS},
        "occupational wages by industry",
    )
    require_columns(
        vacancy_fields,
        {"quarter", "industry", "occupation", "job_vacancy"},
        "quarterly vacancies",
    )

    now = datetime.now(timezone.utc)
    payload, absent, dropped_roles, dropped_vacancies = build_from_csv(
        wage_rows,
        industry_rows,
        vacancy_rows,
        generated_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        accessed_on=now.strftime("%d %B %Y"),
    )
    if len(absent) == len(CATALOGUE):
        raise SystemExit("No catalogue occupations were in the wage file. The layout may have changed.")
    if payload["summary"]["nationalRoles"] < 10:
        raise SystemExit("Fewer than 10 national tech roles survived cleaning.")

    write_sqlite(SQLITE_PATH, payload)
    write_json(JSON_PATH, payload)

    summary = payload["summary"]
    print(f"National tech roles: {summary['nationalRoles']}")
    print(f"Industry pay rows: {summary['industryPayRows']}")
    print(f"Vacancy observations: {summary['vacancyObservations']}")
    print(f"Vacancy span: {summary['earliestQuarter']} to {summary['latestQuarter']}")
    print(f"Wage reference month: {summary['wageReferenceMonth']}")
    print("Job postings collected: 0")
    print(f"Rejected catalogue wage rows: {dropped_roles}")
    print(f"Rejected vacancy cells: {dropped_vacancies}")
    if absent:
        print("Catalogue titles missing from this wage release:")
        for title in absent:
            print(f"  - {title}")
    print(f"Wrote {SQLITE_PATH.relative_to(ROOT)}")
    print(f"Wrote {JSON_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()

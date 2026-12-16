"""Unit tests for cleaning. They use fixtures, not the live API."""

from __future__ import annotations

import unittest

from transform import (
    build_payload,
    clean_vacancies,
    clean_wages,
    display_industry,
    display_title,
    missing_titles,
    parse_count,
)


def wage_row(
    title: str,
    *,
    year: str = "2025",
    gross: tuple[str, str, str] = ("5994", "7808", "11092"),
    basic: tuple[str, str, str] = ("5697", "7605", "10830"),
    industry: str | None = None,
) -> dict[str, str]:
    row = {
        "year": year,
        "occ_desc": title,
        "mthly_gross_wage_25_pctile": gross[0],
        "mthly_gross_wage_50_pctile": gross[1],
        "mthly_gross_wage_75_pctile": gross[2],
        "mthly_basic_wage_25_pctile": basic[0],
        "mthly_basic_wage_50_pctile": basic[1],
        "mthly_basic_wage_75_pctile": basic[2],
    }
    if industry is not None:
        row["ind"] = industry
    return row


class ParseTests(unittest.TestCase):
    def test_parse_count_accepts_plain_integers(self) -> None:
        self.assertEqual(parse_count("7808"), 7808)
        self.assertEqual(parse_count("1,200"), 1200)
        self.assertEqual(parse_count(3900), 3900)

    def test_parse_count_rejects_suppressed_and_blank_cells(self) -> None:
        for value in ("-", "", "na", "NA", None, "s", "*"):
            self.assertIsNone(parse_count(value))

    def test_display_title_keeps_combined_occupations(self) -> None:
        self.assertEqual(display_title("software developer"), "Software developer")
        self.assertEqual(display_title("devops engineer"), "DevOps engineer")
        self.assertEqual(
            display_title("statistical officer/data analyst"),
            "Statistical officer / data analyst",
        )
        self.assertEqual(
            display_title("it infrastructure specialist"),
            "IT infrastructure specialist",
        )
        self.assertEqual(
            display_title(
                "chief information officer/chief technology officer/chief information security officer"
            ),
            "CIO / CTO / CISO",
        )

    def test_display_industry_expands_abbreviations(self) -> None:
        self.assertEqual(display_industry("all"), "All industries")
        self.assertEqual(
            display_industry("financial & insurance svcs"),
            "Financial & insurance services",
        )
        self.assertEqual(
            display_industry("it and other information services"),
            "IT and other information services",
        )


class CleanTests(unittest.TestCase):
    def test_national_software_developer_is_kept(self) -> None:
        roles, dropped = clean_wages(
            [wage_row("software developer"), wage_row("accountant")],
            [wage_row("software developer", industry="information & communications", gross=("5456", "7450", "10500"))],
            source_id="wages",
            industry_source_id="wages_by_industry",
        )
        self.assertEqual(dropped, 0)
        self.assertEqual(len(roles), 2)
        national = next(role for role in roles if role["industry"] == "all")
        self.assertEqual(national["gross"], {"p25": 5994, "p50": 7808, "p75": 11092})
        self.assertEqual(national["basic"]["p50"], 7605)
        self.assertEqual(national["family"], "software")
        self.assertEqual(national["salaryPeriod"], "monthly")
        self.assertIsNone(national["skills"])
        self.assertIsNone(national["company"])
        self.assertIsNone(national["postingUrl"])
        self.assertEqual(national["referenceMonth"], "2025-06")
        industry = next(role for role in roles if role["industry"] != "all")
        self.assertEqual(industry["gross"]["p50"], 7450)
        self.assertEqual(industry["sourceId"], "wages_by_industry")

    def test_broken_percentiles_are_dropped(self) -> None:
        roles, dropped = clean_wages(
            [wage_row("data engineer", gross=("9000", "8000", "7000"))],
            [],
            source_id="wages",
            industry_source_id="wages_by_industry",
        )
        self.assertEqual(roles, [])
        self.assertEqual(dropped, 1)

    def test_inverted_basic_wage_does_not_drop_gross(self) -> None:
        roles, dropped = clean_wages(
            [wage_row("data engineer", basic=("9000", "1000", "8000"))],
            [],
            source_id="wages",
            industry_source_id="wages_by_industry",
        )
        self.assertEqual(dropped, 0)
        self.assertIsNone(roles[0]["basic"])
        self.assertEqual(roles[0]["gross"]["p50"], 7808)

    def test_duplicate_national_row_is_counted_once(self) -> None:
        roles, dropped = clean_wages(
            [wage_row("data scientist"), wage_row("data scientist")],
            [],
            source_id="wages",
            industry_source_id="wages_by_industry",
        )
        self.assertEqual(len(roles), 1)
        self.assertEqual(dropped, 1)

    def test_vacancies_keep_only_the_pmet_series(self) -> None:
        rows = [
            {
                "quarter": "2026-Q2",
                "industry": "information and communications",
                "occupation": "professionals, managers, executives and technicians",
                "job_vacancy": "3900",
            },
            {
                "quarter": "2026-Q2",
                "industry": "information and communications",
                "occupation": "professionals, managers and executives",
                "job_vacancy": "2200",
            },
            {
                "quarter": "2026-Q2",
                "industry": "information and communications",
                "occupation": "clerical, sales and services workers",
                "job_vacancy": "400",
            },
            {
                "quarter": "2026-Q1",
                "industry": "information and communications",
                "occupation": "professionals, managers, executives and technicians",
                "job_vacancy": "-",
            },
            {
                "quarter": "2026-Q2",
                "industry": "construction",
                "occupation": "professionals, managers, executives and technicians",
                "job_vacancy": "9000",
            },
            {
                "quarter": "bad",
                "industry": "manufacturing",
                "occupation": "professionals, managers, executives and technicians",
                "job_vacancy": "100",
            },
        ]
        vacancies, dropped = clean_vacancies(rows, source_id="vacancies")
        self.assertEqual(dropped, 2)
        self.assertEqual(len(vacancies), 1)
        self.assertEqual(vacancies[0]["vacancies"], 3900)
        self.assertEqual(vacancies[0]["year"], 2026)
        self.assertEqual(vacancies[0]["q"], 2)

    def test_payload_records_that_no_job_ads_were_collected(self) -> None:
        roles, _dropped = clean_wages(
            [wage_row("software developer")],
            [],
            source_id="wages",
            industry_source_id="wages_by_industry",
        )
        vacancies, _dropped_vacancies = clean_vacancies(
            [
                {
                    "quarter": "2026-Q2",
                    "industry": "information and communications",
                    "occupation": "professionals, managers, executives and technicians",
                    "job_vacancy": "3900",
                }
            ],
            source_id="vacancies",
        )
        payload = build_payload(
            roles,
            vacancies,
            [
                {
                    "id": "wages",
                    "name": "Resident Occupational Wages, June 2025",
                    "url": "https://data.gov.sg/datasets/example/view",
                }
            ],
            generated_at="2026-12-16T00:00:00Z",
            accessed_on="16 December 2026",
        )
        self.assertEqual(payload["jobPostingsCollected"], 0)
        self.assertEqual(payload["summary"]["nationalRoles"], 1)
        self.assertEqual(payload["summary"]["latestQuarter"], "2026-Q2")
        self.assertIn("https://data.gov.sg/open-data-licence", payload["attribution"][0])
        self.assertIn("do not endorse", payload["disclaimer"])
        comparison = [item["id"] for item in payload["vacancyIndustries"] if item["comparison"]]
        self.assertIn("information and communications", comparison)
        self.assertNotIn("it and other information services", comparison)
        self.assertTrue(missing_titles([]) )


if __name__ == "__main__":
    unittest.main()

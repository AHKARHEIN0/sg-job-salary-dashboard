import { useEffect, useMemo, useState } from "react";
import { DemandBars, PayChart, TrendChart } from "./charts";
import { count, monthLabel, quarterLabel, sgd } from "./format";
import type { DashboardData, RoleRow, SalaryBasis } from "./types";

export function App() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const url = new URL("data/dashboard.json", document.baseURI);
    let cancelled = false;
    fetch(url)
      .then((response) => {
        if (!response.ok) {
          throw new Error(`The data file returned HTTP ${response.status}.`);
        }
        return response.json() as Promise<DashboardData>;
      })
      .then((payload) => {
        if (!cancelled) setData(payload);
      })
      .catch((reason: unknown) => {
        if (!cancelled) {
          const message = reason instanceof Error ? reason.message : "The data file could not be loaded.";
          setError(message);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (error) {
    return (
      <main className="shell">
        <h1>SG Tech Pay</h1>
        <p className="empty">{error}</p>
        <p>From the repository root, run <code>python3 collector/collect.py</code> and reload.</p>
      </main>
    );
  }
  if (!data) {
    return (
      <main className="shell">
        <p className="loading">Loading the wage and vacancy tables…</p>
      </main>
    );
  }
  return <Dashboard data={data} />;
}

function Dashboard({ data }: { data: DashboardData }) {
  const [families, setFamilies] = useState<string[]>(data.defaultFamilies);
  const [industry, setIndustry] = useState("all");
  const [basis, setBasis] = useState<SalaryBasis>("gross");
  const [vacancyIndustry, setVacancyIndustry] = useState(data.defaultVacancyIndustry);
  const [fromYear, setFromYear] = useState(data.defaultVacancyFromYear);
  const [toYear, setToYear] = useState(endYear(data));

  const industryOptions = useMemo(() => {
    const labels = new Map<string, string>();
    for (const role of data.roles) {
      if (role.industry !== "all") labels.set(role.industry, role.industryLabel);
    }
    return [...labels.entries()].sort((a, b) => a[1].localeCompare(b[1]));
  }, [data.roles]);

  const payRows = useMemo(() => {
    return data.roles
      .filter((role) => role.industry === industry && families.includes(role.family))
      .slice()
      .sort((a, b) => bandValue(b, basis) - bandValue(a, basis) || a.displayName.localeCompare(b.displayName));
  }, [data.roles, industry, families, basis]);

  const featured = payRows.find((role) => role.officialTitle === "software developer") ?? payRows[0];
  const featuredBand = featured ? (basis === "gross" ? featured.gross : featured.basic) : null;
  const industryLabel = industry === "all" ? "All industries" : industryOptions.find(([id]) => id === industry)?.[1];

  const vacancyMeta = data.vacancyIndustries.find((item) => item.id === vacancyIndustry);
  const trendRows = data.vacancies.filter(
    (row) => row.industry === vacancyIndustry && row.year >= fromYear && row.year <= toYear,
  );
  const latestQuarter = data.summary.latestQuarter ?? "";
  const comparison = data.vacancies
    .filter((row) => row.quarter === latestQuarter && data.vacancyIndustries.some((item) => item.comparison && item.id === row.industry))
    .slice()
    .sort((a, b) => b.vacancies - a.vacancies);
  const latestInView = trendRows[trendRows.length - 1];
  const yearChoices = yearOptions(data);

  function toggleFamily(id: string) {
    setFamilies((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id]));
  }

  return (
    <>
      <header className="top">
        <div className="shell hero">
          <p className="kicker">Singapore · Ministry of Manpower open data</p>
          <h1>What software and data roles earn, and where professional posts are still open.</h1>
          <p className="lede">
            Monthly gross wages from the {data.summary.wageReferenceMonth ? monthLabel(data.summary.wageReferenceMonth) : "latest"}{" "}
            Occupational Wage Survey, beside quarterly vacancies from the Labour Market Survey.
            Accessed {data.accessedOn}.
          </p>
          <dl className="stats">
            <div>
              <dt>Roles in view</dt>
              <dd>{payRows.length}</dd>
            </div>
            <div>
              <dt>{featured ? `${featured.displayName} median` : "Median"}</dt>
              <dd>{featuredBand ? sgd(featuredBand.p50) : "—"}</dd>
              <dd className="stat-note">
                {industryLabel} · {basis === "gross" ? "monthly gross" : "monthly basic"}
              </dd>
            </div>
            <div>
              <dt>Professional vacancies</dt>
              <dd>{latestInView ? count(latestInView.vacancies) : "—"}</dd>
              <dd className="stat-note">
                {vacancyMeta?.label ?? "Vacancies"}
                {latestInView ? ` · ${quarterLabel(latestInView.quarter)}` : ""}
              </dd>
            </div>
          </dl>
        </div>
      </header>

      <main>
        <section className="shell section" id="pay">
          <div className="section-heading">
            <p className="index">01</p>
            <div>
              <h2>Pay by role</h2>
              <p>
                The bar runs from the 25th to the 75th percentile. The figure is the median, in Singapore
                dollars a month. Bonuses are not included.
              </p>
            </div>
          </div>
          <div className="filters">
            <div className="chips" role="group" aria-label="Role families">
              {data.families.map((family) => (
                <button
                  key={family.id}
                  type="button"
                  className={families.includes(family.id) ? "chip on" : "chip"}
                  aria-pressed={families.includes(family.id)}
                  onClick={() => toggleFamily(family.id)}
                >
                  {family.label}
                </button>
              ))}
            </div>
            <div className="filter-row">
              <label>
                Industry
                <select value={industry} onChange={(event) => setIndustry(event.target.value)}>
                  <option value="all">All industries</option>
                  {industryOptions.map(([id, label]) => (
                    <option key={id} value={id}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              <div className="segmented" role="group" aria-label="Wage basis">
                <button type="button" className={basis === "gross" ? "on" : ""} onClick={() => setBasis("gross")}>
                  Gross
                </button>
                <button type="button" className={basis === "basic" ? "on" : ""} onClick={() => setBasis("basic")}>
                  Basic
                </button>
              </div>
              <button type="button" className="text-button" onClick={() => setFamilies(data.defaultFamilies)}>
                Software and data
              </button>
              <button type="button" className="text-button" onClick={() => setFamilies(data.families.map((family) => family.id))}>
                All roles
              </button>
            </div>
          </div>
          {families.length === 0 ? (
            <p className="empty">Choose a role family to draw the chart.</p>
          ) : payRows.length === 0 ? (
            <p className="empty">
              MOM did not publish these roles for this industry. Unpublished cells are left out, not shown as zero.
            </p>
          ) : (
            <PayChart rows={payRows} basis={basis} />
          )}
          <p className="fine">{data.salaryBasisNote}</p>
          <details className="figure-table">
            <summary>See the percentile table</summary>
            <table>
              <caption>
                {basis === "gross" ? "Monthly gross" : "Monthly basic"} wages, {industryLabel}. Official occupation
                titles from the survey.
              </caption>
              <thead>
                <tr>
                  <th scope="col">Role</th>
                  <th scope="col">25th</th>
                  <th scope="col">Median</th>
                  <th scope="col">75th</th>
                </tr>
              </thead>
              <tbody>
                {payRows.map((role) => {
                  const band = basis === "gross" ? role.gross : role.basic;
                  if (!band) return null;
                  return (
                    <tr key={role.officialTitle}>
                      <th scope="row">
                        {role.displayName}
                        <small>{role.officialTitle}</small>
                      </th>
                      <td>{sgd(band.p25)}</td>
                      <td>{sgd(band.p50)}</td>
                      <td>{sgd(band.p75)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </details>
        </section>

        <section className="shell section" id="demand">
          <div className="section-heading">
            <p className="index">02</p>
            <div>
              <h2>Where professional posts are open</h2>
              <p>
                {data.vacancyNote} {data.skillNote}
              </p>
            </div>
          </div>
          <div className="demand-grid">
            <article>
              <h3>Latest quarter by industry</h3>
              <p className="chart-note">{latestQuarter ? quarterLabel(latestQuarter) : "Latest quarter"} · not added together</p>
              <DemandBars rows={comparison} quarter={latestQuarter} />
            </article>
            <article>
              <h3>Open posts over time</h3>
              <div className="time-filters">
                <label>
                  Industry
                  <select
                    value={vacancyIndustry}
                    onChange={(event) => setVacancyIndustry(event.target.value)}
                  >
                    {data.vacancyIndustries.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.label}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  From
                  <select
                    value={fromYear}
                    onChange={(event) => {
                      const year = Number(event.target.value);
                      setFromYear(year);
                      if (year > toYear) setToYear(year);
                    }}
                  >
                    {yearChoices.map((year) => (
                      <option key={year} value={year}>
                        {year}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  To
                  <select
                    value={toYear}
                    onChange={(event) => {
                      const year = Number(event.target.value);
                      setToYear(year);
                      if (year < fromYear) setFromYear(year);
                    }}
                  >
                    {yearChoices.map((year) => (
                      <option key={year} value={year}>
                        {year}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              {vacancyMeta?.note ? <p className="chart-note">{vacancyMeta.note}</p> : null}
              <TrendChart rows={trendRows} />
            </article>
          </div>
        </section>
      </main>

      <footer className="shell footer">
        <p>{data.disclaimer}</p>
        <ul>
          {data.sources.map((source) => (
            <li key={source.id}>
              <a href={source.url}>{source.name}</a>
              <span> · {source.publisher}</span>
            </li>
          ))}
        </ul>
        {data.attribution.map((notice) => (
          <p key={notice} className="licence">
            {notice}{" "}
            <a href="https://data.gov.sg/open-data-licence">Licence</a>
          </p>
        ))}
      </footer>
    </>
  );
}

function bandValue(role: RoleRow, basis: SalaryBasis): number {
  const band = basis === "gross" ? role.gross : role.basic;
  return band ? band.p50 : -1;
}

function endYear(data: DashboardData): number {
  const latest = data.summary.latestQuarter;
  if (!latest) return new Date().getFullYear();
  return Number(latest.slice(0, 4));
}

function yearOptions(data: DashboardData): number[] {
  const years = data.vacancies.map((row) => row.year);
  if (years.length === 0) return [];
  const start = Math.min(...years);
  const end = Math.max(...years);
  const options: number[] = [];
  for (let year = start; year <= end; year += 1) options.push(year);
  return options;
}

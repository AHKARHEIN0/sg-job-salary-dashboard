import { useState, type PointerEvent } from "react";
import { compact, count, niceCeil, quarterLabel, sgd } from "./format";
import type { RoleRow, SalaryBasis, VacancyRow } from "./types";

type PayChartProps = {
  rows: RoleRow[];
  basis: SalaryBasis;
};

export function PayChart({ rows, basis }: PayChartProps) {
  const bands = rows.flatMap((row) => {
    const band = basis === "gross" ? row.gross : row.basic;
    return band ? [{ row, band }] : [];
  });
  if (bands.length === 0) {
    return (
      <p className="empty">
        MOM did not publish this wage basis for the selected roles and industry.
      </p>
    );
  }
  const scaleMax = niceCeil(Math.max(...bands.map((item) => item.band.p75)));
  const ticks = [0, 0.25, 0.5, 0.75, 1];

  return (
    <div className="pay-chart">
      <div className="pay-axis" aria-hidden="true">
        <span />
        <span className="axis-track">
          {ticks.map((tick) => (
            <span key={tick} style={{ left: `${tick * 100}%` }}>
              {compact(Math.round(scaleMax * tick))}
            </span>
          ))}
        </span>
        <span />
      </div>
      <ul className="pay-list">
        {bands.map(({ row, band }) => {
          const start = (band.p25 / scaleMax) * 100;
          const width = ((band.p75 - band.p25) / scaleMax) * 100;
          const mid = (band.p50 / scaleMax) * 100;
          return (
            <li key={row.officialTitle} className="pay-row">
              <span className="role-name" title={row.officialTitle}>
                {row.displayName}
              </span>
              <span className="track">
                <span className="range" style={{ left: `${start}%`, width: `${width}%` }} />
                <span className="median-mark" style={{ left: `${mid}%` }} />
              </span>
              <span className="median">{sgd(band.p50)}</span>
              <span className="sr-only">
                25th percentile {sgd(band.p25)}, median {sgd(band.p50)}, 75th percentile{" "}
                {sgd(band.p75)}
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

type DemandBarsProps = {
  rows: VacancyRow[];
  quarter: string;
};

export function DemandBars({ rows, quarter }: DemandBarsProps) {
  if (rows.length === 0) {
    return <p className="empty">No industry comparison is available for {quarterLabel(quarter)}.</p>;
  }
  const scaleMax = niceCeil(Math.max(...rows.map((row) => row.vacancies)));
  return (
    <ul className="bar-list">
      {rows.map((row) => (
        <li key={row.industry}>
          <span className="bar-label">{row.industryLabel}</span>
          <span className="bar-track">
            <span
              className="bar-fill"
              style={{ width: `${(row.vacancies / scaleMax) * 100}%` }}
            />
          </span>
          <span className="bar-value">{count(row.vacancies)}</span>
        </li>
      ))}
    </ul>
  );
}

type TrendProps = {
  rows: VacancyRow[];
};

function yearTicks(rows: VacancyRow[]): { index: number; text: string }[] {
  const marks = rows.flatMap((row, index) =>
    row.q === 1 && row.year % 2 === 0 ? [{ index, text: String(row.year) }] : [],
  );
  const last = rows.length - 1;
  if (marks.length === 0 || marks[0].index > 6) {
    marks.unshift({ index: 0, text: String(rows[0].year) });
  }
  if (marks[marks.length - 1].index < last - 6) {
    marks.push({ index: last, text: String(rows[last].year) });
  }
  const spaced: { index: number; text: string }[] = [];
  for (const mark of marks) {
    const previous = spaced[spaced.length - 1];
    if (previous && mark.index - previous.index < 4) continue;
    spaced.push(mark);
  }
  return spaced;
}

export function TrendChart({ rows }: TrendProps) {
  const [active, setActive] = useState<number | null>(null);
  if (rows.length < 2) {
    return <p className="empty">Choose a wider year range to draw this series.</p>;
  }
  const width = 720;
  const height = 280;
  const pad = { l: 48, r: 16, t: 16, b: 32 };
  const yMax = niceCeil(Math.max(...rows.map((row) => row.vacancies)));
  const innerW = width - pad.l - pad.r;
  const innerH = height - pad.t - pad.b;
  const xAt = (index: number) => pad.l + (index / (rows.length - 1)) * innerW;
  const yAt = (value: number) => pad.t + (1 - value / yMax) * innerH;
  const path = rows
    .map((row, index) => `${index === 0 ? "M" : "L"} ${xAt(index).toFixed(1)} ${yAt(row.vacancies).toFixed(1)}`)
    .join(" ");
  const yTicks = [0, 0.5, 1];
  const xLabels = yearTicks(rows);
  const focus = active === null ? rows.length - 1 : active;

  function moveTo(event: PointerEvent<SVGSVGElement>) {
    const bounds = event.currentTarget.getBoundingClientRect();
    const ratio = (event.clientX - bounds.left) / bounds.width;
    const svgX = ratio * width;
    let nearest = 0;
    let best = Number.POSITIVE_INFINITY;
    rows.forEach((_, index) => {
      const distance = Math.abs(xAt(index) - svgX);
      if (distance < best) {
        best = distance;
        nearest = index;
      }
    });
    setActive(nearest);
  }

  const point = rows[focus];

  return (
    <div className="trend">
      <p className="trend-readout">
        <strong>{quarterLabel(point.quarter)}</strong>
        <span>{count(point.vacancies)} open posts</span>
      </p>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label="Quarterly professional vacancies"
        onPointerMove={moveTo}
        onPointerLeave={() => setActive(null)}
      >
        {yTicks.map((tick) => {
          const y = yAt(yMax * tick);
          return (
            <g key={tick}>
              <line x1={pad.l} x2={width - pad.r} y1={y} y2={y} className="grid-line" />
              <text x={pad.l - 8} y={y + 4} className="axis-text" textAnchor="end">
                {compact(Math.round(yMax * tick))}
              </text>
            </g>
          );
        })}
        <path d={path} className="trend-line" />
        <line
          x1={xAt(focus)}
          x2={xAt(focus)}
          y1={pad.t}
          y2={height - pad.b}
          className="focus-line"
        />
        <circle cx={xAt(focus)} cy={yAt(point.vacancies)} r="4.5" className="focus-dot" />
        {xLabels.map((label) => (
          <text
            key={`${label.index}-${label.text}`}
            x={xAt(label.index)}
            y={height - 8}
            className="axis-text"
            textAnchor={label.index === 0 ? "start" : label.index > rows.length - 5 ? "end" : "middle"}
          >
            {label.text}
          </text>
        ))}
      </svg>
    </div>
  );
}

const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

export function sgd(value: number): string {
  return `S$${value.toLocaleString("en-SG")}`;
}

export function count(value: number): string {
  return value.toLocaleString("en-SG");
}

export function compact(value: number): string {
  if (value >= 1000) {
    const scaled = value / 1000;
    const text = scaled >= 10 || Number.isInteger(scaled) ? scaled.toFixed(0) : scaled.toFixed(1);
    return `${text}k`;
  }
  return String(value);
}

export function monthLabel(referenceMonth: string): string {
  const [year, month] = referenceMonth.split("-");
  const name = MONTHS[Number(month) - 1] ?? referenceMonth;
  return `${name} ${year}`;
}

export function quarterLabel(quarter: string): string {
  return quarter.replace("-Q", " Q");
}

export function niceCeil(value: number): number {
  if (value <= 0) return 1;
  const power = 10 ** Math.floor(Math.log10(value));
  const step = power / 2;
  let ceiling = Math.ceil(value / step) * step;
  if (ceiling === value) ceiling += step;
  return ceiling;
}

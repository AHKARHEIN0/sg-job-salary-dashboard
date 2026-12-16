export type PercentileBand = {
  p25: number;
  p50: number;
  p75: number;
};

export type RoleRow = {
  officialTitle: string;
  displayName: string;
  family: string;
  year: number;
  referenceMonth: string;
  industry: string;
  industryLabel: string;
  gross: PercentileBand;
  basic: PercentileBand | null;
  salaryPeriod: "monthly";
  rangeKind: string;
  currency: "SGD";
  skills: null;
  company: null;
  postingUrl: null;
  sourceId: string;
};

export type VacancyRow = {
  quarter: string;
  year: number;
  q: number;
  industry: string;
  industryLabel: string;
  occupationGroup: string;
  vacancies: number;
  sourceId: string;
};

export type Source = {
  id: string;
  name: string;
  publisher: string;
  datasetId: string;
  url: string;
  licence: string;
  licenceUrl: string;
  accessedOn: string;
};

export type DashboardData = {
  generatedAt: string;
  accessedOn: string;
  dataKind: string;
  jobPostingsCollected: number;
  currency: string;
  salaryPeriod: string;
  salaryBasisNote: string;
  vacancyNote: string;
  disclaimer: string;
  skillNote: string;
  defaultFamilies: string[];
  defaultVacancyIndustry: string;
  defaultVacancyFromYear: number;
  families: { id: string; label: string }[];
  vacancyIndustries: { id: string; label: string; comparison: boolean; note?: string }[];
  sources: Source[];
  attribution: string[];
  summary: {
    jobPostingsCollected: number;
    nationalRoles: number;
    industryPayRows: number;
    vacancyObservations: number;
    latestQuarter: string | null;
    earliestQuarter: string | null;
    wageReferenceMonth: string | null;
  };
  roles: RoleRow[];
  vacancies: VacancyRow[];
};

export type SalaryBasis = "gross" | "basic";

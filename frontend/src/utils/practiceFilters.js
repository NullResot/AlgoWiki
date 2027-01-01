import { progressLabels } from "./training.js";

export const seriesOptions = [
  { key: "all", name: "全部赛事" },
  { key: "icpc", name: "ICPC" },
  { key: "ccpc", name: "CCPC" },
];
export const stageOptions = [
  { key: "all", name: "全部类型" },
  { key: "network", name: "网络赛" },
  { key: "regional", name: "区域赛" },
  { key: "invitational", name: "邀请赛" },
  { key: "provincial", name: "省赛" },
];

function validOption(options, key) {
  return options.some((item) => item.key === key) ? key : "all";
}

export function readPracticeFilters(query) {
  const value = (key) => typeof query[key] === "string" ? query[key].trim() : "";
  return {
    search: value("search").slice(0, 120),
    year: /^\d{4}$/.test(value("year")) ? value("year") : "all",
    series: validOption(seriesOptions, value("series")),
    stage: validOption(stageOptions, value("stage")),
    progress: ["active", ...Object.keys(progressLabels)].includes(value("progress")) ? value("progress") : "all",
    has_links: value("has_links") === "1",
    page: /^[1-9]\d{0,5}$/.test(value("page")) ? Number(query.page) : 1,
    practice: /^[1-9]\d{0,17}$/.test(value("practice")) ? value("practice") : "",
  };
}

export function practiceParams(filters) {
  if (filters.practice) return { practice: filters.practice };
  const params = {};
  for (const key of ["year", "series", "stage", "progress"]) {
    if (filters[key] && filters[key] !== "all") params[key] = filters[key];
  }
  if (filters.search) params.search = filters.search;
  if (filters.has_links) params.has_links = "1";
  if (filters.page > 1) params.page = String(filters.page);
  return params;
}

export function matchesProgress(item, progress) {
  return progress === "active" ? item.status !== "reviewed" : item.status === progress;
}

import { savedRecordTypes } from "./training.js";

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
export const referenceOptions = [
  { key: "all", name: "全部资料" },
  { key: "standings", name: "成绩榜单" },
  { key: "report", name: "赛事报道" },
  { key: "links", name: "平台链接" },
  { key: "review", name: "待核对" },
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
    progress: ["active", "saved", ...savedRecordTypes].includes(value("progress")) ? "saved" : "all",
    has_links: value("has_links") === "1",
    reference: validOption(referenceOptions, value("reference")),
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
  if (filters.has_links || filters.reference === "links") params.has_links = "1";
  if (filters.reference && !["all", "links"].includes(filters.reference)) params.reference = filters.reference;
  if (filters.page > 1) params.page = String(filters.page);
  return params;
}

export function matchesProgress(item, progress) {
  if (progress === "saved") return true;
  return progress === "active" ? item.status !== "reviewed" : item.status === progress;
}

const directContest = /^https:\/\/(?:(?:www\.)?codeforces\.com\/(?:gym|contest)|(?:qoj\.ac|(?:www\.)?luogu\.com\.cn)\/contest|ac\.nowcoder\.com\/acm\/contest)\/\d+\/?$/;

// Older submissions sometimes put these two fields in the organizer input.
// Require a complete pair, including the very same already-published contest.
export function publishedTeamLink(organizer, links) {
  const match = /^加入团队[：:]\s*(https:\/\/qoj\.ac\/group\/join\/[A-Za-z0-9._@-]+\/?)\s+比赛链接[：:]\s*(https:\/\/qoj\.ac\/contest\/[0-9]+\/?)$/
    .exec(String(organizer || "").trim());
  if (!match || !links.some(item => item.url === match[2]) || links.some(item => item.url === match[1])) return "";
  return match[1];
}

// A shared problem set can belong to two different events. Fold a row only
// when its event, exact station name, published actions and restrictions agree.
function sameContestKey(row) {
  if (!row.year || !row.event_date || !row.short_name?.trim() || !row.series || !row.stage
    || !row.safeLinks?.some(link => directContest.test(link.url))) return null;
  return JSON.stringify([
    row.year, row.event_date, row.event_date_text, row.series, row.stage, row.short_name.trim(), row.displayNote,
    row.official_url || "", row.teamLink ? "" : row.organizer || "",
    row.safeLinks.map(({ label, url }) => [label, url]),
  ]);
}

function sameTitle(a = "", b = "") {
  // A submitted full name can lose the final letter at a field limit.
  if (a === b) return true;
  if (!a || !b) return false;
  const [longer, shorter] = a.length > b.length ? [a, b] : [b, a];
  return shorter.length >= 40 && longer.slice(0, -1) === shorter;
}

export function collapseSameContest(rows, statusFor) {
  const visible = [];
  const first = new Map();
  for (const row of rows) {
    const key = sameContestKey(row);
    if (!key || !first.has(key)) {
      if (key) first.set(key, visible.length);
      visible.push(row);
      continue;
    }
    const index = first.get(key);
    const lead = visible[index];
    const keepLead = statusFor(lead) || (lead.teamLink && lead.teamLink !== row.teamLink);
    const keepRow = statusFor(row) || (row.teamLink && row.teamLink !== lead.teamLink);
    if (!sameTitle(lead.official_name, row.official_name) || (keepLead && keepRow)) visible.push(row);
    else if (keepRow) visible[index] = row;
  }
  return visible;
}

import { seriesOptions, stageOptions } from "./practiceFilters.js";

// Only original submission fields belong in an edit, never an editorial display hint.
export function contestDraft(row, defaults) {
  return {
    target_entry: row?.id || null,
    proposed_year: row?.year || defaults.year,
    proposed_series: row?.series || defaults.series,
    proposed_stage: row?.stage || defaults.stage,
    proposed_short_name: row?.short_name || "",
    proposed_official_name: row?.official_name || "",
    proposed_official_url: row?.official_url || "",
    proposed_event_date: row?.event_date || "",
    proposed_event_date_text: row?.event_date_text || "",
    proposed_organizer: row?.organizer || "",
    proposed_practice_links_text: row?.practice_links_text || "",
    reason: "",
  };
}

export function changeContestDate(draft, date) {
  // Keep a custom range or note. An exact copy of the old date can follow the edit.
  if (draft.proposed_event_date && draft.proposed_event_date_text === draft.proposed_event_date) {
    draft.proposed_event_date_text = date;
  }
  draft.proposed_event_date = date;
}

export function contestSubmission(draft) {
  return {
    ...draft,
    proposed_year: Number(draft.proposed_year),
    proposed_event_date: draft.proposed_event_date || null,
    reason: draft.reason.trim(),
  };
}

const fields = [
  ["year", "年份"],
  ["series", "赛事体系", seriesOptions],
  ["stage", "赛事类型", stageOptions],
  ["short_name", "简称"],
  ["official_name", "官方名称"],
  ["official_url", "官方链接"],
  ["event_date", "举办日期"],
  ["event_date_text", "日期说明"],
  ["organizer", "承办方或备注"],
  ["practice_links_text", "资料链接和备注"],
];

function display(value, options) {
  if (options) return options.find(option => option.key === value)?.name || value;
  return String(value ?? "").replace(/\r\n?/g, "\n");
}

export function contestReviewFields(item) {
  const current = item.status === "pending" ? item.current_entry : null;
  return fields.map(([key, label, options]) => {
    const source = key === "practice_links_text" ? key : "proposed_" + key;
    const before = display(current?.[key], options);
    const after = display(item[source], options);
    return { key, label, before, after, changed: Boolean(current) && before !== after };
  });
}

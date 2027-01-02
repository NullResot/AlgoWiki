export const seriesLabels = { icpc: "ICPC", ccpc: "CCPC", lanqiao: "蓝桥杯", tianti: "天梯赛" };
export const stageLabels = {
  general: "通用", regional: "区域赛", invitational: "邀请赛", provincial: "省赛", network: "网络赛",
  national: "国赛", popular: "普及赛", standard: "标准赛",
};
const stageKeys = {
  icpc: ["network", "regional", "provincial", "invitational"],
  ccpc: ["network", "regional", "provincial", "invitational"],
  lanqiao: ["national", "provincial"],
  tianti: ["popular", "standard"],
};

export function editorStages(series, current) {
  const choices = stageKeys[series] || [];
  return current && !choices.includes(current) ? [...choices, current] : choices;
}

export function noticeId(raw) {
  if (typeof raw !== "string" || !/^[1-9]\d*$/.test(raw)) return null;
  const value = Number(raw);
  return Number.isSafeInteger(value) ? value : null;
}

export function noticeSummary(item) {
  return [seriesLabels[item.series] || item.series, item.year, stageLabels[item.stage] || item.stage]
    .filter(Boolean).join(" · ");
}

export function filterNotices(rows, filters) {
  const terms = filters.query.normalize("NFKC").trim().toLowerCase().split(/\s+/u).filter(Boolean);
  return rows.filter(row => {
    if (filters.series && row.series !== filters.series) return false;
    if (filters.year && String(row.year) !== String(filters.year)) return false;
    if (filters.stage && row.stage !== filters.stage) return false;
    const label = (noticeSummary(row) + " " + row.title).normalize("NFKC").toLowerCase();
    return terms.every(term => label.includes(term));
  });
}

export const NOTICE_CONTENT_TEMPLATE = `比赛名称：XXXX年 [ICPC/CCPC] XX[省/市] [区域赛/邀请赛/省赛/邀请赛暨省赛]

比赛时间：XXXX 年 XX 月 XX 日

承办方学校：XXXX[大学/学院]

邀请函链接：推荐使用markdown语法：\`[比赛名称 邀请函](邀请函链接)\`

出题组：未说明可填\`无\`

是否有中文：[是/否]

是否有外榜：[是/否]，如果有的话可以附上外榜链接

比赛场地：[机房/体育馆/线上]

午饭：XXXX

热身赛与正式赛是否在同一天：[是/否]

周边推荐旅游场所：XXXX

其他特殊说明：`;

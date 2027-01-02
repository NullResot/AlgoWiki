export const reviewTargets = {
  comment: ["文章评论", "/review/comments"],
  ticket: ["工单", "/review/tickets"],
  moment: ["动态", "/review/moments"],
  moment_comment: ["动态评论", "/review/moment-comments"],
  pulse_topic_proposal: ["话题投稿"],
};

export const decisionLabels = {
  approve: "通过", reject: "驳回", manual: "人工复核", error: "审核出错", skipped: "跳过",
};

export function handlingLabel(record) {
  if (record.retry_state === "queued") return "等待重试";
  if (record.retry_state === "processing") return "处理中";
  if (record.status === "skipped") return "已跳过";
  if (record.status === "pending_review") return "转人工";
  if (record.status === "applied") {
    if (record.decision === "approve") return "已通过";
    if (record.decision === "reject") return "已驳回";
    return "已处理";
  }
  return "未生效";
}

export function moderationParams({ target, decision, handling, author }, page) {
  const params = { page, page_size: 20 };
  if (target) params.target_type = target;
  if (author) params.author = author.trim();
  if (decision) params.decision = decision;
  if (handling === "due") params.due = "1";
  else if (["queued", "processing"].includes(handling)) params.retry_state = handling;
  else if (handling) params.status = handling;
  return params;
}

export function changedSettings(before, after) {
  return Object.fromEntries(Object.entries(after).filter(([key, value]) =>
    JSON.stringify(value) !== JSON.stringify(before[key])));
}

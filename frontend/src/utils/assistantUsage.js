function average(elapsed, count) {
  if (!count || elapsed == null) return null;
  const ms = Math.round(elapsed / count);
  return ms < 1000 ? `${ms} 毫秒` : `${(ms / 1000).toFixed(2)} 秒`;
}

export function assistantUsage(stats, windowName) {
  if (!stats) return null;
  const read = (field) => stats[`${windowName}_${field}`];
  const requests = read("requests");
  const success = read("success");
  const direct = read("direct");
  const model = read("model_with_usage");
  return {
    requests,
    success,
    tokens: read("tokens"),
    rate: requests && success != null
      ? `${Number(((100 * success) / requests).toFixed(1))}%`
      : null,
    groups: direct == null ? [] : [
      { name: "站内直答", count: direct, latency: average(read("direct_ms"), direct) },
      { name: "模型回答", count: model, latency: average(read("model_with_usage_ms"), model) },
      { name: "资料不足", count: read("clarifications") },
      { name: "请求失败", count: read("failures") },
      { name: "来源未确认", count: read("unknown") },
    ],
  };
}

import { END, START, PREVIOUS_START, dayNumber, type PlatformData } from './model.ts'
import { problemKey } from './analysis.ts'

// Use the same elapsed time and the same set of handles in both years.
export function compareYears(current: PlatformData[], previous: PlatformData[]) {
  const asOf = Math.min(END - 1, ...current.map((d) => Math.floor(d.fetchedAt / 1000)))
  const matched = current.map((d) => previous.find((p) => p.platform === d.platform && p.handle === d.handle))
  if (
    !matched.every((p): p is PlatformData => !!p?.submissions && !!p.rounds) ||
    current.some((d) => !d.rounds || !d.submissions)
  )
    return null
  function collect(data: PlatformData[], start: number) {
    const cutoff = start + (asOf - START)
    const rows = data.flatMap((d) => d.submissions!).filter((s) => s.time >= start && s.time <= cutoff)
    const rounds = data.flatMap((d) => d.rounds!).filter((r) => r.time >= start && r.time <= cutoff)
    return [
      new Set(rows.filter((r) => r.verdict === 'AC').map(problemKey)).size,
      rows.length,
      new Set(rows.map((r) => dayNumber(r.time))).size,
      rounds.length,
    ]
  }
  const before = collect(matched, PREVIOUS_START)
  const now = collect(current, START)
  return ['通过题数', '提交次数', '活跃天数', '计分赛'].map((label, i) => ({
    label,
    before: before[i],
    now: now[i],
    delta: now[i] - before[i],
  }))
}

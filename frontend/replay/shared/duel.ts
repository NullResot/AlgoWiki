import { summarize } from './analysis.ts'
import { timedFinishes } from './memories.ts'
import { START, END, type PlatformData } from './model.ts'

type Side = 'player' | 'tourist' | 'tie'
export interface DuelRound {
  label: string
  player: number
  tourist: number
  unit: '题' | '天' | '场' | '%' | '名'
  winner: Side
}
export interface DuelResult {
  rounds: DuelRound[]
  asOf: number
  playerScore: number
  touristScore: number
  won: boolean
  omitted: boolean
}

function record(data: PlatformData[], asOf: number) {
  const stats = summarize(
    data.map((d) => ({
      ...d,
      submissions: d.submissions?.filter((item) => item.time <= asOf) ?? null,
      rounds: d.rounds?.filter((r) => r.time >= START && r.time <= asOf) ?? null,
    })),
  )
  const ranks = data
    .flatMap((d) => d.rounds ?? [])
    .filter((r) => r.time >= START && r.time <= asOf && r.rank > 0)
  const solvedInRound = new Map<string, number>()
  for (const { ac } of timedFinishes(stats.rows)) {
    const id = ac.platform + '/' + ac.contest
    solvedInRound.set(id, (solvedInRound.get(id) ?? 0) + 1)
  }
  const hasSubmissions = data.every((d) => d.submissions !== null)
  const hasHistory = data.every((d) => d.rounds !== null)
  // An absent timer is not the same thing as solving zero problems in a contest.
  const timed =
    hasSubmissions && stats.rows.every((r) => r.inContest != null && (!r.inContest || r.contestStart != null))
  return {
    solved: hasSubmissions ? stats.solved.length : null,
    active: hasSubmissions ? stats.active : null,
    streak: hasSubmissions ? stats.longest : null,
    accuracy:
      hasSubmissions && stats.attempted.length
        ? Math.round((1000 * stats.firstTry) / stats.attempted.length) / 10
        : null,
    contests: hasHistory ? stats.contests : null,
    top: timed ? Math.max(0, ...solvedInRound.values()) : null,
    rank: hasHistory && ranks.length ? Math.min(...ranks.map((r) => r.rank)) : null,
  }
}

export function compareToTourist(player: PlatformData[], opponent: PlatformData[]): DuelResult {
  const matched = player.map((p) =>
    opponent.find((d) => d.platform === p.platform && d.handle.toLowerCase() === 'tourist'),
  )
  if (!player.length || !matched.every((d): d is PlatformData => !!d))
    throw new Error('缺少对应平台的对手记录。')
  const asOf = Math.min(END - 1, ...[...player, ...matched].map((d) => Math.floor(d.fetchedAt / 1000)))
  const left = record(player, asOf)
  const right = record(matched, asOf)
  const rounds: DuelRound[] = []
  function add(label: string, field: keyof typeof left, unit: DuelRound['unit']) {
    const a = left[field],
      b = right[field]
    if (a == null || b == null) return
    const difference = field === 'rank' ? b - a : a - b
    rounds.push({
      label,
      player: a,
      tourist: b,
      unit,
      winner: difference > 0 ? 'player' : difference < 0 ? 'tourist' : 'tie',
    })
  }
  add('年度通过题数', 'solved', '题')
  add('活跃天数', 'active', '天')
  add('单场最多通过', 'top', '题')
  add('最长连续提交', 'streak', '天')
  add('计分赛场次', 'contests', '场')
  add('首投通过率', 'accuracy', '%')
  add('最佳计分赛名次', 'rank', '名')
  if (!rounds.length) throw new Error('没有可比的记录。')
  const playerScore = rounds.filter((r) => r.winner === 'player').length
  const touristScore = rounds.filter((r) => r.winner === 'tourist').length
  return {
    rounds,
    asOf,
    playerScore,
    touristScore,
    won: playerScore > touristScore,
    omitted: rounds.length < 7,
  }
}

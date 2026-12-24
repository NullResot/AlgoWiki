import {
  DAY,
  END,
  START,
  ZONE,
  dateOf,
  dayNumber,
  type PlatformData,
  type Submission,
  type Round,
} from './model.ts'

export const percentage = (value: number, total: number) =>
  total ? +((value / total) * 100).toFixed(1) + '%' : '—'
export const signed = (value: number) => (value > 0 ? '+' : '') + value
export const number = (n: number) => n.toLocaleString('en-US')

export function language(raw: string) {
  if (/C\+\+|G\+\+|Clang\+\+/i.test(raw)) return 'C++'
  if (/C#|CSharp/i.test(raw)) return 'C#'
  if (/^((GNU|Clang) )?C($|[\d (])/i.test(raw)) return 'C'
  if (/Python|PyPy|Cython/i.test(raw)) return 'Python'
  if (/JavaScript|Node[. ]?js/i.test(raw)) return 'JavaScript'
  return raw
    .replace(/\s*\(.*/, '')
    .replace(/\s+\d+(\..*)?$/, '')
    .trim()
}

export function category(s: Submission) {
  if (s.platform === 'cf') return s.tags ?? []
  const series = s.contest.match(/^(abc|agc|arc|ahc|awc|adt|atc|joi|typical90|dp)/i)
  return [series?.[1].toUpperCase() ?? '其他系列']
}

export const verdictNames: Record<string, string> = {
  AC: '通过',
  WA: '答案错误',
  CE: '编译错误',
  RE: '运行错误',
  TLE: '超时',
  MLE: '内存超限',
  OLE: '输出超限',
  PE: '格式错误',
  WJ: '评测中',
  SKIP: '跳过',
  PARTIAL: '部分通过',
  FAILED: '评测失败',
  IE: '系统错误',
  CHALLENGED: '被挑战',
}
export const tags: Record<string, string> = {
  greedy: '贪心',
  math: '数学',
  dp: '动态规划',
  implementation: '模拟与实现',
  'constructive algorithms': '构造',
  'binary search': '二分查找',
  'brute force': '暴力枚举',
  'data structures': '数据结构',
  sortings: '排序',
  'dfs and similar': '深度优先搜索',
  graphs: '图论',
  trees: '树',
  strings: '字符串',
  'number theory': '数论',
  combinatorics: '组合数学',
  bitmasks: '位运算',
  'two pointers': '双指针',
  dsu: '并查集',
  geometry: '计算几何',
  'shortest paths': '最短路',
  'divide and conquer': '分治',
  probabilities: '概率',
  interactive: '交互',
  games: '博弈',
  flows: '网络流',
  matrices: '矩阵',
  hashing: '哈希',
  'graph matchings': '图匹配',
  'ternary search': '三分查找',
  'string suffix structures': '字符串后缀结构',
  'meet-in-the-middle': '折半搜索',
  'expression parsing': '表达式解析',
  fft: '快速傅里叶变换',
  'chinese remainder theorem': '中国剩余定理',
  schedules: '调度',
  communication: '通信',
  '2-sat': '2-SAT',
  ABC: 'ABC 入门赛',
  ARC: 'ARC 常规赛',
  AGC: 'AGC 大赛',
  AHC: 'AHC 启发式赛',
  AWC: 'AWC 平日赛',
  TYPICAL90: '典型 90 题',
  DP: 'DP 专题',
}

export interface Problem {
  key: string
  info: Submission
  tries: number
  firstAC?: Submission
  acAttempt?: number
  last: Submission
  upsolved: boolean
  contestTried: boolean
}

export function problemKey(s: Submission) {
  // Some AtCoder tasks occur in several contest lists. The task ID itself is unique.
  return s.platform === 'at' ? 'at/' + s.problem : 'cf/' + s.contest + '/' + s.problem
}

export function frequency(values: string[]) {
  const counts = new Map<string, number>()
  for (const value of values) counts.set(value, (counts.get(value) ?? 0) + 1)
  return Array.from(counts, ([name, value]) => ({ name, value })).sort((a, b) => b.value - a.value)
}

function calendarRow(index: number) {
  return { index, solved: 0, submits: 0 }
}
export function summarize(data: PlatformData[]) {
  const rows = data
    .flatMap((d) => d.submissions ?? [])
    .filter((s) => s.time >= START && s.time < END)
    .sort((a, b) => a.time - b.time)
  const days = Array.from({ length: (END - START) / DAY }, (_, i) => calendarRow(i))
  const months = Array.from({ length: 12 }, (_, i) => calendarRow(i))
  const hours = Array<number>(24).fill(0)
  const weekdays = Array<number>(7).fill(0)
  const problems = new Map<string, Problem>()
  let accepted = 0
  for (const s of rows) {
    const key = problemKey(s)
    let p = problems.get(key)
    if (!p) {
      p = { key, info: s, tries: 0, last: s, upsolved: false, contestTried: false }
      problems.set(key, p)
    }
    p.tries++
    p.last = s
    if (s.inContest) p.contestTried = true
    const day = dayNumber(s.time)
    const date = dateOf(day)
    const month = date.getUTCMonth()
    days[day].submits++
    months[month].submits++
    hours[Math.floor(((s.time + ZONE) % DAY) / 3600)]++
    weekdays[date.getUTCDay()]++
    if (s.verdict === 'AC') {
      accepted++
      if (!p.firstAC) {
        p.firstAC = s
        p.acAttempt = p.tries
        p.upsolved = s.inContest === false && p.contestTried
        days[day].solved++
        months[month].solved++
      }
    }
  }
  const attempted = [...problems.values()]
  const solved = attempted.filter((p) => p.firstAC)
  const active = days.filter((d) => d.submits).length
  let streak = 0,
    longest = 0,
    streakEnd = 0
  for (const day of days) {
    streak = day.submits ? streak + 1 : 0
    if (streak > longest) {
      longest = streak
      streakEnd = day.index
    }
  }
  const submitting = data.some((d) => d.submissions !== null)
  const competing = data.some((d) => d.rounds !== null)
  const contests = data.reduce((n, d) => n + (d.rounds?.length ?? 0), 0)
  const busiestHour = hours.indexOf(Math.max(...hours))
  const weekday = '日一二三四五六'[weekdays.indexOf(Math.max(...weekdays))]
  const firstTry = solved.filter((p) => p.acAttempt === 1).length
  const inContest = solved.filter((p) => p.firstAC?.inContest).length
  const upsolved = solved.filter((p) => p.upsolved).length
  const topDay = days.reduce((a, b) => (b.solved > a.solved ? b : a))
  const topMonth = months.reduce((a, b) => (b.solved > a.solved ? b : a))
  const verdicts = frequency(rows.map((s) => s.verdict))
  const asOf = Math.min(END - 1, Math.floor(Math.min(...data.map((d) => d.fetchedAt)) / 1000))
  return {
    rows,
    attempted,
    solved,
    accepted,
    days,
    months,
    active,
    longest,
    streakEnd,
    submitting,
    competing,
    contests,
    weekday,
    busiestHour,
    firstTry,
    inContest,
    upsolved,
    topDay,
    topMonth,
    verdicts,
    asOf,
    passRate: percentage(accepted, rows.length),
  }
}

export type Stats = ReturnType<typeof summarize>
export function competition(rounds: Round[]) {
  if (!rounds.length) return null
  const from = rounds[0].before
  const to = rounds.at(-1)!.after
  const peak = Math.max(from, ...rounds.map((r) => r.after))
  const gains = rounds.filter((r) => r.after > r.before)
  const best = rounds.reduce((a, b) => (b.rank < a.rank ? b : a))
  const rise = gains.reduce<Round | null>(
    (a, b) => (!a || b.after - b.before > a.after - a.before ? b : a),
    null,
  )
  return { from, to, peak, gains: gains.length, best, rise }
}

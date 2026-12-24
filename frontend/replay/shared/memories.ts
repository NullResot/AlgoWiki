import { awardsFor, type Awards } from './awards.ts'
import {
  category,
  frequency,
  language,
  number,
  percentage,
  problemKey,
  signed,
  tags,
  verdictNames,
  type Problem,
  type Stats,
} from './analysis.ts'
import {
  contestLink,
  DAY,
  dayNumber,
  formatDate,
  names,
  problemLink,
  ZONE,
  type Platform,
  type PlatformData,
  type Round,
  type Submission,
} from './model.ts'

// Each group of four corresponds to one illustrated sheet, in reading order.
export const scenes = [
  'solved',
  'first',
  'one-shot',
  'attempts',
  'persistence',
  'hardest',
  'topics',
  'best-day',
  'streak',
  'night',
  'contests',
  'gain',
  'loss',
  'rank',
  'fastest',
  'longest',
  'debug',
  'upsolve',
  'last',
  'finale',
  'milestone',
  'submissions',
  'deadline',
  'best-round',
] as const
export type Scene = (typeof scenes)[number]
export type ListFilter = { label: string; matches: (p: Problem) => boolean }
export type Detail =
  'calendar' | 'competition' | 'difficulty' | 'review' | 'submissions' | 'timing' | 'list' | 'compare'
export type Fact = {
  awards?: Awards
  title: string
  value: string | number
  unit?: string
  prefix?: string
  caption?: string
  text?: string
  subject?: { title: string; url: string; platform: Platform }
  platform?: Platform
  round?: Round
  problem?: Problem
  progress?: number
  action?: string
  detail?: Detail
  filter?: ListFilter
  clock?: 'fast' | 'slow' | 'debug' | 'quickFix' | 'deadline'
}
export type Memory = { scene: Scene; label: string; facts: Fact[] }

export const pad = (n: number) => String(n).padStart(2, '0')
export function stopwatch(seconds: number) {
  return [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60].map(pad).join(':')
}
export const localClock = (time: number) => stopwatch((time + ZONE) % DAY)
export const dateLabel = (time: number) => formatDate(dayNumber(time))
export function problemTitle(s: Submission) {
  const code = s.platform === 'cf' ? s.contest + s.problem : s.contest.toUpperCase()
  return code + ' · ' + s.title
}
function problemItem(p: Problem, submission = p.firstAC ?? p.last) {
  return {
    problem: p,
    subject: { title: problemTitle(submission), url: problemLink(submission), platform: submission.platform },
  }
}
function eventItem(platform: Platform, id: string, title: string) {
  return { title, url: contestLink(platform, id), platform }
}
function bestOf<T>(items: T[], score: (item: T) => number): T | undefined {
  return items.reduce<T | undefined>((a, b) => (a == null || score(b) > score(a) ? b : a), undefined)
}

export interface Finish {
  ac: Submission
  first: Submission
  elapsed: number
  span: number
  tries: number
  remaining?: number
}
export const isPracticeName = (name: string) =>
  /\b(practice|training|warm[- ]?up|test (?:round|contest))\b|练习赛|練習/i.test(name)
export function timedFinishes(rows: Submission[]) {
  const finishes: Finish[] = []
  const tasks = new Map<string, { first: Submission; tries: number; done: boolean }>()
  // The input has already been sorted by submission time in summarize().
  for (const s of rows) {
    if (
      !s.inContest ||
      s.contestStart == null ||
      s.time < s.contestStart ||
      isPracticeName(s.contestName ?? '') ||
      (s.contestEnd != null && s.time >= s.contestEnd)
    )
      continue
    const key = s.platform + '/' + s.contest + '/' + s.problem
    let task = tasks.get(key)
    if (!task) {
      task = { first: s, tries: 0, done: false }
      tasks.set(key, task)
    }
    if (task.done) continue
    task.tries++
    if (s.verdict !== 'AC') continue
    task.done = true
    finishes.push({
      ac: s,
      first: task.first,
      elapsed: s.time - s.contestStart,
      span: s.time - task.first.time,
      tries: task.tries,
      remaining: s.contestEnd == null ? undefined : s.contestEnd - s.time,
    })
  }
  return finishes
}
export function timeRanking(finishes: Finish[], clock: NonNullable<Fact['clock']>) {
  switch (clock) {
    case 'deadline':
      return finishes.filter((f) => f.remaining != null).sort((a, b) => a.remaining! - b.remaining!)
    case 'quickFix':
      return finishes.filter((f) => f.tries > 1).sort((a, b) => a.span - b.span)
    case 'debug':
      return finishes.filter((f) => f.tries > 1).sort((a, b) => b.span - a.span)
    case 'fast':
      return finishes.toSorted((a, b) => a.elapsed - b.elapsed)
    case 'slow':
      return finishes.toSorted((a, b) => b.elapsed - a.elapsed)
  }
}
const contestKey = (s: Submission) => s.platform + '/' + s.contest
export function memories(s: Stats, data: PlatformData[], finishes = timedFinishes(s.rows)): Memory[] {
  const pages: Memory[] = []
  function add(scene: Scene, label: string, ...options: (Fact | undefined)[]) {
    const facts = options.filter((x): x is Fact => !!x)
    if (facts.length) pages.push({ scene, label, facts })
  }
  const tasks = s.solved.toSorted((a, b) => a.firstAC!.time - b.firstAC!.time)
  const total = tasks.length
  const rounds = data.flatMap((d) => (d.rounds ?? []).map((round) => ({ platform: d.platform, round })))
  const hasData = s.rows.length > 0 || rounds.length > 0
  const asOf = formatDate(dayNumber(s.asOf))
  if (s.submitting)
    add('solved', '年度通过', {
      title: total ? '2026 年，你一共通过了' : '2026 年，已通过',
      value: total,
      unit: '道题',
      text: total
        ? '截至 ' + asOf + '，每道题只计一次。'
        : s.rows.length
          ? '还有 ' + s.attempted.length + ' 道尝试过的题，等着你回来。'
          : '截至 ' + asOf + '，没有查到今年的公开提交。',
      detail: s.rows.length ? 'list' : undefined,
      action: total ? '查看通过的题目' : '查看尝试过的题目',
      filter: total ? { label: '年内已通过', matches: (p) => !!p.firstAC } : undefined,
    })
  if (!hasData && !pages.length)
    add('solved', '记录状态', {
      title: '暂时没有可展示的比赛',
      value: 0,
      unit: '场',
      text: '没有计分赛记录，提交记录暂时不可用。',
    })
  if (total) {
    const first = tasks[0],
      t = first.firstAC!.time
    add('first', '第一道题', {
      title: '今年的第一次通过',
      value: localClock(t),
      caption: dateLabel(t),
      ...problemItem(first),
      text:
        first.acAttempt === 1
          ? '这道题，你第一次提交就通过了。'
          : '第 ' + first.acAttempt + ' 次提交，这道题终于通过了。',
      detail: 'submissions',
      action: '回看这道题',
    })
    add('one-shot', '一次就过', {
      title: '第一次提交就通过的题目',
      value: s.firstTry,
      unit: '道',
      text:
        '今年尝试的 ' +
        number(s.attempted.length) +
        ' 道题中，' +
        percentage(s.firstTry, s.attempted.length) +
        ' 一次就过。',
      progress: s.firstTry / s.attempted.length,
      detail: s.firstTry ? 'list' : 'review',
      action: s.firstTry ? '查看一次通过的题' : '查看提交结果',
      filter: { label: '一次通过', matches: (p) => p.acAttempt === 1 },
    })
  }
  const attempts = bestOf(s.attempted, (p) => p.tries)
  if (attempts && attempts.tries > 1) {
    const n = attempts.tries
    const tied = s.attempted.filter((p) => p.tries === n)
    add(
      'attempts',
      '尝试最多',
      ...tied.map((p): Fact => ({
        title: tied.length > 1 ? '提交次数并列最多的题' : '这道题，你提交的次数最多',
        value: n,
        unit: '次',
        ...problemItem(p),
        text: p.firstAC
          ? '第 ' +
            p.acAttempt +
            ' 次提交通过' +
            (p.acAttempt! < n ? '，后来又提交了 ' + (n - p.acAttempt!) + ' 次。' : '。')
          : '最后一次提交在 ' +
            dateLabel(p.last.time) +
            '，结果为' +
            (verdictNames[p.last.verdict] ?? p.last.verdict) +
            '。',
        detail: 'submissions',
        action: '逐次查看提交',
      })),
    )
  }
  const hardWon = bestOf(tasks, (p) => p.acAttempt!)
  if (hardWon && hardWon.acAttempt! > 1 && hardWon !== attempts) {
    add('persistence', '最多次才通过', {
      title: '从第一次尝试，到终于通过',
      prefix: '第',
      value: hardWon.acAttempt!,
      unit: '次',
      ...problemItem(hardWon),
      text:
        dateLabel(hardWon.firstAC!.time) +
        '，前 ' +
        (hardWon.acAttempt! - 1) +
        ' 次没有通过。这一次，你做到了。',
      detail: 'submissions',
      action: '回看这几次尝试',
    })
  }
  add(
    'hardest',
    '最高难度',
    ...data.map(({ platform }) => {
      const p = bestOf(
        tasks.filter((t) => t.info.platform === platform && t.info.difficulty != null),
        (t) => t.info.difficulty!,
      )
      if (!p) return
      return {
        platform,
        title: platform === 'cf' ? '你通过的最高难度题' : '你通过的最高估算难度题',
        value: p.info.difficulty!,
        ...problemItem(p),
        text: dateLabel(p.firstAC!.time) + '，你用 ' + language(p.firstAC!.lang) + ' 通过了这道题。',
        detail: 'difficulty' as const,
        action: '查看难度分布',
      }
    }),
  )
  add(
    'topics',
    '最常遇到的题型',
    ...data.map(({ platform }) => {
      const popular = frequency(
        tasks.filter((t) => t.info.platform === platform).flatMap((p) => category(p.firstAC ?? p.info)),
      )[0]
      if (!popular) return
      return {
        platform,
        title: platform === 'cf' ? '最常遇到的算法标签' : '通过题目最多的系列',
        value: tags[popular.name] ?? popular.name,
        text:
          platform === 'cf'
            ? '你通过的题目中，有 ' + popular.value + ' 道带有这个标签。'
            : '这个系列里，你一共通过了 ' + popular.value + ' 道题。',
        detail: 'list' as const,
        action: '查看这些题目',
        filter: {
          label: tags[popular.name] ?? popular.name,
          matches: (p: Problem) =>
            !!p.firstAC &&
            p.info.platform === platform &&
            category(p.firstAC ?? p.info).includes(popular.name),
        },
      }
    }),
  )
  if (s.rows.length) {
    if (total) {
      const day = s.topDay
      const today = tasks.filter((p) => dayNumber(p.firstAC!.time) === day.index)
      add('best-day', '单日纪录', {
        title: '这一天，你通过的题最多',
        caption: formatDate(day.index),
        value: day.solved,
        unit: '道题',
        text:
          today.length > 1
            ? '第一题在 ' +
              localClock(today[0].firstAC!.time) +
              ' 通过，最后一题在 ' +
              localClock(today.at(-1)!.firstAC!.time) +
              ' 通过。'
            : '当天提交了 ' + day.submits + ' 次。',
        detail: 'list',
        action: '回看这一天',
        filter: {
          label: formatDate(day.index) + ' 通过的题',
          matches: (p) => !!p.firstAC && dayNumber(p.firstAC.time) === day.index,
        },
      })
    }
    add('streak', '连续提交', {
      title: '坚持最久的一段日子',
      value: s.longest,
      unit: '天',
      prefix: '连续',
      caption:
        formatDate(s.streakEnd - s.longest + 1) + (s.longest > 1 ? ' 至 ' + formatDate(s.streakEnd) : ''),
      text: '这一年，你在 ' + number(s.active) + ' 个不同的日子里提交过代码。',
      detail: 'calendar',
      action: '查看训练日历',
    })

    const nearMidnight = bestOf(s.rows, (row) => -Math.abs(((row.time + ZONE + DAY / 2) % DAY) - DAY / 2))!
    const p = s.attempted.find((item) => item.key === problemKey(nearMidnight))!
    const distance = Math.abs(((nearMidnight.time + ZONE + DAY / 2) % DAY) - DAY / 2)
    if (distance < 7200)
      add('night', '离零点最近', {
        title: '离午夜最近的一次提交',
        value: localClock(nearMidnight.time),
        caption: dateLabel(nearMidnight.time),
        ...problemItem(p, nearMidnight),
        text:
          '离零点只差 ' +
          stopwatch(distance) +
          '。这次提交' +
          (nearMidnight.verdict === 'AC'
            ? '通过了。'
            : '的结果是' + (verdictNames[nearMidnight.verdict] ?? nearMidnight.verdict) + '。'),
        detail: 'submissions',
        action: '查看提交记录',
      })
    else
      add('night', '常用时段', {
        title: '你最常提交代码的时段',
        value: pad(s.busiestHour) + ':00',
        text:
          '北京时间 ' +
          s.busiestHour +
          ' 点到 ' +
          (s.busiestHour + 1) +
          ' 点，你一共提交了 ' +
          s.rows.filter((r) => Math.floor(((r.time + ZONE) % DAY) / 3600) === s.busiestHour).length +
          ' 次。',
        detail: 'calendar',
        action: '查看训练日历',
      })
  }
  if (rounds.length) {
    const first = bestOf(rounds, (r) => -r.round.time)!
    add('contests', '年度参赛', {
      title: '今年，你参加了',
      value: rounds.length,
      unit: '场计分赛',
      text: dateLabel(first.round.time) + '，这是你今年的第一场计分赛。',
      subject: eventItem(first.platform, first.round.id, first.round.name),
      detail: 'competition',
      action: '查看积分曲线',
    })
    for (const metric of ['gain', 'loss', 'rank'] as const) {
      const name = { gain: '单场涨分最多', loss: '单场掉分最多', rank: '最佳名次' }[metric]
      add(
        metric,
        name,
        ...data.map(({ platform, rounds: events }): Fact | undefined => {
          const eligible = (events ?? []).filter((r) =>
            metric === 'gain' ? r.after > r.before : metric === 'loss' ? r.after < r.before : r.rank > 0,
          )
          const r = bestOf(eligible, (r) =>
            metric === 'rank' ? -r.rank : (metric === 'gain' ? 1 : -1) * (r.after - r.before),
          )
          if (!r) return
          const ranking = metric === 'rank'
          return {
            platform,
            title: ranking
              ? '今年的最佳名次'
              : metric === 'gain'
                ? '涨分最多的那场比赛'
                : '掉分最多的那场比赛',
            value: ranking ? r.rank : signed(r.after - r.before),
            prefix: ranking ? '第' : undefined,
            unit: ranking ? '名' : '分',
            caption: dateLabel(r.time),
            round: r,
            subject: eventItem(platform, r.id, r.name),
            text:
              (ranking ? '' : '第 ' + number(r.rank) + ' 名　·　') +
              '积分从 ' +
              r.before +
              ' 变为 ' +
              r.after +
              '。',
            detail: 'competition',
            action: '回看这场比赛',
          }
        }),
      )
    }
  }
  const groups = new Map<string, Finish[]>()
  for (const f of finishes) {
    const key = contestKey(f.ac)
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key)!.push(f)
  }
  const top = bestOf([...groups.values()], (f) => f.length)
  if (top) {
    const s0 = top[0].ac
    const title = s0.contestName ?? names[s0.platform] + ' ' + s0.contest
    const keys = new Set(top.map((f) => problemKey(f.ac)))
    add('best-round', '单场通过最多', {
      title: '这一场，你通过的题最多',
      value: top.length,
      unit: '道题',
      subject: eventItem(s0.platform, s0.contest, title),
      text: dateLabel(s0.time) + '，开赛 ' + stopwatch(top[0].elapsed) + ' 后，你拿下了第一题。',
      detail: 'list',
      action: '查看这场通过的题',
      filter: { label: '本场通过', matches: (p) => keys.has(p.key) },
    })
  }
  for (const [scene, label, title, clock] of [
    ['fastest', '赛中最快通过', '从开赛到通过，最快的一题', 'fast'],
    ['longest', '赛中最晚通过', '从开赛到通过，用时最长的一题', 'slow'],
    ['debug', '首投到通过', '赛中首次提交到通过，间隔最久', 'debug'],
    ['deadline', '最接近终场', '这道题通过时，离终场还剩', 'deadline'],
  ] as const) {
    const f = timeRanking(finishes, clock)[0]
    if (!f || (clock === 'slow' && finishes.length === 1)) continue
    const ac = f.ac,
      p = s.attempted.find((t) => t.key === problemKey(ac))!
    const seconds = clock === 'debug' ? f.span : clock === 'deadline' ? f.remaining! : f.elapsed
    const titleOfContest =
      ac.contestName ??
      data.find((d) => d.platform === ac.platform)?.rounds?.find((r) => r.id === ac.contest)?.name ??
      names[ac.platform] + ' ' + ac.contest
    add(scene, label, {
      title,
      value: stopwatch(seconds),
      caption: dateLabel(ac.time),
      ...problemItem(p, ac),
      clock,
      text: titleOfContest + '　·　第 ' + f.tries + ' 次提交通过',
      progress: ac.contestEnd != null ? f.elapsed / (f.elapsed + f.remaining!) : undefined,
      detail: 'timing',
      action: '查看赛时记录',
    })
  }
  const upsolved = tasks.filter((p) => p.upsolved)
  if (upsolved.length) {
    const last = bestOf(upsolved, (p) => p.firstAC!.time - p.info.time)!
    add('upsolve', '赛后补题', {
      title: '赛场上没过，后来你补上了',
      value: upsolved.length,
      unit: '道题',
      ...problemItem(last),
      text: '这道题在 ' + dateLabel(last.firstAC!.time) + ' 通过，是其中从首次提交到通过间隔最久的一道。',
      detail: 'list',
      action: '查看补过的题',
      filter: { label: '赛后补题', matches: (p) => p.upsolved },
    })
  }
  const milestone = [5000, 2000, 1000, 500, 300, 200, 100, 50, 20, 10].find((n) => n < total)
  if (milestone) {
    const p = tasks[milestone - 1]
    add('milestone', '解题里程碑', {
      title: '还记得这道题吗？',
      prefix: '第',
      value: milestone,
      unit: '题',
      ...problemItem(p),
      text:
        dateLabel(p.firstAC!.time) +
        ' ' +
        localClock(p.firstAC!.time) +
        '，它让你今年的通过题数达到 ' +
        number(milestone) +
        '。',
      detail: 'submissions',
      action: '重温这次通过',
    })
  }
  if (total > 1) {
    const p = tasks.at(-1)!
    add('last', '最近通过', {
      title: '截至这次回顾，最后通过的一道题',
      value: localClock(p.firstAC!.time),
      caption: dateLabel(p.firstAC!.time),
      ...problemItem(p),
      text: '你用 ' + language(p.firstAC!.lang) + ' 提交，第 ' + p.acAttempt + ' 次尝试通过。',
      detail: 'submissions',
      action: '回看这道题',
    })
  }
  if (s.rows.length)
    add('submissions', '提交记录', {
      title: '2026 年，你一共提交了',
      value: s.rows.length,
      unit: '次',
      text: '其中 ' + number(s.accepted) + ' 次通过评测，提交通过率为 ' + s.passRate + '。',
      detail: 'review',
      action: '查看提交结果',
    })
  const awards = awardsFor(s, data, finishes)
  add('finale', '年度称号', {
    title: '你的年度称号',
    value: awards.primary.name,
    text: awards.primary.reason,
    awards,
  })
  return pages
}

import assert from 'node:assert/strict'
import { test } from 'node:test'
import { readFileSync } from 'node:fs'
import {
  START,
  END,
  DAY,
  problemLink,
  dayNumber,
  validID,
  type PlatformData,
  type Submission,
} from '../shared/model.ts'
import { competition, language, percentage, summarize } from '../shared/analysis.ts'

const sub = (offset: number, overrides: Partial<Submission> = {}): Submission => ({
  time: START + offset,
  platform: 'cf',
  contest: '123',
  problem: 'A',
  title: 'Test',
  lang: 'C++20',
  verdict: 'AC',
  ...overrides,
})
const source = (
  submissions: Submission[] | null,
  platform: PlatformData['platform'] = 'cf',
): PlatformData => ({
  platform,
  handle: 'sample',
  submissions,
  rounds: [],
  warnings: [],
  fetchedAt: END * 1000,
})

test('按北京时间截取 2026 年，前闭后开', () => {
  assert.equal(START, Date.parse('2025-12-31T16:00:00Z') / 1000)
  assert.equal(END, Date.parse('2026-12-31T16:00:00Z') / 1000)
  const s = summarize([source([sub(-1), sub(0), sub(END - START - 1), sub(END - START)])])
  assert.equal(s.rows.length, 2)
  assert.equal(s.days.length, 365)
  assert.equal(s.days[0].solved, 1)
  assert.equal(s.days[364].submits, 1)
  assert.equal(s.months[11].solved, 0)
  assert.equal(dayNumber(s.asOf), 364)
})

test('重复通过只计一道题，提交通过率仍使用全部提交', () => {
  const s = summarize([
    source([
      sub(3 * DAY),
      sub(0, { verdict: 'WA', inContest: true }),
      sub(DAY, { inContest: false }),
      sub(4 * DAY, { problem: 'B', verdict: 'TLE' }),
      sub(4 * DAY + 30, { contest: '124' }),
    ]),
  ])
  assert.equal(s.attempted.length, 3)
  assert.equal(s.solved.length, 2)
  assert.equal(s.days[1].solved, 1)
  assert.equal(s.days[3].solved, 0)
  assert.equal(s.accepted, 3)
  assert.equal(s.passRate, '60%')
  assert.equal(s.firstTry, 1)
  assert.equal(s.upsolved, 1)
  assert.equal(s.longest, 2)
  assert.equal(s.streakEnd, 1)
  assert.equal(s.attempted[0].acAttempt, 2)
  assert.equal(s.attempted[0].tries, 3)
})

test('跨站分别计题，活跃日合并。AtCoder 共享题号只计一次', () => {
  const s = summarize([
    source([sub(10), sub(30, { contest: '124' })]),
    source(
      [
        sub(15, { platform: 'at' }),
        sub(2 * DAY, { platform: 'at', contest: '124' }),
        sub(DAY, { platform: 'at', problem: 'B' }),
      ],
      'at',
    ),
  ])
  assert.equal(s.solved.length, 4)
  assert.equal(s.active, 3)
  assert.equal(s.longest, 3)
  assert.equal(
    s.months.reduce((n, m) => n + m.solved, 0),
    4,
  )
  assert.equal(
    s.days.reduce((n, d) => n + d.submits, 0),
    5,
  )
})

test('无记录与接口缺失不同。分母为零时不报错', () => {
  const empty = summarize([source([])])
  assert.equal(empty.longest, 0)
  assert.equal(empty.submitting, true)
  assert.equal(empty.passRate, '—')
  assert.equal(percentage(1, 3), '33.3%')
  const missing = summarize([{ ...source(null), rounds: null }])
  assert.equal(missing.submitting, false)
  assert.equal(missing.competing, false)
  assert.equal(competition([]), null)
})

test('全年掉分时保留年初最高分和最高名次，最大涨分留空', () => {
  const rounds = [
    { id: '1', name: 'First', time: START, rank: 400, before: 1800, after: 1700 },
    { id: '2', name: 'Second', time: START + DAY, rank: 204, before: 1700, after: 1690 },
  ]
  const c = competition(rounds)!
  assert.equal(c.peak, 1800)
  assert.equal(c.best, rounds[1])
  assert.equal(c.to - c.from, -110)
  assert.equal(c.rise, null)
})

test('按语言归并不同编译器，保留 C 和 C++ 的差异', () => {
  assert.equal(language('C++20 (GCC 13-64)'), 'C++')
  assert.equal(language('GNU C11'), 'C')
  assert.equal(language('PyPy 3-64'), 'Python')
  assert.equal(language('Python (CPython 3.11.4)'), 'Python')
  assert.equal(language('JavaScript (Node.js)'), 'JavaScript')
})
test('ID 格式校验和原题链接', () => {
  assert.ok(validID('cf', 'Ab.c-d_e'))
  assert.ok(!validID('at', 'user/test'))
  assert.ok(!validID('cf', 'bob&count=5'))
  assert.match(problemLink(sub(0)), /contest\/123\/problem\/A$/)
  assert.match(problemLink(sub(0, { contest: '100005' })), /gym\/100005\/problem\/A$/)
  assert.match(
    problemLink(sub(0, { platform: 'at', contest: 'abc200', problem: 'abc200_a' })),
    /contests\/abc200\/tasks\/abc200_a$/,
  )
})

test('示例报告的题目、月份、提交、计分赛各项总数自洽', () => {
  const data = JSON.parse(
    readFileSync(new URL('../../public/replay/example.json', import.meta.url), 'utf8'),
  ) as PlatformData[]
  const s = summarize(data)
  const rows = data.flatMap((d) => d.submissions!)
  const keys = new Set(
    rows
      .filter((r) => r.verdict === 'AC')
      .map((r) => (r.platform === 'cf' ? r.contest + '/' + r.problem : r.problem)),
  )
  assert.equal(keys.size, s.solved.length)
  assert.equal(
    s.solved.length,
    s.months.reduce((n, m) => n + m.solved, 0),
  )
  assert.equal(
    s.solved.length,
    s.days.reduce((n, m) => n + m.solved, 0),
  )
  assert.equal(s.contests, data.flatMap((d) => d.rounds!).length)
  assert.equal(
    s.verdicts.reduce((n, v) => n + v.value, 0),
    rows.length,
  )
})

test('只对照相同账号去年同期的数据，截点之后不计入', async () => {
  const { compareYears } = await import('../shared/compare.ts')
  const { PREVIOUS_START } = await import('../shared/model.ts')
  const current = {
    ...source([sub(0), sub(DAY), sub(DAY + 1, { problem: 'B' })]),
    fetchedAt: (START + DAY) * 1000,
  }
  const past = source([
    sub(0, { time: PREVIOUS_START + DAY }),
    sub(0, { time: PREVIOUS_START + DAY + 1, problem: 'B' }),
  ])
  const compared = compareYears([current], [past])!
  assert.deepEqual(
    compared.map((c) => c.delta),
    [0, 1, 1, 0],
  )
  assert.equal(compareYears([current], [{ ...past, handle: 'other' }]), null)
  assert.equal(compareYears([current], [source(null)]), null)
})

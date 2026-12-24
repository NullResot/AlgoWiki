import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { START, type Submission, type PlatformData } from '../shared/model.ts'
import { summarize } from '../shared/analysis.ts'
import { memories, scenes, stopwatch, timedFinishes, timeRanking } from '../shared/memories.ts'

const entry = (
  time: number,
  problem: string,
  verdict = 'AC',
  props: Partial<Submission> = {},
): Submission => ({
  platform: 'cf',
  problem,
  verdict,
  time: START + time,
  contest: '123',
  title: 'test',
  lang: 'C++',
  inContest: true,
  contestStart: START,
  contestEnd: START + 3600,
  ...props,
})
const statsOf = (submissions: Submission[] | null): PlatformData => ({
  platform: 'cf',
  handle: 'sample',
  submissions,
  rounds: [],
  fetchedAt: (START + 4000) * 1000,
  warnings: [],
})

test('赛时记录使用每题首次通过，分别计算开赛时间、重试间隔和剩余时间', () => {
  const f = timedFinishes([
    entry(0, 'A', 'WA'),
    entry(24, 'A'),
    entry(25, 'B', 'TLE'),
    entry(27, 'B'),
    entry(3599, 'D'),
    entry(3599, 'A'),
  ])
  assert.equal(f.length, 3)
  assert.equal(timeRanking(f, 'fast')[0].elapsed, 24)
  assert.equal(timeRanking(f, 'slow')[0].ac.problem, 'D')
  assert.equal(timeRanking(f, 'debug')[0].span, 24)
  assert.equal(timeRanking(f, 'quickFix')[0].span, 2)
  assert.equal(timeRanking(f, 'deadline')[0].remaining, 1)
  assert.equal(stopwatch(7385), '02:03:05')
})

test('排除虚拟、练习、越界、缺失开赛时间的提交，不将它们从年度解题中删除', () => {
  const rows = [
    entry(1, 'A', 'AC', { inContest: false }),
    entry(2, 'B', 'AC', { contestName: 'Kotlin Heroes: Practice 15' }),
    entry(3600, 'C'),
    entry(10, 'D', 'AC', { contestStart: undefined }),
    entry(11, 'E', 'AC', { contestStart: START + 20 }),
    entry(12, 'F', 'AC', { contestEnd: undefined }),
  ]
  const s = summarize([statsOf(rows)])
  assert.equal(s.solved.length, 6)
  const f = timedFinishes(s.rows)
  assert.equal(f.length, 1)
  assert.equal(f[0].ac.problem, 'F')
  assert.equal(timeRanking(f, 'deadline').length, 0)
})

test('两个平台的同名题各自计时，同秒首次通过不丢失', () => {
  const outcomes = timedFinishes([
    entry(0, 'A'),
    entry(0, 'A', 'AC', { platform: 'at' }),
    entry(1, 'A', 'AC', { contest: '2' }),
  ])
  assert.equal(outcomes.length, 3)
  assert.equal(outcomes[0].elapsed, 0)
})

test('保留并列提交次数，区分重复通过与首次做对', () => {
  const data = [statsOf([entry(1, 'A'), entry(2, 'A'), entry(3, 'B', 'WA'), entry(4, 'B', 'WA')])]
  const values = memories(summarize(data), data)
  const ties = values.find((x) => x.scene === 'attempts')!.facts
  assert.equal(ties.length, 2)
  assert.equal(ties[0].problem!.acAttempt, 1)
  assert.equal(ties[1].problem!.firstAC, undefined)
  assert.equal(values.find((x) => x.scene === 'one-shot')!.facts[0].value, 1)
})

test('涨分、掉分和排名对应正确的场次，未涨分时省略涨分页', () => {
  const data = [statsOf(null)]
  data[0].rounds = [
    { id: 'a', name: 'A', time: START, rank: 20, before: 1000, after: 900 },
    { id: 'b', name: 'B', time: START + 1, rank: 200, before: 900, after: 880 },
  ]
  const pages = () => memories(summarize(data), data)
  assert.ok(!pages().some((x) => x.scene === 'gain'))
  assert.equal(pages().find((x) => x.scene === 'loss')?.facts[0].round?.id, 'a')
  data[0].rounds.push({ id: 'c', name: 'C', time: START + 2, rank: 8, before: 880, after: 1110 })
  assert.equal(pages().find((x) => x.scene === 'gain')!.facts[0].value, '+230')
  assert.equal(pages().find((x) => x.scene === 'rank')!.facts[0].round!.id, 'c')
})

test('里程碑按通过先后排序，非按首次尝试排序', () => {
  const data = [
    statsOf([
      entry(1, 'A', 'WA'),
      ...Array.from({ length: 10 }, (_, i) => entry(i + 2, 'B' + i)),
      entry(12, 'A'),
    ]),
  ]
  const pages = memories(summarize(data), data)
  assert.equal(pages.find((p) => p.scene === 'first')?.facts[0].problem?.info.problem, 'B0')
  assert.equal(pages.find((p) => p.scene === 'milestone')?.facts[0].problem?.info.problem, 'B9')
  assert.equal(pages.find((p) => p.scene === 'last')?.facts[0].problem?.info.problem, 'A')
})

test('空账号、未通过与仅训练账号不生成虚构赛时和积分记录', () => {
  for (const rows of [[], [entry(3, 'A', 'WA')], [entry(5, 'A', 'AC', { inContest: false })]]) {
    const data = [statsOf(rows)]
    const pages = memories(summarize(data), data)
    assert.ok(pages.length >= 1)
    assert.ok(
      !pages.some((p) =>
        ['longest', 'fastest', 'contests', 'rank', 'gain', 'loss', 'debug', 'deadline'].includes(p.scene),
      ),
    )
  }
})

test('完整示例中场景互不重复，所有页面都有可展示的数据和独立背景', () => {
  const data = JSON.parse(
    readFileSync(new URL('../../public/replay/example.json', import.meta.url), 'utf8'),
  ) as PlatformData[]
  const pages = memories(summarize(data), data)
  assert.equal(pages.length, new Set(pages.map((p) => p.scene)).size)
  for (const page of pages) {
    assert.ok(page.facts.length > 0)
    const sheet = Math.floor(scenes.indexOf(page.scene) / 4) + 1
    const bytes = readFileSync(new URL('../../public/replay/scenes/' + sheet + '.webp', import.meta.url))
    assert.equal(bytes.toString('ascii', 8, 12), 'WEBP')
  }
})

test('同一 AtCoder 题目跨场次复用时，赛时纪录引用对应场次的题名和原题链接', () => {
  const first = entry(1, 'abc440_a', 'AC', {
    platform: 'at',
    contest: 'abc440',
    title: 'A. Octave',
    contestStart: START - 70,
  })
  const other = entry(200, 'abc440_a', 'AC', {
    platform: 'at',
    contest: 'adt_easy_20261123_2',
    title: 'B. Octave',
    contestStart: START + 198,
  })
  const data = [{ ...statsOf([first, other]), platform: 'at' as const }]
  const stats = summarize(data)
  assert.equal(stats.solved.length, 1)
  const pages = memories(stats, data)
  const fastest = pages.find((p) => p.scene === 'fastest')!.facts[0]
  const last = pages.find((p) => p.scene === 'longest')!.facts[0]
  assert.equal(fastest.subject?.title, 'ADT_EASY_20261123_2 · B. Octave')
  assert.equal(last.subject?.title, 'ABC440 · A. Octave')
  assert.equal(last.value, '00:01:11')
  assert.equal(last.subject?.url, 'https://atcoder.jp/contests/abc440/tasks/abc440_a')
})

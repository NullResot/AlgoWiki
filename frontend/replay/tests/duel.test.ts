import { test } from 'node:test'
import assert from 'node:assert/strict'
import { compareToTourist } from '../shared/duel.ts'
import { DAY, START, type PlatformData } from '../shared/model.ts'

const account = (
  handle: string,
  n: number,
  rank: number,
  platform: PlatformData['platform'] = 'cf',
): PlatformData => ({
  platform,
  handle,
  fetchedAt: (START + 14 * DAY) * 1000,
  warnings: [],
  submissions: Array.from({ length: n }, (_, i) => ({
    platform,
    time: START + 60 + i * DAY,
    contest: '7',
    problem: String(i),
    title: 'task',
    lang: 'C++',
    verdict: 'AC',
    inContest: true,
    contestStart: START,
    contestEnd: START + DAY * 31,
  })),
  rounds: [{ id: '7', name: 'Round', rank, time: START + 86, before: 1000, after: 1100 }],
})

test('七项对决中，更多过题、更长连刷和更靠前的名次胜出', () => {
  const result = compareToTourist([account('me', 6, 1)], [account('tourist', 3, 50)])
  assert.equal(result.rounds.length, 7)
  assert.equal(result.playerScore, 5)
  assert.equal(result.touristScore, 0)
  assert.equal(result.won, true)
  assert.equal(result.rounds.find((r) => r.unit === '名')?.winner, 'player')
})
test('输掉挑战时展示落败结果，平分由守擂方获胜', () => {
  const t = account('tourist', 6, 1)
  const lose = compareToTourist([account('me', 3, 50)], [t])
  assert.equal(lose.won, false)
  assert.equal(lose.touristScore, 5)
  const tie = compareToTourist([t], [t])
  assert.equal(tie.won, false)
  assert.equal(tie.playerScore, 0)
  assert.equal(tie.touristScore, 0)
})
test('只取对应平台，按相同截止时刻计算，跨年与较晚的记录都排除', () => {
  const me = account('me', 9, 20)
  const rival = account('tourist', 3, 20)
  rival.fetchedAt = (START + 3 * DAY) * 1000
  const result = compareToTourist([me], [account('tourist', 11, 1, 'at'), rival])
  assert.equal(result.rounds[0].player, 3)
  assert.equal(result.rounds[0].tourist, 3)
  assert.equal(result.asOf, START + 3 * DAY)
  assert.throws(() => compareToTourist([me], [account('tourist', 3, 20, 'at')]))
})
test('缺失数据的指标不计分，无计分赛不虚构排名', () => {
  const me = account('me', 1, 7),
    rival = account('tourist', 2, 1)
  me.rounds = null
  assert.equal(compareToTourist([me], [rival]).rounds.length, 5)
  me.rounds = []
  const result = compareToTourist([me], [rival])
  assert.equal(result.rounds.length, 6)
  assert.equal(result.omitted, true)
  assert.equal(result.rounds.find((r) => r.unit === '场')?.player, 0)
  me.submissions = null
  me.rounds = null
  assert.throws(() => compareToTourist([me], [rival]))
})
test('同个比赛中重复通过只算一题，首投按尝试的题目计', () => {
  const me = account('me', 2, 1)
  me.submissions!.push(
    { ...me.submissions![0], time: START + 90 },
    { ...me.submissions![0], problem: 'new', verdict: 'WA' },
  )
  const result = compareToTourist([me], [account('tourist', 2, 1)])
  assert.equal(result.rounds[2].player, 2)
  assert.equal(result.rounds.find((r) => r.unit === '%')?.player, 66.7)
})

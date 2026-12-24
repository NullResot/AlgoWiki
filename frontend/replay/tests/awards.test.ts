import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { START, DAY, type PlatformData, type Submission } from '../shared/model.ts'
import { summarize } from '../shared/analysis.ts'
import { memories } from '../shared/memories.ts'
import { shareLink } from '../shared/share.ts'

const sub = (offset: number, problem = 'A', properties: Partial<Submission> = {}): Submission => ({
  platform: 'cf',
  time: START + offset,
  contest: '1',
  problem,
  title: 'Test',
  verdict: 'AC',
  lang: 'C++',
  ...properties,
})
const account = (rows: Submission[], platform: PlatformData['platform'] = 'cf'): PlatformData => ({
  handle: 'sample',
  platform,
  fetchedAt: (START + 365 * DAY) * 1000,
  submissions: rows,
  rounds: [],
  warnings: [],
})
function getAwards(...data: PlatformData[]) {
  const result = memories(summarize(data), data).at(-1)!
  assert.equal(result.scene, 'finale')
  return result.facts[0].awards!
}

test('最后保留总提交和通过率，删除语言排行，称号由数据稳定决定', () => {
  const data = JSON.parse(
    readFileSync(new URL('../../public/replay/example.json', import.meta.url), 'utf8'),
  ) as PlatformData[]
  const pages = memories(summarize(data), data)
  assert.ok(pages.every((p) => !p.label.includes('语言')))
  assert.equal(pages.at(-2)!.scene, 'submissions')
  const a = getAwards(...data)
  assert.deepEqual(a, getAwards(...data))
  assert.equal(a.primary.name, '登顶者')
  assert.equal(a.hidden.length, 3)
  assert.equal(a.earned.length, new Set(a.earned.map((a) => a.name)).size)
})

test('刷题狂人按去重后的通过题数解锁，重复提交不计数', () => {
  const rows = Array.from({ length: 500 }, (_, i) => sub(45000 + 2 * DAY * Math.floor(i / 4), String(i)))
  const a = getAwards(account(rows))
  assert.equal(a.primary.name, '刷题狂人')
  assert.match(a.primary.reason, /500/)
  assert.ok(!getAwards(account([...rows.slice(0, 499), rows[0]])).earned.some((a) => a.name === '刷题狂人'))
})

test('空记录不会授予成就，未解锁的隐藏称号不提供名字', () => {
  const a = getAwards(account([]))
  assert.equal(a.primary.name, '整装待发')
  assert.ok(a.hidden.every((item) => !item.award))
  assert.equal(getAwards(account([sub(0, 'A', { verdict: 'WA' })])).primary.name, '起跑者')
})

test('三种隐藏称号分别匹配北京时间零点、终场倒计时和跨平台通过的边界', () => {
  const a = getAwards(
    account([
      sub(DAY - 5, 'A'),
      sub(3600, 'B', { inContest: true, contestStart: START, contestEnd: START + 3610 }),
    ]),
    account([sub(3900, 'A', { platform: 'at' })], 'at'),
  )
  assert.deepEqual(
    a.hidden.map((h) => h.award?.name),
    ['午夜敲钟人', '读秒绝杀', '双线闪现'],
  )
  const b = getAwards(
    account([
      sub(DAY - 6, 'A'),
      sub(3600, 'B', { inContest: true, contestStart: START, contestEnd: START + 3611 }),
    ]),
    account([sub(3901, 'A', { platform: 'at' })], 'at'),
  )
  assert.ok(b.hidden.every((h) => !h.award))
})
test('同一道题的重复通过不能触发压线成就，练习赛也不计入', () => {
  const official = { inContest: true, contestStart: START, contestEnd: START + 4000 }
  const a = getAwards(
    account([
      sub(200, 'A', official),
      sub(3999, 'A', official),
      sub(3998, 'B', { ...official, contestName: 'Practice' }),
    ]),
  )
  assert.ok(!a.hidden[1].award)
})

test('长图只链接到当前选中的平台，保留网址子路径并移除浏览器当前页和无关参数', () => {
  const base = 'https://example.org/annual/?other=1#finale'
  const data = [
    { platform: 'cf', handle: 'Red.Blue-23' },
    { platform: 'at', handle: 'user_20' },
  ] as const
  assert.equal(shareLink(base, [...data], false), 'https://example.org/annual/?cf=Red.Blue-23&at=user_20')
  assert.equal(shareLink(base, [data[1]], false), 'https://example.org/annual/?at=user_20')
  assert.equal(shareLink(base, [...data], true), 'https://example.org/annual/?demo=1')
  assert.equal(shareLink(base, [data[1]], true), 'https://example.org/annual/?demo=at')
  assert.throws(() => shareLink('file:///tmp/doc', [...data], true))
  assert.throws(() => shareLink('https://u:p@example.org/', [...data], true))
})

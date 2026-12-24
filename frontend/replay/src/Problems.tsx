import { useState } from 'react'
import {
  category,
  frequency,
  number,
  percentage,
  tags,
  verdictNames,
  type Stats,
  type Problem,
} from '../shared/analysis.ts'
import { dayNumber, formatDate, names, problemLink, type Platform } from '../shared/model.ts'
import { Icon, PlatformIcon } from './Icons.tsx'

export type Filter = { label: string; matches: (problem: Problem) => boolean }
type Pick = (filter: Filter) => void

function ProblemName({ problem: p }: { problem: Problem }) {
  const submission = p.firstAC ?? p.last
  const { platform, contest, problem, title } = submission
  return (
    <a href={problemLink(submission)} target="_blank" rel="noreferrer" className="problem-name">
      <span>
        {platform === 'cf' ? contest + problem : contest.toUpperCase()}　{title}
      </span>
      <Icon name="external" size={15} />
    </a>
  )
}

export function Difficulty({
  platform: p,
  stats: s,
  pick,
}: {
  platform: Platform
  stats: Stats
  pick: Pick
}) {
  const [more, setMore] = useState(false)
  const solved = s.solved.filter((problem) => problem.info.platform === p)
  const rated = solved
    .filter((problem) => problem.info.difficulty != null)
    .sort((a, b) => b.info.difficulty! - a.info.difficulty!)
  const hardest = rated[0]
  const thresholds =
    p === 'cf' ? [0, 1200, 1400, 1600, 1900, 2100, 2400, 3000] : [0, 400, 800, 1200, 1600, 2000, 2400, 2800]
  const ranges = thresholds.map((start, i) => {
    const end = thresholds[i + 1] ?? Infinity
    const matches = (item: Problem) =>
      !!item.firstAC &&
      item.info.platform === p &&
      item.info.difficulty! >= start &&
      item.info.difficulty! < end
    const label = i === 0 ? '< ' + end : end === Infinity ? start + '+' : start + '–' + (end - 1)
    return { label, matches, count: rated.filter(matches).length }
  })
  const cats = frequency(solved.flatMap((problem) => category(problem.firstAC ?? problem.info)))
  const max = Math.max(...ranges.map((b) => b.count), 1)
  if (!solved.length) return null
  return (
    <article className={'panel difficulty ' + p}>
      <h3>
        <PlatformIcon id={p} />
        {names[p]}
        <span>通过 {number(solved.length)} 题</span>
      </h3>
      {!!hardest && (
        <div className="challenge">
          <span>
            最高难度 <b>{hardest.info.difficulty}</b>
          </span>
          <ProblemName problem={hardest} />
        </div>
      )}
      {rated.length > 0 && (
        <div className="bars">
          {ranges.map((r) => (
            <button
              className="bar"
              key={r.label}
              disabled={!r.count}
              onClick={() => pick({ label: names[p] + ' 难度 ' + r.label, matches: r.matches })}
            >
              <span>{r.label}</span>
              <i>
                <i style={{ width: (r.count / max) * 100 + '%' }} />
              </i>
              <strong>{r.count}</strong>
            </button>
          ))}
        </div>
      )}
      {rated.length !== solved.length && (
        <p className="footnote">有 {solved.length - rated.length} 题未标注难度，未计入分布。</p>
      )}
      {cats.length > 0 && (
        <div className="tags">
          <div>
            <h4>{p === 'cf' ? '常见算法标签' : '题目所属系列'}</h4>
            {cats.length > 6 && (
              <button onClick={() => setMore(!more)}>
                {more ? '收起' : '全部 ' + cats.length + ' 项'}
                <Icon name={more ? 'up' : 'down'} size={14} />
              </button>
            )}
          </div>
          <div className="tag-list">
            {cats.slice(0, more ? cats.length : 6).map(({ name, value }) => (
              <button
                key={name}
                title={name}
                onClick={() =>
                  pick({
                    label: names[p] + ' · ' + (tags[name] ?? name),
                    matches: (item) =>
                      !!item.firstAC &&
                      item.info.platform === p &&
                      category(item.firstAC ?? item.info).includes(name),
                  })
                }
              >
                {tags[name] ?? name} <b>{value}</b>
              </button>
            ))}
          </div>
          {p === 'cf' && <p className="footnote">一道题可能有多个标签。点击标签可查看对应题目。</p>}
        </div>
      )}
    </article>
  )
}

function Counts({
  title,
  items,
  total,
}: {
  title: string
  items: { name: string; value: number }[]
  total: number
}) {
  const [all, setAll] = useState(false)
  return (
    <div className="counts">
      <h4>{title}</h4>
      {items.slice(0, all ? items.length : 5).map(({ name, value }, i) => (
        <div className="bar" key={name}>
          <span title={name}>{verdictNames[name] ?? name}</span>
          <i>
            <i
              style={{
                width: (value / total) * 100 + '%',
                background: ['#75a6ff', '#ffcd67', '#a197ff', '#58d7c5', '#fd8f9f'][i % 5],
              }}
            />
          </i>
          <b>{number(value)}</b>
          <small>{percentage(value, total)}</small>
        </div>
      ))}
      {items.length > 5 && (
        <button className="expand" onClick={() => setAll(!all)}>
          {all ? '收起' : '查看全部 ' + items.length + ' 项'}
          <Icon name={all ? 'up' : 'down'} size={14} />
        </button>
      )}
    </div>
  )
}

export function Review({ stats: s, pick }: { stats: Stats; pick: Pick }) {
  const stubborn = s.solved.reduce<Problem | null>(
    (best, p) => ((p.acAttempt ?? 0) > (best?.acAttempt ?? 1) ? p : best),
    null,
  )
  const tracked = s.solved.every((p) => p.firstAC?.inContest != null)
  const highlights: [string, number, (p: Problem) => boolean][] = [
    ['首次提交就通过', s.firstTry, (p) => p.acAttempt === 1],
    ['重试后通过', s.solved.length - s.firstTry, (p) => (p.acAttempt ?? 0) > 1],
  ]
  if (tracked)
    highlights.push(
      ['赛时通过', s.inContest, (p) => !!p.firstAC?.inContest],
      ['赛后补题成功', s.upsolved, (p) => p.upsolved],
    )
  return (
    <section className="report-section" id="review">
      <div className="section-head">
        <h2>
          <Icon name="code" size={23} />
          提交复盘
        </h2>
        <span>
          尝试 {number(s.attempted.length)} 题，解决 {percentage(s.solved.length, s.attempted.length)}
        </span>
      </div>
      <article className="panel review">
        {!!s.solved.length && (
          <div className="attempts">
            {highlights.map(([label, n, matches]) => (
              <button key={label} disabled={!n} onClick={() => pick({ label, matches })}>
                <span>{label}</span>
                <b>{number(n)} 题</b>
              </button>
            ))}
          </div>
        )}
        {stubborn && (
          <div className="persistence">
            尝试次数最多的已通过题目 <ProblemName problem={stubborn} />{' '}
            <span>
              第 <b>{stubborn.acAttempt}</b> 次提交通过
            </span>
          </div>
        )}
        <div className="breakdowns">
          <Counts title="提交结果" total={s.rows.length} items={s.verdicts} />
        </div>
        {tracked && !!s.solved.length && (
          <p className="footnote">
            赛后补题指在比赛中尝试过，赛后才在年内首次通过的题。赛时统计依据 Codeforces 正式参赛身份和 AtCoder
            算法赛时间。
          </p>
        )}
      </article>
    </section>
  )
}

const modes = ['待补题', '已通过', '全部'] as const
type Mode = (typeof modes)[number]

export function ProblemList({
  stats: s,
  filter,
  clear,
}: {
  stats: Stats
  filter: Filter | null
  clear: () => void
}) {
  const remaining = s.attempted.length - s.solved.length
  const [mode, setMode] = useState<Mode>(filter ? '全部' : remaining ? '待补题' : '已通过')
  const [search, setSearch] = useState('')
  const [limit, setLimit] = useState(8)
  const [sort, setSort] = useState('tries')
  const term = search.toLowerCase().trim()
  const items = s.attempted
    .filter((p) => {
      if (filter && !filter.matches(p)) return false
      if ((mode === '已通过' && !p.firstAC) || (mode === '待补题' && p.firstAC)) return false
      const x = p.firstAC ?? p.last
      return (
        !term ||
        [x.title, x.problem, x.contest + x.problem, ...category(x).flatMap((c) => [c, tags[c] ?? ''])].some(
          (t) => t.toLowerCase().includes(term),
        )
      )
    })
    .sort((a, b) => {
      if (sort === 'difficulty') return (b.info.difficulty ?? -1) - (a.info.difficulty ?? -1)
      if (sort === 'tries' && a.tries !== b.tries) return b.tries - a.tries
      return b.last.time - a.last.time
    })
  return (
    <section className="report-section" id="problems">
      <div className="section-head">
        <h2>
          <Icon name="book" size={22} />
          题目清单
        </h2>
        <span>{number(items.length)} 题</span>
      </div>
      <div className="panel problem-list">
        {filter && (
          <button className="filter" onClick={clear} title="取消筛选">
            {filter.label}
            <Icon name="close" size={16} />
          </button>
        )}
        <div className="filters">
          <div className="toggle">
            {modes.map((m) => (
              <button
                key={m}
                aria-pressed={m === mode}
                onClick={() => {
                  setMode(m)
                  setLimit(8)
                }}
              >
                {m}{' '}
                {!filter &&
                  number(m === '已通过' ? s.solved.length : m === '待补题' ? remaining : s.attempted.length)}
              </button>
            ))}
          </div>
          <div className="lookup">
            <label>
              <Icon name="search" size={16} />
              <input
                type="search"
                placeholder="搜索题号、题名或标签"
                aria-label="搜索题目"
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value)
                  setLimit(8)
                }}
              />
            </label>
            <select value={sort} aria-label="题目排序" onChange={(e) => setSort(e.target.value)}>
              <option value="tries">提交最多</option>
              <option value="time">最近提交</option>
              <option value="difficulty">难度最高</option>
            </select>
          </div>
        </div>
        {items.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>题目</th>
                  <th>难度</th>
                  <th>提交次数</th>
                  <th>最近提交</th>
                  <th>年内结果</th>
                </tr>
              </thead>
              <tbody>
                {items.slice(0, limit).map((p) => (
                  <tr key={p.key}>
                    <td>
                      <div>
                        <PlatformIcon id={p.info.platform} />
                        <ProblemName problem={p} />
                      </div>
                    </td>
                    <td>{p.info.difficulty ?? '—'}</td>
                    <td>{p.tries}</td>
                    <td>{formatDate(dayNumber(p.last.time))}</td>
                    <td className={p.firstAC ? 'rise' : 'fall'}>
                      {p.firstAC ? '已通过' : (verdictNames[p.last.verdict] ?? p.last.verdict)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="quiet">
            {!filter && !term && !remaining ? '所有尝试过的题目都已通过。' : '没有符合条件的题目。'}
          </p>
        )}
        {limit < items.length && (
          <button className="expand" onClick={() => setLimit(limit + 25)}>
            查看更多题目
            <Icon name="down" size={16} />
          </button>
        )}
      </div>
    </section>
  )
}

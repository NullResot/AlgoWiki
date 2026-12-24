import { useState, useSyncExternalStore } from 'react'
import { competition, number, signed, type Stats } from '../shared/analysis.ts'
import {
  contestLink,
  dateOf,
  dayNumber,
  formatDate,
  names,
  type PlatformData,
  type Round,
} from '../shared/model.ts'
import { Icon, PlatformIcon } from './Icons.tsx'

export function Toggle<T extends string>({
  value,
  options,
  onChange,
  label,
}: {
  value: T
  options: [T, string][]
  onChange: (value: T) => void
  label: string
}) {
  return (
    <div className="toggle" role="group" aria-label={label}>
      {options.map(([key, title]) => (
        <button key={key} aria-pressed={value === key} onClick={() => onChange(key)}>
          {title}
        </button>
      ))}
    </div>
  )
}

type Measure = 'solved' | 'submits'
type Scale = 'day' | 'month'
type Selection = { scale: Scale; index: number; measure: Measure }

function intensity(value: number) {
  return !value ? 0 : value < 3 ? 1 : value < 6 ? 2 : value < 10 ? 3 : 4
}

const compact = window.matchMedia('(max-width: 760px)')
function observeWidth(cb: () => void) {
  compact.addEventListener('change', cb)
  return () => compact.removeEventListener('change', cb)
}
const monthStarts = Array.from(
  { length: 13 },
  (_, month) => (Date.UTC(2026, month, 1) - Date.UTC(2026, 0, 1)) / 86400000,
)

export function Activity({ stats: s, onSelect }: { stats: Stats; onSelect: (selection: Selection) => void }) {
  const [measure, setMeasure] = useState<Measure>('solved')
  const [scale, setScale] = useState<Scale>('day')
  const [focus, setFocus] = useState<number>()
  const split = useSyncExternalStore(observeWidth, () => compact.matches)
  const rows = scale === 'day' ? s.days : s.months
  const best = rows.reduce((a, b) => (b[measure] > a[measure] ? b : a))
  const selected = rows[focus ?? best.index] ?? best
  const message = (row: typeof best) =>
    (scale === 'day' ? formatDate(row.index) : row.index + 1 + ' 月') +
    '　通过 ' +
    number(row.solved) +
    ' 题，提交 ' +
    number(row.submits) +
    ' 次'
  const point = (r: typeof best) => ({
    'aria-label': message(r),
    onMouseEnter: () => setFocus(r.index),
    onFocus: () => setFocus(r.index),
    onClick: () => {
      setFocus(r.index)
      if (r[measure]) onSelect({ scale, index: r.index, measure })
    },
    tabIndex: r[measure] ? 0 : -1,
  })
  return (
    <section className="report-section" id="activity">
      <div className="section-head">
        <h2>
          <Icon name="calendar" size={22} />
          训练日历
        </h2>
        <Toggle<Measure>
          value={measure}
          options={[
            ['solved', '通过题数'],
            ['submits', '提交次数'],
          ]}
          label="统计指标"
          onChange={setMeasure}
        />
      </div>
      <div className="panel activity">
        <div className="plot-top">
          <div>{message(selected)}</div>
          <Toggle<Scale>
            value={scale}
            options={[
              ['day', '按日'],
              ['month', '按月'],
            ]}
            label="时间范围"
            onChange={(v) => {
              setScale(v)
              setFocus(undefined)
            }}
          />
        </div>
        {scale === 'day' ? (
          <>
            <div className="calendar-scroll">
              {(split ? [0, 6] : [0]).map((first) => {
                const start = monthStarts[first],
                  stop = first + (split ? 6 : 12)
                const offset = (dateOf(start).getUTCDay() + 6) % 7
                return (
                  <div
                    className={'calendar' + (split ? ' half' : '')}
                    key={first}
                    onMouseLeave={() => setFocus(undefined)}
                  >
                    <div className="week">
                      <span>一</span>
                      <span>三</span>
                      <span>五</span>
                      <span>日</span>
                    </div>
                    <div className="calendar-months">
                      {monthStarts.slice(first, stop).map((day, i) => (
                        <span key={i} style={{ gridColumn: Math.floor((day - start + offset) / 7) + 1 }}>
                          {i + first + 1}月
                        </span>
                      ))}
                    </div>
                    <div className="cells">
                      {s.days.slice(start, monthStarts[stop]).map((d) => (
                        <button
                          key={d.index}
                          className={'level-' + intensity(d[measure])}
                          {...point(d)}
                          disabled={d.index > dayNumber(s.asOf)}
                          style={d.index === start ? { gridRowStart: offset + 1 } : undefined}
                        />
                      ))}
                    </div>
                  </div>
                )
              })}
            </div>
            <div className="legend">
              <span>少</span>
              {[0, 1, 2, 3, 4].map((j) => (
                <i key={j} className={'level-' + j} />
              ))}
              <span>多</span>
            </div>
          </>
        ) : (
          <div className="monthly" onMouseLeave={() => setFocus(undefined)}>
            {s.months.map((m) => (
              <button
                key={m.index}
                {...point(m)}
                disabled={m.index > dateOf(dayNumber(s.asOf)).getUTCMonth()}
              >
                <span>{m[measure] || ''}</span>
                <i style={{ height: Math.max(1, (m[measure] / (best[measure] || 1)) * 110) + 'px' }} />
                <small>{m.index + 1}月</small>
              </button>
            ))}
          </div>
        )}
        <div className="activity-facts">
          <div>
            <span>最长连续提交</span>
            <b>{s.longest} 天</b>
            <small>
              {formatDate(s.streakEnd - s.longest + 1)}
              {s.longest > 1 ? ' 至 ' + formatDate(s.streakEnd) : ''}
            </small>
          </div>
          {s.solved.length > 0 && (
            <>
              <div>
                <span>单日最多通过</span>
                <b>{s.topDay.solved} 题</b>
                <small>{formatDate(s.topDay.index)}</small>
              </div>
              <div>
                <span>单月最多通过</span>
                <b>{s.topMonth.solved} 题</b>
                <small>{s.topMonth.index + 1} 月</small>
              </div>
            </>
          )}
          <div>
            <span>提交高峰（北京时间）</span>
            <b>
              {s.busiestHour}:00–{s.busiestHour + 1}:00
            </b>
            <small>周{s.weekday}的提交次数最多</small>
          </div>
        </div>
      </div>
    </section>
  )
}

function RatingChart({ rounds, highlight }: { rounds: Round[]; highlight?: string }) {
  const [hover, setHover] = useState<number>()
  const scores = [rounds[0].before, ...rounds.map((r) => r.after)]
  const min = Math.min(...scores)
  const max = Math.max(...scores)
  const pad = Math.max(10, Math.ceil((max - min) * 0.15))
  const low = Math.max(0, min - pad),
    high = max + pad
  const x = (i: number) => (i / rounds.length) * 100
  const y = (score: number) => +(100 - (100 * (score - low)) / (high - low)).toFixed(2)
  const path = scores.map((score, i) => (i ? 'L' : 'M') + x(i) + ' ' + y(score)).join(' ')
  const current = hover ?? (rounds.findIndex((r) => r.id === highlight) + 1 || rounds.length)
  const value = scores[current]
  const r = current ? rounds[current - 1] : undefined
  return (
    <>
      <div className="chart">
        <div className="axis">
          {[high, Math.round((low + high) / 2), low].map((n) => (
            <span key={n}>{n}</span>
          ))}
        </div>
        <div
          className="curve"
          onMouseLeave={() => setHover(undefined)}
          onPointerMove={(e) => {
            const rect = e.currentTarget.getBoundingClientRect()
            setHover(
              Math.min(
                rounds.length,
                Math.max(0, Math.round(((e.clientX - rect.left) / rect.width) * rounds.length)),
              ),
            )
          }}
        >
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
            <path d={path + 'L100 100H0Z'} fill="currentColor" opacity=".11" />
            <path
              d={path}
              fill="none"
              stroke="currentColor"
              strokeWidth="2.2"
              strokeLinejoin="round"
              vectorEffect="non-scaling-stroke"
            />
          </svg>
          {scores.map((score, i) => (
            <button
              type="button"
              key={i}
              aria-label={(i ? rounds[i - 1].name : '年初') + ' 积分 ' + score}
              style={{ left: x(i) + '%', top: y(score) + '%' }}
              onFocus={() => setHover(i)}
              onClick={() => setHover(i)}
              className={'dot ' + (current === i ? 'selected' : '')}
            />
          ))}
        </div>
      </div>
      <div className="chart-detail" title={r?.name}>
        <span>{r ? formatDate(dayNumber(r.time)) + ' · ' + r.name : '首场赛前'}</span>
        <b>{value}</b>
        {r && <Delta round={r} />}
      </div>
    </>
  )
}

function Delta({ round: r }: { round: Round }) {
  return (
    <strong className={r.after > r.before ? 'rise' : r.after < r.before ? 'fall' : ''}>
      {signed(r.after - r.before)}
    </strong>
  )
}

export function Competition({ entry, highlight }: { entry: PlatformData; highlight?: string }) {
  const [open, setOpen] = useState(false)
  const { platform: p, rounds } = entry
  const stats = competition(rounds ?? [])
  return (
    <article className={'panel competition ' + p}>
      <h3>
        <PlatformIcon id={p} />
        {names[p]}
        <span>{rounds?.length ?? '—'} 场计分赛</span>
      </h3>
      {stats && rounds ? (
        <>
          <div className="score">
            <span>{stats.from}</span> → <b>{stats.to}</b>{' '}
            <strong className={stats.to >= stats.from ? 'rise' : 'fall'}>
              {signed(stats.to - stats.from)}
            </strong>
          </div>
          <RatingChart rounds={rounds} highlight={highlight} />
          <div className="round-facts">
            <div>
              <span>年内最高分</span>
              <b>{stats.peak}</b>
            </div>
            <div>
              <span>最佳名次</span>
              <b>#{number(stats.best.rank)}</b>
            </div>
            <div>
              <span>涨分场次</span>
              <b>{stats.gains}</b>
            </div>
            <div>
              <span>单场最大涨分</span>
              <b>{stats.rise ? signed(stats.rise.after - stats.rise.before) : '—'}</b>
            </div>
          </div>
          <button className="expand" aria-expanded={open} onClick={() => setOpen(!open)}>
            {open ? '收起比赛明细' : '查看比赛明细'}
            <Icon name="down" size={16} />
          </button>
          {open && (
            <div className="rounds">
              {rounds.toReversed().map((r) => (
                <a
                  key={r.id}
                  className={highlight === r.id ? 'featured-round' : ''}
                  href={contestLink(p, r.id)}
                  target="_blank"
                  rel="noreferrer"
                >
                  <span>
                    {r.name} <Icon name="external" size={13} />
                    <small>
                      {formatDate(dayNumber(r.time))}　排名 #{number(r.rank)}
                    </small>
                  </span>
                  <b>{r.after}</b>
                  <Delta round={r} />
                </a>
              ))}
            </div>
          )}
        </>
      ) : (
        <p className="quiet">{rounds ? '今年没有计分赛记录。' : '暂时无法读取比赛成绩。'}</p>
      )}
    </article>
  )
}

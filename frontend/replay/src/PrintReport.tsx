import { useMemo } from 'react'
import { dayNumber, formatDate, type PlatformData } from '../shared/model.ts'
import { summarize } from '../shared/analysis.ts'
import { Activity, Competition } from './Charts.tsx'
import { PlatformIcon } from './Icons.tsx'
import { Difficulty, ProblemList, Review } from './Problems.tsx'

const noop = () => {}
export function PrintReport({
  data,
  demo,
  warnings,
}: {
  data: PlatformData[]
  demo: boolean
  warnings: string[]
}) {
  const s = useMemo(() => summarize(data), [data])
  return (
    <article className="paper report">
      {warnings.map((w) => (
        <p key={w}>{w}</p>
      ))}
      <section className="overview panel">
        <div className="cover">
          <div className="cover-date">
            {demo ? '示例报告　' : ''}2026 年度刷题报告　·　截至 {formatDate(dayNumber(s.asOf))}
          </div>
          <h1>
            {s.submitting ? (
              <>
                今年，你通过了 <strong>{s.solved.length}</strong> 道题
              </>
            ) : (
              <>
                今年，你参加了 <strong>{s.contests}</strong> 场计分赛
              </>
            )}
          </h1>
          <div className="handles">
            {data.map((d) => (
              <div key={d.platform}>
                <PlatformIcon id={d.platform} />
                <b>{d.handle}</b>
              </div>
            ))}
          </div>
        </div>
        <div className="summary-facts">
          {[
            ['总提交', s.submitting ? s.rows.length : '—'],
            ['提交通过率', s.passRate],
            ['活跃天数', s.submitting ? s.active : '—'],
            ['计分赛', s.competing ? s.contests : '—'],
          ].map(([label, n]) => (
            <div key={label}>
              <span>{label}</span>
              <b>{n}</b>
            </div>
          ))}
        </div>
      </section>
      {!!s.rows.length && <Activity stats={s} onSelect={noop} />}
      {!!s.contests && (
        <section className="report-section" id="competitions">
          <div className="section-head">
            <h2>比赛表现</h2>
          </div>
          <div className="columns">
            {data.map((d) => (
              <Competition key={d.platform} entry={d} />
            ))}
          </div>
        </section>
      )}
      {!!s.solved.length && (
        <section className="report-section" id="difficulty">
          <div className="section-head">
            <h2>难度分布</h2>
          </div>
          <div className="columns">
            {data.map((d) => (
              <Difficulty key={d.platform} platform={d.platform} stats={s} pick={noop} />
            ))}
          </div>
        </section>
      )}
      {!!s.rows.length && (
        <>
          <Review stats={s} pick={noop} />
          <ProblemList stats={s} filter={null} clear={noop} />
        </>
      )}
    </article>
  )
}

import { useEffect, useRef, useState, type ReactNode } from 'react'
import {
  contestLink,
  dateOf,
  dayNumber,
  names,
  problemLink,
  type PlatformData,
  type Submission,
} from '../shared/model.ts'
import { problemKey, verdictNames, type Stats } from '../shared/analysis.ts'
import {
  dateLabel,
  localClock,
  problemTitle,
  stopwatch,
  timeRanking,
  type Detail,
  type Fact,
  type Finish,
  type ListFilter,
} from '../shared/memories.ts'
import { Icon, PlatformIcon } from './Icons.tsx'
import { Activity, Competition } from './Charts.tsx'
import { Difficulty, ProblemList, Review } from './Problems.tsx'
import { Compare } from './Compare.tsx'

export function Popup({
  title,
  close,
  children,
  small = false,
}: {
  title: string
  close: () => void
  children: ReactNode
  small?: boolean
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = dialog.current!
    el.showModal()
    return () => el.close()
  }, [])
  return (
    <dialog
      ref={dialog}
      className={'story-dialog' + (small ? ' small-dialog' : '')}
      aria-label={title}
      onCancel={close}
      onClick={(e) => {
        if (e.target === e.currentTarget) close()
      }}
    >
      <div>
        <div className="dialog-title">
          <h2>{title}</h2>
          <button onClick={close} aria-label="关闭">
            <Icon name="close" size={22} />
          </button>
        </div>
        <div className="dialog-content">{children}</div>
      </div>
    </dialog>
  )
}

function submissionsUrl(s: Submission) {
  const root = contestLink(s.platform, s.contest)
  if (!s.submissionId) return problemLink(s)
  return root + (s.platform === 'cf' ? '/submission/' : '/submissions/') + s.submissionId
}
function SubmissionHistory({ rows }: { rows: Submission[] }) {
  return (
    <div className="entry-log">
      {rows.map((s, index) => (
        <a key={s.submissionId ?? index} href={submissionsUrl(s)} rel="noreferrer" target="_blank">
          <span className="entry-index">#{index + 1}</span>
          <span>
            {dateLabel(s.time)}　{localClock(s.time)}
            <small>
              {s.lang}
              {s.inContest ? ' · 赛时' : ''}
            </small>
          </span>
          <b className={s.verdict === 'AC' ? 'rise' : 'fall'}>{verdictNames[s.verdict] ?? s.verdict}</b>
          <Icon name="external" size={16} />
        </a>
      ))}
    </div>
  )
}

function Timing({ finishes, fact }: { finishes: Finish[]; fact: Fact }) {
  const [clock, setClock] = useState(fact.clock!)
  const [limit, setLimit] = useState(12)
  const ranked = timeRanking(finishes, clock)
  return (
    <>
      <div className="timer-nav">
        {(
          [
            ['fast', '最快通过'],
            ['slow', '最晚通过'],
            ['debug', '重试最久'],
            ['quickFix', '重试最快'],
            ['deadline', '最接近终场'],
          ] as const
        ).map(([id, name]) => (
          <button
            key={id}
            aria-pressed={clock === id}
            onClick={() => {
              setClock(id)
              setLimit(12)
            }}
          >
            {name}
          </button>
        ))}
      </div>
      <p className="log-note">
        {clock === 'deadline'
          ? '从通过到比赛结束，只统计已知结束时间的比赛。'
          : clock === 'debug' || clock === 'quickFix'
            ? '从该题首次赛时提交到第一次通过。只统计重试过的题，期间可能做过其他题。'
            : '从开赛到该题首次通过。公开记录没有读题时间，无法计算实际思考时长。'}{' '}
        时间格式为时、分、秒。
      </p>
      <div className="entry-log">
        {ranked.slice(0, limit).map((f) => (
          <a
            key={f.ac.platform + f.ac.contest + f.ac.problem}
            href={problemLink(f.ac)}
            rel="noreferrer"
            target="_blank"
          >
            <PlatformIcon id={f.ac.platform} />
            <span>
              {problemTitle(f.ac)}
              <small>
                {dateLabel(f.ac.time)}　{f.ac.contestName ?? names[f.ac.platform]} · 第 {f.tries} 次提交通过
              </small>
            </span>
            <b>
              {stopwatch(
                clock === 'debug' || clock === 'quickFix'
                  ? f.span
                  : clock === 'deadline'
                    ? f.remaining!
                    : f.elapsed,
              )}
            </b>
            <Icon name="external" size={15} />
          </a>
        ))}
      </div>
      {!ranked.length && <p className="quiet">没有符合条件的赛时记录。</p>}
      {ranked.length > limit && (
        <button className="expand" onClick={() => setLimit(limit + 30)}>
          查看更多记录
          <Icon name="down" />
        </button>
      )}
    </>
  )
}

const titles: Record<Detail, string> = {
  calendar: '训练日历',
  list: '题目记录',
  competition: '比赛记录',
  timing: '赛时通过记录',
  difficulty: '难度与题型',
  submissions: '提交过程',
  review: '提交复盘',
  compare: '对比去年同期',
}
type Props = {
  detail: Detail
  fact: Fact
  data: PlatformData[]
  demo: boolean
  stats: Stats
  finishes: Finish[]
  close: () => void
}
export function Details({ detail, fact, data, demo, stats: s, finishes, close }: Props) {
  const [filter, setFilter] = useState<ListFilter | null>(detail === 'list' ? (fact.filter ?? null) : null)
  const selected = filter ? 'list' : detail
  const scoped = data.filter((d) => !fact.platform || fact.platform === d.platform)
  const history = fact.problem ? s.rows.filter((r) => problemKey(r) === fact.problem!.key) : []
  function pick(value: ListFilter | null) {
    setFilter(value)
    document.querySelector('.story-dialog')?.scrollTo(0, 0)
  }
  return (
    <Popup title={titles[selected]} close={close} small={['submissions', 'compare'].includes(selected)}>
      {selected === 'list' && (
        <ProblemList key={filter?.label} stats={s} filter={filter} clear={() => pick(null)} />
      )}
      {selected === 'compare' && <Compare data={data} demo={demo} asOf={s.asOf} />}
      {selected === 'calendar' && (
        <Activity
          stats={s}
          onSelect={({ scale, index, measure }) => {
            const rows = measure === 'solved' ? s.solved.map((p) => p.firstAC!) : s.rows
            const matches = rows.filter((r) =>
              scale === 'day'
                ? dayNumber(r.time) === index
                : dateOf(dayNumber(r.time)).getUTCMonth() === index,
            )
            const keys = new Set(matches.map(problemKey))
            pick({
              label:
                (scale === 'day' ? dateLabel(matches[0].time) : index + 1 + ' 月') +
                (measure === 'solved' ? '通过的题' : '提交过的题'),
              matches: (p) => keys.has(p.key),
            })
          }}
        />
      )}
      {selected === 'review' && <Review stats={s} pick={pick} />}
      {selected === 'difficulty' && (
        <div className="columns">
          {scoped.map((d) => (
            <Difficulty key={d.platform} platform={d.platform} stats={s} pick={pick} />
          ))}
        </div>
      )}
      {selected === 'submissions' && fact.subject && (
        <>
          <a className="featured-link" href={fact.subject.url} target="_blank" rel="noreferrer">
            <PlatformIcon id={fact.subject.platform} />
            {fact.subject.title}
            <Icon name="external" size={15} />
          </a>
          <SubmissionHistory rows={history} />
        </>
      )}
      {selected === 'competition' && (
        <>
          {fact.round && fact.subject && (
            <a className="featured-link" href={fact.subject.url} target="_blank" rel="noreferrer">
              {fact.round.name} <Icon name="external" size={16} />
            </a>
          )}
          <div className="columns">
            {scoped.map((d) => (
              <Competition key={d.platform} entry={d} highlight={fact.round?.id} />
            ))}
          </div>
        </>
      )}
      {selected === 'timing' && <Timing finishes={finishes} fact={fact} />}
    </Popup>
  )
}

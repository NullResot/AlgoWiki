import { useEffect, useRef, useState } from 'react'
import { number } from '../../shared/analysis.ts'
import { dateLabel, pad } from '../../shared/memories.ts'
import { names, type PlatformData } from '../../shared/model.ts'
import type { DuelRound } from '../../shared/duel.ts'
import { Icon } from '../Icons.tsx'
import { resolveMatch } from './records.ts'
import { RainLove } from './RainLove.tsx'
import versus from './versus.jpg'
import win from './win.jpg'
import loss from './loss.jpg'
import './challenge.css'

type Match = Awaited<ReturnType<typeof resolveMatch>>

function value(round: DuelRound, n: number) {
  if (round.unit === '名') return '#' + number(n)
  return number(n) + round.unit
}
function FaceOff({ handle, rounds }: { handle: string; rounds: DuelRound[] }) {
  const left = rounds.filter((r) => r.winner === 'player').length
  const right = rounds.filter((r) => r.winner === 'tourist').length
  return (
    <div className="duel-score" aria-label={'你 ' + left + ' 分，tourist ' + right + ' 分'}>
      <div className="challenger">
        <span title={handle}>{handle}</span>
        <strong key={left}>{pad(left)}</strong>
      </div>
      <b aria-hidden="true">VS</b>
      <div className="defender">
        <span>tourist</span>
        <strong key={right}>{pad(right)}</strong>
      </div>
    </div>
  )
}
function Results({ rounds }: { rounds: DuelRound[] }) {
  return (
    <table className="duel-results" aria-label="逐项对比结果">
      <thead className="sr-only">
        <tr>
          <th>你</th>
          <th>对比项</th>
          <th>tourist</th>
        </tr>
      </thead>
      <tbody>
        {rounds.map((round) => (
          <tr key={round.label} data-winner={round.winner}>
            <td>
              {value(round, round.player)}
              {round.winner === 'player' && <span className="sr-only"> 领先</span>}
            </td>
            <th scope="row">{round.label}</th>
            <td>
              {value(round, round.tourist)}
              {round.winner === 'tourist' && <span className="sr-only"> 领先</span>}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

type Props = { data: PlatformData[]; demo: boolean; handle: string; onClose: () => void }
export function Challenge({ data, demo, handle, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [match, setMatch] = useState<Match>()
  const [failed, setFailed] = useState(false)
  const [retry, setRetry] = useState(0)
  const [step, setStep] = useState(-1)
  const [paused, setPaused] = useState(false)
  const [quick, setQuick] = useState(false)
  const rounds = match?.result.rounds ?? []
  const done = !!match && (step >= rounds.length || quick)
  const current = rounds[step]
  const victory = !!match?.result.won
  const tie = match?.result.playerScore === match?.result.touristScore
  const phase = done ? (victory ? 'win' : 'loss') : 'versus'
  const platforms = data.map((entry) => names[entry.platform]).join(' + ')
  useEffect(() => {
    const el = dialog.current!
    el.showModal()
    return () => el.close()
  }, [])
  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    resolveMatch(data, demo, signal)
      .then((record) => {
        if (signal.aborted) return
        setMatch(record)
        // Decode the two endings during the face-off, not on the annual report's first load.
        for (const image of [win, loss]) {
          const img = new Image()
          img.src = image
        }
      })
      .catch(() => {
        if (!signal.aborted) setFailed(true)
      })
    return () => controller.abort()
  }, [data, demo, retry])
  useEffect(() => {
    if (!match || done || paused) return
    const timer = window.setTimeout(() => setStep((k) => k + 1), step < 0 ? 1350 : 1750)
    return () => window.clearTimeout(timer)
  }, [match, done, paused, step])
  useEffect(() => {
    if (done) dialog.current?.scrollTo(0, 0)
  }, [done])

  function restart() {
    setQuick(false)
    setPaused(false)
    setStep(-1)
    dialog.current?.scrollTo(0, 0)
  }
  return (
    <dialog className="duel" data-phase={phase} ref={dialog} onCancel={onClose} aria-label="挑战宿傩">
      <div className="duel-shell">
        <header className="duel-head">
          <button className="duel-exit" onClick={onClose}>
            <Icon name="back" />
            返回年报
          </button>
          <RainLove />
        </header>
        <div className="duel-main">
          <div className="manga" key={phase}>
            <div className="manga-panel">
              <img
                fetchPriority="high"
                alt={done ? (victory ? '五条悟赢得对决' : '五条悟落败') : '五条悟与宿傩对峙'}
                src={done ? (victory ? win : loss) : versus}
              />
            </div>
            {done && (
              <div className="verdict" role="status">
                <strong>{victory ? '挑战成功' : '挑战失败'}</strong>
                <p>{victory ? '你战胜了宿傩。' : tie ? '双方平分，宿傩守擂成功。' : '宿傩守擂成功。'}</p>
              </div>
            )}
          </div>
          <section className="duel-data">
            <div className="duel-intro">
              <div className="duel-scope">
                2026 <i /> {platforms}
              </div>
              <h1>
                挑战<span>宿傩</span>
              </h1>
            </div>
            <FaceOff
              handle={demo ? '你 · 示例' : handle}
              rounds={done ? rounds : rounds.slice(0, step + 1)}
            />
            {failed ? (
              <div className="duel-error" role="alert">
                <p>没有可用的对比数据，暂时无法判定胜负。</p>
                <button
                  className="duel-primary"
                  onClick={() => {
                    setFailed(false)
                    setRetry((n) => n + 1)
                    restart()
                  }}
                >
                  重新读取
                </button>
              </div>
            ) : (
              <>
                {done ? (
                  <Results rounds={rounds} />
                ) : (
                  <>
                    <div className="duel-track" aria-hidden="true">
                      {rounds.map((r, i) => (
                        <i key={r.label} data-point={i > step ? 'pending' : r.winner} />
                      ))}
                    </div>
                    <div className="duel-round" aria-live="polite" aria-atomic="true">
                      {current ? (
                        <div className="round-live" key={step}>
                          <p>
                            第 {step + 1} / {rounds.length} 项
                          </p>
                          <h2>{current.label}</h2>
                          <div className="round-values" data-winner={current.winner}>
                            <b>{value(current, current.player)}</b>
                            <em>
                              {current.winner === 'tie'
                                ? '平分'
                                : current.winner === 'player'
                                  ? '你得分'
                                  : '宿傩得分'}
                            </em>
                            <b>{value(current, current.tourist)}</b>
                          </div>
                        </div>
                      ) : (
                        <div className="round-start">
                          <h2>{match ? '对决开始' : '正在读取 tourist 的记录…'}</h2>
                          <p>
                            {match
                              ? '共 ' + rounds.length + ' 项，逐项较量。'
                              : '双方按相同平台和时间段对比。'}
                          </p>
                        </div>
                      )}
                    </div>
                  </>
                )}
                <div className="duel-notes">
                  <p>每项领先得 1 分，单项平局不计分。总分相同则由宿傩守擂。</p>
                  {match && (
                    <p>
                      截至 {dateLabel(match.result.asOf)}
                      {match.snapshot ? ' · tourist 公开快照' : ''}
                      {match.result.omitted ? ' · 跳过无可比数据的项目' : ''}
                    </p>
                  )}
                </div>
                <div className="duel-controls">
                  {done ? (
                    <>
                      <button className="duel-secondary" onClick={restart}>
                        再战一次
                      </button>
                      <button className="duel-primary" onClick={onClose}>
                        返回年度称号
                        <Icon name="right" />
                      </button>
                    </>
                  ) : (
                    <>
                      <button className="duel-secondary" disabled={!match} onClick={() => setPaused(!paused)}>
                        {paused ? '继续' : '暂停'}
                      </button>
                      <button className="duel-primary" disabled={!match} onClick={() => setQuick(true)}>
                        直接看结果
                        <Icon name="right" />
                      </button>
                    </>
                  )}
                </div>
              </>
            )}
          </section>
        </div>
      </div>
    </dialog>
  )
}

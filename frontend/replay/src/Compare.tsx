import { getRecords } from './query.ts'
import { useEffect, useState } from 'react'
import { compareYears } from '../shared/compare.ts'
import { number, signed } from '../shared/analysis.ts'
import { dayNumber, formatDate, type PlatformData } from '../shared/model.ts'

async function fetchPrevious(
  data: PlatformData[],
  demo: boolean,
  signal: AbortSignal,
): Promise<PlatformData[]> {
  if (demo) return (await fetch('/replay/previous.json', { signal })).json()
  return Promise.all(
    data.map(async (d) => {
      const res = await getRecords(d.platform, d.handle, signal, 2025)
      if (!res.ok) throw new Error()
      return res.json()
    }),
  )
}

export function Compare({ data, demo, asOf }: { data: PlatformData[]; demo: boolean; asOf: number }) {
  const [records, setRecords] = useState<PlatformData[]>()
  const [attempt, setAttempt] = useState(0)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    const abort = new AbortController()
    setFailed(false)
    setRecords(undefined)
    fetchPrevious(data, demo, abort.signal)
      .then((result) => {
        if (!abort.signal.aborted) setRecords(result)
      })
      .catch(() => {
        if (!abort.signal.aborted) setFailed(true)
      })
    return () => abort.abort()
  }, [data, demo, attempt])
  const values = records ? compareYears(data, records) : null
  return (
    <div className="comparison" aria-live="polite">
      {values ? (
        <table>
          <caption>两年均统计 1 月 1 日至 {formatDate(dayNumber(asOf))} 的公开记录</caption>
          <thead>
            <tr>
              <th>指标</th>
              <th>2025 同期</th>
              <th>2026</th>
              <th>变化</th>
            </tr>
          </thead>
          <tbody>
            {values.map((r) => (
              <tr key={r.label}>
                <th>{r.label}</th>
                <td>{number(r.before)}</td>
                <td>{number(r.now)}</td>
                <td className={r.delta > 0 ? 'rise' : r.delta < 0 ? 'fall' : ''}>{signed(r.delta)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : failed || records ? (
        <p>
          去年同期数据不完整。<button onClick={() => setAttempt(attempt + 1)}>重新读取</button>
        </p>
      ) : (
        <p>正在读取 2025 年的提交与比赛记录…</p>
      )}
    </div>
  )
}

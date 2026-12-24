import { getRecords } from './query.ts'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { createRoot } from 'react-dom/client'
import { names, PLATFORMS, validID, type Handles, type PlatformData, type Platform } from '../shared/model.ts'
import { Icon, PlatformIcon, Play } from './Icons.tsx'
import { Title } from './Title.tsx'
import { Sound } from './Sound.tsx'
import { Report } from './Report.tsx'
import './style.css'

const readQuery = () => {
  const params = new URLSearchParams(location.search)
  return {
    cf: params.get('cf')?.trim() ?? '',
    at: params.get('at')?.trim() ?? '',
    demo: params.has('demo'),
    scope: params.get('demo'),
  }
}
type Query = ReturnType<typeof readQuery>
type Result = { data: PlatformData[]; errors: string[] }

async function queryPlatform(id: string, p: Platform, signal: AbortSignal): Promise<PlatformData> {
  if (!validID(p, id)) throw new Error(names[p] + ' 用户名格式不正确。')
  const response = await getRecords(p, id, signal)
  const json = await response.json().catch(() => null)
  if (!response.ok || json?.platform !== p) throw new Error(json?.error || names[p] + ' 数据服务暂时不可用。')
  return json
}

async function getReport(q: Query, signal: AbortSignal, onReady: (id: Platform) => void): Promise<Result> {
  if (q.demo) {
    const response = await fetch('/replay/example.json', { signal })
    const entries: PlatformData[] = await response.json()
    const data =
      q.scope === 'cf' || q.scope === 'at' ? entries.filter((d) => d.platform === q.scope) : entries
    return { data, errors: [] }
  }
  const requests = PLATFORMS.filter((p) => q[p]).map(async (p) => {
    try {
      return await queryPlatform(q[p], p, signal)
    } finally {
      if (!signal.aborted) onReady(p)
    }
  })
  const results = await Promise.allSettled(requests)
  const data: PlatformData[] = [],
    errors: string[] = []
  for (const entry of results) {
    if (entry.status === 'fulfilled') data.push(entry.value)
    else
      errors.push(
        entry.reason instanceof TypeError ? '网络连接失败，请检查网络后重试。' : entry.reason.message,
      )
  }
  return { data, errors: [...new Set(errors)] }
}

function DataNotes({ close }: { close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog
      ref={ref}
      aria-labelledby="notes-title"
      onCancel={close}
      onClick={(e) => {
        if (e.target === e.currentTarget) close()
      }}
    >
      <article className="notes">
        <div>
          <h2 id="notes-title">数据说明</h2>
          <button aria-label="关闭" onClick={close}>
            <Icon name="close" size={22} />
          </button>
        </div>
        <h3>统计到哪一天？</h3>
        <p>
          从北京时间 2026 年 1 月 1 日起，到数据读取时为止，最晚统计到 12 月 31
          日。平台同步可能有延迟。对比去年同期时，两年都截止到相同的月、日和时刻。示例使用已保存的公开记录。
        </p>
        <h3>一道题会重复计数吗？</h3>
        <p>
          同一平台的同一题在年内通过多次，只计 1
          题，归入今年第一次通过的日期。往年做过、今年再次通过也计入。两站题数相加，同一天有提交只计 1
          个活跃日。
        </p>
        <h3>怎样计算通过率？</h3>
        <p>通过率是通过的提交次数除以总提交次数。例如，同一题提交 3 次，通过 1 次，提交通过率为 33.3%。</p>
        <h3>比赛和难度如何统计？</h3>
        <p>
          计分赛指平台记录了积分（Rating）变动的比赛。Codeforces 按积分更新时间统计，AtCoder
          按算法赛结束时间统计。两站积分和题目难度分开显示。AtCoder
          难度为社区估算，未定难度的题仍计入解题总数。
        </p>
        <h3>赛中用时从何时算起？</h3>
        <p>
          最快和最晚通过按开赛到该题第一次通过的间隔排列。另有一页统计同一题首次赛时提交到通过的间隔。平台没有记录读题时间，两种间隔都可能包含做其他题的时间。
        </p>
        <p>
          只看有开赛时间的正式参赛记录，排除虚拟赛、赛后练习和明确标为练习的场次。压线记录还需要已知比赛结束时间。时钟从左到右显示小时、分钟和秒。
        </p>
        <h3>数据来自哪里？</h3>
        <p>
          仅使用{' '}
          <a href="https://codeforces.com/apiHelp/methods" target="_blank" rel="noreferrer">
            Codeforces
          </a>
          、
          <a href="https://atcoder.jp/" target="_blank" rel="noreferrer">
            AtCoder
          </a>{' '}
          和{' '}
          <a href="https://kenkoooo.com/atcoder/" target="_blank" rel="noreferrer">
            AtCoder Problems
          </a>{' '}
          的公开记录。无需登录。查询结果在服务内存中缓存 10 分钟，报告网址包含所填 ID。
        </p>
      </article>
    </dialog>
  )
}

function Sky() {
  return (
    <div className="sky" aria-hidden="true">
      <img src="/replay/rooftop.webp" fetchPriority="high" alt="" />
      {[
        [8, 34],
        [15, 25],
        [19, 38],
        [24, 18],
        [28, 48],
        [33, 9],
        [38, 29],
        [56, 6],
        [64, 39],
        [69, 22],
        [74, 12],
        [79, 42],
        [84, 34],
        [92, 17],
        [95, 37],
        [4, 14],
        [21, 54],
        [76, 56],
        [70, 50],
        [29, 33],
        [62, 26],
        [72, 34],
      ].map(([x, y], i) => (
        <i
          key={i}
          className={i % 4 === 0 ? 'bright' : ''}
          style={{ left: x + '%', top: y + '%', animationDelay: -i * 0.56 + 's' }}
        />
      ))}
    </div>
  )
}

function App() {
  const [query, setQuery] = useState(readQuery)
  const [ids, setIds] = useState<Handles>({ cf: query.cf, at: query.at })
  const [duelOpen, setDuelOpen] = useState(false)
  const [notes, setNotes] = useState(false)
  const [result, setResult] = useState<Result>()
  const [message, setMessage] = useState('')
  const [finished, setFinished] = useState<Platform[]>([])
  const isRequest = Boolean(query.cf || query.at || query.demo)
  const loading = isRequest && !result
  const showing = result && result.data.length > 0
  const error = message || result?.errors.join(' ')
  const pending = PLATFORMS.filter((p) => query[p] && !finished.includes(p))
    .map((p) => names[p])
    .join('、')

  function change(next: Query) {
    setResult(undefined)
    setQuery(next)
    setFinished([])
    setMessage('')
    window.scrollTo(0, 0)
  }
  function navigate(url: string) {
    if (url !== location.pathname + location.search) history.pushState(null, '', url)
    change(readQuery())
  }
  const home = () => navigate('/replay/')
  useEffect(() => {
    function pop() {
      const next = readQuery()
      change(next)
      if (next.cf || next.at) setIds({ cf: next.cf, at: next.at })
    }
    window.addEventListener('popstate', pop)
    return () => window.removeEventListener('popstate', pop)
  }, [])
  useEffect(() => {
    if (!isRequest) return
    const controller = new AbortController()
    const signal = controller.signal
    getReport(query, signal, (id) => setFinished((prev) => [...prev, id]))
      .then((value) => {
        if (!signal.aborted) setResult(value)
      })
      .catch(() => {
        if (!signal.aborted) setResult({ data: [], errors: ['读取报告失败，请稍后重试。'] })
      })
    return () => controller.abort()
  }, [query, isRequest])

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (loading) return
    const params = new URLSearchParams()
    for (const p of PLATFORMS) {
      const id = ids[p].trim()
      if (!id) continue
      if (!validID(p, id)) {
        setMessage('请检查 ' + names[p] + ' 用户名，只需填写 ID，无需输入网址。')
        document.getElementById(p)?.focus()
        return
      }
      params.set(p, id)
    }
    if (!params.size) {
      setMessage('请至少填写一个平台的用户名。')
      document.getElementById('cf')?.focus()
      return
    }
    navigate('/replay/?' + params)
  }

  return (
    <div className={showing ? 'app reading' : 'app landing'}>
      {!showing && <Sky />}
      <header className="site-header">
        <button className="brand" onClick={home} aria-label="XCPC Replay 首页">
          <img src="/replay/trophy.svg" alt="" />
          XCPC Replay
        </button>
        <div className="site-tools">
          {!showing && (
            <a className="back-wiki" href="/">
              回到 AlgoWiki
            </a>
          )}
          <button className="info" onClick={() => setNotes(true)}>
            <Icon name="info" size={18} />
            数据说明
          </button>
          <span className="tool-divider" />
          <Sound paused={duelOpen} />
        </div>
      </header>
      {showing ? (
        <Report
          onDuelChange={setDuelOpen}
          data={result.data}
          demo={query.demo}
          errors={result.errors}
          home={home}
          retry={() => change({ ...query })}
        />
      ) : (
        <main className="start">
          <Title />
          <p className="tagline">输入任一平台的 ID，也可以同时填写两个</p>
          <div className="frame">
            <form onSubmit={submit}>
              {PLATFORMS.map((p) => (
                <label className="field" key={p}>
                  <span>
                    <PlatformIcon id={p} />
                    {names[p]}
                  </span>
                  <input
                    type="text"
                    aria-label={names[p] + ' 用户名'}
                    name={p}
                    id={p}
                    spellCheck="false"
                    autoComplete="off"
                    autoCapitalize="off"
                    maxLength={32}
                    placeholder="输入用户名"
                    value={ids[p]}
                    disabled={loading}
                    onChange={(e) => {
                      if (isRequest) home()
                      setMessage('')
                      setIds({ ...ids, [p]: e.target.value })
                    }}
                  />
                  {!!ids[p] && !loading && (
                    <button
                      type="button"
                      aria-label={'清空 ' + names[p]}
                      className="clear"
                      onClick={() => {
                        setIds({ ...ids, [p]: '' })
                        setMessage('')
                        if (isRequest) home()
                        document.getElementById(p)?.focus()
                      }}
                    >
                      <Icon name="close" size={16} />
                    </button>
                  )}
                </label>
              ))}
              {error && (
                <p className="input-error" role="alert">
                  {error}
                </p>
              )}
              <button className="generate" type="submit" disabled={loading}>
                {loading ? (
                  <>
                    <span className="loader" />
                    正在生成报告
                  </>
                ) : (
                  <>
                    <Play />
                    生成年度报告
                  </>
                )}
              </button>
            </form>
          </div>
          <div className="below-form">
            {loading ? (
              <div className="pending" role="status">
                <span>{pending ? '正在读取 ' + pending : '整理年度记录中'}…</span>
                <button onClick={home}>取消</button>
              </div>
            ) : (
              <button onClick={() => navigate('/replay/?demo=1')} className="example">
                <Icon name="eye" size={19} />
                查看示例报告
                <Icon name="right" size={16} />
              </button>
            )}
          </div>
        </main>
      )}
      {notes && <DataNotes close={() => setNotes(false)} />}
    </div>
  )
}

createRoot(document.getElementById('root')!).render(<App />)

// This entry point bypasses the main site's Vue router. Track the document once,
// never the handle, query string, chapter, polling request or challenge dialog.
void fetch('/api/site-visits/track/', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ path: '/replay/' }),
  credentials: 'omit',
  referrerPolicy: 'no-referrer',
  keepalive: true,
}).catch(() => {})

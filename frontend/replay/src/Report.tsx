import { useEffect, useMemo, useRef, useState, type CSSProperties } from 'react'
import { dayNumber, formatDate, names, type Platform, type PlatformData } from '../shared/model.ts'
import { number, problemKey, summarize, type Stats } from '../shared/analysis.ts'
import { memories, pad, timedFinishes, type Detail, type Fact, type Memory } from '../shared/memories.ts'
import { Icon, PlatformIcon, Play } from './Icons.tsx'
import { Figure, SceneArt, Spark } from './StoryArt.tsx'
import { Details, Popup } from './StoryDetails.tsx'
import { AwardBook, AwardPage, type AwardActions } from './AwardPage.tsx'
import { sheet, toneFor } from './sceneTheme.ts'
import { shareLink, isLoopback } from '../shared/share.ts'
import { ShareSettings, configuredAddress, localPreview } from './ShareSettings.tsx'
import { PrintReport } from './PrintReport.tsx'
import './report.css'
import './story.css'

type Props = { data: PlatformData[]; demo: boolean; errors: string[]; home: () => void; retry: () => void }
type View = Platform | 'all'
type Menu = 'address' | 'awards' | 'share' | 'directory' | 'accounts' | 'more' | 'warnings' | 'detail' | null
function LogPreview({ fact, stats }: { fact: Fact; stats: Stats }) {
  const p = fact.problem!
  const entries = stats.rows.filter((s) => problemKey(s) === p.key)
  return (
    <div className="mini-log" aria-label="提交结果">
      {entries.slice(0, 7).map((s, i) => (
        <span key={i} className={s.verdict === 'AC' ? 'passed' : ''}>
          {s.verdict}
        </span>
      ))}
      {entries.length > 7 && <span>+{entries.length - 7}</span>}
    </div>
  )
}
function Story({
  page,
  stats,
  data,
  pickFact,
  fact,
  open,
  actions,
  home,
}: {
  page: Memory
  stats: Stats
  data: PlatformData[]
  pickFact: (index: number) => void
  fact: Fact
  open: (detail: Detail) => void
  actions: AwardActions
  home: () => void
}) {
  const { scene } = page
  if (fact.awards) return <AwardPage awards={fact.awards} actions={actions} />
  const isTotal = scene === 'solved' && stats.solved.length > 0
  const clock = typeof fact.value === 'string' && fact.value.includes(':')
  const display = page.facts.length > 1
  return (
    <article className="story-page" aria-live="polite" aria-atomic="true">
      {display && scene === 'attempts' && (
        <div className="story-tabs ties">
          <button
            aria-label="上一道并列题"
            onClick={() => pickFact((page.facts.indexOf(fact) + page.facts.length - 1) % page.facts.length)}
          >
            <Icon name="back" size={16} />
          </button>
          <span>
            并列 {page.facts.indexOf(fact) + 1} / {page.facts.length}
          </span>
          <button
            aria-label="下一道并列题"
            onClick={() => pickFact((page.facts.indexOf(fact) + 1) % page.facts.length)}
          >
            <Icon name="back" size={16} />
          </button>
        </div>
      )}
      {display && scene !== 'attempts' && (
        <div className="story-tabs" role="group" aria-label="切换本页平台">
          {page.facts.map((option, i) => (
            <button key={i} aria-pressed={fact === option} onClick={() => pickFact(i)}>
              {option.platform ? (
                <>
                  <PlatformIcon id={option.platform} />
                  {names[option.platform]}
                </>
              ) : (
                '并列 ' + (i + 1)
              )}
            </button>
          ))}
        </div>
      )}
      <div className="memory" key={page.facts.indexOf(fact)}>
        <h1>{fact.title}</h1>
        <div className={'figure-row' + (clock ? ' is-time' : '')}>
          {isTotal && <Spark />}
          {fact.prefix && <span className="quantity">{fact.prefix}</span>}
          <Figure value={fact.value} />
          {fact.unit && <span className="quantity">{fact.unit}</span>}
          {isTotal && <Spark flip />}
        </div>
        {isTotal && (
          <div className="split-total">
            {data
              .filter((d) => d.submissions)
              .map((d) => (
                <span key={d.platform}>
                  <PlatformIcon id={d.platform} />
                  {names[d.platform]}{' '}
                  <b>{number(stats.solved.filter((p) => p.info.platform === d.platform).length)} 题</b>
                </span>
              ))}
          </div>
        )}
        {fact.progress != null && (
          <div className="memory-meter" aria-hidden="true">
            <span style={{ width: fact.progress * 100 + '%' }} />
          </div>
        )}
        {fact.subject && (
          <a className="memory-link" href={fact.subject.url} target="_blank" rel="noreferrer">
            <PlatformIcon id={fact.subject.platform} />
            <span>{fact.subject.title}</span>
            <Icon name="external" size={18} />
          </a>
        )}
        {(scene === 'attempts' || scene === 'persistence') && <LogPreview fact={fact} stats={stats} />}
        <p className="story-line">
          {fact.caption && (
            <>
              <b>{fact.caption}</b>
              {fact.text ? '　' : ''}
            </>
          )}
          {fact.text}
        </p>
        {fact.detail && (
          <button className="see-more" onClick={() => open(fact.detail!)}>
            {fact.action}
            <Icon name="right" size={16} />
          </button>
        )}

        {!stats.rows.length && !stats.contests && (
          <button className="see-more" onClick={home}>
            查询其他账号
          </button>
        )}
      </div>
    </article>
  )
}

function currentTitle(view: View, data: PlatformData[]) {
  const d = data.find((d) => d.platform === view) ?? data[0]
  return view === 'all' && data.length > 1 ? [...new Set(data.map((d) => d.handle))].join(' / ') : d.handle
}

export function Report({ data, demo, home, retry, errors }: Props) {
  const [view, setView] = useState<View>('all')
  const [current, setCurrent] = useState<string>(() => location.hash.slice(1))
  const [choice, setChoice] = useState(0)
  const [menu, setMenu] = useState<Menu>(null)
  const [allTasks, setAllTasks] = useState(false)
  const [detail, setDetail] = useState<Detail>('list')
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState('')
  const swipe = useRef<{ x: number; y: number } | undefined>(undefined)
  const suppressed = useRef(0)
  const root = useRef<HTMLElement>(null)
  const active = useMemo(
    () => (view === 'all' ? data : data.filter((d) => d.platform === view)),
    [view, data],
  )
  const stats = useMemo(() => summarize(active), [active])
  const finishes = useMemo(() => timedFinishes(stats.rows), [stats])
  const pages = useMemo(() => memories(stats, active, finishes), [stats, active, finishes])
  const index = Math.max(
    0,
    pages.findIndex((p) => p.scene === current),
  )
  const page = pages[index],
    fact = page.facts[choice] ?? page.facts[0]
  const warnings = [...errors, ...data.flatMap((d) => d.warnings.map((w) => names[d.platform] + ' · ' + w))]
  const last = index === pages.length - 1
  const title = currentTitle(view, active)
  const [address, setAddress] = useState(configuredAddress)
  const url = shareLink(address, active, demo)
  const awards = pages.at(-1)!.facts[0].awards!
  useEffect(() => {
    history.replaceState(null, '', location.pathname + location.search + '#' + page.scene)
    document.title = page.label + ' · ' + title + ' | XCPC Replay 2026'
    for (const item of pages.slice(index + 1, index + 3)) {
      const image = new Image()
      image.src = sheet(item.scene)
    }
    return () => {
      document.title = 'XCPC Replay · 2026 年度刷题报告'
    }
  }, [page, index, pages, title])
  function go(i: number) {
    if (i < 0) {
      home()
      return
    }
    if (i >= pages.length) i = 0
    setMenu(null)
    setCurrent(pages[i].scene)
    setChoice(0)
    root.current?.scrollTo(0, 0)
    window.scrollTo(0, 0)
  }
  useEffect(() => {
    function keyboard(e: KeyboardEvent) {
      if (document.querySelector('dialog[open]') || e.ctrlKey || e.metaKey || e.altKey || e.isComposing)
        return
      if (e.key === 'ArrowRight' || (e.key === ' ' && !(e.target as HTMLElement)?.closest('button, a')))
        go(index + 1)
      else if (e.key === 'ArrowLeft' && index > 0) go(index - 1)
      else if (e.key === 'Home') go(0)
      else if (e.key === 'End') go(pages.length - 1)
      else return
      e.preventDefault()
    }
    window.addEventListener('keydown', keyboard)
    return () => window.removeEventListener('keydown', keyboard)
  })
  useEffect(() => {
    if (!notice) return
    const timeout = setTimeout(() => setNotice(''), 3000)
    return () => clearTimeout(timeout)
  }, [notice])
  function open(d: Detail) {
    setAllTasks(menu === 'more')
    setDetail(d)
    setMenu('detail')
  }
  function close() {
    setMenu(null)
  }
  async function copyLink() {
    try {
      await navigator.clipboard.writeText(url)
      setNotice(isLoopback(url) ? '已复制本机链接，手机分享网址可在「更多」设置。' : '回顾链接已复制')
    } catch {
      setMenu('share')
    }
  }
  async function save(compact = false) {
    if (saving) return
    setSaving(true)
    try {
      const { savePoster } = await import('./poster.ts')
      await savePoster({ stats, data: active, pages, demo, partial: !!warnings.length, url, compact })
      setNotice(
        isLoopback(url)
          ? '图片已生成。二维码仅限本机，可在「更多」设置分享网址。'
          : compact
            ? '精简海报已生成'
            : '完整回顾长图已生成',
      )
    } catch {
      setNotice('图片导出失败，请重试或使用精简海报。')
    } finally {
      setSaving(false)
    }
  }
  const tone = toneFor(page.scene)
  const vars = {
    '--tone': tone,
    '--ink': 'color-mix(in srgb, ' + tone + ', white 36%)',
    '--depth': 'color-mix(in srgb, ' + tone + ', #35103c 40%)',
  } as CSSProperties
  return (
    <>
      <main
        ref={root}
        className="stories"
        data-scene={page.scene}
        style={vars}
        onTouchStart={(e) => {
          if (menu || e.touches.length !== 1) {
            swipe.current = undefined
            return
          }
          swipe.current = { x: e.touches[0].clientX, y: e.touches[0].clientY }
        }}
        onTouchEnd={(e) => {
          const start = swipe.current
          swipe.current = undefined
          if (!start || menu) return
          const delta = e.changedTouches[0].clientX - start.x
          if (
            Math.abs(delta) > 54 &&
            Math.abs(delta) > Math.abs(e.changedTouches[0].clientY - start.y) * 1.45
          ) {
            suppressed.current = performance.now() + 400
            go(delta > 0 ? Math.max(0, index - 1) : index + 1)
          }
        }}
        onClickCapture={(e) => {
          if (performance.now() < suppressed.current) {
            e.preventDefault()
            e.stopPropagation()
          }
        }}
      >
        <SceneArt key={page.scene} scene={page.scene} />
        <button
          className="current-user"
          onClick={() => setMenu('accounts')}
          aria-label={'查看账号和切换平台，当前 ' + title}
        >
          {demo && <span>示例</span>}
          <b>{title}</b>
          <Icon name="down" size={16} />
        </button>
        {!!warnings.length && (
          <button className="data-warning" onClick={() => setMenu('warnings')}>
            部分数据未获取 · 查看原因
          </button>
        )}
        <div
          className="story-stage"
          onClick={(e) => {
            if (
              (e.target as HTMLElement).closest('button,a') ||
              window.getSelection()?.toString() ||
              menu ||
              last
            )
              return
            go(index + 1)
          }}
        >
          <Story
            key={page.scene}
            page={page}
            fact={fact}
            stats={stats}
            data={active}
            pickFact={setChoice}
            open={open}
            actions={{
              pending: saving,
              exportImage: () => void save(),
              showAwards: () => setMenu('awards'),
              copyLink,
            }}
            home={home}
          />
        </div>
        <nav className="story-nav" aria-label="逐页回顾">
          <button className="chapters" onClick={() => setMenu('directory')} aria-label="打开目录">
            <svg width="19" height="19" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
              <path d="M1 1h6v6H1zM9 1h6v6H9zM1 9h6v6H1zM9 9h6v6H9z" />
            </svg>
            <span>目录</span>
            <b>
              {pad(index + 1)} / {pad(pages.length)}
            </b>
          </button>
          <div className="pager">
            <button
              className="prev"
              aria-label={index ? '上一页' : '返回首页'}
              title={index ? '上一页' : '返回首页'}
              onClick={() => go(index - 1)}
            >
              <Icon name="back" size={21} />
            </button>
            <button className="next" onClick={() => (pages.length === 1 ? home() : go(index + 1))}>
              {pages.length === 1 ? '返回首页' : last ? '再看一次' : '下一页'}
              <Play />
            </button>
          </div>
          <button className="options" onClick={() => setMenu('more')} aria-label="更多操作">
            <span>更多</span>
            <svg width="22" height="18" viewBox="0 0 21 18" fill="currentColor" aria-hidden="true">
              <path d="M2 7h4v4H2zM9 7h4v4H9zM16 7h4v4h-4z" />
            </svg>
          </button>
          <div className="page-track" role="group" aria-label="章节进度">
            {pages.map((p, i) => (
              <button
                title={p.label}
                key={p.scene}
                aria-current={i === index ? 'step' : undefined}
                aria-label={'第 ' + (i + 1) + ' 页，' + p.label}
                className={i <= index ? 'seen' : ''}
                onClick={() => go(i)}
              >
                <i />
              </button>
            ))}
          </div>
        </nav>
        {notice && (
          <div role="status" className="story-toast">
            {notice}
          </div>
        )}
      </main>

      {menu === 'address' && (
        <ShareSettings
          base={address}
          close={close}
          save={(value) => {
            setAddress(value)
            close()
            setNotice('分享网址已更新')
          }}
        />
      )}
      {menu === 'awards' && <AwardBook awards={awards} close={close} />}
      {menu === 'share' && (
        <Popup title="回顾链接" close={close} small>
          <p className="log-note">长按或选中下方网址即可复制。链接包含当前展示的用户名。</p>
          <a className="shared-url" href={url} target="_blank" rel="noreferrer">
            {url}
          </a>
        </Popup>
      )}
      {menu === 'directory' && (
        <Popup title="回顾目录" close={close}>
          <div className="directory">
            {pages.map((p, i) => (
              <button key={p.scene} aria-current={i === index ? 'step' : undefined} onClick={() => go(i)}>
                <span>{pad(i + 1)}</span>
                {p.label}
              </button>
            ))}
          </div>
        </Popup>
      )}
      {menu === 'accounts' && (
        <Popup small title="选择回顾范围" close={close}>
          <div className="action-list">
            {(data.length === 2 ? (['all', 'cf', 'at'] as View[]) : [data[0].platform]).map((v) => (
              <button
                key={v}
                aria-pressed={view === v || data.length === 1}
                onClick={() => {
                  setView(v)
                  setChoice(0)
                  setCurrent(page.scene)
                  close()
                }}
              >
                {v === 'all' ? <Icon name="chart" /> : <PlatformIcon id={v} />}{' '}
                {v === 'all' ? '双站合并' : names[v]}
                <small>{currentTitle(v, data)}</small>
                {(view === v || data.length === 1) && <Icon name="check" />}
              </button>
            ))}
            <button onClick={home}>
              <Icon name="back" />
              {demo ? '生成我的报告' : '更换用户'}
            </button>
          </div>
        </Popup>
      )}
      {menu === 'more' && (
        <Popup small title="更多操作" close={close}>
          <div className="action-list">
            <button
              onClick={() => {
                close()
                void save()
              }}
            >
              <Icon name="download" />
              导出完整长图
            </button>
            <button
              onClick={() => {
                close()
                void save(true)
              }}
              disabled={saving}
            >
              <Icon name="download" />
              保存精简海报
            </button>
            <button
              onClick={() => {
                close()
                void copyLink()
              }}
            >
              <Icon name="link" />
              复制回顾链接
            </button>
            {localPreview && (
              <button onClick={() => setMenu('address')}>
                <Icon name="link" />
                设置分享网址
              </button>
            )}
            <button onClick={() => setMenu('awards')}>
              <Icon name="check" />
              称号图鉴
            </button>
            <button
              onClick={() => {
                close()
                setTimeout(() => window.print(), 80)
              }}
            >
              <Icon name="book" />
              打印报告
            </button>
            {active.every((d) => d.submissions && d.rounds) && (
              <button onClick={() => open('compare')}>
                <Icon name="chart" />
                对比去年同期
              </button>
            )}
            {!!stats.rows.length && (
              <>
                <button onClick={() => open('calendar')}>
                  <Icon name="calendar" />
                  训练日历
                </button>
                <button onClick={() => open('review')}>
                  <Icon name="code" />
                  提交复盘
                </button>
                <button onClick={() => open('list')}>
                  <Icon name="search" />
                  全部题目与待补题
                </button>
              </>
            )}
            <button onClick={() => setMenu('accounts')}>
              <Icon name="down" />
              切换平台
            </button>
            <button onClick={home}>
              <Icon name="back" />
              {demo ? '生成我的报告' : '更换用户'}
            </button>
          </div>
          <p className="log-note">
            数据截至 2026 年 {formatDate(dayNumber(stats.asOf))}。点击画面、左右滑动或使用方向键翻页。
          </p>
        </Popup>
      )}
      {menu === 'warnings' && (
        <Popup title="部分数据不可用" close={close} small>
          {warnings.map((w) => (
            <p key={w}>{w}</p>
          ))}
          <div className="action-list">
            <button onClick={retry}>重试</button>
            <button onClick={home}>修改用户名</button>
          </div>
        </Popup>
      )}
      {menu === 'detail' && (
        <Details
          detail={detail}
          fact={allTasks ? { ...fact, filter: undefined } : fact}
          data={active}
          demo={demo}
          stats={stats}
          finishes={finishes}
          close={close}
        />
      )}
      <PrintReport data={active} demo={demo} warnings={warnings} />
    </>
  )
}

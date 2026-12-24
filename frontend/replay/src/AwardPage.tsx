import type { Awards } from '../shared/awards.ts'
import { Icon } from './Icons.tsx'
import { Spark } from './StoryArt.tsx'
import { Popup } from './StoryDetails.tsx'
import './awards.css'

function Laurel({ right = false }: { right?: boolean }) {
  return (
    <svg
      viewBox="0 0 36 58"
      className={'laurel' + (right ? ' right' : '')}
      shapeRendering="crispEdges"
      fill="#ffda60"
      aria-hidden="true"
    >
      <path
        d="M8 18h2v19H8zM10 35h2v5h-2zM12 39h2v4h-2zM14 42h3v3h-3zM17 45h4v2h-4zM21 47h4v2h-4zM25 49h6v2h-6z"
        fill="#dc8939"
      />
      <path d="M8 19V11h2V8h3V5h4V3h2v6h-2v4h-3v3h-3v3Z" />
      {[0, 1, 2, 3].map((i) => (
        <g key={i} transform={'rotate(' + -i * 21 + ' 34 24)'}>
          <path d="M8 28H5v-3H3v-4H2v-6h2v2h2v3h2z" />
          <path d="M11 28v-6h2v-3h3v-2h3v4h-2v3h-3v2h-2v2Z" fill="#ffed9e" />
        </g>
      ))}
    </svg>
  )
}
function Crown() {
  return (
    <svg
      className="award-crown"
      width="58"
      viewBox="0 0 30 22"
      aria-hidden="true"
      shapeRendering="crispEdges"
    >
      <path d="M1 5h4v2h3v2h2V6h2V3h2V1h2v2h2v3h2v3h2V7h3V5h4v6h-2v6H3v-6H1ZM4 18h22v3H4z" fill="#e98525" />
      <path d="M1 4h3v2h3v2h3V5h2V3h2V0h2v3h2v2h2v3h3V6h3V4h3v5h-2v6H3V9H1ZM4 17h22v2H4z" fill="#ffdb54" />
      <path d="M14 7h2v2h2v3h-2v1h-2v-1h-2V9h2z" fill="#ff7351" />
      <path d="M1 4h3v3H1zM26 4h3v3h-3zM14 0h2v3h-2zM4 11h2v4H4zM4 17h17v1H4z" fill="#fff3ad" />
    </svg>
  )
}
export type AwardActions = {
  pending: boolean
  exportImage: () => void
  copyLink: () => void
  showAwards: () => void
  challenge: () => void
}
export function AwardPage({ awards, actions }: { awards: Awards; actions: AwardActions }) {
  const hidden = awards.hidden.flatMap((s) => (s.award ? [s.award] : []))
  return (
    <article className="award-page" aria-live="polite">
      <Crown />
      <h1>你的 2026 年度称号</h1>
      <div className="title-medal">
        <Laurel />
        <strong>{awards.primary.name}</strong>
        <Laurel right />
      </div>
      <p>{awards.primary.reason}</p>
      <button className="award-book" onClick={actions.showAwards}>
        <Spark />
        称号图鉴
        <span>
          隐藏 {hidden.length} / {awards.hidden.length}
        </span>
        <Icon name="right" size={15} />
      </button>
      <button className="challenge-start" onClick={actions.challenge}>
        <svg
          viewBox="0 0 24 24"
          width="22"
          height="22"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M2 2l5 1 12 13-3 3L3 7zM13 20l7-7m-3 4 5 5M15 6l3-3 4-1-1 5-3 3m-8 5-4 4-2-2 4-4M4 13l7 7m-4-3-5 5" />
        </svg>
        挑战宿傩
      </button>
      <div className="award-actions">
        <button className="export-review" onClick={actions.exportImage} disabled={actions.pending}>
          <Icon name="download" size={20} />
          {actions.pending ? '生成长图中…' : '导出完整长图'}
        </button>
        <button className="copy-share" onClick={actions.copyLink}>
          <Icon name="link" />
          复制首页链接
        </button>
      </div>
    </article>
  )
}

export function AwardBook({ awards, close }: { awards: Awards; close: () => void }) {
  return (
    <Popup title="称号图鉴" close={close} small>
      <section className="award-index">
        <h3>隐藏称号</h3>
        {awards.hidden.map(({ award, hint }, i) => (
          <div key={hint} className={award ? 'unlocked' : 'locked'}>
            <b>{award?.name ?? '未解锁 ' + (i + 1)}</b>
            <span>{award?.reason ?? hint}</span>
          </div>
        ))}
        <h3>今年获得的称号</h3>
        <p>按当前平台的成绩匹配。最突出的记录决定年度称号。</p>
        {awards.earned.map(({ name, reason }, i) => (
          <div key={name} className={i === 0 ? 'primary' : ''}>
            <b>{name}</b>
            <span>{reason}</span>
          </div>
        ))}
      </section>
    </Popup>
  )
}

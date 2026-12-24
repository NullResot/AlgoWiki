import { useEffect, useRef } from 'react'
import { scenes, type Scene } from '../shared/memories.ts'
import { sheet } from './sceneTheme.ts'
import { animateScene } from './animation.ts'

// The viewport sees one quadrant. A narrow bleed protects against rounding on odd-sized displays.
export function SceneArt({ scene }: { scene: Scene }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const tile = scenes.indexOf(scene) % 4
  useEffect(() => animateScene(canvas.current!, scene), [scene])
  return (
    <div className="scenery" aria-hidden="true">
      <div
        className="illustration"
        style={{
          backgroundImage: 'url(' + sheet(scene) + ')',
          backgroundPosition: (tile % 2 ? '99%' : '1%') + ' ' + (tile > 1 ? '99%' : '1%'),
        }}
      />
      <canvas ref={canvas} />
    </div>
  )
}

const glyph: Record<string, string> = {
  '0': 'M1 0H7V1H8V9H7V10H1V9H0V1H1ZM2 2V6H3V5H4V4H5V3H6V2ZM6 8V5H5V6H4V7H3V8Z',
  '1': 'M3 0H5V8H7V10H1V8H3V3H1V2H2V1H3Z',
  '2': 'M1 0H7V1H8V4H7V5H5V6H3V7H2V8H8V10H0V7H1V6H2V5H4V4H6V2H2V3H0V1H1Z',
  '3': 'M1 0H7V1H8V4H7V6H8V9H7V10H1V9H0V7H2V8H6V6H3V4H6V2H2V3H0V1H1Z',
  '4': 'M4 0H7V6H8V8H7V10H5V8H0V4H1V3H2V2H3V1H4ZM5 2H4V3H3V4H2V6H5Z',
  '5': 'M0 0H8V2H2V4H7V5H8V9H7V10H0V8H6V6H0Z',
  '6': 'M2 0H7V2H3V3H2V4H7V5H8V9H7V10H1V9H0V2H1V1H2ZM2 6V8H6V6Z',
  '7': 'M0 0H8V4H7V5H6V6H5V7H4V10H2V6H3V5H4V4H5V3H6V2H2V3H0Z',
  '8': 'M1 0H7V1H8V4H7V6H8V9H7V10H1V9H0V6H1V4H0V1H1ZM2 2V4H6V2ZM2 6V8H6V6Z',
  '9': 'M1 0H7V1H8V8H7V9H6V10H1V8H5V7H6V6H1V5H0V1H1ZM2 2V4H6V2Z',
  ':': 'M0 2H2V4H0ZM0 6H2V8H0Z',
  '+': 'M0 4H3V1H5V4H8V6H5V9H3V6H0Z',
  '-': 'M1 4H7V6H1Z',
}
export function Figure({ value }: { value: number | string }) {
  const chars = String(value).split('')
  if (chars.some((c) => !glyph[c])) return <strong className="word-value">{value}</strong>
  let width = 0
  const paths = chars.map((c, i) => {
    const start = width
    width += (c === ':' ? 2 : 8) + 1.5
    return (
      <g key={i} transform={'translate(' + start + ' 0)'}>
        <g className="digit" style={{ animationDelay: i * 36 + 'ms' }}>
          <path d={glyph[c]} transform="translate(0 1.1)" fill="#02081f" stroke="#02081f" strokeWidth=".6" />
          <path d={glyph[c]} transform="translate(0 .65)" fill="var(--depth)" />
          <path d={glyph[c]} fill="url(#figure-color)" />
        </g>
      </g>
    )
  })
  return (
    <strong className={'pixel-value' + (chars.length > 5 ? ' clock-value' : '')}>
      <span className="sr-only">{value}</span>
      <svg
        aria-hidden="true"
        viewBox={'-.45 -.4 ' + (width - 0.6) + ' 12'}
        shapeRendering="crispEdges"
        fillRule="evenodd"
      >
        <defs>
          <linearGradient id="figure-color" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#fff" />
            <stop offset="10%" stopColor="var(--ink)" />
            <stop offset="50%" stopColor="var(--ink)" />
            <stop offset="50%" stopColor="var(--tone)" />
            <stop offset="100%" stopColor="var(--tone)" />
          </linearGradient>
        </defs>
        {paths}
      </svg>
    </strong>
  )
}

export function Spark({ flip = false }: { flip?: boolean }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 28 28"
      className={'spark' + (flip ? ' flip' : '')}
      fill="currentColor"
    >
      <path d="M10 5H14V11H17V14H23V18H17V21H14V27H10V21H7V18H1V14H7V11H10Z" />
      <path d="M22 0H24V3H27V5H24V8H22V5H19V3H22Z" />
    </svg>
  )
}

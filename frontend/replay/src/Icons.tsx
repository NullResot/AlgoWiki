import { useId } from 'react'
import type { Platform } from '../shared/model.ts'

export function PlatformIcon({ id }: { id: Platform }) {
  const laurel = useId()
  return id === 'cf' ? (
    <svg className="platform-icon" viewBox="0 0 26 26" aria-hidden="true">
      <rect x="1" y="9" width="6.6" height="14" rx="1.4" fill="#FFD348" />
      <rect x="9.6" y="3" width="6.7" height="20" rx="1.4" fill="#3B96FF" />
      <rect x="18.3" y="6.5" width="6.6" height="16.5" rx="1.4" fill="#FF5369" />
    </svg>
  ) : (
    <svg className="platform-icon" viewBox="0 0 28 28" aria-hidden="true" fill="currentColor">
      <g id={laurel}>
        <path d="M13.4 25.5Q2 22.5 2.7 11Q3 21 13.4 25.5M3 11Q1 7 5 4Q5 8 3 11M2.8 15Q-.5 13 .3 9Q3 10.6 2.8 15M4 18.5Q.5 18 .5 14Q4 15.2 4 18.5M6 22Q2 22 1 18Q5 18.4 6 22M10 24.5Q6 26 4 22Q8 21.6 10 24.5M3 14Q3 11 6 9Q6 12 3 14M4.4 18Q3.6 15 6 13Q7 16 4.4 18M7 21Q5 19 6.6 16Q8 17 7 21M10 23Q8 22 8 19.5Q10 20 10 23" />
      </g>
      <use href={'#' + laurel} transform="translate(28 0) scale(-1 1)" />
      <path
        d="M7.6 18.7V17.6H9L13.4 5.5H15.6L20 17.6H21V18.7H15V17.6H16.6L15.6 14.5H11.7L10.7 17.6H12.2V18.7ZM12.1 13.2H15.2L13.7 8.6Z"
        fillRule="evenodd"
      />
      <path d="M7 3.3 16.5 1l5 2.6-4.3 1V8l-1.1-.6V4.9L13 5.4Z" />
    </svg>
  )
}

const paths = {
  info: 'M12 11v5m0-9v.2M21.3 12a9.3 9.3 0 1 1-18.6 0 9.3 9.3 0 1 1 18.6 0',
  eye: 'M1.5 12S5 5.5 12 5.5 22.5 12 22.5 12 19 18.5 12 18.5 1.5 12 1.5 12ZM15 12A3 3 0 1 1 9 12 3 3 0 1 1 15 12Z',
  right: 'm9 6 6 6-6 6',
  back: 'M20 12H4m7-7-7 7 7 7',
  close: 'm6 6 12 12M18 6 6 18',
  link: 'M9 15l6-6m-5 0 3.3-3.4a4.4 4.4 0 0 1 6.3 6.3l-3.3 3.3M8 9 4.5 12.5a4.4 4.4 0 0 0 6.3 6.3l3.5-3.5',
  download: 'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
  external: 'M7 17 18 6M7 6h11v11',
  calendar: 'M3 5h18v16H3ZM3 10h18M8 3v4m8-4v4M7 14h1m3 0h1m3 0h1m-9 3h1m3 0h1',
  chart: 'M3 4v16h18M6 15l4-5 3.5 2.5 7-8M16 4h5v5',
  mountain: 'm2 19 9-15 5 8 2.5-3L23 19ZM7 11l3 1 2-2 3 2',
  code: 'm7 7-5 5 5 5m10-10 5 5-5 5M14 4l-4 16',
  book: 'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5Q17 3 12 6v14',
  check: 'm4 13 5 5L20 6',
  up: 'M12 20V4m-7 7 7-7 7 7',
  down: 'm6 9 6 6 6-6',
  search: 'M16 16l5 5M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0',
}
export function Icon({ name, size = 18 }: { name: keyof typeof paths; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={paths[name]} />
    </svg>
  )
}

export function Speaker({ enabled }: { enabled: boolean }) {
  return (
    <svg width="23" height="23" viewBox="0 0 22 22" fill="currentColor" aria-hidden="true">
      <path d="M1 8H5V6H7V4H9V3H11V19H9V18H7V16H5V14H1Z" />
      <path
        d={
          enabled
            ? 'M13 7H15V9H16V13H15V15H13V13H14V9H13ZM16 4H18V6H20V8H21V14H20V16H18V18H16V16H17V14H19V8H17V6H16Z'
            : 'M14 8H16V10H18V8H20V10H18V12H20V14H18V12H16V14H14V12H16V10H14Z'
        }
      />
    </svg>
  )
}

export function Play() {
  return (
    <svg width="19" height="20" viewBox="0 0 18 18" aria-hidden="true" fill="currentColor">
      <path d="M2 1H5V3H8V5H11V7H14V8H16V10H14V11H11V13H8V15H5V17H2Z" />
    </svg>
  )
}

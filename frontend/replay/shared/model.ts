export const YEAR = 2026
export const ZONE = 8 * 3600
export const DAY = 86400
export const PREVIOUS_START = Date.UTC(YEAR - 1, 0, 1) / 1000 - ZONE
export const START = Date.UTC(YEAR, 0, 1) / 1000 - ZONE
export const END = Date.UTC(YEAR + 1, 0, 1) / 1000 - ZONE
export const PLATFORMS = ['cf', 'at'] as const
export type Platform = (typeof PLATFORMS)[number]
export const names = { cf: 'Codeforces', at: 'AtCoder' }
export type Handles = Record<Platform, string>
export function validID(platform: Platform, value: string) {
  return (platform === 'cf' ? /^[a-zA-Z0-9_.-]{1,32}$/ : /^[a-zA-Z0-9_]{1,32}$/).test(value)
}

export interface Submission {
  platform: Platform
  time: number
  problem: string
  contest: string
  title: string
  lang: string
  verdict: string
  difficulty?: number
  tags?: string[]
  inContest?: boolean
  contestStart?: number
  contestEnd?: number
  contestName?: string
  submissionId?: number
}

export interface Round {
  id: string
  name: string
  time: number
  rank: number
  before: number
  after: number
}

export interface PlatformData {
  platform: Platform
  handle: string
  fetchedAt: number
  submissions: Submission[] | null
  rounds: Round[] | null
  warnings: string[]
}

export function dayNumber(time: number) {
  return Math.floor((time - START) / DAY)
}

export function dateOf(day: number) {
  return new Date((START + ZONE + day * DAY) * 1000)
}

export function formatDate(day: number) {
  const date = dateOf(day)
  return date.getUTCMonth() + 1 + ' 月 ' + date.getUTCDate() + ' 日'
}

export function contestLink(platform: Platform, id: string) {
  if (platform === 'at') return 'https://atcoder.jp/contests/' + encodeURIComponent(id)
  return 'https://codeforces.com/' + (Number(id) >= 100000 ? 'gym/' : 'contest/') + encodeURIComponent(id)
}

export function problemLink(s: Submission) {
  return (
    contestLink(s.platform, s.contest) +
    (s.platform === 'cf' ? '/problem/' : '/tasks/') +
    encodeURIComponent(s.problem)
  )
}

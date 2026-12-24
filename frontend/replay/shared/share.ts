import type { PlatformData } from './model.ts'

/** Build a link to the start of the same report, using only the visible platforms. */
export function shareLink(base: string, data: Pick<PlatformData, 'platform' | 'handle'>[], demo: boolean) {
  const url = new URL(base)
  if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password)
    throw new Error('无效的网站地址')
  url.hash = ''
  url.search = ''
  if (demo) url.searchParams.set('demo', data.length === 1 ? data[0].platform : '1')
  else for (const entry of data) url.searchParams.set(entry.platform, entry.handle)
  return url.href
}

export function isLoopback(url: string) {
  const host = new URL(url).hostname
  return (
    host === 'localhost' ||
    host.endsWith('.localhost') ||
    host === '[::1]' ||
    host === '0.0.0.0' ||
    host.startsWith('127.')
  )
}

export function siteBase(input: string) {
  const url = new URL(input)
  if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password || url.search || url.hash) {
    throw new Error('请填写网站的完整地址，不要附加参数。')
  }
  return url.href
}

import type { Platform } from '../shared/model.ts'

// Django starts a bounded background job on a cache miss. Wait outside the web worker.
export async function getRecords(platform: Platform, id: string, signal: AbortSignal, year = 2026) {
  const url = '/api/replay/?' + new URLSearchParams({ id, platform, year: String(year) })
  const deadline = Date.now() + 150000
  while (!signal.aborted && Date.now() < deadline) {
    const res = await fetch(url, { signal, cache: 'no-store' })
    if (res.status !== 202) return res
    await new Promise<void>((resolve, reject) => {
      const abort = () => {
        clearTimeout(timer)
        reject(signal.reason)
      }
      const timer = setTimeout(() => {
        signal.removeEventListener('abort', abort)
        resolve()
      }, 1400)
      signal.addEventListener('abort', abort, { once: true })
    })
  }
  if (signal.aborted) throw signal.reason
  throw new Error('查询耗时较长，请稍后重试。')
}

export const samplePath = '/replay/example.json'

import { getRecords, samplePath } from '../query.ts'
import type { PlatformData } from '../../shared/model.ts'
import { compareToTourist } from '../../shared/duel.ts'

export async function resolveMatch(player: PlatformData[], demo: boolean, signal: AbortSignal) {
  // The demo is itself a saved tourist report. Do not compare one version of the same user against another.
  if (demo || player.every((p) => p.handle.toLowerCase() === 'tourist')) {
    return { result: compareToTourist(player, player), snapshot: demo }
  }
  const live = new AbortController()
  const stop = () => live.abort()
  const timer = setTimeout(stop, 12500)
  signal.addEventListener('abort', stop, { once: true })
  try {
    const opponent = await Promise.all(
      player.map(async (entry) => {
        if (entry.handle.toLowerCase() === 'tourist') return entry
        const response = await getRecords(entry.platform, 'tourist', live.signal)
        if (!response.ok) throw new Error('读取对手数据失败')
        const record: PlatformData = await response.json()
        if (record.platform !== entry.platform || !record.rounds || !record.submissions)
          throw new Error('对手数据不完整')
        return record
      }),
    )
    return { result: compareToTourist(player, opponent), snapshot: false }
  } catch (error) {
    if (signal.aborted) throw error
    stop()
    const response = await fetch(samplePath, { signal })
    if (!response.ok) throw new Error('对手记录暂时不可用')
    return { result: compareToTourist(player, await response.json()), snapshot: true }
  } finally {
    clearTimeout(timer)
    signal.removeEventListener('abort', stop)
  }
}

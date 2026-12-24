import { useEffect, useState } from 'react'
import { Speaker } from './Icons.tsx'

function play() {
  const context = new AudioContext()
  const chords = [
    [48, 55, 59, 64],
    [45, 52, 55, 60],
    [41, 48, 52, 57],
    [43, 50, 57, 59],
  ]
  const melody = [
    76, 0, 79, 0, 83, 81, 79, 0, 76, 0, 72, 0, 0, 71, 72, 0, 69, 0, 76, 0, 79, 0, 76, 0, 74, 0, 71, 0, 72, 0,
    0, 0,
  ]
  function note(key: number, time: number, duration: number, lead: boolean) {
    const oscillator = context.createOscillator()
    const gain = context.createGain()
    oscillator.type = lead ? 'square' : 'triangle'
    oscillator.frequency.value = 440 * 2 ** ((key - 69) / 12)
    gain.gain.setValueAtTime(0, time)
    gain.gain.linearRampToValueAtTime(lead ? 0.021 : 0.062, time + 0.018)
    gain.gain.exponentialRampToValueAtTime(0.0001, time + duration)
    oscillator.connect(gain).connect(context.destination)
    oscillator.start(time)
    oscillator.stop(time + duration)
  }
  let beat = 0
  let next = context.currentTime
  function schedule() {
    while (next < context.currentTime + 0.6) {
      const key = chords[Math.floor(beat / 8)][[0, 1, 2, 3, 2, 1, 3, 1][beat % 8]]
      note(key, next, 1, false)
      if (melody[beat]) note(melody[beat], next, 1.35, true)
      beat = (beat + 1) % melody.length
      next += 0.33
    }
  }
  schedule()
  const timer = setInterval(schedule, 300)
  return () => {
    clearInterval(timer)
    void context.close()
  }
}

export function Sound({ paused }: { paused: boolean }) {
  const [enabled, setEnabled] = useState(false)
  useEffect(() => {
    if (enabled && !paused) return play()
  }, [enabled, paused])
  const title = enabled ? '关闭背景音乐' : '开启背景音乐'
  if (!window.AudioContext) return null
  return (
    <button
      type="button"
      className="sound"
      aria-pressed={enabled}
      aria-label={title}
      title={title}
      onClick={() => setEnabled(!enabled)}
    >
      <Speaker enabled={enabled} />
    </button>
  )
}

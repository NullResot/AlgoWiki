import { useEffect, useRef, useState } from 'react'
import { Icon, Speaker } from '../Icons.tsx'

// A site-provided audio source can play immediately on the user's challenge gesture.
// Otherwise keep the Apple Music player visible on demand with its own playback controls.
const audioURL: string | undefined = import.meta.env.VITE_REPLAY_DUEL_AUDIO

function OfficialPlayer() {
  const [open, setOpen] = useState(false)
  return (
    <div className="duel-track-player">
      <button aria-label="打开雨愛播放器" aria-expanded={open} onClick={() => setOpen(!open)}>
        <span aria-hidden="true">♫</span>雨愛 · 楊丞琳
        <Icon name={open ? 'up' : 'down'} size={14} />
      </button>
      <div className="duel-embed" hidden={!open}>
        <iframe
          title="楊丞琳《雨愛》Apple Music 播放器"
          allow="autoplay *; encrypted-media *"
          referrerPolicy="no-referrer"
          height="180"
          width="100%"
          src="https://embed.music.apple.com/cn/album/347295255?i=347295290"
        />
        <div className="player-actions">
          <a href="https://music.apple.com/cn/song/347295290" target="_blank" rel="noreferrer">
            在 Apple Music 打开
            <Icon name="external" size={14} />
          </a>
          <button onClick={() => setOpen(false)}>收起</button>
        </div>
      </div>
    </div>
  )
}

export function RainLove() {
  const audio = useRef<HTMLAudioElement>(null)
  const [playing, setPlaying] = useState(false)
  const [unavailable, setUnavailable] = useState(false)
  useEffect(() => {
    const music = audio.current
    if (!music) return
    music.volume = 0.45
    void music.play().catch(() => setPlaying(false))
    return () => music.pause()
  }, [])
  if (!audioURL || unavailable) return <OfficialPlayer />
  return (
    <div className="duel-track-player">
      <audio
        ref={audio}
        src={audioURL}
        loop
        onPlaying={() => setPlaying(true)}
        onPause={() => setPlaying(false)}
        onError={() => setUnavailable(true)}
      />
      <button
        aria-label={playing ? '暂停雨愛' : '播放雨愛'}
        aria-pressed={playing}
        onClick={() => {
          const music = audio.current
          if (!music) return
          if (music.paused) void music.play().catch(() => setUnavailable(true))
          else music.pause()
        }}
      >
        <Speaker enabled={playing} />
        雨愛 · 楊丞琳
      </button>
    </div>
  )
}

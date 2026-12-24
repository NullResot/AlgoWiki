import { useState } from 'react'
import { isLoopback, siteBase } from '../shared/share.ts'
import { Popup } from './StoryDetails.tsx'

const key = 'xcpc-replay.public-url'
export const localPreview = isLoopback(location.href)
export function configuredAddress() {
  try {
    const setting = localPreview ? localStorage.getItem(key) : null
    const base = setting || import.meta.env.VITE_PUBLIC_URL
    if (base) return siteBase(base)
  } catch {
    /* Storage may be unavailable in a private browser. */
  }
  return 'https://www.algowiki.cn/replay/'
}
export function ShareSettings({
  base,
  save,
  close,
}: {
  base: string
  save: (value: string) => void
  close: () => void
}) {
  const [address, setAddress] = useState(isLoopback(base) ? '' : base)
  const [error, setError] = useState('')
  return (
    <Popup title="分享网址" close={close} small>
      <form
        className="share-settings"
        onSubmit={(e) => {
          e.preventDefault()
          let normalized = ''
          try {
            normalized = siteBase(address.trim())
            if (isLoopback(normalized)) throw new Error()
          } catch {
            setError('请填写带 https:// 的网站地址，不要附加用户名或参数。')
            return
          }
          try {
            localStorage.setItem(key, normalized)
          } catch {
            /* Retain in memory for this visit. */
          }
          save(normalized)
        }}
      >
        <label htmlFor="public-site">已部署本网站的公网地址</label>
        <input
          id="public-site"
          type="url"
          placeholder="https://…"
          required
          value={address}
          onChange={(e) => {
            setAddress(e.target.value)
            setError('')
          }}
        />
        <p className="log-note">
          只影响此浏览器在本机生成的链接和二维码。网址会自动附上当前展示的账号。请确认该地址已运行这份网站。
        </p>
        {error && (
          <p className="input-error" role="alert">
            {error}
          </p>
        )}
        <div>
          <button
            type="button"
            onClick={() => {
              try {
                localStorage.removeItem(key)
              } catch {}
              save(configuredAddress())
            }}
          >
            恢复默认
          </button>
          <button className="save" type="submit">
            保存网址
          </button>
        </div>
      </form>
    </Popup>
  )
}

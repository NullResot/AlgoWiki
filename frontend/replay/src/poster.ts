import { REPLAY_HOME } from '../shared/share.ts'
import QRCode from 'qrcode'
import { competition, number, signed, type Stats } from '../shared/analysis.ts'
import { dayNumber, formatDate, names, type PlatformData } from '../shared/model.ts'
import { pad, scenes, type Fact, type Memory, type Scene } from '../shared/memories.ts'
import { sheet, toneFor } from './sceneTheme.ts'

export interface ExportOptions {
  stats: Stats
  data: PlatformData[]
  pages: Memory[]
  demo: boolean
  partial: boolean
  compact: boolean
}
const WIDTH = 1080
const white = '#f6f8ff',
  gold = '#ffdb65',
  light = '#c6d4f7',
  night = '#090f2c'
const family = '"PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", sans-serif'
const font = (px: number, bold = false) => (bold ? 'bold ' : '') + px + 'px ' + family

async function loadImage(src: string) {
  const img = new Image()
  img.src = src
  await img.decode()
  return img
}

// Wrap identifiers as well as CJK characters. Never crop a problem name or a share URL.
function wrap(ctx: CanvasRenderingContext2D, text: string, width: number, size: number, bold = false) {
  ctx.font = font(size, bold)
  const lines: string[] = []
  let line = ''
  for (const token of text.match(/[A-Za-z0-9_]+|./gu) ?? []) {
    if (ctx.measureText(line + token).width <= width) {
      line += token
      continue
    }
    if (line.trim()) lines.push(line.trim())
    line = ''
    for (const c of token.trimStart()) {
      if (ctx.measureText(line + c).width > width) {
        lines.push(line)
        line = ''
      }
      line += c
    }
  }
  if (line.trim()) lines.push(line.trim())
  return lines
}

function metric(f: Fact) {
  return [f.prefix, f.value, f.unit].filter((v) => v != null).join(' ')
}

function layout(ctx: CanvasRenderingContext2D, pages: Memory[]) {
  return pages
    .filter((p) => p.scene !== 'finale')
    .map((page, i) => {
      const segments = page.facts.map((f) => {
        const platform = f.platform ?? f.subject?.platform
        const measured = metric(f)
        const size = measured.length > 12 ? 38 : measured.length > 7 ? 49 : 57
        const title = f.subject ? wrap(ctx, f.subject.title, 895, 32, true) : []
        const context = wrap(ctx, [f.caption, f.text].filter(Boolean).join('　'), 908, 29)
        return {
          platform,
          measured,
          size,
          title,
          context,
          height: 90 + title.length * 45 + context.length * 42,
        }
      })
      return { page, i, segments, height: 114 + segments.reduce((n, f) => n + f.height, 0) }
    })
}

function paintQR(
  ctx: CanvasRenderingContext2D,
  url: string,
  x: number,
  y: number,
  side: number,
  scale: number,
) {
  const { modules } = QRCode.create(url, { errorCorrectionLevel: 'Q' })
  // Draw in output pixels with a four-module white margin to avoid blurred QR edges.
  ctx.save()
  ctx.resetTransform()
  const pitch = Math.max(1, Math.floor((side * scale) / (modules.size + 8)))
  const size = (modules.size + 8) * pitch
  const left = Math.round((x + side / 2) * scale - size / 2),
    top = Math.round((y + side / 2) * scale - size / 2)
  ctx.fillStyle = '#fff'
  ctx.fillRect(left, top, size, size)
  ctx.fillStyle = '#030619'
  for (let r = 0; r < modules.size; r++)
    for (let c = 0; c < modules.size; c++) {
      if (modules.get(r, c)) ctx.fillRect(left + (c + 4) * pitch, top + (r + 4) * pitch, pitch, pitch)
    }
  ctx.restore()
}

export async function savePoster({ stats: s, data, pages, partial, demo, compact }: ExportOptions) {
  const awards = pages.at(-1)?.facts[0].awards
  if (!awards) throw new Error('Missing award')
  const canvas = document.createElement('canvas')
  const ctx = canvas.getContext('2d', { alpha: false })!
  await document.fonts.ready
  const sections = layout(ctx, compact ? [] : pages)
  const files = new Set([
    '/replay/trophy.svg',
    sheet('finale'),
    ...sections.map(({ page }) => sheet(page.scene)),
  ])
  const images = new Map(
    await Promise.all([...files].map(async (file) => [file, await loadImage(file)] as const)),
  )
  const bonus = awards.hidden.flatMap((h) => (h.award ? [h.award] : []))
  const coverH = 610
  const overviewH = 219 + (s.rows.length ? 286 : 0) + data.length * 113
  const urls = wrap(ctx, REPLAY_HOME, 620, 27)
  const endH = Math.max(388, 235 + urls.length * 38)
  const hiddenH = bonus.length ? 104 + bonus.length * 68 : 0
  const height = coverH + overviewH + sections.reduce((sum, c) => sum + c.height, 0) + hiddenH + endH
  const scale = Math.min(1, 15000 / height, Math.sqrt(12500000 / (height * WIDTH)))
  canvas.width = Math.floor(WIDTH * scale)
  canvas.height = Math.ceil(height * scale)
  ctx.scale(scale, scale)
  ctx.imageSmoothingEnabled = false
  function label(
    text: string,
    x: number,
    y: number,
    size: number,
    fill = white,
    bold = false,
    max = 960,
    align: CanvasTextAlign = 'left',
  ) {
    ctx.font = font(size, bold)
    ctx.fillStyle = fill
    ctx.textAlign = align
    ctx.fillText(text, x, y, max)
  }
  function rect(x: number, y: number, w: number, h: number, fill: string | CanvasGradient) {
    ctx.fillStyle = fill
    ctx.fillRect(x, y, w, h)
  }
  function scene(id: Scene, y: number, h: number, cover = false) {
    const img = images.get(sheet(id))!
    const idx = scenes.indexOf(id) % 4
    const w = img.naturalWidth / 2,
      hh = img.naturalHeight / 2
    const targetW = Math.min(WIDTH, Math.max(685, h * 1.78))
    const cropH = Math.min(hh - 8, (h / targetW) * w)
    const dx = WIDTH - targetW
    rect(0, y, WIDTH, h, night)
    ctx.drawImage(
      img,
      (idx % 2) * w + 4,
      (idx > 1 ? hh : 0) + hh - cropH - 4,
      w - 8,
      cropH,
      dx,
      y,
      targetW,
      h,
    )
    if (cover) {
      const fade = ctx.createLinearGradient(0, y, 0, y + h)
      fade.addColorStop(0, '#050b2a63')
      fade.addColorStop(0.57, '#07113535')
      fade.addColorStop(0.82, '#080e271a')
      fade.addColorStop(1, night)
      rect(0, y, WIDTH, h, fade)
    } else {
      const fade = ctx.createLinearGradient(dx, y, WIDTH, y)
      fade.addColorStop(0, night)
      fade.addColorStop(0.39, '#090f2cf5')
      fade.addColorStop(0.76, '#090f2cbd')
      fade.addColorStop(1, '#090f2c35')
      rect(dx, y, targetW, h, fade)
    }
  }
  rect(0, 0, WIDTH, height, night)
  scene('finale', 0, coverH, true)
  ctx.drawImage(images.get('/replay/trophy.svg')!, 58, 52, 52, 52)
  label('XCPC Replay', 126, 94, 38, white, true)
  label((demo ? '示例  ·  ' : '') + '2026 年度刷题回顾', 1020, 94, 33, light, true, 475, 'right')
  const accounts = [...new Set(data.map((d) => d.handle))].join('  /  ')
  label(accounts + ' 的年度称号', 540, 205, 36, white, true, 930, 'center')
  const awardName = awards.primary.name
  label(awardName, 540, 340, 112, '#ad5b28', true, 932, 'center')
  label(awardName, 540, 333, 112, gold, true, 932, 'center')
  ctx.shadowBlur = 9
  ctx.shadowColor = '#000622'
  label(awards.primary.reason, 540, 391, 33, white, true, 955, 'center')
  ctx.shadowBlur = 0
  let y = coverH
  const metrics = [
    ['通过题数', s.submitting ? number(s.solved.length) : '—'],
    ['提交次数', s.submitting ? number(s.rows.length) : '—'],
    ['活跃天数', s.submitting ? number(s.active) : '—'],
    ['计分赛', s.competing ? number(s.contests) : '—'],
  ]
  rect(54, y + 9, 972, 174, '#14234d')
  metrics.forEach(([name, n], i) => {
    const x = 175 + i * 243
    if (i) rect(x - 122, y + 45, 2, 100, '#304473')
    label(name, x, y + 69, 30, light, false, 220, 'center')
    label(n, x, y + 143, 54, i === 0 ? gold : white, true, 219, 'center')
  })
  y += 219
  for (const d of data) {
    const c = competition(d.rounds ?? [])
    const siteSolved = s.solved.filter((p) => p.info.platform === d.platform).length
    label(
      names[d.platform] + '    ' + d.handle,
      64,
      y + 35,
      33,
      d.platform === 'cf' ? '#97bcff' : gold,
      true,
      710,
    )
    label(
      d.submissions ? '通过 ' + number(siteSolved) + ' 题' : '提交缺失',
      1016,
      y + 35,
      31,
      white,
      true,
      234,
      'right',
    )
    label(
      c
        ? '积分 ' +
            c.from +
            ' → ' +
            c.to +
            '（' +
            signed(c.to - c.from) +
            '）    最高 ' +
            c.peak +
            ' 分    最佳排名 #' +
            number(c.best.rank)
        : d.rounds
          ? '暂无计分赛'
          : '比赛数据不可用',
      64,
      y + 84,
      29,
      light,
      false,
      950,
    )
    y += 113
  }
  if (s.rows.length) {
    rect(64, y + 6, 952, 2, '#253555')
    label('全年提交记录', 64, y + 69, 33, white, true)
    label('最长连续 ' + s.longest + ' 天', 1016, y + 69, 30, light, false, 420, 'right')
    const palette = ['#213461', '#3d64b9', '#5895fc', '#85bfff', '#ffd869']
    const offset = (new Date(Date.UTC(2026, 0, 1)).getUTCDay() + 6) % 7
    for (const { index, submits: n } of s.days) {
      const k = index + offset
      rect(
        65 + Math.floor(k / 7) * 18,
        y + 102 + (k % 7) * 18,
        15,
        15,
        palette[!n ? 0 : n < 3 ? 1 : n < 6 ? 2 : n < 10 ? 3 : 4],
      )
    }
    y += 286
  }
  for (const { page, i, segments, height: h } of sections) {
    const accent = toneFor(page.scene)
    scene(page.scene, y, h)
    rect(0, y, WIDTH, 2, '#354363')
    rect(0, y + 29, 9, 44, accent)
    label(pad(i + 1), 60, y + 65, 31, accent, true)
    const heading =
      page.scene === 'fastest'
        ? '从开赛到通过，最快的一题'
        : page.scene === 'longest'
          ? '从开赛到通过，最晚的一题'
          : page.scene === 'debug'
            ? '赛中首投到通过，间隔最久'
            : page.scene === 'deadline'
              ? '最接近终场 · 通过时还剩'
              : page.label
    label(heading, 133, y + 65, 34, white, true, 825)
    let offset = y + 80
    for (const [j, f] of segments.entries()) {
      if (j) rect(63, offset, 700, 1, '#536587')
      label(f.measured, 62, offset + 60, f.size, accent, true, f.platform ? 628 : 880)
      if (f.platform) label(names[f.platform], 1016, offset + 56, 28, white, true, 245, 'right')
      offset += 77
      ctx.shadowColor = '#030722'
      ctx.shadowBlur = 6
      for (const line of f.title) {
        label(line, 64, offset + 26, 32, white, true)
        offset += 45
      }
      for (const line of f.context) {
        label(line, 64, offset + 26, 29, '#d7e2fa')
        offset += 42
      }
      ctx.shadowBlur = 0
      offset += 13
    }
    y += h
  }
  if (bonus.length) {
    rect(0, y, WIDTH, hiddenH, '#191a40')
    label('解锁的隐藏称号', 63, y + 61, 33, gold, true)
    bonus.forEach((award, i) => {
      label(award.name, 63, y + 126 + 68 * i, 32, '#99f7de', true, 253)
      label(award.reason, 326, y + 126 + 68 * i, 28, white, false, 695)
    })
    y += hiddenH
  }
  rect(0, y, WIDTH, endH, '#101d42')
  rect(0, y, WIDTH, 3, '#405e9c')
  label('扫码生成你的年度回顾', 62, y + 93, 45, gold, true, 650)
  label('输入 Codeforces 或 AtCoder ID 即可查看', 62, y + 151, 29, white, true, 612)
  urls.forEach((line, i) => label(line, 62, y + 210 + i * 38, 27, '#dce8ff'))
  label(
    '截至 2026 年 ' + formatDate(dayNumber(s.asOf)) + (partial ? '   ·   部分记录不可用' : ''),
    62,
    y + endH - 58,
    26,
    light,
    false,
    625,
  )
  paintQR(ctx, REPLAY_HOME, 705, y + (endH - 333) / 2, 333, scale)
  const blob = await new Promise<Blob>((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject()), 'image/png'),
  )
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download =
    'XCPC-2026-' +
    [...new Set(data.map((d) => d.handle))].join('-') +
    (compact ? '-精简海报' : '-完整回顾') +
    '.png'
  link.click()
  canvas.width = canvas.height = 1
  setTimeout(() => URL.revokeObjectURL(link.href), 30000)
}

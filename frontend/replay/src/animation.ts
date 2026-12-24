import type { Scene } from '../shared/memories.ts'

// Render on a low-resolution pixel grid. All movement is driven by elapsed time.
export function animateScene(canvas: HTMLCanvasElement, scene: Scene) {
  const ctx = canvas.getContext('2d')!
  const reduced = matchMedia('(prefers-reduced-motion: reduce)')
  let frame = 0,
    last = -1,
    width = 0,
    height = 0
  const start = performance.now()
  const { sin, cos, PI, round, floor, abs } = Math
  const tau = PI * 2
  const rand = (i: number) => {
    const x = sin(1234 + i * 143.3) * 43758.5
    return x - floor(x)
  }
  function box(x: number, y: number, w: number, h: number, fill: string, alpha = 1) {
    ctx.globalAlpha = Math.min(1, Math.max(0, alpha))
    ctx.fillStyle = fill
    ctx.fillRect(round(x), round(y), w, h)
  }
  function star(x: number, y: number, r: number, c: string, a: number) {
    box(x - r, y, r * 2 + 1, 1, c, a)
    box(x, y - r, 1, 2 * r + 1, c, a)
    box(x, y, 1, 1, '#fff', a)
  }
  function draw(t: number) {
    const w = width,
      h = height
    ctx.clearRect(0, 0, w, h)
    const density = w < 260 ? 0.6 : 1
    // Leave the middle of the screen quiet while the numbers are visible.
    for (let i = 0; i < 116 * density; i++) {
      const u = rand(i),
        v = rand(i + 200),
        a = rand(i + 400)
      const f = (v + t * (0.06 + 0.05 * a)) % 1
      const x = u * w,
        y = v * h
      const wink = 0.5 + 0.5 * sin(2.8 * t + 90 * u)
      const side = i % 2 ? 0.04 + u * 0.22 : 0.96 - u * 0.22
      const opacity = u > 0.22 && u < 0.78 ? 0.38 : 1
      switch (scene) {
        case 'solved': {
          if (i < 3) {
            const k = (t * 0.18 + i * 0.333 + 0.075) % 1
            if (k < 0.21)
              for (let j = 0; j < 28; j++) {
                box(
                  (0.18 + i * 0.33 - k * 0.89) * w + j * 1.8,
                  (0.19 + i * 0.04 + k * 0.59) * h - j,
                  2,
                  1,
                  j < 3 ? '#fff' : '#95dfff',
                  (1 - j / 28) * sin((PI * k) / 0.21),
                )
              }
          } else if (y < h * 0.61) star(x, y, i % 15 === 0 ? 2 : 0, '#b3dfff', wink * 0.85)
          break
        }
        case 'first': {
          if (i < 7) {
            const bx = w * ((t * 0.036 + 0.14) % 1) - (i % 2 ? 1 : -1) * i * 5,
              by = h * 0.41 + i * 4 + sin(t + i) * 2
            for (let j = 0; j < 4; j++) {
              const yy = by - j * sin(5 * t + u * 7)
              box(bx + j, yy, 1, 1, '#faead7', 0.85)
              box(bx - j, yy, 1, 1, '#faead7', 0.85)
            }
          } else box(x, h * (0.76 + v * 0.19), 2 + floor(4 * a), 1, '#ffcea5', 0.6 * wink)
          break
        }
        case 'one-shot': {
          if (i > 51 * density) break
          const px = (x + t * 8 + sin(t + v * 30) * 11) % w,
            py = f * h
          box(px, py, 2, 1, '#ff98bf', opacity)
          box(px - 1, py + 1, round(1 + abs(cos(t * 3 + u * 45)) * 2), 1, '#ffe5ef', opacity)
          break
        }
        case 'attempts': {
          const k = 1 - f
          box(
            x + sin(5 * f + v * 8) * 10,
            h * (0.45 + k * 0.5),
            1,
            a > 0.8 ? 3 : 1,
            a > 0.6 ? '#ffda68' : '#ff6526',
            k * 1.35,
          )
          break
        }
        case 'persistence': {
          if (i < 35 * density) star(side * w, h * (0.24 + v * 0.68), round(2 * wink), '#a3fbff', wink ** 4)
          else box(x, h * (0.78 + v * 0.17), 1 + round(5 * a), 1, '#32ffd7', wink * 0.7)
          break
        }
        case 'hardest': {
          const px = (x + sin(f * 6 + v * 100) * 14 + 6 * t) % w
          box(px, f * h, a > 0.85 ? 2 : 1, a > 0.85 ? 2 : 1, '#edfbff', opacity * (0.42 + 0.55 * a))
          break
        }
        case 'topics': {
          if (i < 16 * density) {
            ctx.fillStyle = i % 2 ? '#f7cc70' : '#a7caff'
            ctx.globalAlpha = sin(PI * f) * 0.65
            ctx.font = 'bold 7px monospace'
            ctx.fillText(
              ['{}', '∑', '++', 'π', 'λ', '∞'][i % 6],
              round(side * w + sin(t + i) * 5),
              round(h * (0.81 - 0.68 * f)),
            )
          } else box(x, h * (0.88 - f * 0.68), 1, 1, '#ffc063', sin(PI * f) * wink * 0.6)
          break
        }
        case 'best-day': {
          if (i > 12 * density) break
          const px = side * w + sin(t * 0.7 + i) * 16,
            py = h * (0.57 + v * 0.29) + cos(t * 1.8 + i * 4) * 6
          const wing = 1 + round(abs(sin(t * 10 + i)) * 2)
          box(px, py, 1, 3, '#67370d')
          box(px - wing, py - 1, wing, 2, '#ffd94d')
          box(px + 1, py - 1, wing, 2, '#fff398')
          break
        }
        case 'streak': {
          if (i > 39 * density) break
          const lx = ((u + f * 0.31) * w + 18 * sin(9 * f + i)) % w,
            ly = h * f
          box(lx, ly, 3, 2, i % 2 ? '#ec5e26' : '#ffaf31', opacity)
          box(lx + 1 + sin(t * 3 + i), ly - 1, 1, 4, '#ffd852', opacity * 0.82)
          break
        }
        case 'night': {
          if (i < 3) {
            const k = (t * 0.16 + 0.33 * i) % 1
            ctx.font = 'bold ' + (5 + round(k * 3)) + 'px monospace'
            ctx.globalAlpha = sin(PI * k)
            ctx.fillStyle = '#ffe4a2'
            ctx.fillText('z', round(w * (w < 260 ? 0.79 : 0.71) + k * 8), round(h * (0.71 - 0.19 * k)))
          } else if (y < h * 0.64 && u > 0.2 && u < 0.8) box(x, y, 1, 1, '#ccddff', wink ** 2)
          break
        }
        case 'contests': {
          const spot = abs(((u + t * 0.11) % 1) - 0.5)
          star(
            x,
            h * (0.77 + v * 0.16),
            wink > 0.91 ? 2 : 0,
            i % 2 ? '#ffb7fa' : '#a2f8ff',
            spot < 0.07 ? 1 : wink ** 6,
          )
          break
        }
        case 'gain': {
          const k = (v + t * 0.9) % 1
          const px = w * (w < 260 ? 0.69 : 0.76) + (u - 0.5) * (3 + k * 36)
          box(px, h * (0.43 + 0.28 * k), 1, 2 + round(a * 3), i % 3 ? '#ffbe41' : '#fffacd', (1 - k) * 0.9)
          break
        }
        case 'loss': {
          const k = (v + t * (0.6 + a * 0.35)) % 1,
            rx = ((u - k * 0.12 + 1) % 1) * w
          if (k < 0.92) box(rx, k * h, 1, 3 + round(4 * a), '#92c8ff', opacity * (0.3 + 0.32 * a))
          else box(rx, h * (0.85 + v * 0.15), round((k - 0.91) * 70), 1, '#91bdfc', (1 - k) * 7)
          break
        }
        case 'rank': {
          if (i > 59 * density) break
          const gx = x + sin(t * 2 + v * 28) * 9,
            gy = h * f
          box(
            gx,
            gy,
            1 + round(wink * 2),
            1 + round(2 * (1 - wink)),
            ['#fcdf53', '#f890a2', '#fff1be'][i % 3],
            opacity,
          )
          break
        }
        case 'fastest': {
          const k = ((v + t * (0.46 + a * 0.6)) % 1) ** 2
          const len = round(k * 27) + 1
          box(
            w * 0.5 + (i % 2 ? 1 : -1) * k * w * 0.56 - (i % 2 ? 0 : len),
            h * (0.66 + (u - 0.5) * 0.34 + 0.27 * k),
            len,
            1,
            i % 2 ? '#ff68cb' : '#65fcff',
            k,
          )
          break
        }
        case 'longest': {
          // Rotating clock ticks on the margins.
          const angle = (PI * i) / 30 - PI / 2
          if (i >= 60) break
          const radius = Math.min(w * 0.41, h * 0.39)
          const k = (i - floor(t * 4) + 600000) % 60
          box(
            w * 0.5 + cos(angle) * radius,
            h * 0.45 + sin(angle) * radius,
            1,
            1,
            k === 0 ? '#fff' : '#ffcc7d',
            k === 0 ? 1 : i % 5 ? 0.25 : 0.64,
          )
          if (k === 0) star(w * 0.5 + cos(angle) * radius, h * 0.45 + sin(angle) * radius, 2, '#fff4bd', 0.95)
          break
        }
        case 'debug': {
          const k = (u + t * 0.21) % 1
          box(
            k * w,
            h * (0.78 + 0.1 * v) + sin(k * 14 + t + v * 5) * 7,
            round(a * 4) + 1,
            1,
            '#ffdf8b',
            wink * 0.65,
          )
          break
        }
        case 'upsolve': {
          if (i >= 45 * density) break
          const fx = x + sin(t * 1.4 + i * 5) * 8,
            fy = h * (0.6 + v * 0.33) + cos(t * 0.9 + i) * 9
          box(fx - 2, fy - 2, 5, 5, '#baff80', wink * 0.12)
          box(fx, fy, 1, 1, '#faff9d', wink)
          break
        }
        case 'last': {
          if (i >= 13 * density) break
          const fx = side * w + sin(t + i) * 4,
            fy = h * (0.8 - ((v + t * 0.043) % 1) * 0.8),
            k = sin(((fy / h) * PI) / 0.8)
          box(fx, fy, 4, 5, '#ff793b', k)
          box(fx + 1, fy + 2, 2, 4, '#fff28f', k)
          break
        }
        case 'finale': {
          const burst = floor(i / 29)
          const k = (t * 0.45 + burst * 0.32) % 1
          const angle = (i * tau) / 29,
            radius = h * 0.16 * (1 - (1 - k) ** 3) * (0.5 + a * 0.55)
          const fx = w * [0.17, 0.78, 0.31, 0.86][burst],
            fy = h * [0.33, 0.2, 0.15, 0.48][burst]
          const color = ['#ffce66', '#f690cb', '#76efff', '#a5afff'][burst]
          box(fx + cos(angle) * radius, fy + sin(angle) * radius + 30 * k * k, 1, 2, color, (1 - k) ** 0.7)
          break
        }
        case 'milestone': {
          if (i >= 10 * density) break
          const ax = side * w + sin(t * 0.5 + i) * 9,
            ay = h * (1 - ((v + t * 0.027) % 1))
          box(ax, ay, 6, 4, '#f29158', 0.82)
          box(ax + 1, ay - 1, 4, 6, '#ffc074', 0.85)
          box(ax + 2, ay + 6, 2, 2, '#603f3e')
          break
        }
        case 'submissions': {
          if (i >= 20 * density) break
          ctx.font = '6px monospace'
          ctx.fillStyle = '#51f5ea'
          for (let j = 0; j < 7; j++) {
            ctx.globalAlpha = (1 - j / 7) * 0.67
            ctx.fillText((floor(t * 3) + i + j) % 2 ? '1' : '0', round(side * w), round(f * h - j * 7))
          }
          break
        }
        case 'deadline': {
          const k = (u + t * 0.37) % 1
          box(k * w, h * (0.65 + v * 0.3), round(a * 12) + 2, 1, '#ffba6e', wink * 0.55)
          break
        }
        case 'best-round': {
          const angle = i * 2.4 + t * 0.13,
            radius = 0.05 + 0.24 * v
          const px = w * (i % 2 ? 0.84 : 0.16) + cos(angle) * h * radius,
            py = h * 0.28 + sin(angle) * h * radius * 0.55
          star(px, py, i % 18 ? 0 : 2, '#aecbff', 0.12 + 0.73 * wink)
        }
      }
    }
    ctx.globalAlpha = 1
  }
  function tick(now: number) {
    if (now - last > 32) {
      draw((now - start) / 1000)
      last = now
    }
    frame = requestAnimationFrame(tick)
  }
  function reset() {
    cancelAnimationFrame(frame)
    const scale = Math.max(2, canvas.clientHeight / 280)
    width = canvas.width = round(canvas.clientWidth / scale)
    height = canvas.height = round(canvas.clientHeight / scale)
    if (!reduced.matches && !document.hidden) tick(performance.now())
  }
  const resize = new ResizeObserver(reset)
  resize.observe(canvas)
  reduced.addEventListener('change', reset)
  document.addEventListener('visibilitychange', reset)
  return () => {
    cancelAnimationFrame(frame)
    resize.disconnect()
    reduced.removeEventListener('change', reset)
    document.removeEventListener('visibilitychange', reset)
  }
}

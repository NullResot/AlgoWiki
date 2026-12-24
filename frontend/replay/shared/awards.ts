import type { Finish } from './memories.ts'
import { number, percentage, type Stats } from './analysis.ts'
import { DAY, ZONE, dayNumber, dateOf, names, type PlatformData } from './model.ts'

export type Award = { name: string; reason: string }
export type Awards = { primary: Award; earned: Award[]; hidden: { hint: string; award?: Award }[] }

function secrets(s: Stats, finishes: Finish[]): Awards['hidden'] {
  let midnight = Infinity,
    lastSeconds = Infinity,
    cross = Infinity
  let cf = -Infinity,
    at = -Infinity
  for (const row of s.rows) {
    if (row.verdict !== 'AC') continue
    const t = (row.time + ZONE) % DAY
    midnight = Math.min(midnight, t, DAY - t)
    if (row.platform === 'cf') cf = row.time
    else at = row.time
    cross = Math.min(cross, Math.abs(cf - at))
  }
  for (const f of finishes) lastSeconds = Math.min(lastSeconds, f.remaining ?? Infinity)
  return [
    {
      hint: '跨过零点的那一刻，评测机还醒着。',
      award:
        midnight <= 5
          ? {
              name: '午夜敲钟人',
              reason:
                midnight === 0
                  ? '有一次提交正好在午夜通过。'
                  : '有一次通过，距离零点只有 ' + midnight + ' 秒。',
            }
          : undefined,
    },
    {
      hint: '赛场的倒计时只剩最后几秒。',
      award:
        lastSeconds <= 10
          ? { name: '读秒绝杀', reason: '离比赛结束仅剩 ' + lastSeconds + ' 秒时，你通过了一道题。' }
          : undefined,
    },
    {
      hint: '让两座赛场的通过提示接连亮起。',
      award:
        cross <= 300
          ? { name: '双线闪现', reason: '两站各有一次通过，提交时间只相差 ' + cross + ' 秒。' }
          : undefined,
    },
  ]
}

// Select at most one tier from each family. Stable priority makes repeat visits reproducible.
export function awardsFor(s: Stats, data: PlatformData[], finishes: Finish[]): Awards {
  const choices: (Award & { score: number })[] = []
  function qualify(score: number, name: string, reason: string) {
    choices.push({ score, name, reason })
  }
  function tier(value: number, levels: [number, string, number][], reason: string) {
    const result = levels.find(([min]) => value >= min)
    if (result) qualify(result[2], result[1], reason)
  }
  const n = s.solved.length,
    tries = s.attempted.length
  const rounds = data.flatMap((d) => d.rounds ?? [])
  const acDays = s.days.filter((d) => d.solved > 0)
  const months = s.months.filter((m) => m.solved).length
  const weekends = acDays.filter((d) => [0, 6].includes(dateOf(d.index).getUTCDay())).length
  const midnight = s.solved.filter((p) => (p.firstAC!.time + ZONE) % DAY < 5 * 3600).length
  const early = s.solved.filter((p) => {
    const h = (p.firstAC!.time + ZONE) % DAY
    return h >= 5 * 3600 && h < 9 * 3600
  }).length
  let mostTries = 0,
    hardest = 0,
    comeback = 0,
    bestRank = Infinity,
    bestGain = 0,
    rise = 0,
    riseStreak = 0
  const solvedByPlatform = { cf: 0, at: 0 }
  const tagCounts = new Map<string, number>()
  for (const p of s.solved) {
    mostTries = Math.max(mostTries, p.acAttempt!)
    hardest = Math.max(hardest, p.info.difficulty ?? 0)
    comeback = Math.max(comeback, dayNumber(p.firstAC!.time) - dayNumber(p.info.time))
    solvedByPlatform[p.info.platform]++
    for (const tag of p.info.tags ?? []) tagCounts.set(tag, (tagCounts.get(tag) ?? 0) + 1)
  }
  for (const d of data) {
    rise = 0
    for (const round of d.rounds ?? []) {
      if (round.rank > 0) bestRank = Math.min(bestRank, round.rank)
      bestGain = Math.max(bestGain, round.after - round.before)
      rise = round.after > round.before ? rise + 1 : 0
      riseStreak = Math.max(riseStreak, rise)
    }
  }
  const firstSeconds = finishes.reduce((time, r) => Math.min(time, r.elapsed), Infinity)
  const decisive = finishes.filter((f) => f.remaining !== undefined && f.remaining <= 60).length
  const byRound = new Map<string, number>()
  for (const f of finishes) {
    const id = f.ac.platform + '/' + f.ac.contest
    byRound.set(id, (byRound.get(id) ?? 0) + 1)
  }
  const bestRound = Math.max(0, ...byRound.values())
  tier(
    n,
    [
      [2000, '题海传说', 109],
      [1000, '千题王者', 104],
      [500, '刷题狂人', 99],
      [300, '刷题达人', 88],
      [100, '百题勇士', 72],
      [50, '半百先行者', 60],
      [20, '破题新星', 45],
      [10, '十题闯关者', 36],
      [2, '解题探险家', 18],
      [1, '初次点亮', 10],
    ],
    '这一年，你一共通过了 ' + number(n) + ' 道不同的题。',
  )
  tier(
    s.active,
    [
      [300, '全年在线', 103],
      [200, '键盘常驻客', 94],
      [100, '百日行动派', 83],
      [50, '打卡能手', 64],
      [20, '日历收藏家', 50],
    ],
    '今年有 ' + s.active + ' 天，你提交过代码。',
  )
  tier(
    s.longest,
    [
      [100, '百日不息', 108],
      [60, '长跑冠军', 99],
      [30, '自律大师', 91],
      [14, '两周全勤', 84],
      [7, '七日连击', 68],
      [3, '连击新秀', 43],
    ],
    '你最长连续提交了 ' + s.longest + ' 天。',
  )
  tier(
    s.topDay.solved,
    [
      [30, '单日破纪录', 101],
      [20, '极速清场', 93],
      [12, '高产选手', 83],
      [8, '解题快手', 68],
      [5, '单日冲刺手', 53],
    ],
    '最高产的那天，你通过了 ' + s.topDay.solved + ' 道题。',
  )
  tier(
    s.topMonth.solved,
    [
      [100, '单月破百', 95],
      [60, '月度冲刺王', 81],
      [30, '月度之星', 66],
    ],
    s.topMonth.index + 1 + ' 月，你通过了 ' + s.topMonth.solved + ' 道题。',
  )
  if (months === 12) qualify(86, '四季常青', '从 1 月到 12 月，每个月你都有题目通过。')
  if (acDays.length >= 8 && weekends / acDays.length >= 0.6)
    qualify(77, '周末战士', '有 ' + weekends + ' 个周末日，你留下了通过记录。')
  if (early >= 5 && early / n >= 0.3)
    qualify(79, '晨光先行者', '有 ' + early + ' 道题，你在早上 5 点到 9 点之间通过。')
  if (midnight >= 5 && midnight / n >= 0.3)
    qualify(79, '深夜解题家', '有 ' + midnight + ' 道题，你在凌晨 0 点到 5 点之间通过。')
  if (tries >= 10)
    tier(
      s.firstTry / tries,
      [
        [1, '一发全中', 98],
        [0.9, '一击必中', 90],
        [0.75, '稳准快', 78],
        [0.6, '首投高手', 58],
      ],
      '尝试过的 ' + tries + ' 道题里，' + percentage(s.firstTry, tries) + ' 一次就过。',
    )
  tier(
    s.firstTry,
    [
      [300, '一遍过大师', 97],
      [100, '首过百题', 82],
      [50, '首投达人', 64],
    ],
    '你有 ' + s.firstTry + ' 道题第一次提交就通过了。',
  )
  tier(
    mostTries,
    [
      [20, '不屈的调试者', 96],
      [10, '死磕到底', 87],
      [5, '越挫越勇', 67],
      [3, '再试一次', 42],
    ],
    '有一道题，你在第 ' + mostTries + ' 次提交时通过了。',
  )
  tier(
    comeback,
    [
      [90, '跨季归来', 90],
      [30, '旧题终结者', 80],
      [7, '念念不忘', 65],
    ],
    '有一道题，第一次尝试后过了 ' + comeback + ' 天，你把它做出来了。',
  )
  tier(
    s.upsolved,
    [
      [30, '补题狂魔', 94],
      [10, '赛后逆袭者', 83],
      [3, '补题能手', 63],
      [1, '不留遗憾', 41],
    ],
    '有 ' + s.upsolved + ' 道赛中没过的题，被你在赛后补完了。',
  )
  tier(
    s.contests,
    [
      [80, '赛场劳模', 100],
      [50, '参赛狂人', 92],
      [25, '赛场常客', 80],
      [10, '周赛先锋', 61],
      [3, '赛场新锐', 37],
      [1, '赛场挑战者', 16],
    ],
    '这一年，你参加了 ' + s.contests + ' 场计分赛。',
  )
  if (bestRank <= 1000)
    qualify(
      bestRank === 1 ? 105 : bestRank <= 10 ? 98 : bestRank <= 100 ? 89 : 69,
      bestRank === 1 ? '登顶者' : bestRank <= 10 ? '十强选手' : bestRank <= 100 ? '百强选手' : '千人榜上客',
      '你的最佳计分赛名次是第 ' + number(bestRank) + ' 名。',
    )
  tier(
    bestGain,
    [
      [300, '涨分火箭', 93],
      [150, '一战腾飞', 85],
      [100, '百点突破', 74],
      [50, '上分能手', 54],
    ],
    '涨分最多的一场比赛，你的积分增加了 ' + bestGain + ' 分。',
  )
  tier(
    riseStreak,
    [
      [8, '连涨王者', 99],
      [5, '连涨高手', 88],
      [3, '三连涨', 71],
    ],
    '在同一平台，你曾连续 ' + riseStreak + ' 场计分赛涨分。',
  )
  tier(
    bestRound,
    [
      [10, '赛场收割机', 95],
      [7, '多题连破', 81],
      [5, '五题强手', 67],
    ],
    '你在一场比赛里通过了 ' + bestRound + ' 道题。',
  )
  if (firstSeconds <= 300)
    qualify(
      firstSeconds <= 60 ? 91 : firstSeconds <= 120 ? 81 : 61,
      firstSeconds <= 60 ? '闪电破题手' : firstSeconds <= 120 ? '开场快枪手' : '快攻选手',
      '最快的一场，开赛仅 ' + firstSeconds + ' 秒你就通过了第一题。',
    )
  if (decisive) qualify(82, '压线高手', '有 ' + decisive + ' 道题，你在比赛最后一分钟通过。')
  if (rounds.length >= 5 && rounds.every((r) => r.after >= r.before))
    qualify(92, '稳步上行', '参加的 ' + s.contests + ' 场计分赛里，你没有掉过分。')
  if (solvedByPlatform.at && solvedByPlatform.cf) {
    const lesser = Math.min(solvedByPlatform.at, solvedByPlatform.cf)
    tier(
      lesser,
      [
        [100, '双百王者', 96],
        [40, '双栖高手', 85],
        [10, '双线选手', 70],
        [1, '双站旅人', 38],
      ],
      '你在 Codeforces 通过了 ' +
        solvedByPlatform.cf +
        ' 题，在 AtCoder 通过了 ' +
        solvedByPlatform.at +
        ' 题。',
    )
  }
  if (hardest >= 1600) {
    const record = s.solved.find((p) => p.info.difficulty === hardest)!
    tier(
      hardest,
      [
        [3200, '巅峰攀登者', 97],
        [2600, '难题猎手', 91],
        [2200, '攻坚先锋', 80],
        [1900, '破壁者', 73],
        [1600, '进阶挑战者', 59],
      ],
      '你通过了 ' + names[record.info.platform] + ' 一道难度为 ' + hardest + ' 的题。',
    )
  }
  const skills: Record<string, [string, string]> = {
    dp: ['动态规划', '状态设计师'],
    math: ['数学', '数学猎手'],
    greedy: ['贪心', '贪心高手'],
    trees: ['树', '树上行者'],
    graphs: ['图论', '图论向导'],
    'data structures': ['数据结构', '结构大师'],
    strings: ['字符串', '字符串玩家'],
    'binary search': ['二分查找', '二分专家'],
    'number theory': ['数论', '数论探索者'],
    geometry: ['计算几何', '几何画师'],
    'constructive algorithms': ['构造', '构造能手'],
    combinatorics: ['组合数学', '计数专家'],
    'shortest paths': ['最短路', '寻路大师'],
    implementation: ['模拟与实现', '实现派高手'],
  }
  for (const [tag, [label, name]] of Object.entries(skills)) {
    const count = tagCounts.get(tag) ?? 0
    if (count >= 8 && count >= solvedByPlatform.cf * 0.25)
      qualify(
        62 + Math.min(23, Math.floor(count / 3)),
        name,
        '你通过了 ' + count + ' 道带有“' + label + '”标签的题。',
      )
  }
  if (tagCounts.size >= 25)
    qualify(76, '算法多面手', '你通过的题目覆盖了 ' + tagCounts.size + ' 种算法标签。')
  if (choices.length === 0)
    qualify(
      1,
      s.rows.length ? '起跑者' : '整装待发',
      s.rows.length
        ? '你已经提交了 ' + s.rows.length + ' 次，下一次继续。'
        : '今年还没有可用的解题或计分赛记录。',
    )
  const earned = choices.sort((a, b) => b.score - a.score).map(({ name, reason }) => ({ name, reason }))
  return { primary: earned[0], earned, hidden: secrets(s, finishes) }
}

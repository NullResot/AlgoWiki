// The warm-ups are local, original checks. Only the linked judge evaluates programs.
export const starterTracks = {
  start: {
    name: "入门题单",
    tasks: [
      {
        id: "P1001", skill: "输入输出", title: "A+B Problem",
        goal: "读入两个数，只输出它们的和。先试试下面这组数，再去洛谷提交代码。",
        question: "输入 7 和 -2，程序应该输出什么？",
        answer: 5,
        hint: "第二个数是负数。只填结果，别加“答案是”这样的提示语。",
        explanation: "7 加上 -2 等于 5。程序要从输入读取两个数，换一组输入也要能算对。",
        boundary: "再试一次两个数刚好相反的情况，比如 6 和 -6。",
      },
      {
        id: "P5710", skill: "条件判断", title: "数的性质",
        goal: "把一个复杂条件拆成两个简单判断，先分别检查，再组合它们。",
        question: "一个数既要是偶数，又要大于 4 且不超过 12。4 符合吗？符合填 1，否则填 0。",
        answer: 0,
        hint: "试着把“大于 4”和“大于等于 4”分别写成条件，看看差别。",
        explanation: "4 虽然是偶数，但不大于 4。两条限制需要同时成立。",
        boundary: "再比较 5、6 和 12。原题有四种判断，记得按题面顺序输出。",
      },
      {
        id: "P5720", skill: "循环计数", title: "一尺之棰",
        goal: "写下每一轮结束时变量的值，再找出循环应该停下的位置。",
        question: "第 1 天长度是 9。之后每天减半，向下取整。第几天第一次变成 1？",
        answer: 4,
        hint: "第 1 天还没减半。把第几天和当天长度分两列写。",
        explanation: "四天的长度依次是 9、4、2、1。执行了 3 次减半，天数是 4。",
        boundary: "把初始长度改成 1，检查循环一次也不执行时的答案。",
      },
    ],
  },
  basics: {
    name: "基础训练",
    tasks: [
      {
        id: "P1046", skill: "遍历与计数", title: "陶陶摘苹果",
        goal: "先算出能碰到的最高位置，再逐个检查。想清楚恰好相等时要不要计数。",
        question: "最高能碰到 138 厘米。三个苹果分别在 136、138、142 厘米处，能摘几个？",
        answer: 2,
        hint: "只要碰到就算摘到。注意第二个苹果。",
        explanation: "136 和 138 都没有超过上限，142 超出了。条件要包含等号。",
        boundary: "去原题检查全都够不到、全部刚好够到时的结果。",
      },
      {
        id: "P5709", skill: "整数运算", title: "苹果和虫子",
        goal: "分清已经吃完的数量和已经开始吃的数量，检查两次动作之间的状态。",
        question: "一共 7 个苹果，吃完一个要 3 分钟，吃完立即吃下一个。第 8 分钟结束时，还有几个完整的苹果？",
        answer: 4,
        hint: "在纸上画出第 0、3、6、9 分钟。第 8 分钟时，哪一个已经被咬过了？",
        explanation: "吃完了 2 个，还有 1 个正在吃。剩下 7 − 3 = 4 个完整的苹果。",
        boundary: "再看时间恰好整除、苹果吃完，以及每个耗时为 0 的情况。",
      },
      {
        id: "P1089", skill: "过程模拟", title: "津津的储蓄计划",
        goal: "用两个变量分别记手头余额和已存金额，按月份更新，先把一个月算清楚。",
        question: "上月结余 70 元，本月又拿到 300 元，开销 156 元。把剩下的钱按整百存起来，手头还留几元？",
        answer: 14,
        hint: "先算这个月花完后还剩多少，再找出能存的最大整百数。",
        explanation: "70 + 300 − 156 = 214。存起 200 元，手头 14 元留到下个月。",
        boundary: "尝试中途第一次钱不够的情况，检查程序能否立即报告月份。",
      },
    ],
  },
};

export function starterCheck(raw, task) {
  const value = String(raw ?? "").trim().replace(/[０-９]/g, (ch) => String(ch.charCodeAt(0) - 65296));
  if (!/^[0-9]{1,8}$/.test(value)) return "invalid";
  return Number(value) === task.answer ? "correct" : "retry";
}

export function starterRoute(level, id) {
  return { name: "training", params: { level }, query: id ? { task: id } : {} };
}

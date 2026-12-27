<script setup>
import { Route as IconWorkflow, ChevronLeft, ChevronRight } from "@lucide/vue";
import { computed, ref } from "vue";
const nodes = [[44,116],[150,42],[150,190],[263,116],[366,42],[366,190],[480,116]];
const edges = [[0,1,2],[0,2,5],[1,2,4],[1,3,1],[2,3,3],[1,4,6],[3,4,3],[3,5,2],[2,5,4],[4,6,3],[5,6,1]];
const end = ref(6);
const label = i => "ABCDEFG"[i];
const dist = nodes.map((_,i) => i ? Infinity : 0);
const prev = [];
const cost = [];
const queue = new Set(nodes.keys());
while (queue.size) {
  const u = [...queue].reduce((a,b) => dist[a] < dist[b] ? a : b);
  queue.delete(u);
  for (const [a,b,w] of edges) {
    if (a !== u && b !== u) continue;
    const v = a === u ? b : a;
    if (dist[v] > dist[u] + w) {
      dist[v] = dist[u] + w;
      prev[v] = u;
      cost[v] = w;
    }
  }
}
const path = computed(() => {
  const result = [end.value];
  while (result[0]) result.unshift(prev[result[0]]);
  return result;
});
const step = ref(null);
const position = computed(() => step.value ?? path.value.length - 1);
const shown = computed(() => path.value.slice(0, position.value + 1));
const current = computed(() => shown.value.at(-1));

function selectEnd(i) {
  end.value = i;
  step.value = null;
}
</script>
<template>
  <section class="graph">
    <header><strong><IconWorkflow :size="16" />Dijkstra 最短路</strong><span>点击节点选择终点</span></header>
    <svg viewBox="0 0 524 232" aria-label="带权无向图，起点 A">
      <g v-for="([a,b,w],i) in edges" :key="i" :class="{on:shown.includes(a) && shown.includes(b) && (prev[a]===b || prev[b]===a)}">
        <line :x1="nodes[a][0]" :y1="nodes[a][1]" :x2="nodes[b][0]" :y2="nodes[b][1]"/>
        <text :x="(nodes[a][0]+nodes[b][0])/2" :y="(nodes[a][1]+nodes[b][1])/2">{{ w }}</text>
      </g>
      <g v-for="([x,y],i) in nodes" :key="label(i)" :transform="'translate('+x+','+y+')'" role="button" tabindex="0"
        :aria-label="'终点 '+label(i)" :aria-pressed="end===i" :class="{on:shown.includes(i)}"
        @click="selectEnd(i)" @keydown.enter="selectEnd(i)" @keydown.space.prevent="selectEnd(i)">
        <circle v-if="end===i" class="target" r="27"/><circle r="19"/><circle class="hit" r="29"/><text>{{label(i)}}</text>
      </g>
    </svg>
    <footer>
      <div aria-live="polite" class="result">
        <b>{{ shown.map(label).join(' → ') }}</b>
        <span>距离 <span v-if="shown.length > 2" class="weights">{{ shown.slice(1).map(i => cost[i]).join(' + ') }} = </span>{{ dist[current] }}</span>
      </div>
      <div class="steps">
        <button type="button" aria-label="路径上一步" :disabled="position === 0" @click="step = position - 1"><ChevronLeft :size="16" /></button>
        <button type="button" aria-label="路径下一步" :disabled="position === path.length - 1" @click="step = position + 1"><ChevronRight :size="16" /></button>
      </div>
    </footer>
  </section>
</template>
<style scoped>
.graph {
  min-width:0;
  overflow:hidden;
  background:var(--ui-bg);
  color:var(--ui-text-muted);
  border:1px solid var(--ui-border);
  border-radius:var(--radius-2xl);
  box-shadow:0 14px 36px -16px rgb(15 60 45 / 15%),var(--shadow-sm);
  font:14px var(--font-body);
}
header,footer,.result,strong,.steps {display:flex;align-items:center;gap:10px;}
header,footer,.result {justify-content:space-between;}
header {padding:16px 20px;border-bottom:1px solid var(--ui-border);}
header span {font-size:13px;}
strong {color:var(--ui-text-highlighted);}
strong svg {color:var(--ui-primary);}
.graph > svg {
  width:100%;
  display:block;
  padding:10px;
  background:radial-gradient(circle,var(--ui-border) 1px,transparent 1.2px) center / 16px 16px;
}
line,circle {stroke:var(--ui-border-accented);stroke-width:2;fill:var(--ui-bg);}
text {font:16px var(--font-mono);text-anchor:middle;dominant-baseline:central;fill:currentColor;stroke:var(--ui-bg);stroke-width:8;paint-order:stroke;}
.on {color:var(--ui-primary-text);}
.on line,.on circle,g[role]:hover circle {stroke:var(--ui-primary);stroke-width:3;}
.on circle {fill:var(--ui-primary-text);stroke:var(--ui-primary-text);}
g[role] {cursor:pointer;outline:none;}
g[role] .target {fill:var(--ui-color-primary-100);stroke:none;}
g[role] .hit,g[role]:hover .hit {fill:transparent;stroke:none;}
g[role]:focus-visible .hit {stroke:var(--ui-text-highlighted);stroke-width:2;stroke-dasharray:4 3;}
g[role] text {stroke:none;font-weight:700;}
g[role].on text {fill:var(--ui-text-inverted);}
footer {padding:12px 18px;background:var(--ui-bg-muted);border-top:1px solid var(--ui-border);}
.result {flex:1;color:var(--ui-primary-text);font-family:var(--font-mono);}
.weights {color:var(--ui-text-muted);}
.steps {gap:4px;}
button {
  display:grid;
  place-items:center;
  width:32px;
  height:32px;
  border:1px solid var(--ui-border);
  background:var(--ui-bg);
  border-radius:var(--radius-md);
  color:var(--ui-text);
  cursor:pointer;
}
button:disabled {opacity:.45;cursor:default;}
button:enabled:hover {border-color:var(--ui-primary);color:var(--ui-primary-text);}
@media(max-width:1100px) {.weights {display:none;}}
@media(max-width:540px) {
  header,footer {padding:12px;font-size:12px;gap:5px;}
  header span {font-size:11px;}
  .graph > svg {padding:6px 0;}
  text {font-size:19px;}
  .result {flex-wrap:wrap;gap:4px;}
}
@media(prefers-reduced-motion:no-preference) {
  line,circle {transition:stroke .16s,fill .16s;}
}
</style>

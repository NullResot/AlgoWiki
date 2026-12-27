<template>
  <RouterLink
    class="pulse-header-entry"
    :class="{ 'pulse-header-entry--complete': pulse.isComplete }"
    :to="{ name: 'pulse' }"
    :title="pulse.isComplete ? '今日任务已完成' : '今日脉冲 · 回答问题、完成挑战、参与投票'"
    :aria-label="'今日脉冲，已完成 ' + pulse.progressCount + ' 项，共 3 项'"
  >
    <span class="meter" aria-hidden="true">
      <svg viewBox="0 0 28 28">
        <circle cx="14" cy="14" r="12" />
        <circle cx="14" cy="14" r="12" pathLength="3" :stroke-dasharray="pulse.progressCount + ' 3'" />
      </svg>
      <component :is="pulse.isComplete ? Check : Activity" :size="14" :stroke-width="2.4" />
    </span>
    <strong>{{ pulse.isComplete ? "今日完成" : "今日脉冲" }}</strong>
    <small v-if="!pulse.isComplete">{{ pulse.progressCount }}/3</small>
  </RouterLink>
</template>

<script setup>
import { watch } from "vue";
import { RouterLink } from "vue-router";

import { useAuthStore } from "../../stores/auth";
import { usePulseStore } from "../../stores/pulse";
import { Activity, Check } from "@lucide/vue";

const auth = useAuthStore();
const pulse = usePulseStore();

watch(
  () => auth.token || "anonymous",
  (sessionKey) => {
    pulse.initialize(sessionKey).catch(() => {});
  },
  { immediate: true },
);
</script>

<style scoped>
.pulse-header-entry {
  display:inline-flex;
  align-items:center;
  flex:none;
  gap:7px;
  height:36px;
  width:132px;
  justify-content:center;
  padding:0 11px 0 6px;
  border-radius:var(--radius-lg);
  color:var(--ui-primary-text);
  background:var(--ui-color-primary-50);
  border:1px solid var(--ui-color-primary-100);
  white-space:nowrap;
  transition:background .16s,border-color .16s;
}
.pulse-header-entry:is(:hover,.router-link-active) {
  background:var(--ui-color-primary-100);
  border-color:var(--ui-color-primary-300);
}
.meter {display:grid;place-items:center;}
.meter svg {grid-area:1/1;}
.meter svg:first-child {width:25px;height:25px;fill:none;stroke-width:2;transform:rotate(-90deg);}
circle {stroke:var(--ui-color-primary-200);}
circle + circle {stroke:currentColor;}
strong {font-size:13px;font-weight:600;}
small {font:600 12px var(--font-mono);}
@media(max-width:620px) {
  .pulse-header-entry {width:68px;padding:0 8px;gap:4px;}
  strong {display:none;}
}
@media(max-width:365px) {
  .pulse-header-entry {width:36px;padding:0 4px;}
  small {display:none;}
}
</style>

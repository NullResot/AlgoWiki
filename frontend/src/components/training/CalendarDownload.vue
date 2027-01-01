<template>
  <button
    type="button" class="calendar-save"
    :aria-label="`加到日历，${event.title}`"
    title="下载 .ics 文件，可导入手机或电脑日历"
    @click="save"
  >
    <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true">
      <rect x="3" y="5" width="18" height="16" rx="3" />
      <path d="M7 3v4M17 3v4M3 10h18M12 13v5M9.5 15.5h5" />
    </svg>
    <span v-if="!compact">加到日历</span>
  </button>
</template>

<script setup lang="ts">
import { useUiStore } from "../../stores/ui";
import { downloadContest } from "../../utils/contestCalendar";

const props = defineProps<{ event: { id: number; title: string; start_time: string; end_time: string }; compact?: boolean }>();
const ui = useUiStore();
function save() {
  if (downloadContest(props.event)) ui.info("打开下载的 .ics 文件，在系统日历中确认添加。");
  else ui.error("这场比赛的时间还不完整，暂时无法导出。");
}
</script>

<style scoped>
.calendar-save {
  display: inline-flex;
  justify-content: center;
  align-items: center;
  flex: none;
  gap: 5px;
  min-width: 36px;
  min-height: 36px;
  padding: 0 7px;
  border: 1px solid var(--hairline);
  border-radius: 8px;
  background: var(--surface-strong);
  color: var(--text-soft);
  font-size: 13px;
  cursor: pointer;
}
.calendar-save:hover { background: var(--accent-soft); color: var(--accent); }
</style>

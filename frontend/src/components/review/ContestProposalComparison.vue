<template>
  <section class="comparison" aria-label="投稿内容">
    <div v-if="target" class="compare-head">
      <strong>{{ changed.length ? changed.length + " 项变更" : "与当前资料相同" }}</strong>
      <RouterLink :to="{ name: 'competitions', query: { tab: 'practice', ...contestReference(target) } }">
        查看当前场次
      </RouterLink>
    </div>
    <p v-else-if="pending && !item.target_entry" class="new-entry">没有对应的现有场次，通过后会新增一条资料。</p>
    <dl v-if="changed.length" class="change-list">
      <div v-for="field in changed" :key="field.key">
        <dt>{{ field.label }}</dt>
        <dd><span>当前</span><div>{{ field.before || "未填写" }}</div></dd>
        <dd class="proposed"><span>投稿</span><div>{{ field.after || "清空此项" }}</div></dd>
      </div>
    </dl>
    <details :open="pending && !target">
      <summary>完整投稿内容</summary>
      <dl class="submitted">
        <div v-for="field in fields" :key="field.key">
          <dt>{{ field.label }}</dt>
          <dd>{{ field.after || "未填写" }}</dd>
        </div>
      </dl>
    </details>
  </section>
</template>

<script setup>
import { computed } from "vue";
import { RouterLink } from "vue-router";
import { contestReviewFields } from "../../utils/contestProposal";
import { contestReference } from "../../utils/training";

const props = defineProps({ item: { type: Object, required: true } });
const pending = computed(() => props.item.status === "pending");
const target = computed(() => pending.value && props.item.current_entry);
const fields = computed(() => contestReviewFields(props.item));
const changed = computed(() => fields.value.filter(field => field.changed));
</script>

<style scoped>
.comparison { margin: 12px 0; font-size: 14px; line-height: 1.6; overflow-wrap: anywhere; }
.compare-head { display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
summary, a { cursor: pointer; color: var(--link); font-weight: 600; }
summary { padding: 8px 0; }
dl, dd { margin: 0; }
dt { font-weight: 600; }
dd { white-space: pre-wrap; min-width: 0; }
.change-list > div { padding-block: 9px; border-bottom: 1px solid var(--hairline); }
.change-list dd { display: grid; gap: 6px; grid-template-columns: 2.5em minmax(0, 1fr); padding: 7px 9px; }
.change-list span { color: var(--text-soft); font-size: 13px; }
.proposed { background: var(--surface); border-left: 3px solid var(--accent); color: var(--text-strong); }
.submitted > div { display: grid; grid-template-columns: minmax(68px, 25%) minmax(0, 1fr); gap: 12px; padding: 6px 0; }
.submitted dt { color: var(--text-soft); }
.new-entry { margin: 0; font-weight: 600; }
</style>

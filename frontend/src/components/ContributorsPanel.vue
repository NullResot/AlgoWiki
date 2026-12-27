<template>
  <div class="byline" :class="{ compact }" @keydown.esc="expanded = false">
    <div class="byline-row">
      <button type="button" class="contributors-toggle" :aria-expanded="expanded"
        :title="expanded ? '收起贡献记录' : '查看贡献记录'" @click="expanded = !expanded">
        <span class="faces" aria-hidden="true">
          <span v-for="(item, index) in normalizedContributors.slice(0, 3)" :key="item.user.id ?? index" class="face">
            <img v-if="hasAvatar(item.user)" :src="item.user.avatar_url" alt="" @error="failed.add(item.user.avatar_url)" />
            <template v-else>{{ initial(item.user) }}</template>
          </span>
        </span>
        <template v-if="single">
          <strong>{{ single.user.username || "匿名用户" }}</strong>
          <span class="role">{{ single.is_creator ? creatorBadgeText : title }}</span>
        </template>
        <strong v-else>{{ normalizedContributors.length }} 位{{ title }}</strong>
        <ChevronDown :size="14" />
      </button>
      <slot />
    </div>
    <div v-if="expanded" class="contributors-panel">
      <p v-if="single">{{ contributorSummaryText(single) || emptyText }}</p>
      <ul v-else-if="normalizedContributors.length">
        <li v-for="(item, index) in normalizedContributors" :key="item.user.id ?? index">
          <span class="face" aria-hidden="true">
            <img v-if="hasAvatar(item.user)" :src="item.user.avatar_url" alt="" loading="lazy" @error="failed.add(item.user.avatar_url)" />
            <template v-else>{{ initial(item.user) }}</template>
          </span>
          <div>
            <strong>{{ item.user.username || "匿名用户" }}</strong>
            <span v-if="item.is_creator" class="role">{{ creatorBadgeText }}</span>
            <p>{{ contributorSummaryText(item) }}</p>
          </div>
        </li>
      </ul>
      <p v-else>{{ emptyText }}</p>
    </div>
  </div>
</template>

<script setup>
import { ChevronDown } from "@lucide/vue";
import { computed, ref } from "vue";
import { formatDate } from "../utils/format";

const props = defineProps({
  title: {
    type: String,
    default: "贡献者",
  },
  contributors: {
    type: Array,
    default: () => [],
  },
  compact: {
    type: Boolean,
    default: false,
  },
  emptyText: {
    type: String,
    default: "暂无贡献者记录",
  },
  creatorBadgeText: {
    type: String,
    default: "创建者",
  },
  defaultExpanded: {
    type: Boolean,
    default: false,
  },
});

const expanded = ref(Boolean(props.defaultExpanded));
const DEFAULT_AVATAR_URL = "/wiki-assets/default-avatar.svg";

const normalizedContributors = computed(() =>
  Array.isArray(props.contributors) ? props.contributors.filter((item) => item?.user) : []
);

const single = computed(() => normalizedContributors.value.length === 1 ? normalizedContributors.value[0] : null);
const failed = ref(new Set());

function hasAvatar(user) {
  return String(user.avatar_url || "").trim() && user.avatar_url !== DEFAULT_AVATAR_URL && !failed.value.has(user.avatar_url);
}

function initial(user) {
  return Array.from(user.username?.trim() || "?")[0].toUpperCase();
}

function contributorSummaryText(item) {
  const parts = [];
  const createdEntryCount = Number(item?.created_entry_count || 0);
  if (createdEntryCount > 0) {
    parts.push(`创建条目 ${createdEntryCount} 条`);
  } else if (item?.is_creator) {
    parts.push("创建条目");
  }
  if (Number(item?.approved_revision_count || 0) > 0) {
    parts.push(`已通过 ${Number(item.approved_revision_count)} 次修订`);
  }
  if (item.first_contributed_at) parts.push(`首次贡献 ${formatDate(item?.first_contributed_at)}`);
  if (item.last_contributed_at && formatDate(item.last_contributed_at) !== formatDate(item.first_contributed_at)) {
    parts.push(`最近贡献 ${formatDate(item?.last_contributed_at)}`);
  }
  return parts.join(" · ");
}

</script>

<style scoped>
.byline {font-size:14px;color:var(--ui-text-toned);}
.byline-row,.contributors-toggle,.faces,li {display:flex;align-items:center;}
.byline-row {flex-wrap:wrap;gap:4px 16px;}
.contributors-toggle {
  background:transparent;
  color:inherit;
  border:0;
  padding:3px 0;
  gap:8px;
  font:inherit;
  cursor:pointer;
  max-width:100%;
}
strong {font-weight:600;color:var(--ui-text-highlighted);overflow-wrap:anywhere;}
.contributors-toggle strong {overflow:hidden;white-space:nowrap;text-overflow:ellipsis;}
.contributors-toggle:hover strong {color:var(--ui-primary-text);}
.contributors-toggle svg {color:var(--ui-text-muted);flex:none;}
[aria-expanded="true"] svg {transform:rotate(180deg);}
.face {
  display:grid;
  place-items:center;
  grid-template: minmax(0,1fr) / minmax(0,1fr);
  width:30px;
  height:30px;
  border-radius:50%;
  box-shadow:0 0 0 2px var(--ui-bg);
  background:var(--ui-color-primary-100);
  color:var(--ui-primary-text);
  font-weight:700;
  flex:none;
}
.face img {width:100%;height:100%;border-radius:inherit;object-fit:cover;min-width:0;min-height:0;}
.faces .face + .face {margin-left:-9px;}
.role {color:var(--ui-text-muted);font-size:12px;white-space:nowrap;}
.compact,.contributors-panel p {font-size:13px;}
.contributors-panel p {margin:0;color:var(--ui-text-muted);line-height:1.65;}
.contributors-panel > p {margin:2px 0 6px 38px;}
ul {padding:0;margin:10px 0;list-style:none;max-height:min(320px,48dvh);overflow:auto;}
li {gap:12px;padding:10px 2px;border-top:1px solid var(--ui-border);}
li .role {margin-left:8px;}
@media(max-width:480px) {
  .byline-row {gap:4px 10px;}
  .contributors-toggle {font-size:13px;gap:5px;}
  .face {width:26px;height:26px;}
  .contributors-panel > p {margin-left:31px;}
}
</style>

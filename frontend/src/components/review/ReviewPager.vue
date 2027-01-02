<template>
  <nav v-if="page > 1 || hasNext" class="review-pager" aria-label="赛事资料审核翻页">
    <button type="button" class="btn" :disabled="busy || page === 1" @click="$emit('go', page - 1)">上一页</button>
    <span aria-live="polite">第 {{ page }} 页</span>
    <button type="button" class="btn" :disabled="busy || !hasNext" @click="$emit('go', page + 1)">下一页</button>
  </nav>
</template>

<script setup>
defineProps({ page: { type: Number, required: true }, hasNext: Boolean, busy: Boolean });
defineEmits(["go"]);
</script>

<style scoped>
.review-pager {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  flex-wrap: wrap;
  margin: 14px 0 4px;
}
span { font-size: 14px; font-variant-numeric: tabular-nums; }
button { min-height: 40px; padding-inline: 10px; }
</style>

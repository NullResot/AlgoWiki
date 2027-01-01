<template>
  <section ref="container" class="markdown" v-html="html"></section>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { useMarkdownCodeCopy } from "../composables/useMarkdownCodeCopy";
import { renderMarkdown } from "../services/markdown";

const props = defineProps<{ text: string }>();
const container = ref(null);
const html = computed(() => renderMarkdown(props.text));
useMarkdownCodeCopy(container, () => html.value);
</script>

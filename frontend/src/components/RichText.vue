<template>
  <section ref="container" class="markdown" v-html="html"></section>
</template>

<script setup lang="ts">
import { ref } from "vue";
import { useMarkdownCodeCopy } from "../composables/useMarkdownCodeCopy";
import { useMarkdownPreview } from "../composables/useMarkdownPreview";

const props = defineProps<{ text: string }>();
const container = ref(null);
const html = useMarkdownPreview(() => props.text);
useMarkdownCodeCopy(container, () => html.value);
</script>

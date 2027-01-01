<template>
  <img
    :key="url"
    :src="url"
    referrerpolicy="no-referrer"
    @error="onError"
  />
</template>

<script setup lang="ts">
import { useAvatar } from "../composables/useAvatar";

const props = defineProps<{ src?: string | null }>();
const { url, onError } = useAvatar(() => props.src);
</script>

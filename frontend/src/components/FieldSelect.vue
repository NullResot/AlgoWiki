<script setup>
import { computed } from "vue";

import { optionForKey, selectedKey } from "@/lib/select-options";
defineOptions({ inheritAttrs: false });
const props = defineProps({ disabled: Boolean, items: { type: Array, required: true } });
const model = defineModel();
const emit = defineEmits(["change"]);
const items = computed(() => props.items.map(({ label }, i) => ({
  label: String(label),
  value: String(i),
})));
const selected = computed(() => selectedKey(props.items, model.value));
function choose(key) {
  const item = optionForKey(props.items, key);
  if (!item) return;
  model.value = item.value;
  emit("change", item.value);
}
</script>

<template>
  <USelect v-bind="$attrs" class="field-select" :disabled="props.disabled"
    :items="items" :model-value="selected" placeholder="请选择" @update:model-value="choose" />
</template>

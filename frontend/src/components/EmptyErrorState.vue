<template>
  <div class="state-box" :class="`state-box--${tone}`">
    <UIcon class="state-icon" :name="tone === 'error' ? 'i-lucide-circle-alert' : 'i-lucide-inbox'" aria-hidden="true" />
    <strong class="state-title">{{ title }}</strong>
    <p v-if="description" class="state-desc">{{ description }}</p>
    <div v-if="actionLabel" class="state-actions">
      <UButton variant="outline" color="neutral" size="sm" type="button" class="btn btn-mini" :disabled="busy" @click="$emit('action')">
        {{ busy ? "处理中..." : actionLabel }}
      </UButton>
    </div>
  </div>
</template>

<script setup>
defineProps({
  title: {
    type: String,
    required: true,
  },
  description: {
    type: String,
    default: "",
  },
  actionLabel: {
    type: String,
    default: "",
  },
  busy: {
    type: Boolean,
    default: false,
  },
  tone: {
    type: String,
    default: "neutral",
  },
});

defineEmits(["action"]);
</script>

<style scoped>
.state-box {
  display: grid;
  gap: 8px;
  padding: 18px 20px;
  border: 1px dashed var(--ui-border-accented);
  border-radius: var(--radius-md);
  background: var(--ui-bg-muted);
  text-align: center;
  justify-items: center;
}

.state-box--error {
  border-style: solid;
  border-color: color-mix(in srgb, var(--ui-error) 35%, var(--ui-border));
  background: color-mix(in srgb, var(--ui-error) 7%, var(--ui-bg-muted));
}

.state-icon {font-size:23px;color:var(--ui-text-muted);}
.state-box--error .state-icon {color:var(--ui-error);}
.state-title {
  font-size: 15px;
  color: var(--ui-text-highlighted);
}

.state-desc {
  margin: 0;
  max-width: 48ch;
  font-size: 13.5px;
  color: var(--ui-text-muted);
  line-height: 1.6;
}

.state-actions {
  display: flex;
  gap: 8px;
  margin-top: 2px;
}
</style>

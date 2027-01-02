<template>
  <details v-if="options.length" class="local-picker" @toggle="toggle">
    <summary>从本机选择要导入的{{ noun }}（{{ options.length }}{{ unit }}）</summary>
    <div v-if="open">
      <p>这台设备可能由多人使用。请只选自己的收藏。导入成功后会移除对应的本机记录，账号已有的收藏不会被覆盖。</p>
      <div class="bulk">
        <label>
          <input type="checkbox" :checked="available.length > 0 && selected.length === available.length"
            :indeterminate="selected.length > 0 && selected.length < available.length"
            :disabled="busy || !available.length" @change="selected = $event.target.checked ? available : []" />
          全选可导入的{{ noun }}
        </label>
        <button type="button" class="btn btn-accent" :disabled="busy || !selected.length" @click="submit">
          {{ busy ? "处理中…" : "导入所选（" + selected.length + "）" }}
        </button>
      </div>
      <ul>
        <li v-for="row in options" :key="row.key">
          <label>
            <input v-model="selected" type="checkbox" :disabled="busy || row.disabled" :value="row.key" />
            <span>{{ row.label }}<small v-if="row.disabled">{{ row.reason || "缺少来源，请重新收藏" }}</small></span>
          </label>
          <button type="button" class="remove" :disabled="busy" :aria-label="'移除本机收藏 ' + row.label" @click="emit('remove', row.item)">移除</button>
        </li>
      </ul>
      <button v-if="options.length > 6" type="button" class="btn btn-accent" :disabled="busy || !selected.length" @click="submit">
        导入所选（{{ selected.length }}）
      </button>
    </div>
  </details>
</template>

<script setup>
import { computed, ref, watch } from "vue";
const props = defineProps({
  noun: { type: String, required: true },
  unit: { type: String, required: true },
  options: { type: Array, required: true },
  busy: Boolean,
});
const emit = defineEmits(["import", "remove"]);
const selected = ref([]);
const open = ref(false);
const available = computed(() => props.options.filter(row => !row.disabled).map(row => row.key));

function toggle(event) {
  open.value = event.target.open;
  if (!open.value) selected.value = [];
}
watch(available, keys => {
  const current = new Set(keys);
  selected.value = selected.value.filter(key => current.has(key));
});
function submit() {
  if (props.busy) return;
  const pending = props.options.filter(row => !row.disabled && selected.value.includes(row.key));
  if (pending.length) emit("import", pending.map(row => row.item));
}
</script>

<style scoped>
.local-picker { min-width: 0; font-size: .93rem; overflow-wrap: anywhere; }
summary { color: var(--link); cursor: pointer; font-weight: 650; padding-block: 8px; }
p, small { display: block; color: var(--text-soft); line-height: 1.65; margin: 6px 0; }
.bulk, li, label { display: flex; align-items: center; gap: 10px; }
.bulk { flex-wrap: wrap; justify-content: space-between; margin: 10px 0; }
label { flex: 1; min-width: 0; min-height: 40px; cursor: pointer; }
.bulk label { flex: 0 1 auto; }
ul { list-style: none; margin: 0; padding: 0; }
li { border-bottom: 1px solid var(--hairline); padding: 4px 0; }
li:last-child { border: none; }
input[type="checkbox"] { flex: none; width: 18px; height: 18px; accent-color: var(--accent); }
.remove { flex: none; border: 0; background: transparent; color: var(--text-soft); font: inherit; padding: 10px 8px; cursor: pointer; }
.remove:hover, summary:hover { text-decoration: underline; }
</style>

<template>
  <Teleport to="body">
    <Transition name="aw-modal">
      <div
        v-if="dialog"
        class="confirm-backdrop"
        @click.self="handleCancel"
      >
        <section
          class="confirm-dialog card aw-modal-panel"
          role="alertdialog"
          aria-modal="true"
          :aria-labelledby="titleId"
          :aria-describedby="descId"
        >
          <header class="confirm-head">
            <h3 :id="titleId">{{ dialog.title }}</h3>
            <UButton variant="ghost" color="neutral"
              type="button"
              class="confirm-close" icon="i-lucide-x"
              aria-label="关闭弹窗"
              @click="handleCancel"
            />
          </header>

          <p v-if="dialog.message" :id="descId" class="confirm-message">{{ dialog.message }}</p>

          <div v-if="dialog.choices && dialog.choices.length" class="confirm-choices" role="radiogroup">
            <UButton variant="ghost" color="neutral"
              v-for="item in dialog.choices"
              :key="item.value"
              type="button"
              class="confirm-choice"
              :class="{ 'is-selected': selectedChoice === item.value }"
              :aria-pressed="selectedChoice === item.value"
              @click="selectedChoice = item.value"
            >
              <strong>{{ item.label }}</strong>
              <small v-if="item.description">{{ item.description }}</small>
            </UButton>
          </div>

          <div v-if="dialog.requireText" class="confirm-field">
            <label class="confirm-label" :for="requireInputId">
              {{ dialog.requireLabel || `请输入 “${dialog.requireText}” 以确认继续：` }}
            </label>
            <UInput variant="none"
              :id="requireInputId"
              ref="primaryInputRef"
              v-model.trim="typedRequireText"
              class="field-shell" :ui="{ base: 'input' }"
              :placeholder="dialog.requireText"
              autocomplete="off"
              @keyup.enter="handleSubmit" />
          </div>

          <div v-if="dialog.inputLabel" class="confirm-field">
            <label class="confirm-label" :for="textInputId">{{ dialog.inputLabel }}</label>
            <UTextarea variant="none"
              :id="textInputId"
              ref="secondaryInputRef"
              v-model="typedInput"
              class="field-shell" :ui="{ base: 'textarea confirm-textarea' }"
              :placeholder="dialog.inputPlaceholder || '请输入内容'"
              :rows="3" />
          </div>

          <p v-if="validationError" class="confirm-error">{{ validationError }}</p>

          <footer class="confirm-actions">
            <UButton variant="ghost" color="neutral"
              ref="cancelBtnRef"
              type="button"
              class="btn"
              @click="handleCancel"
            >
              {{ dialog.cancelText || "取消" }}
            </UButton>
            <UButton variant="ghost" color="neutral"
              ref="confirmBtnRef"
              type="button"
              class="btn"
              :class="confirmButtonClass"
              :disabled="!canConfirm"
              @click="handleSubmit"
            >
              {{ dialog.confirmText || "确认" }}
            </UButton>
          </footer>
        </section>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { computed, nextTick, ref, watch } from "vue";

import { useOverlayA11y } from "../composables/useOverlayA11y";
import { useUiStore } from "../stores/ui";

const ui = useUiStore();
const dialog = computed(() => ui.confirmDialog);
const titleId = "aw-confirm-title";
const descId = "aw-confirm-desc";
const requireInputId = "aw-confirm-require";
const textInputId = "aw-confirm-text";

const typedRequireText = ref("");
const typedInput = ref("");
const selectedChoice = ref("");
const validationError = ref("");

const primaryInputRef = ref(null);
const secondaryInputRef = ref(null);
const cancelBtnRef = ref(null);
const confirmBtnRef = ref(null);

const canConfirm = computed(() => {
  if (!dialog.value) return false;
  if (dialog.value.requireText && typedRequireText.value !== dialog.value.requireText) {
    return false;
  }
  if (dialog.value.mode === "prompt" && dialog.value.choices?.length && !selectedChoice.value) {
    return false;
  }
  if (dialog.value.mode === "prompt" && dialog.value.inputRequired && !typedInput.value.trim()) {
    return false;
  }
  return true;
});

const confirmButtonClass = computed(() => {
  if (dialog.value?.tone === "danger") return "btn-danger";
  return "btn-accent";
});

function handleCancel() {
  if (!dialog.value) return;
  ui.resolveConfirmDialog(dialog.value.mode === "prompt" ? null : false);
}

function handleSubmit() {
  if (!dialog.value) return;
  if (dialog.value.requireText && typedRequireText.value !== dialog.value.requireText) {
    validationError.value = `请准确输入 “${dialog.value.requireText}”`;
    return;
  }
  if (dialog.value.mode === "prompt" && dialog.value.inputRequired && !typedInput.value.trim()) {
    validationError.value = "请填写必要说明后再提交";
    return;
  }
  if (dialog.value.mode === "prompt") {
    ui.resolveConfirmDialog({
      choice: selectedChoice.value,
      text: typedInput.value.trim(),
    });
    return;
  }
  ui.resolveConfirmDialog(true);
}

useOverlayA11y(() => Boolean(dialog.value), handleCancel);

watch(
  dialog,
  async (nextDialog) => {
    typedRequireText.value = "";
    typedInput.value = nextDialog?.initialInput || "";
    selectedChoice.value = nextDialog?.defaultChoice || nextDialog?.choices?.[0]?.value || "";
    validationError.value = "";
    if (!nextDialog) return;
    await nextTick();
    if (nextDialog.requireText && primaryInputRef.value?.inputRef) {
      primaryInputRef.value?.inputRef.focus();
      return;
    }
    if (nextDialog.inputLabel && secondaryInputRef.value?.textareaRef) {
      secondaryInputRef.value?.textareaRef.focus();
      return;
    }
    if (nextDialog.tone === "danger") {
      cancelBtnRef.value?.$el?.focus();
    } else {
      confirmBtnRef.value?.$el?.focus();
    }
  },
  { immediate: true }
);
</script>

<style scoped>
.confirm-backdrop {
  position: fixed;
  inset: 0;
  z-index: var(--z-confirm, 1400);
  display: grid;
  place-items: center;
  padding: 18px;
  background: color-mix(in srgb, #020617 48%, transparent);
}

.confirm-dialog {
  width: min(460px, calc(100vw - 24px));
  padding: 20px;
  display: grid;
  gap: 14px;
  background: var(--ui-bg);
  border: 1px solid var(--ui-border-accented);
  box-shadow: var(--shadow-md);
}

.confirm-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.confirm-head h3 {
  margin: 0;
  font-size: 19px;
  line-height: 1.35;
  color: var(--ui-text-highlighted);
}

.confirm-close {
  width: 30px;
  height: 30px;
  flex: 0 0 auto;
  border: 1px solid var(--ui-border);
  border-radius: 999px;
  background: var(--ui-bg-muted);
  color: var(--ui-text-muted);
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
  transition:
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-press, 90ms) var(--ease-out, ease);
}

.confirm-close:hover {
  color: var(--ui-text-highlighted);
  background: var(--ui-bg);
}

.confirm-close:active {
  transform: scale(0.94);
}

.confirm-message {
  margin: 0;
  color: var(--ui-text-highlighted);
  font-size: 14.5px;
  line-height: 1.65;
  overflow-wrap: anywhere;
}

.confirm-choices {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.confirm-choice {
  border: 1px solid var(--ui-border-accented);
  border-radius: var(--radius-sm);
  padding: 10px 12px;
  background: var(--ui-bg-muted);
  color: var(--ui-text-highlighted);
  text-align: left;
  cursor: pointer;
  display: grid;
  gap: 3px;
  transition:
    border-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    background-color var(--dur-fast, 150ms) var(--ease-standard, ease),
    transform var(--dur-press, 90ms) var(--ease-out, ease);
}

.confirm-choice strong {
  font-size: 13.5px;
  color: var(--ui-text-highlighted);
}

.confirm-choice small {
  font-size: 12px;
  color: var(--ui-text-muted);
  line-height: 1.4;
}

.confirm-choice.is-selected {
  border-color: var(--ui-primary);
  background: color-mix(in srgb, var(--ui-primary) 12%, var(--ui-bg));
}

.confirm-choice:active {
  transform: scale(0.98);
}

.confirm-field {
  display: grid;
  gap: 6px;
}

.confirm-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--ui-text-muted);
}

.confirm-textarea {
  min-height: 84px;
}

.confirm-error {
  margin: 0;
  font-size: 13px;
  color: var(--ui-error);
}

.confirm-actions {
  display: flex;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 10px;
}

@media (max-width: 520px) {
  .confirm-choices {
    grid-template-columns: 1fr;
  }
}
</style>

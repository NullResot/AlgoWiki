<template>
  <section class="auth-wrap" :class="{ 'auth-wrap-register': mode === 'register' }">
  <aside class="auth-visual" aria-label="AlgoWiki">
    <RouterLink to="/" class="auth-brand" aria-label="返回首页"><SiteLogo decorative /><span>AlgoWiki</span></RouterLink>
    <div class="auth-visual-center"><span class="auth-kicker">ALGORITHM · WIKI</span><p class="auth-wordmark">AlgoWiki</p><p>记录与分享算法知识</p></div>
  </aside>
  <article class="auth-card" :class="{ 'aw-is-shaking': authShake }">
    <h1 class="auth-heading">{{ mode === 'login' ? '登录 AlgoWiki' : mode === 'register' ? '创建账号' : '找回密码' }}</h1>

      <Transition name="aw-swap" mode="out-in">
        <form v-if="mode === 'login'" key="login" class="auth-form" @submit.prevent="login">
          <UInput variant="none"
            ref="loginFirstInputRef"
            class="field-shell" :ui="{ base: 'input' }"
            v-model.trim="loginForm.username"
            placeholder="用户名 / 邮箱 / 手机号"
            autocomplete="username"
            @input="clearError" />
          <div class="password-field">
            <UInput variant="none"
              class="field-shell" :ui="{ base: 'input password-input' }"
              v-model="loginForm.password"
              :type="passwordVisibility.login ? 'text' : 'password'"
              placeholder="密码"
              autocomplete="current-password"
              @input="clearError" />
            <UButton variant="ghost" color="neutral"
              class="password-toggle"
              type="button"
              :aria-label="passwordVisibility.login ? '隐藏密码' : '显示密码'"
              :title="passwordVisibility.login ? '隐藏密码' : '显示密码'"
              @click="togglePasswordVisibility('login')"
            >
              <UIcon :name="passwordVisibility.login ? 'i-lucide-eye-off' : 'i-lucide-eye'" aria-hidden="true" />
            </UButton>
          </div>
          <UButton type="submit" class="btn btn-accent" :disabled="submitting">
            {{ submitting ? "登录中..." : "登录" }}
          </UButton>
        </form>

        <form v-else-if="mode === 'register'" key="register" class="auth-form register-form" @submit.prevent="completeRegister">
          <UInput variant="none"
            ref="registerFirstInputRef"
            class="field-shell" :ui="{ base: 'input' }"
            v-model.trim="registerForm.username"
            placeholder="用户名"
            autocomplete="username"
            @input="handleRegisterCoreInput" />
          <UInput variant="none"
            class="field-shell" :ui="{ base: 'input' }"
            v-model.trim="registerForm.email"
            placeholder="邮箱（可选，用于找回账号）"
            autocomplete="email"
            @input="handleRegisterCoreInput" />
          <div class="phone-field">
                      <UInput variant="none"
            class="field-shell" :ui="{ base: 'input' }"
            v-model.trim="registerForm.phone_number"
            placeholder="手机号"
            autocomplete="tel"
            inputmode="tel"
            @input="handleRegisterCoreInput" />
            <UButton variant="outline" color="neutral"
              type="button"
              class="phone-code-button"
              :disabled="sendingCode || submitting || registerCooldown > 0"
              @click="sendRegisterCode"
            >
              <span class="tabular-nums">
                {{
                  sendingCode
                    ? "发送中..."
                    : registerCooldown > 0
                      ? `重新发送 (${registerCooldown}s)`
                      : registerTicket.token
                        ? "重新发送验证码"
                        : "发送验证码"
                }}
              </span>
            </UButton>
          </div>
                    <UInput variant="none"
            class="field-shell" :ui="{ base: 'input' }"
            v-model.trim="registerForm.school_name"
            autocomplete="organization"
            placeholder="学校"
            @input="handleRegisterCoreInput" />
          <UInput variant="none"
            class="field-shell" :ui="{ base: 'input' }"
            v-model.trim="registerForm.invitation_code"
            placeholder="邀请码（可选）"
            autocomplete="off"
            @input="clearError" />
          <p v-if="registerInviteHint" class="code-meta invite-hint">{{ registerInviteHint }}</p>
          <div class="password-field">
            <UInput variant="none"
              class="field-shell" :ui="{ base: 'input password-input' }"
              v-model="registerForm.password"
              :type="passwordVisibility.register ? 'text' : 'password'"
              placeholder="密码（至少8位，不能全为数字）"
              autocomplete="new-password"
              @input="handleRegisterCoreInput" />
            <UButton variant="ghost" color="neutral"
              class="password-toggle"
              type="button"
              :aria-label="passwordVisibility.register ? '隐藏密码' : '显示密码'"
              :title="passwordVisibility.register ? '隐藏密码' : '显示密码'"
              @click="togglePasswordVisibility('register')"
            >
              <UIcon :name="passwordVisibility.register ? 'i-lucide-eye-off' : 'i-lucide-eye'" aria-hidden="true" />
            </UButton>
          </div>


          <div v-if="registerTicket.token" class="code-card">
            <p class="code-title">验证码已发送</p>
            <p class="code-meta">
              验证码已发送至 {{ registerTicket.masked_phone }}。
              有效期 {{ Math.ceil(registerTicket.expires_in_seconds / 60) }} 分钟。
            </p>
            <UInput variant="none"
              ref="registerCodeInputRef"
              class="field-shell" :ui="{ base: 'input' }"
              v-model.trim="registerForm.code"
              placeholder="短信验证码"
              inputmode="numeric"
              @input="clearError" />
          </div>

          <p v-if="registerCompletionHint" class="code-meta action-hint">{{ registerCompletionHint }}</p>
          <div class="auth-actions">
            <UButton
              type="submit"
              class="btn btn-accent"
              :disabled="submitting || sendingCode || !registerTicket.token"
            >
              {{ submitting ? "处理中..." : "完成注册" }}
            </UButton>
          </div>
        </form>

        <form v-else key="reset" class="auth-form" @submit.prevent="completeResetPassword">
          <UInput variant="none"
            ref="resetFirstInputRef"
            class="field-shell" :ui="{ base: 'input' }"
            v-model.trim="resetForm.email"
            placeholder="注册邮箱"
            autocomplete="email"
            @input="handleResetEmailInput" />

          <div v-if="resetTicket.token" class="code-card">
            <p class="code-title">重置验证码已发送</p>
            <p class="code-meta">
              若该邮箱已注册，验证码已发送至 {{ resetTicket.masked_email }}。
            </p>
            <UInput variant="none"
              ref="resetCodeInputRef"
              class="field-shell" :ui="{ base: 'input' }"
              v-model.trim="resetForm.code"
              placeholder="邮箱验证码"
              inputmode="numeric"
              @input="clearError" />
            <div class="password-field">
              <UInput variant="none"
                class="field-shell" :ui="{ base: 'input password-input' }"
                v-model="resetForm.new_password"
                :type="passwordVisibility.resetNew ? 'text' : 'password'"
                placeholder="新密码"
                autocomplete="new-password"
                @input="clearError" />
              <UButton variant="ghost" color="neutral"
                class="password-toggle"
                type="button"
                :aria-label="passwordVisibility.resetNew ? '隐藏密码' : '显示密码'"
                :title="passwordVisibility.resetNew ? '隐藏密码' : '显示密码'"
                @click="togglePasswordVisibility('resetNew')"
              >
                <UIcon :name="passwordVisibility.resetNew ? 'i-lucide-eye-off' : 'i-lucide-eye'" aria-hidden="true" />
              </UButton>
            </div>
            <div class="password-field">
              <UInput variant="none"
                class="field-shell" :ui="{ base: 'input password-input' }"
                v-model="resetForm.confirm_password"
                :type="passwordVisibility.resetConfirm ? 'text' : 'password'"
                placeholder="确认新密码"
                autocomplete="new-password"
                @input="clearError" />
              <UButton variant="ghost" color="neutral"
                class="password-toggle"
                type="button"
                :aria-label="passwordVisibility.resetConfirm ? '隐藏密码' : '显示密码'"
                :title="passwordVisibility.resetConfirm ? '隐藏密码' : '显示密码'"
                @click="togglePasswordVisibility('resetConfirm')"
              >
                <UIcon :name="passwordVisibility.resetConfirm ? 'i-lucide-eye-off' : 'i-lucide-eye'" aria-hidden="true" />
              </UButton>
            </div>
          </div>

          <div class="auth-actions">
            <UButton variant="outline" color="neutral"
              type="button"
              class="btn"
              :disabled="sendingCode || submitting || resetCooldown > 0"
              @click="sendResetCode"
            >
              <span class="tabular-nums">
                {{
                  sendingCode
                    ? "发送中..."
                    : resetCooldown > 0
                      ? `重新发送 (${resetCooldown}s)`
                      : resetTicket.token
                        ? "重新发送验证码"
                        : "发送找回验证码"
                }}
              </span>
            </UButton>
            <UButton
              type="submit"
              class="btn btn-accent"
              :disabled="submitting || sendingCode || !resetTicket.token"
            >
              {{ submitting ? "处理中..." : "重置密码" }}
            </UButton>
          </div>
        </form>
      </Transition>
      <nav class="auth-switch" aria-label="账号操作">
        <template v-if="mode === 'login'">
          <span>还没有账号？</span>
          <button type="button" @click="switchMode('register')">立即注册</button>
          <button type="button" @click="switchMode('reset')">忘记密码？</button>
        </template>
        <template v-else>
          <span>{{ mode === 'register' ? '已有账号？' : '想起密码了？' }}</span>
          <button type="button" @click="switchMode('login')">返回登录</button>
        </template>
      </nav>

      <p v-if="infoMsg" class="meta info-text" aria-live="polite">{{ infoMsg }}</p>
    </article>
  </section>
</template>

<script setup>
import SiteLogo from "../components/SiteLogo.vue";
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { useAuthStore } from "../stores/auth";
import { useUiStore } from "../stores/ui";
import { resolveSafeRedirect } from "../utils/format";

const router = useRouter();
const route = useRoute();
const auth = useAuthStore();
const ui = useUiStore();

const mode = ref("login");
const errorMsg = ref("");
watch(errorMsg, (message) => { if (message) ui.error(message); }, { flush: "sync" });
const infoMsg = ref("");
const sendingCode = ref(false);
const submitting = ref(false);
const authShake = ref(false);
const registerCooldown = ref(0);
const resetCooldown = ref(0);
let cooldownTimer = 0;

const loginFirstInputRef = ref(null);
const registerFirstInputRef = ref(null);
const resetFirstInputRef = ref(null);
const registerCodeInputRef = ref(null);
const resetCodeInputRef = ref(null);
const registerTicket = reactive({
  token: "",
  masked_phone: "",
  expires_in_seconds: 0,
});
const resetTicket = reactive({
  token: "",
  masked_email: "",
  expires_in_seconds: 0,
});
const passwordVisibility = reactive({
  login: false,
  register: false,
  resetNew: false,
  resetConfirm: false,
});

const loginForm = reactive({
  username: "",
  password: "",
});

const registerForm = reactive({
  username: "",
  email: "",
  phone_number: "",
  school_name: "",
  invitation_code: "",
  password: "",
  code: "",
});

const registerInviteHint = computed(() => {
  const code = String(registerForm.invitation_code || "").trim();
  if (!code) return "";
  return `将使用邀请码 ${code.toUpperCase()} 完成注册。手机号验证通过后，邀请人会获得社区贡献。`;
});

const registerCompletionHint = computed(() => {
  if (!registerTicket.token) return "";
  if (!String(registerForm.code || "").trim()) return "请填写收到的短信验证码。";
  return "";
});

const resetForm = reactive({
  email: "",
  code: "",
  new_password: "",
  confirm_password: "",
});

function clearMessages() {
  errorMsg.value = "";
  infoMsg.value = "";
}

function clearError() {
  errorMsg.value = "";
}

function triggerShake() {
  authShake.value = false;
  window.requestAnimationFrame(() => {
    authShake.value = true;
    window.setTimeout(() => {
      authShake.value = false;
    }, 320);
  });
}

function resolvePostAuthDestination() {
  return resolveSafeRedirect(route.query.redirect) || { name: "profile" };
}

function normalizeLoginIdentifier(value) {
  const raw = String(value || "").trim();
  const compact = raw.replace(/[\s-]+/g, "");
  if (/^(?:\+?86)?1[3-9]\d{9}$/.test(compact)) {
    return compact.replace(/^\+?86/, "");
  }
  return raw;
}

function startCooldownLoop() {
  if (cooldownTimer) return;
  cooldownTimer = window.setInterval(() => {
    if (registerCooldown.value > 0) registerCooldown.value -= 1;
    if (resetCooldown.value > 0) resetCooldown.value -= 1;
    if (registerCooldown.value <= 0 && resetCooldown.value <= 0) {
      window.clearInterval(cooldownTimer);
      cooldownTimer = 0;
    }
  }, 1000);
}

function setRegisterCooldown(seconds) {
  const secs = Math.max(0, Math.floor(Number(seconds) || 0));
  if (!secs) return;
  registerCooldown.value = secs;
  startCooldownLoop();
}

function setResetCooldown(seconds) {
  const secs = Math.max(0, Math.floor(Number(seconds) || 0));
  if (!secs) return;
  resetCooldown.value = secs;
  startCooldownLoop();
}

function resetPasswordVisibility() {
  passwordVisibility.login = false;
  passwordVisibility.register = false;
  passwordVisibility.resetNew = false;
  passwordVisibility.resetConfirm = false;
}

function togglePasswordVisibility(key) {
  if (!(key in passwordVisibility)) return;
  passwordVisibility[key] = !passwordVisibility[key];
}

function clearRegisterSession() {
  registerTicket.token = "";
  registerTicket.masked_phone = "";
  registerTicket.expires_in_seconds = 0;
  registerForm.code = "";
}

function handleRegisterCoreInput() {
  clearError();
  if (registerTicket.token) {
    clearRegisterSession();
  }
}

function handleResetEmailInput() {
  clearError();
  if (resetTicket.token) {
    clearResetSession();
  }
}


function clearResetSession() {
  resetTicket.token = "";
  resetTicket.masked_email = "";
  resetTicket.expires_in_seconds = 0;
  resetForm.code = "";
}

function getErrorText(error, fallback) {
  const payload = error?.response?.data;
  if (!payload) return fallback;
  if (typeof payload === "string") return translateAuthError(payload);
  if (typeof payload.detail === "string") return translateAuthError(payload.detail);
  if (Array.isArray(payload)) return payload.map(translateAuthError).join("; ");
  if (typeof payload === "object") {
    const items = [];
    for (const [key, value] of Object.entries(payload)) {
      if (key === "request_id" || key === "retry_after_seconds") continue;
      const label = authFieldLabel(key);
      if (Array.isArray(value)) {
        items.push(`${label}: ${value.map(translateAuthError).join("; ")}`);
      } else if (typeof value === "string") {
        items.push(`${label}: ${translateAuthError(value)}`);
      }
    }
    if (items.length) return items.join("; ");
  }
  return fallback;
}

function authFieldLabel(key) {
  const labels = {
    username: "用户名",
    email: "邮箱",
    phone_number: "手机号",
    phone_country_code: "手机号",
    password: "密码",
    new_password: "新密码",
    confirm_password: "确认密码",
    school_name: "学校",
    code: "验证码",
    verify_code: "验证码",
    ticket_token: "验证码会话",
    non_field_errors: "提示",
  };
  return labels[key] || key;
}

function translateAuthError(message) {
  const text = String(message || "").trim();
  const exact = {
    "Username is required.": "请填写用户名。",
    "Invalid username or password.": "用户名或密码错误。",
    "This username is already in use.": "用户名已被使用，请换一个。",
    "Email is required.": "请填写邮箱。",
    "This email is already in use.": "邮箱已被使用，请换一个或直接留空。",
    "School is required.": "请填写学校。",
    "This phone number is already in use.": "手机号已绑定其他账号。",
    "Only mainland China phone numbers are supported.": "目前仅支持中国大陆手机号。",
    "Please enter a valid mainland China mobile number.": "请输入有效的中国大陆手机号。",
    "Please request a new verification code.": "请先发送新的验证码。",
    "Verification session is invalid.": "验证码会话无效，请重新发送验证码。",
    "Verification code expired. Please request a new one.": "验证码已过期，请重新发送。",
    "Please enter the verification code.": "请填写短信验证码。",
    "Verification code is incorrect or expired.": "验证码错误或已过期，请核对后重试。",
    "Too many incorrect attempts. Please request a new verification code.": "验证码错误次数过多，请重新发送验证码。",
  };
  if (exact[text]) return exact[text];
  if (text.includes("too short") && text.includes("at least 8")) {
    return "密码至少需要 8 个字符。";
  }
  if (text.includes("entirely numeric")) {
    return "密码不能全是数字。";
  }
  if (text.includes("too common")) {
    return "密码过于常见，请换一个更安全的密码。";
  }
  if (text.includes("too similar")) {
    return "密码不能与用户名、邮箱或学校过于相似。";
  }
  return text;
}

function normalizeMainlandPhone(value) {
  let text = String(value || "").replace(/\D/g, "");
  if (text.startsWith("86") && text.length === 13) {
    text = text.slice(2);
  }
  return text;
}

function getRegisterFormError() {
  const username = String(registerForm.username || "").trim();
  const email = String(registerForm.email || "").trim();
  const phone = normalizeMainlandPhone(registerForm.phone_number);
  const school = String(registerForm.school_name || "").trim();
  const password = String(registerForm.password || "");

  if (!username) return "请填写用户名。";
  if (email && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
    return "邮箱格式不正确。邮箱是可选项，也可以先留空。";
  }
  if (!phone) return "请填写手机号。";
  if (!/^1[3-9]\d{9}$/.test(phone)) return "请输入有效的中国大陆手机号。";
  if (!school) return "请填写学校。";
  if (!password) return "请填写密码。";
  if (password.length < 8) return "密码至少需要 8 个字符。";
  if (/^\d+$/.test(password)) return "密码不能全是数字。";
  const lowerPassword = password.toLowerCase();
  const comparableValues = [username, email.split("@")[0], school]
    .map((item) => String(item || "").trim().toLowerCase())
    .filter((item) => item.length >= 3);
  if (comparableValues.some((item) => lowerPassword.includes(item) || item.includes(lowerPassword))) {
    return "密码不能与用户名、邮箱或学校过于相似。";
  }
  return "";
}

function focusFirstInputForMode(nextMode = mode.value) {
  nextTick(() => {
    if (nextMode === "login") loginFirstInputRef.value?.inputRef?.focus();
    else if (nextMode === "register") registerFirstInputRef.value?.inputRef?.focus();
    else resetFirstInputRef.value?.inputRef?.focus();
  });
}

function switchMode(nextMode) {
  if (mode.value === nextMode) return;
  mode.value = nextMode;
  clearMessages();
  clearRegisterSession();
  clearResetSession();
  resetPasswordVisibility();
  focusFirstInputForMode(nextMode);
}

function applyInviteFromRoute() {
  const invite = String(route.query.invite || route.query.invitation || "").trim();
  if (invite) {
    registerForm.invitation_code = invite.toUpperCase();
    mode.value = "register";
  }
  if (String(route.query.mode || "").trim() === "register") {
    mode.value = "register";
  }
}

async function login() {
  if (submitting.value) return;
  clearMessages();
  if (!String(loginForm.username || "").trim() || !loginForm.password) {
    errorMsg.value = "请输入账号和密码。";
    triggerShake();
    return;
  }
  submitting.value = true;
  try {
    await auth.login({
      username: normalizeLoginIdentifier(loginForm.username),
      password: loginForm.password,
    });
    await router.push(resolvePostAuthDestination());
  } catch (error) {
    errorMsg.value = getErrorText(error, "登录失败");
    triggerShake();
  } finally {
    submitting.value = false;
  }
}

async function sendRegisterCode() {
  if (sendingCode.value || submitting.value || registerCooldown.value > 0) return;
  clearMessages();
  const validationError = getRegisterFormError();
  if (validationError) {
    errorMsg.value = validationError;
    triggerShake();
    return;
  }

  sendingCode.value = true;
  try {
    const data = await auth.requestRegisterPhoneCode({
      username: registerForm.username,
      email: registerForm.email,
      phone_country_code: "86",
      phone_number: normalizeMainlandPhone(registerForm.phone_number),
      school_name: registerForm.school_name,
      invitation_code: registerForm.invitation_code,
      password: registerForm.password,
    });
    registerTicket.token = data.ticket_token || "";
    registerTicket.masked_phone = data.masked_phone || "";
    registerTicket.expires_in_seconds = Number(data.expires_in_seconds || 0);
    registerForm.code = "";
    setRegisterCooldown(Number(data?.retry_after_seconds || 60));
    infoMsg.value = `验证码已发送至 ${registerTicket.masked_phone}。`;
    nextTick(() => registerCodeInputRef.value?.inputRef?.focus());
  } catch (error) {
    const retryAfter = Number(error?.response?.data?.retry_after_seconds || 0);
    if (retryAfter > 0) setRegisterCooldown(retryAfter);
    errorMsg.value = getErrorText(error, "注册验证码发送失败");
    triggerShake();
  } finally {
    sendingCode.value = false;
  }
}

async function completeRegister() {
  if (submitting.value || sendingCode.value) return;
  clearMessages();
  const validationError = getRegisterFormError();
  if (validationError) {
    errorMsg.value = `请先修正注册信息：${validationError}`;
    triggerShake();
    return;
  }
  if (!registerTicket.token) {
    errorMsg.value = "请先点击“发送验证码”，完成短信验证后再注册。";
    triggerShake();
    return;
  }
  if (!String(registerForm.code || "").trim()) {
    errorMsg.value = "请填写收到的短信验证码。";
    triggerShake();
    return;
  }

  submitting.value = true;
  try {
    const payload = {
      ticket_token: registerTicket.token,
      code: registerForm.code,
    };
    await auth.register(payload);
    await router.push(resolvePostAuthDestination());
  } catch (error) {
    errorMsg.value = getErrorText(error, "注册失败");
    triggerShake();
  } finally {
    submitting.value = false;
  }
}

async function sendResetCode() {
  if (sendingCode.value || submitting.value || resetCooldown.value > 0) return;
  clearMessages();
  if (!String(resetForm.email || "").trim()) {
    errorMsg.value = "请先填写注册邮箱。";
    triggerShake();
    return;
  }
  sendingCode.value = true;
  try {
    const data = await auth.requestPasswordResetCode({
      email: resetForm.email,
    });
    resetTicket.token = data.ticket_token || "";
    resetTicket.masked_email = data.masked_email || "";
    resetTicket.expires_in_seconds = Number(data.expires_in_seconds || 0);
    resetForm.code = "";
    setResetCooldown(Number(data?.retry_after_seconds || 60));
    infoMsg.value = data.detail || "若该邮箱已注册，验证码已发送。";
    nextTick(() => resetCodeInputRef.value?.inputRef?.focus());
  } catch (error) {
    const retryAfter = Number(error?.response?.data?.retry_after_seconds || 0);
    if (retryAfter > 0) setResetCooldown(retryAfter);
    errorMsg.value = getErrorText(error, "找回密码验证码发送失败");
    triggerShake();
  } finally {
    sendingCode.value = false;
  }
}

async function completeResetPassword() {
  if (submitting.value || sendingCode.value) return;
  clearMessages();
  if (!resetTicket.token) {
    errorMsg.value = "请先发送找回验证码。";
    triggerShake();
    return;
  }
  if (!String(resetForm.code || "").trim() || !resetForm.new_password || !resetForm.confirm_password) {
    errorMsg.value = "请完整填写验证码和新密码。";
    triggerShake();
    return;
  }
  if (resetForm.new_password !== resetForm.confirm_password) {
    errorMsg.value = "两次输入的新密码不一致。";
    triggerShake();
    return;
  }

  submitting.value = true;
  try {
    await auth.resetPassword({
      ticket_token: resetTicket.token,
      code: resetForm.code,
      new_password: resetForm.new_password,
      confirm_password: resetForm.confirm_password,
    });
    await router.push(resolvePostAuthDestination());
  } catch (error) {
    errorMsg.value = getErrorText(error, "密码重置失败");
    triggerShake();
  } finally {
    submitting.value = false;
  }
}

watch(
  () => [route.query.invite, route.query.invitation, route.query.mode],
  () => applyInviteFromRoute(),
);

onMounted(() => {
  applyInviteFromRoute();
  focusFirstInputForMode();
});

onBeforeUnmount(() => {
  if (cooldownTimer) {
    window.clearInterval(cooldownTimer);
    cooldownTimer = 0;
  }
});

</script>

<style scoped>
.auth-wrap {
  display: grid;
  place-items: center;
  align-content: center;
  padding-block: 32px;
  min-height: calc(100vh - 180px);
}

.auth-card {
  width: min(410px, 100%);
  min-width: 0;
}

.auth-tabs {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.auth-form {
  display: grid;
  gap: 10px;
}

.password-field {
  position: relative;
}
.phone-field { position: relative; }
.phone-field :deep(input) { padding-right: 125px; }
.phone-code-button { position: absolute; right: 6px; top: 50%; transform: translateY(-50%); padding: 4px 8px; font-size: 12px; white-space: nowrap; }

.field-shell :deep(.password-input) {
  padding-right: 64px;
}

.password-toggle {
  position: absolute;
  top: 50%;
  right: 14px;
  transform: translateY(-50%);
  border: 0;
  background: transparent;
  padding: 2px 4px;
  font-size: 16px;
  font-weight: 600;
  color: var(--ui-text-muted);
  cursor: pointer;
}

.password-toggle:hover {
  color: var(--ui-primary);
}

.auth-actions {
  display: grid;
  gap: 10px;
  grid-template-columns: 1fr;
}
.auth-actions .btn { width: 100%; justify-content: center; padding: 13px; }
.register-form .auth-actions { grid-template-columns: 1fr; }

.field-help,
.action-hint {
  margin-top: -4px;
  line-height: 1.6;
}



.code-card {
  display: grid;
  gap: 10px;
  padding: 14px;
  border: 1px solid color-mix(in srgb, var(--ui-primary) 26%, var(--ui-border));
  border-radius: var(--radius-xl);
  background: color-mix(in srgb, var(--ui-primary) 6%, var(--ui-bg-muted));
}

.code-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--ui-text-highlighted);
}

.code-meta {
  margin: 0;
  font-size: 12px;
  color: var(--ui-text-muted);
}

.info-text {
  margin-top: 10px;
  color: var(--ui-primary);
}

.error-text {
  margin-top: 10px;
  color: var(--ui-error, #e11d48);
}

.auth-wrap {grid-template-columns:minmax(0,1fr);}
.auth-intro {text-align:center;margin-bottom:26px;}
.auth-intro :deep(svg) {display:inline-block;width:52px;height:52px;margin-bottom:12px;}
.auth-intro h1 {font-size:27px;letter-spacing:-.03em;}
.auth-card .auth-tabs {display:grid;grid-template-columns:repeat(3,1fr);gap:3px;padding:4px;background:var(--ui-bg-muted);border-radius:var(--radius-lg);margin-bottom:22px;}
.auth-tabs .btn {box-shadow:none;border:0;color:var(--ui-text-muted);background:transparent;padding:10px 4px;}
.auth-tabs .btn:hover {color:var(--ui-text-highlighted);}
.auth-tabs .btn[aria-selected=true] {background:var(--ui-bg);box-shadow:0 1px 4px var(--ui-border-accented);color:var(--ui-text-highlighted);}
.auth-card .auth-form {gap:16px;}
.auth-form > .btn[type=submit] {padding:13px;}
.auth-form :deep(input) {min-width:0;}
.auth-wrap-register { align-content: start; padding-inline: 16px; }
.auth-wrap-register .auth-card { box-sizing: border-box; width: min(680px, 100%); padding: 24px; border: 1px solid var(--ui-border); border-radius: var(--radius-xl); background: var(--ui-bg); }
.auth-wrap-register .auth-tabs { margin-bottom: 22px; }
.auth-card .register-form { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.register-form > * { grid-column: 1 / -1; min-width: 0; }
.register-form > .field-shell:nth-child(-n + 4) { grid-column: auto; width: 100%; }
.register-form .auth-actions { display: grid; grid-template-columns: 1fr; }
.register-form .auth-actions .btn { width: 100%; justify-content: center; }
@media (max-width: 600px) { .auth-wrap-register .auth-card { padding: 18px; } .auth-card .register-form, .register-form .auth-actions { grid-template-columns: 1fr; } }

@media (min-width: 900px) { .auth-wrap { box-sizing: border-box; width: min(680px, 100%); margin-inline: auto; grid-template-columns: minmax(0, 1fr); align-content: center; padding-block: 16px; } .auth-intro { display: flex; align-items: center; justify-content: center; gap: 12px; margin-bottom: 16px; } .auth-intro :deep(svg) { width: 32px; height: 32px; margin-bottom: 0; } .auth-intro h1 { font-size: 22px; } .auth-card { box-sizing: border-box; width: min(480px, 100%); padding: 20px; border: 1px solid var(--ui-border); border-radius: var(--radius-xl); background: var(--ui-bg); } .auth-wrap-register .auth-card { padding: 20px; } .auth-wrap-register .auth-tabs { margin-bottom: 16px; } .auth-card .register-form { gap: 12px; } }
/* Keep the card and its tabs steady while the form changes. */
.auth-wrap, .auth-wrap-register { align-content: center; padding-inline: 16px; }
.auth-card, .auth-wrap-register .auth-card { box-sizing: border-box; display: flex; flex-direction: column; width: min(680px, 100%); min-height: 500px; padding: 20px; border: 1px solid var(--ui-border); border-radius: var(--radius-xl); background: var(--ui-bg); }
.auth-card .auth-form { width: min(480px, 100%); margin: auto; }
.auth-card .register-form { width: 100%; }
@media (max-width: 600px) { .auth-card, .auth-wrap-register .auth-card { min-height: 650px; padding: 18px; } }
/* Split authentication layout */
.auth-wrap, .auth-wrap-register { box-sizing: border-box; display: grid; grid-template-columns: minmax(0, 1fr) minmax(320px, 400px); align-items: stretch; align-content: stretch; place-items: stretch; width: min(1100px, 100%); min-height: calc(100vh - 180px); margin-inline: auto; padding: 0; }
.auth-visual { display: flex; flex-direction: column; min-width: 0; padding: 30px; border-right: 1px solid var(--ui-border); background-color: var(--ui-bg-muted); background-image: radial-gradient(ellipse 70% 45% at 50% 30%, color-mix(in oklab, var(--ui-primary) 8%, transparent), transparent 72%), linear-gradient(color-mix(in srgb, var(--ui-border) 55%, transparent) 1px, transparent 1px), linear-gradient(90deg, color-mix(in srgb, var(--ui-border) 55%, transparent) 1px, transparent 1px); background-size: auto, 28px 28px, 28px 28px; }
.auth-brand { display: flex; align-items: center; gap: 9px; color: var(--ui-text-highlighted); font-weight: 700; }
.auth-brand :deep(svg) { width: 28px; height: 28px; }
.auth-visual-center { display: flex; flex: 1; flex-direction: column; align-items: center; justify-content: center; text-align: center; color: var(--ui-text-muted); }
.auth-kicker { color: var(--ui-primary-text); font-size: 11px; font-weight: 700; letter-spacing: .18em; }
.auth-wordmark { margin: 12px 0 8px; color: var(--ui-text-highlighted); font-size: clamp(38px, 5vw, 64px); font-weight: 800; letter-spacing: -.04em; }
.auth-visual-center p:last-child { margin: 0; font-size: 14px; }
.auth-card, .auth-wrap-register .auth-card { box-sizing: border-box; display: flex; flex-direction: column; justify-content: center; width: 100%; min-height: 0; padding: 28px 36px; border: 0; border-radius: 0; background: var(--ui-bg); }
.auth-heading { margin: 0 0 22px; color: var(--ui-text-highlighted); font-size: 24px; font-weight: 700; letter-spacing: -.02em; }
.auth-card .auth-form { width: 100%; margin: 0; gap: 10px; }
.auth-card .register-form { grid-template-columns: minmax(0, 1fr); }
.auth-switch { display: flex; align-items: center; flex-wrap: wrap; gap: 6px 10px; margin-top: 18px; color: var(--ui-text-muted); font-size: 13px; }
.auth-switch button { padding: 0; border: 0; background: transparent; color: var(--ui-primary-text); cursor: pointer; font: inherit; }
.auth-switch button:hover { text-decoration: underline; }
.auth-switch button:focus-visible { outline: 2px solid var(--ui-primary); outline-offset: 3px; }
@media (max-width: 720px) {
.auth-wrap, .auth-wrap-register { display: flex; flex-direction: column; min-height: 0; }
.auth-visual { padding: 18px 24px; border-right: 0; border-bottom: 1px solid var(--ui-border); }
.auth-visual-center { display: none; }
.auth-card, .auth-wrap-register .auth-card { min-height: 0; padding: 28px 24px; }
}
.auth-wrap, .auth-wrap-register { width: 100%; min-height: 100vh; }
@media (max-width: 720px) { .auth-card, .auth-wrap-register .auth-card { flex: 1 0 auto; } }
</style>

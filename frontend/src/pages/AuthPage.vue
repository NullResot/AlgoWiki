<template>
  <section class="auth-wrap">
    <article class="card auth-card" :class="{ 'aw-is-shaking': authShake }">
      <h1>{{ mode === "register" ? "注册 AlgoWiki" : mode === "reset" ? "找回密码" : "登录 AlgoWiki" }}</h1>
      <p v-if="mode === 'register'" class="auth-context">
        {{ registerTicket.token ? "第 2 步，验证手机并完成注册。" : "第 1 步，填写资料。下一步用短信验证手机号。" }}
      </p>
      <p v-else-if="mode === 'login'" class="auth-context">{{ loginHint }}</p>
      <p class="auth-context" v-else>用账号已验证的邮箱接收验证码，再设置新密码。</p>
      <div class="auth-tabs" role="tablist" aria-label="账号操作模式">
        <button
          type="button"
          role="tab"
          :disabled="sendingCode || submitting"
          :aria-selected="mode === 'login'"
          class="btn"
          :class="{ 'btn-accent': mode === 'login' }"
          @click="switchMode('login')"
        >
          登录
        </button>
        <button
          type="button"
          role="tab"
          :disabled="sendingCode || submitting"
          :aria-selected="mode === 'register'"
          class="btn"
          :class="{ 'btn-accent': mode === 'register' }"
          @click="switchMode('register')"
        >
          注册
        </button>
        <button
          type="button"
          role="tab"
          :disabled="sendingCode || submitting"
          :aria-selected="mode === 'reset'"
          class="btn"
          :class="{ 'btn-accent': mode === 'reset' }"
          @click="switchMode('reset')"
        >
          找回密码
        </button>
      </div>

      <Transition name="aw-swap" mode="out-in">
        <form v-if="mode === 'login'" key="login" class="auth-form" @submit.prevent="login">
          <input
            ref="loginFirstInputRef"
            class="input"
            v-model.trim="loginForm.username"
            aria-label="用户名 / 邮箱 / 手机号"
            placeholder="用户名 / 邮箱 / 手机号"
            autocomplete="username"
            @input="clearError"
          />
          <div class="password-field">
            <input
              class="input password-input"
              v-model="loginForm.password"
              :type="passwordVisibility.login ? 'text' : 'password'"
              aria-label="密码"
              placeholder="密码"
              autocomplete="current-password"
              @input="clearError"
            />
            <button
              class="password-toggle"
              type="button"
              :aria-label="passwordVisibility.login ? '隐藏密码' : '显示密码'"
              :title="passwordVisibility.login ? '隐藏密码' : '显示密码'"
              @click="togglePasswordVisibility('login')"
            >
              {{ passwordVisibility.login ? "隐藏" : "显示" }}
            </button>
          </div>
          <button type="submit" class="btn btn-accent" :disabled="submitting">
            {{ submitting ? "登录中..." : "登录" }}
          </button>
        </form>

        <form v-else-if="mode === 'register'" key="register" class="auth-form" @submit.prevent="completeRegister">
          <fieldset v-show="!registerTicket.token" class="register-fields" :disabled="sendingCode || submitting">
            <input
              ref="registerFirstInputRef"
              class="input"
              v-model.trim="registerForm.username"
              aria-label="用户名"
              placeholder="用户名"
              autocomplete="username"
              @input="handleRegisterCoreInput"
            />
            <input
              class="input"
              v-model.trim="registerForm.phone_number"
              aria-label="手机号"
              placeholder="中国大陆手机号"
              autocomplete="tel"
              inputmode="tel"
              @input="handleRegisterCoreInput"
            />
            <input
              class="input"
              v-model.trim="registerForm.school_name"
              autocomplete="organization"
              aria-label="学校"
              placeholder="学校"
              @input="handleRegisterCoreInput"
            />
            <div class="password-field">
              <input
                class="input password-input"
                v-model="registerForm.password"
                :type="passwordVisibility.register ? 'text' : 'password'"
                aria-label="密码"
                placeholder="密码"
                autocomplete="new-password"
                @input="handleRegisterCoreInput"
              />
              <button
                class="password-toggle"
                type="button"
                :aria-label="passwordVisibility.register ? '隐藏密码' : '显示密码'"
                :title="passwordVisibility.register ? '隐藏密码' : '显示密码'"
                @click="togglePasswordVisibility('register')"
              >
                {{ passwordVisibility.register ? "隐藏" : "显示" }}
              </button>
            </div>
            <p class="field-help">
              至少 8 位，请避免纯数字、常用密码和个人信息。
            </p>

            <input
              class="input"
              v-model.trim="registerForm.email"
              aria-label="邮箱（选填，验证后可找回密码）"
              placeholder="邮箱（选填，验证后可找回密码）"
              autocomplete="email"
              @input="handleRegisterCoreInput"
            />
            <input
              class="input"
              v-model.trim="registerForm.invitation_code"
              aria-label="邀请码（可选）"
              placeholder="邀请码（可选）"
              autocomplete="off"
              @input="handleRegisterCoreInput"
            />
            <p v-if="registerInviteHint" class="code-meta invite-hint">{{ registerInviteHint }}</p>
          </fieldset>

          <div v-if="registerTicket.token" class="code-card">
            <p class="code-title">正在注册 {{ registerForm.username }}</p>
            <p class="code-meta">
              验证码已发送至 {{ registerTicket.masked_phone }}。
              有效期 {{ Math.ceil(registerTicket.expires_in_seconds / 60) }} 分钟。
            </p>
            <input
              ref="registerCodeInputRef"
              class="input"
              v-model.trim="registerForm.code"
              aria-label="短信验证码"
              placeholder="短信验证码"
              autocomplete="one-time-code"
              inputmode="numeric"
              @input="clearError"
            />
          </div>

          <template v-if="registerTicket.token">
            <button type="button" class="back-edit" :disabled="submitting || sendingCode" @click="editRegistration">
              返回修改资料并重新验证
            </button>
            <details class="avatar-options">
              <summary>{{ registerAvatarFile ? "已选头像，可更换或移除" : "选择头像（可跳过）" }}</summary>
              <div class="register-avatar-card">
                <div class="register-avatar-preview">
                  <img :src="registerAvatarPreviewSrc" alt="注册头像预览" />
                </div>
                <div class="register-avatar-body">
                  <strong>注册头像</strong>
                  <p class="code-meta">支持 JPG、PNG、WebP，最大 2MB。未上传时使用默认头像。</p>
                  <input
                    ref="registerAvatarInputRef"
                    class="visually-hidden-input"
                    aria-label="选择注册头像"
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    @change="onRegisterAvatarSelected"
                  />
                  <div class="register-avatar-actions">
                    <button class="btn btn-mini" type="button" @click="pickRegisterAvatar">
                      {{ registerAvatarFile ? "重新选择" : "上传头像" }}
                    </button>
                    <button
                      v-if="registerAvatarFile"
                      class="btn btn-mini"
                      type="button"
                      @click="clearRegisterAvatar"
                    >
                      移除
                    </button>
                  </div>
                </div>
              </div>
            </details>
          </template>
          <div class="auth-actions">
            <button v-if="registerTicket.token" class="btn" type="button"
              :disabled="sendingCode || submitting || registerCooldown > 0" @click="sendRegisterCode">
              {{ sendingCode ? "发送中…" : registerCooldown > 0 ? "重新发送 (" + registerCooldown + "s)" : "重新发送验证码" }}
            </button>
            <button type="submit" class="btn btn-accent"
              :disabled="submitting || sendingCode || (!registerTicket.token && registerCooldown > 0)">
              {{ registerAction }}
            </button>
          </div>
        </form>

        <form v-else key="reset" class="auth-form" @submit.prevent="completeResetPassword">
          <input
            ref="resetFirstInputRef"
            class="input"
            v-model.trim="resetForm.email"
            aria-label="已验证的邮箱"
            placeholder="已验证的邮箱"
            :readonly="sendingCode || submitting"
            autocomplete="email"
            @input="handleResetEmailInput"
          />

          <div v-if="resetTicket.token" class="code-card">
            <p class="code-title">查收邮箱验证码</p>
            <p class="code-meta">
              若 {{ resetTicket.masked_email }} 已绑定并验证，请查收验证码，也可以检查垃圾邮件。
            </p>
            <input
              ref="resetCodeInputRef"
              class="input"
              v-model.trim="resetForm.code"
              aria-label="邮箱验证码"
              placeholder="邮箱验证码"
              autocomplete="one-time-code"
              inputmode="numeric"
              @input="clearError"
            />
            <div class="password-field">
              <input
                class="input password-input"
                v-model="resetForm.new_password"
                :type="passwordVisibility.resetNew ? 'text' : 'password'"
                aria-label="新密码"
                placeholder="新密码"
                autocomplete="new-password"
                @input="clearError"
              />
              <button
                class="password-toggle"
                type="button"
                :aria-label="passwordVisibility.resetNew ? '隐藏密码' : '显示密码'"
                :title="passwordVisibility.resetNew ? '隐藏密码' : '显示密码'"
                @click="togglePasswordVisibility('resetNew')"
              >
                {{ passwordVisibility.resetNew ? "隐藏" : "显示" }}
              </button>
            </div>
            <div class="password-field">
              <input
                class="input password-input"
                v-model="resetForm.confirm_password"
                :type="passwordVisibility.resetConfirm ? 'text' : 'password'"
                aria-label="确认新密码"
                placeholder="确认新密码"
                autocomplete="new-password"
                @input="clearError"
              />
              <button
                class="password-toggle"
                type="button"
                :aria-label="passwordVisibility.resetConfirm ? '隐藏密码' : '显示密码'"
                :title="passwordVisibility.resetConfirm ? '隐藏密码' : '显示密码'"
                @click="togglePasswordVisibility('resetConfirm')"
              >
                {{ passwordVisibility.resetConfirm ? "隐藏" : "显示" }}
              </button>
            </div>
          </div>

          <div class="auth-actions">
            <button v-if="resetTicket.token" type="button" class="btn"
              :disabled="sendingCode || submitting || resetCooldown > 0" @click="sendResetCode">
              {{ sendingCode ? "发送中…" : resetCooldown > 0 ? "重新发送 (" + resetCooldown + "s)" : "重新发送验证码" }}
            </button>
            <button type="submit" class="btn btn-accent"
              :disabled="submitting || sendingCode || (!resetTicket.token && resetCooldown > 0)">
              {{ resetAction }}
            </button>
          </div>
        </form>
      </Transition>

      <p v-if="errorMsg" class="meta error-text" role="alert">{{ errorMsg }}</p>
    </article>
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import { useUiStore } from "../stores/ui";
import { useAuthStore } from "../stores/auth";
import { extractApiError, resolveSafeRedirect } from "../utils/format";

const router = useRouter();
const route = useRoute();
const auth = useAuthStore();
const ui = useUiStore();

const mode = ref("login");
const errorMsg = ref("");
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
const DEFAULT_AVATAR_URL = "/wiki-assets/default-avatar.svg";
const registerAvatarInputRef = ref(null);
const registerAvatarFile = ref(null);
const registerAvatarPreviewUrl = ref("");
const registerAvatarMaxBytes = 2 * 1024 * 1024;
const allowedRegisterAvatarMimeTypes = new Set(["image/jpeg", "image/png", "image/webp"]);
const registerAvatarPreviewSrc = computed(() => registerAvatarPreviewUrl.value || DEFAULT_AVATAR_URL);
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

const registerAction = computed(() => {
  if (submitting.value || sendingCode.value) return "处理中…";
  if (registerTicket.token) return "完成注册";
  if (registerCooldown.value > 0) return "重新发送 (" + registerCooldown.value + "s)";
  return "发送短信验证码";
});

const resetAction = computed(() => {
  if (submitting.value || sendingCode.value) return "处理中…";
  if (resetTicket.token) return "重置密码";
  if (resetCooldown.value > 0) return "重新发送 (" + resetCooldown.value + "s)";
  return "发送找回验证码";
});

const resetForm = reactive({
  email: "",
  code: "",
  new_password: "",
  confirm_password: "",
});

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

const loginHint = computed(() => {
  const next = resolveSafeRedirect(route.query.redirect);
  if (next?.startsWith("/pulse")) return "登录后返回今日脉冲，继续挑战、投票或讨论。";
  if (next?.startsWith("/moments/discussions")) return "登录后将回到这场讨论，可以写下你的思路。";
  if (next?.startsWith("/school-surveys")) return "登录后返回高校调研，查看或填写校队问卷。";
  if (next?.startsWith("/competitions")) return "登录后将回到当前赛事页面。可按需导入这台设备上的游客补题进度。";
  if (next) return "登录后将返回刚才的页面。";
  return "登录后可同步补题进度、收藏文章，也能参与每日挑战。";
});

function resolvePostAuthDestination() {
  return resolveSafeRedirect(route.query.redirect) || { name: "home" };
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

function editRegistration() {
  clearRegisterSession();
  clearError();
  focusFirstInputForMode("register");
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

function revokeRegisterAvatarPreview() {
  if (registerAvatarPreviewUrl.value) {
    URL.revokeObjectURL(registerAvatarPreviewUrl.value);
  }
  registerAvatarPreviewUrl.value = "";
}

function pickRegisterAvatar() {
  registerAvatarInputRef.value?.click();
}

function clearRegisterAvatar() {
  registerAvatarFile.value = null;
  revokeRegisterAvatarPreview();
  if (registerAvatarInputRef.value) {
    registerAvatarInputRef.value.value = "";
  }
}

function onRegisterAvatarSelected(event) {
  const file = event.target.files?.[0] || null;
  if (!file) return;
  const fileName = String(file.name || "").toLowerCase();
  const hasAllowedExtension = [".jpg", ".jpeg", ".png", ".webp"].some((ext) => fileName.endsWith(ext));
  if (!allowedRegisterAvatarMimeTypes.has(file.type) && !hasAllowedExtension) {
    errorMsg.value = "仅支持 JPG、PNG、WebP 头像。";
    clearRegisterAvatar();
    return;
  }
  if (file.size > registerAvatarMaxBytes) {
    errorMsg.value = "头像图片不能超过 2MB。";
    clearRegisterAvatar();
    return;
  }
  revokeRegisterAvatarPreview();
  registerAvatarFile.value = file;
  registerAvatarPreviewUrl.value = URL.createObjectURL(file);
}

function clearResetSession() {
  resetTicket.token = "";
  resetTicket.masked_email = "";
  resetTicket.expires_in_seconds = 0;
  resetForm.code = "";
}

function getErrorText(error, fallback) {
  return extractApiError(error, fallback, translateAuthError);
}

function translateAuthError(message) {
  const text = String(message || "").trim();
  const exact = {
    "Username is required.": "请填写用户名。",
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
    if (nextMode === "login") loginFirstInputRef.value?.focus();
    else if (nextMode === "register") registerFirstInputRef.value?.focus();
    else resetFirstInputRef.value?.focus();
  });
}

function switchMode(nextMode) {
  if (mode.value === nextMode || sendingCode.value || submitting.value) return;
  mode.value = nextMode;
  clearError();
  clearRegisterSession();
  clearResetSession();
  if (nextMode !== "register") {
    clearRegisterAvatar();
  }
  resetPasswordVisibility();
  focusFirstInputForMode(nextMode);
}

function applyInviteFromRoute() {
  const invite = String(route.query.invite || route.query.invitation || "").trim();
  if (invite) {
    registerForm.invitation_code = invite.toUpperCase();
    mode.value = "register";
  }
  if (!invite && route.query.mode === "reset") mode.value = "reset";
  if (String(route.query.mode || "").trim() === "register") {
    mode.value = "register";
  }
}

async function login() {
  if (submitting.value) return;
  clearError();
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
  clearError();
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
    nextTick(() => registerCodeInputRef.value?.focus());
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
  if (!registerTicket.token) return sendRegisterCode();
  clearError();
  const validationError = getRegisterFormError();
  if (validationError) {
    errorMsg.value = `请先修正注册信息：${validationError}`;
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
    let payload = {
      ticket_token: registerTicket.token,
      code: registerForm.code,
    };
    if (registerAvatarFile.value) {
      const formData = new FormData();
      Object.entries(payload).forEach(([key, value]) => formData.append(key, value));
      formData.append("avatar_image", registerAvatarFile.value);
      payload = formData;
    }
    await auth.register(payload);
    clearRegisterAvatar();
    await router.push(resolvePostAuthDestination());
    ui.success("验证邮箱后，可以用它找回密码。", "注册成功", 8500, {
      action: { label: registerForm.email ? "验证邮箱" : "绑定邮箱", onClick: () => router.push("/profile/security?focus=email") },
    });
  } catch (error) {
    errorMsg.value = getErrorText(error, "注册失败");
    triggerShake();
  } finally {
    submitting.value = false;
  }
}

async function sendResetCode() {
  if (sendingCode.value || submitting.value || resetCooldown.value > 0) return;
  clearError();
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(resetForm.email.trim())) {
    errorMsg.value = "请填写正确的邮箱地址。";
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
    nextTick(() => resetCodeInputRef.value?.focus());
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
  clearError();
  if (!resetTicket.token) return sendResetCode();
  if (!String(resetForm.code || "").trim() || !resetForm.new_password || !resetForm.confirm_password) {
    errorMsg.value = "请完整填写验证码和新密码。";
    triggerShake();
    return;
  }
  if (resetForm.new_password.length < 8) {
    errorMsg.value = "新密码至少需要 8 个字符。";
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
    ui.success("密码已重置，已自动登录。");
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
  revokeRegisterAvatarPreview();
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
  min-height: calc(100vh - 180px);
}

.auth-card {
  width: min(560px, 100%);
  padding: 20px;
}

.auth-card h1 { font-size: 26px; }
.auth-context { margin: 6px 0 18px; color: var(--text-soft); font-size: 14px; }
.auth-form .btn[type="submit"] { min-height: 44px; }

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

.register-fields {
  min-inline-size: 0;
  border: none;
  padding: 0;
  margin: 0;
  display: grid;
  gap: 10px;
}

.auth-actions .btn { min-height: 44px; flex: 1 0 auto; }
.auth-card .field-help, .auth-card .code-meta { font-size: 13px; color: var(--text-soft); margin: 0; }
.auth-card .input { min-width: 0; font-size: 16px; }
.back-edit, .avatar-options summary {
  font-size: 14px;
  color: var(--accent);
  padding: 6px 0;
  cursor: pointer;
  background: none;
  border: 0;
  text-align: left;
}
.back-edit:hover, .avatar-options summary:hover { text-decoration: underline; }

.password-field {
  position: relative;
}

.password-input {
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
  font-size: 12px;
  font-weight: 600;
  color: var(--text-quiet);
  cursor: pointer;
}

.password-toggle:hover {
  color: var(--accent);
}

.auth-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.field-help,
.action-hint {
  margin-top: -4px;
  line-height: 1.6;
}

.register-avatar-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 14px;
  border: 1px solid var(--hairline);
  border-radius: 16px;
  background: var(--surface-soft);
}

.register-avatar-preview {
  flex: 0 0 auto;
  width: 64px;
  height: 64px;
  border-radius: 999px;
  overflow: hidden;
  border: 1px solid color-mix(in srgb, var(--accent) 28%, var(--hairline));
  background: color-mix(in srgb, var(--accent) 12%, var(--surface-strong));
}

.register-avatar-preview img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.register-avatar-body {
  display: grid;
  gap: 6px;
  min-width: 0;
}

.register-avatar-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.visually-hidden-input {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

.code-card {
  display: grid;
  gap: 10px;
  padding: 14px;
  border: 1px solid color-mix(in srgb, var(--accent) 26%, var(--hairline));
  border-radius: 16px;
  background: color-mix(in srgb, var(--accent) 6%, var(--surface-soft));
}

.code-title {
  margin: 0;
  overflow-wrap: anywhere;
  font-size: 14px;
  font-weight: 700;
  color: var(--text-strong);
}

.code-meta {
  margin: 0;
  font-size: 12px;
  color: var(--text-quiet);
}

.error-text {
  margin-top: 10px;
  color: var(--danger, #e11d48);
}
</style>

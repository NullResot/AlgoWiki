import { defineStore } from "pinia";

import { getCaptchaProof } from "../composables/useCaptcha.js";
import api from "../services/api.js";
import {
  clearPhoneVerificationDraft,
  isSamePhoneVerificationPrincipal,
} from "../services/phoneVerificationDraft.js";
import { resolveSafeRedirect } from "../utils/format.js";

const ASSISTANT_SESSION_STORAGE_KEY = "algowiki_assistant_session_id_v1";
const USER_SCOPED_LOCAL_STORAGE_PREFIXES = [
  "algowiki_qa_question_draft_",
  "algowiki_qa_answer_draft_",
  "announcement_banner_user_",
];
const USER_SCOPED_SESSION_STORAGE_KEYS = [
  "algowiki_phone_verification_prompted",
  "algowiki_phone_verification_number",
  "algowiki_phone_verification_ticket",
  "algowiki_phone_verification_masked",
  "algowiki_phone_verification_expires",
];

let pendingSessionVerification = null;
let pendingSessionToken = "";
let storageSyncBound = false;
let storageSyncHandler = null;

function readStoredToken() {
  if (typeof localStorage === "undefined") return "";
  try {
    return localStorage.getItem("algowiki_token") || "";
  } catch {
    return "";
  }
}

function readStoredUser() {
  if (typeof localStorage === "undefined") return null;
  try {
    const raw = localStorage.getItem("algowiki_user");
    return raw ? JSON.parse(raw) : null;
  } catch {
    try {
      localStorage.removeItem("algowiki_user");
    } catch {
      // Ignore storage access errors.
    }
    return null;
  }
}

function clearUserScopedStorage() {
  if (typeof localStorage !== "undefined") {
    try {
      localStorage.removeItem(ASSISTANT_SESSION_STORAGE_KEY);
      const keysToRemove = [];
      for (let i = 0; i < localStorage.length; i += 1) {
        const key = localStorage.key(i);
        if (key && USER_SCOPED_LOCAL_STORAGE_PREFIXES.some((prefix) => key.startsWith(prefix))) {
          keysToRemove.push(key);
        }
      }
      keysToRemove.forEach((key) => localStorage.removeItem(key));
    } catch {
      // Ignore storage access errors.
    }
  }
  if (typeof sessionStorage !== "undefined") {
    try {
      USER_SCOPED_SESSION_STORAGE_KEYS.forEach((key) => sessionStorage.removeItem(key));
    } catch {
      // Ignore storage access errors.
    }
  }
}

export const useAuthStore = defineStore("auth", {
  state: () => ({
    token: readStoredToken(),
    user: readStoredUser(),
    sessionVerified: false,
    loading: false,
  }),
  getters: {
    isAuthenticated: (state) => Boolean(state.token),
    role: (state) => state.user?.role || "anonymous",
    isManager: (state) => ["admin", "superadmin"].includes(state.user?.role),
    isSuperAdmin: (state) => state.user?.role === "superadmin",
    isSchoolOrHigher: (state) => ["school", "admin", "superadmin"].includes(state.user?.role),
  },
  actions: {
    applyAuth(token, user) {
      if (!isSamePhoneVerificationPrincipal(this.user, user)) {
        clearPhoneVerificationDraft();
      }
      this.token = token;
      this.user = user;
      this.sessionVerified = Boolean(token && user);
      pendingSessionVerification = null;
      pendingSessionToken = "";
      if (typeof localStorage !== "undefined") {
        localStorage.setItem("algowiki_token", token);
        localStorage.setItem("algowiki_user", JSON.stringify(user));
      }
    },
    clearAuth() {
      this.token = "";
      this.user = null;
      this.sessionVerified = false;
      pendingSessionVerification = null;
      pendingSessionToken = "";
      clearPhoneVerificationDraft();
      clearUserScopedStorage();
      if (typeof localStorage !== "undefined") {
        localStorage.removeItem("algowiki_token");
        localStorage.removeItem("algowiki_user");
      }
    },
    syncFromStorage() {
      const nextToken = readStoredToken();
      const nextUser = readStoredUser();
      const tokenChanged = nextToken !== this.token;
      if (!nextToken) {
        this.token = "";
        this.user = null;
        this.sessionVerified = false;
        pendingSessionVerification = null;
        pendingSessionToken = "";
        clearPhoneVerificationDraft();
        clearUserScopedStorage();
        return { loggedOut: true, tokenChanged };
      }
      if (!isSamePhoneVerificationPrincipal(this.user, nextUser)) {
        clearPhoneVerificationDraft();
      }
      this.token = nextToken;
      this.user = nextUser;
      if (tokenChanged) {
        this.sessionVerified = false;
        pendingSessionVerification = null;
        pendingSessionToken = "";
      }
      return { loggedOut: false, tokenChanged };
    },
    async requestRegisterPhoneCode(payload) {
      this.loading = true;
      try {
        const captcha = await getCaptchaProof("send_sms_code");
        const { data } = await api.post("/auth/register-phone-code/", {
          ...payload,
          captcha,
        });
        return data;
      } finally {
        this.loading = false;
      }
    },
    async requestRegisterEmailCode(payload) {
      return this.requestRegisterPhoneCode(payload);
    },
    async register(payload) {
      this.loading = true;
      try {
        const { data } = await api.post("/auth/register/", payload);
        this.applyAuth(data.token, data.user);
        return data;
      } finally {
        this.loading = false;
      }
    },
    async requestPasswordResetCode(payload) {
      this.loading = true;
      try {
        const captcha = await getCaptchaProof("password_reset");
        const { data } = await api.post("/auth/password-reset-code/", {
          ...payload,
          captcha,
        });
        return data;
      } finally {
        this.loading = false;
      }
    },
    async resetPassword(payload) {
      this.loading = true;
      try {
        const { data } = await api.post("/auth/password-reset/", payload);
        this.applyAuth(data.token, data.user);
        return data;
      } finally {
        this.loading = false;
      }
    },
    async login(payload) {
      this.loading = true;
      try {
        const { data } = await api.post("/auth/login/", payload);
        this.applyAuth(data.token, data.user);
        return data;
      } finally {
        this.loading = false;
      }
    },
    async fetchMe() {
      const activeToken = this.token;
      if (!activeToken) return null;
      const { data } = await api.get("/me/", { __skipAuthRetry: true });
      if (this.token !== activeToken) {
        return null;
      }
      this.user = data.user;
      this.sessionVerified = true;
      if (typeof localStorage !== "undefined") {
        localStorage.setItem("algowiki_user", JSON.stringify(data.user));
      }
      return data;
    },
    async verifySession() {
      if (!this.token) {
        this.sessionVerified = false;
        return null;
      }
      if (this.sessionVerified && this.user) {
        return { user: this.user };
      }
      const tokenSnapshot = this.token;
      if (pendingSessionVerification && pendingSessionToken === tokenSnapshot) {
        return pendingSessionVerification;
      }
      pendingSessionToken = tokenSnapshot;
      pendingSessionVerification = this.fetchMe().finally(() => {
        if (pendingSessionToken === tokenSnapshot) {
          pendingSessionVerification = null;
          pendingSessionToken = "";
        }
      });
      return pendingSessionVerification;
    },
    async logout() {
      try {
        if (this.token) {
          await api.post("/auth/logout/");
        }
      } finally {
        this.clearAuth();
      }
    },
  },
});

export function initAuthStorageSync(router) {
  if (typeof window === "undefined" || storageSyncBound) {
    return () => {};
  }

  storageSyncHandler = (event) => {
    if (
      event.storageArea &&
      typeof localStorage !== "undefined" &&
      event.storageArea !== localStorage
    ) {
      return;
    }
    if (event.key !== null && event.key !== "algowiki_token" && event.key !== "algowiki_user") {
      return;
    }

    const auth = useAuthStore();
    const wasAuthenticated = auth.isAuthenticated;
    const { loggedOut, tokenChanged } = auth.syncFromStorage();
    const currentRoute = router?.currentRoute?.value;

    if (loggedOut) {
      if (wasAuthenticated && currentRoute) {
        const requiresProtected = Boolean(
          currentRoute.meta?.requiresAuth ||
            currentRoute.meta?.requiresManager ||
            currentRoute.meta?.requiresSuperAdmin,
        );
        if (requiresProtected) {
          const safeRedirect = resolveSafeRedirect(currentRoute.fullPath);
          router
            .replace({
              name: "auth",
              query: safeRedirect ? { redirect: safeRedirect } : undefined,
            })
            .catch(() => {});
        }
      }
      return;
    }

    if (currentRoute) {
      if (currentRoute.meta?.requiresSuperAdmin && !auth.isSuperAdmin) {
        router.replace({ name: "home" }).catch(() => {});
      } else if (currentRoute.meta?.requiresManager && !auth.isManager) {
        router.replace({ name: "home" }).catch(() => {});
      } else if (tokenChanged && auth.token) {
        auth.verifySession().catch(() => {
          auth.clearAuth();
        });
      }
    }
  };

  window.addEventListener("storage", storageSyncHandler);
  storageSyncBound = true;

  return () => {
    if (storageSyncHandler) {
      window.removeEventListener("storage", storageSyncHandler);
      storageSyncHandler = null;
    }
    storageSyncBound = false;
  };
}

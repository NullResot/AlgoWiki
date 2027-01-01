// Private browsing can reject even the property access for localStorage.
// Fall back to a tab-only session when a successful login cannot be persisted.
let temporary = null;

export function readStoredToken() {
  if (temporary) return temporary.token;
  try {
    return localStorage.getItem("algowiki_token") || "";
  } catch {
    return "";
  }
}

export function readStoredUser() {
  if (temporary) return temporary.user;
  try {
    const raw = localStorage.getItem("algowiki_user");
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function clearSession() {
  temporary = null;
  try {
    localStorage.removeItem("algowiki_token");
    localStorage.removeItem("algowiki_user");
  } catch {
    // Nothing to remove if the browser does not allow storage.
  }
}

export function saveSession(token, user) {
  temporary = null;
  try {
    localStorage.setItem("algowiki_token", token);
    localStorage.setItem("algowiki_user", JSON.stringify(user));
  } catch {
    clearSession();
    temporary = { token, user };
  }
}

export function refreshStoredUser(token, user) {
  if (readStoredToken() !== token) return;
  if (temporary) {
    temporary.user = user;
    return;
  }
  try {
    localStorage.setItem("algowiki_user", JSON.stringify(user));
  } catch {
    // The verified user still lives in the current store.
  }
}

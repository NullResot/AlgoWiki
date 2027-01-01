import { sanitizeInternalPath } from "./url.js";

const RETRY = "__route_reload__";
const LEGACY_RETRY = "__asset_reload__";
const chunkError = /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module|Unable to preload CSS|Loading chunk .+ failed/i;

// Run before createWebHistory reads the URL. Keep the retry guard in memory
// for this document, even after the temporary marker disappears from the URL.
export function prepareAssetRecovery(browser, warn) {
  const { location, history } = browser;
  const current = new URL(location.href);
  const retried = current.searchParams.get(RETRY) === "1" || current.searchParams.get(LEGACY_RETRY) === "1";
  if (retried) {
    current.searchParams.delete(RETRY);
    current.searchParams.delete(LEGACY_RETRY);
    history.replaceState(history.state, "", current.href);
  }

  return (router) => {
    let pending;
    let navigating = false;
    const missing = new WeakSet();

    browser.addEventListener("vite:preloadError", (event) => {
      if (pending) {
        // Do not cancel the rejection. Vue Router knows the destination,
        // whereas location.href still refers to the page the user left.
        if (event.payload && typeof event.payload === "object") missing.add(event.payload);
        return;
      }
      event.preventDefault();
      // Optional components can fail while the user is typing. Do not discard drafts.
      if (!navigating) warn({ retry: () => location.reload(), partial: true });
    });

    router.beforeEach((to) => {
      pending = to;
    });

    router.afterEach((to, _from, failure) => {
      if (pending !== to) return;
      pending = undefined;
      if (!failure) warn(null);
    });

    router.onError((error, to) => {
      if (!to || pending !== to || navigating) return;
      pending = undefined;
      if (!missing.has(error) && !chunkError.test(error?.message || "")) return;

      const path = to.name && to.name !== "not-found" && sanitizeInternalPath(to.fullPath);
      const destination = path ? new URL(path, location.origin) : null;
      if (!destination || destination.origin !== location.origin || destination.pathname.startsWith("//")) {
        warn({ retry: () => location.reload() });
        return;
      }

      const samePage = destination.href === location.href;
      destination.searchParams.set(RETRY, "1");
      const retry = () => {
        if (samePage) location.replace(destination.href);
        else location.assign(destination.href);
      };
      if (retried || browser.navigator?.onLine === false) {
        warn({ retry });
        return;
      }
      navigating = true;
      retry();
    });
  };
}

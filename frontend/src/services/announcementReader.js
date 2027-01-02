import api from "./api.js";

// The app header and the homepage start in the same render. Join only their
// in-flight reads for the same user. Never retain a response across visits.
let pending;

export function readerMode(auth) {
  return auth.isAuthenticated ? `auth:${auth.user?.id || "unknown"}` : "anon";
}

async function fetchAnnouncements(home) {
  try {
    const { data } = await api.get("/announcements/reader/", { params: home ? { home: 1 } : {} });
    return data;
  } catch (error) {
    // During a rollback, a tab with the new bundle may briefly reach the
    // previous API. Only a missing endpoint warrants the legacy requests.
    if (error.response?.status !== 404) throw error;
    const [candidate, banner, news] = await Promise.all([
      api.get("/announcements/popup-candidate/"),
      api.get("/announcements/banner/"),
      home ? api.get("/announcements/published-history/", { params: { limit: 3 } }) : null,
    ]);
    return { candidate: candidate.data, banner: banner.data, news: news?.data };
  }
}

export function readAnnouncements(auth, home) {
  const mode = readerMode(auth);
  if (mode !== "auth:unknown" && pending?.mode === mode && (!home || pending.home)) return pending.promise;
  const flight = { mode, home };
  flight.promise = fetchAnnouncements(home)
    .finally(() => {
      if (pending === flight) pending = undefined;
    });
  pending = flight;
  return flight.promise;
}

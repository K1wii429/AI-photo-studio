export function createClient({
  fetchImpl = (...args) => fetch(...args),
  getToken = () => "",
  onUnauthorized = () => {},
} = {}) {
  return async function request(
    path,
    { method = "GET", body, signal, blob = false } = {},
  ) {
    const headers = new Headers();
    const token = getToken();
    if (token) headers.set("Authorization", "Bearer " + token);
    const encoded =
      body instanceof FormData || body instanceof URLSearchParams
        ? body
        : body === undefined
          ? undefined
          : JSON.stringify(body);
    if (body !== undefined && typeof encoded === "string")
      headers.set("Content-Type", "application/json");
    const response = await fetchImpl("/api" + path, {
      method,
      body: encoded,
      headers,
      signal,
    });
    // An older request must not expire an account that signed in after it began.
    if (token && token !== getToken()) {
      throw new DOMException("登录账号已切换，请重试", "AbortError");
    }
    if (!response.ok) {
      if (response.status === 401 && token) onUnauthorized();
      let detail;
      try {
        detail = (await response.json()).detail;
      } catch {}
      const error = new Error(
        typeof detail === "string"
          ? detail
          : Array.isArray(detail)
            ? detail.map((x) => x.msg).join("；")
            : "请求失败，请稍后重试",
      );
      error.status = response.status;
      throw error;
    }
    const result = await (blob
      ? response.blob()
      : response.status === 204
        ? null
        : response.json());
    if (token && token !== getToken()) {
      throw new DOMException("登录账号已切换，请重试", "AbortError");
    }
    return result;
  };
}

/** Keep persisted credentials and verified UI identity in the same session. */
export function createSessionController({ state, storage, request }) {
  let generation = 0;
  let verifiedToken = "";
  let verification = null;

  function logout(message = "") {
    generation++;
    verifiedToken = "";
    verification = null;
    storage.removeItem("token");
    storage.removeItem("username");
    Object.assign(state, {
      loggedIn: false,
      user: null,
      ready: true,
      error: message,
      revision: state.revision + 1,
    });
  }

  function expire() {
    logout("登录状态已失效，请重新登录");
  }

  async function refreshSession() {
    const token = storage.getItem("token") || "";
    if (!token) {
      logout();
      return null;
    }
    if (verification?.token === token) return verification.promise;
    if (verifiedToken !== token) {
      generation++;
      Object.assign(state, {
        loggedIn: false,
        user: null,
        revision: state.revision + 1,
      });
    }
    const activeGeneration = generation;
    state.ready = false;
    state.error = "";
    const active = { token, promise: null };
    active.promise = (async () => {
      try {
        const user = await request("/users/me");
        if (generation !== activeGeneration || storage.getItem("token") !== token)
          return null;
        verifiedToken = token;
        Object.assign(state, { user, loggedIn: true });
        return user;
      } catch (error) {
        if (generation === activeGeneration && storage.getItem("token") === token)
          state.error = error.message || "登录状态暂时无法恢复，请重试";
        throw error;
      } finally {
        if (generation === activeGeneration) state.ready = true;
        if (verification === active) verification = null;
      }
    })();
    verification = active;
    return active.promise;
  }

  async function login(username, password, register = false) {
    logout();
    const activeGeneration = generation;
    const assertActive = () => {
      if (activeGeneration !== generation)
        throw new DOMException("登录操作已取消，请重试", "AbortError");
    };
    if (register) {
      await request("/auth/register", {
        method: "POST",
        body: { username, password },
      });
      assertActive();
    }
    const token = await request("/auth/login", {
      method: "POST",
      body: new URLSearchParams({ username, password }),
    });
    assertActive();
    if (typeof token.access_token !== "string" || !token.access_token.trim())
      throw new Error("登录服务未返回有效凭据，请重试");
    storage.setItem("token", token.access_token);
    try {
      return await refreshSession();
    } catch (error) {
      // Never leave a newly received but unverified identity active in the UI.
      if (storage.getItem("token") === token.access_token) logout(error.message);
      throw error;
    }
  }

  return { login, logout, expire, refreshSession };
}

export function safeNextPath(value, fallback = "/studio") {
  if (typeof value !== "string" || !value.startsWith("/")) return fallback;
  try {
    const url = new URL(value, "https://studio.invalid");
    if (url.origin !== "https://studio.invalid" || url.pathname === "/login")
      return fallback;
    return url.pathname + url.search + url.hash;
  } catch {
    return fallback;
  }
}

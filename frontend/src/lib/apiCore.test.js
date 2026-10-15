import test from "node:test";
import assert from "node:assert/strict";
import { createClient, createSessionController, safeNextPath } from "./apiCore.js";
test("authenticated uploads retain FormData and token, JSON task requests encode correctly", async () => {
  const calls = [];
  const api = createClient({
    getToken: () => "qa-token",
    fetchImpl: async (...args) => {
      calls.push(args);
      return new Response("{}", { status: 200 });
    },
  });
  const form = new FormData();
  form.append("consent", "true");
  await api("/photos/upload", { method: "POST", body: form });
  await api("/tasks", {
    method: "POST",
    body: { photo_id: 3, params: { category: "idphoto", n: 4 } },
  });
  assert.equal(calls[0][1].body, form);
  assert.equal(calls[0][1].headers.get("Content-Type"), null);
  assert.equal(calls[0][1].headers.get("Authorization"), "Bearer qa-token");
  assert.equal(calls[1][0], "/api/tasks");
  assert.equal(JSON.parse(calls[1][1].body).params.n, 4);
});
test("ownership failure remains an error, 401 expires session without fake fallback", async () => {
  let expired = 0;
  const api = createClient({
    getToken: () => "expired-token",
    onUnauthorized: () => expired++,
    fetchImpl: async () =>
      new Response(JSON.stringify({ detail: "作品不存在" }), { status: 401 }),
  });
  await assert.rejects(api("/works/99"), /作品不存在/);
  assert.equal(expired, 1);
});

test("stale unauthorized responses cannot expire a later account", async () => {
  let token = "account-a", expired = 0, finish;
  const api = createClient({
    getToken: () => token,
    onUnauthorized: () => expired++,
    fetchImpl: () => new Promise(resolve => { finish = resolve; }),
  });
  const pending = api("/works");
  token = "account-b";
  finish(new Response(JSON.stringify({ detail: "expired" }), { status: 401 }));
  await assert.rejects(pending, { name: "AbortError" });
  assert.equal(expired, 0);
});

test("failed password login has no existing session to expire", async () => {
  let expired = 0;
  const api = createClient({
    onUnauthorized: () => expired++,
    fetchImpl: async () => new Response(JSON.stringify({ detail: "用户名或密码错误" }), { status: 401 }),
  });
  await assert.rejects(api("/auth/login"), /用户名或密码错误/);
  assert.equal(expired, 0);
});

function sessionFixture(request, initialToken = "") {
  const values = new Map(initialToken ? [["token", initialToken]] : []);
  const storage = {
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: key => values.delete(key),
  };
  const state = { loggedIn: false, user: null, ready: false, error: "", revision: 0 };
  return { state, storage, auth: createSessionController({ state, storage, request }) };
}

test("session restoration verifies identity and logout prevents late resurrection", async () => {
  let finish;
  const { state, storage, auth } = sessionFixture(() => new Promise(resolve => { finish = resolve; }), "saved-token");
  const pending = auth.refreshSession();
  assert.equal(state.loggedIn, false);
  assert.equal(state.ready, false);
  auth.logout();
  finish({ id: 1, username: "previous-account" });
  await pending;
  assert.equal(state.loggedIn, false);
  assert.equal(state.user, null);
  assert.equal(state.ready, true);
  assert.equal(storage.getItem("token"), null);
});

test("cross-tab account changes discard the previous user's in-flight identity", async () => {
  const pending = [];
  const { state, storage, auth } = sessionFixture(() => new Promise(resolve => pending.push(resolve)), "account-a");
  const old = auth.refreshSession();
  storage.setItem("token", "account-b");
  const current = auth.refreshSession();
  pending[1]({ id: 2, username: "account-b" });
  await current;
  const revision = state.revision;
  pending[0]({ id: 1, username: "account-a" });
  await old;
  assert.equal(state.user.id, 2);
  assert.equal(state.loggedIn, true);
  assert.equal(state.revision, revision);
});

test("temporary restoration errors keep credentials for retry without a fake identity", async () => {
  let fail = true;
  const { state, storage, auth } = sessionFixture(async () => {
    if (fail) throw new Error("网络暂时不可用");
    return { id: 3 };
  }, "saved-token");
  await assert.rejects(auth.refreshSession(), /网络暂时不可用/);
  assert.equal(state.loggedIn, false);
  assert.equal(state.ready, true);
  assert.equal(storage.getItem("token"), "saved-token");
  fail = false;
  await auth.refreshSession();
  assert.equal(state.user.id, 3);
  assert.equal(state.loggedIn, true);
});

test("registration signs in only after the new token's identity is verified", async () => {
  const calls = [];
  const { state, storage, auth } = sessionFixture(async (path, options) => {
    calls.push([path, options]);
    if (path === "/auth/login") return { access_token: "new-token" };
    if (path === "/users/me") { assert.equal(state.loggedIn, false); return { id: 4 }; }
    return { id: 4 };
  });
  await auth.login("new-user", "secure-pass", true);
  assert.deepEqual(calls.map(([path]) => path), ["/auth/register", "/auth/login", "/users/me"]);
  assert.equal(calls[1][1].body.get("password"), "secure-pass");
  assert.equal(storage.getItem("token"), "new-token");
  assert.equal(state.user.id, 4);
});

test("unverified login credentials are removed if identity verification fails", async () => {
  const { state, storage, auth } = sessionFixture(async path => {
    if (path === "/auth/login") return { access_token: "unverified-token" };
    throw new Error("身份暂时无法验证");
  });
  await assert.rejects(auth.login("user", "password"), /身份暂时无法验证/);
  assert.equal(storage.getItem("token"), null);
  assert.equal(state.loggedIn, false);
  assert.equal(state.user, null);
});

test("logout cancels an in-flight login before credentials are persisted", async () => {
  let finish;
  const { state, storage, auth } = sessionFixture(() => new Promise(resolve => { finish = resolve; }));
  const pending = auth.login("user", "password");
  auth.logout();
  finish({ access_token: "late-token" });
  await assert.rejects(pending, { name: "AbortError" });
  assert.equal(storage.getItem("token"), null);
  assert.equal(state.loggedIn, false);
});

test("post-login navigation stays within app routes and does not loop to login", () => {
  assert.equal(safeNextPath("/tasks/2?tab=result#preview"), "/tasks/2?tab=result#preview");
  for (const value of ["//evil.example", "/\\evil.example", "https://evil.example", "/login?next=/login", ["/profile"]])
    assert.equal(safeNextPath(value), "/studio");
});

test("private remote data is cleared immediately on account changes and late requests stay discarded", async () => {
  const { effectScope } = await import("vue");
  const originalFetch = globalThis.fetch;
  const values = new Map([["token", "account-a"]]);
  const listeners = new Map(), pending = [];
  globalThis.localStorage = {
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: key => values.delete(key),
  };
  globalThis.window = { addEventListener: (name, handler) => listeners.set(name, handler) };
  globalThis.fetch = async (url, options) => {
    if (url === "/api/users/me") return new Response(JSON.stringify({ id: options.headers.get("Authorization").endsWith("account-a") ? 1 : 2 }));
    return new Promise(resolve => pending.push(resolve));
  };
  const scope = effectScope();
  try {
    const { session, useRemote, refreshSession } = await import("../live/api.js");
    await refreshSession();
    const remote = scope.run(() => useRemote(() => session.loggedIn ? "/works" : null));
    pending[0](new Response(JSON.stringify([{ id: 11 }])));
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(remote.data[0].id, 11);
    remote.reload(); // An older authenticated request remains in flight.
    localStorage.setItem("token", "account-b");
    listeners.get("storage")({ storageArea: localStorage, key: "token" });
    assert.equal(remote.data, null);
    await new Promise(resolve => setImmediate(resolve));
    pending.at(-1)(new Response(JSON.stringify([{ id: 22 }])));
    await new Promise(resolve => setImmediate(resolve));
    pending[1](new Response(JSON.stringify([{ id: 12 }])));
    await new Promise(resolve => setImmediate(resolve));
    assert.equal(session.user.id, 2);
    assert.equal(remote.data[0].id, 22);
  } finally {
    scope.stop();
    globalThis.fetch = originalFetch;
    delete globalThis.localStorage;
    delete globalThis.window;
  }
});
test("private JPEG download remains a blob, API 409 deletion message is retained", async () => {
  const api = createClient({
    fetchImpl: async (url) =>
      url.endsWith("/download")
        ? new Response("image-data", {
            headers: { "Content-Type": "image/jpeg" },
          })
        : new Response(JSON.stringify({ detail: "作品关联订单" }), {
            status: 409,
          }),
  });
  assert.equal(
    (await api("/works/2/download", { blob: true })).type,
    "image/jpeg",
  );
  await assert.rejects(api("/works/2", { method: "DELETE" }), /作品关联订单/);
});

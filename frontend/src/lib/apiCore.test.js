import test from "node:test";
import assert from "node:assert/strict";
import { createClient } from "./apiCore.js";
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
    onUnauthorized: () => expired++,
    fetchImpl: async () =>
      new Response(JSON.stringify({ detail: "作品不存在" }), { status: 401 }),
  });
  await assert.rejects(api("/works/99"), /作品不存在/);
  assert.equal(expired, 1);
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

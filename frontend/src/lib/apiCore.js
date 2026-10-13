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
    if (!response.ok) {
      if (response.status === 401) onUnauthorized();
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
    return blob
      ? response.blob()
      : response.status === 204
        ? null
        : response.json();
  };
}

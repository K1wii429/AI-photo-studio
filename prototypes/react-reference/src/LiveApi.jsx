import { useEffect, useState, useSyncExternalStore } from "react";
import { createClient } from "./apiCore";
let current = {
  loggedIn: !!localStorage.getItem("token"),
  user: null,
  ready: false,
};
const listeners = new Set();
function publish(value) {
  current = { ...current, ...value };
  listeners.forEach((fn) => fn());
}
export function useSession() {
  return useSyncExternalStore(
    (fn) => {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
    () => current,
  );
}
export function logout() {
  localStorage.removeItem("token");
  localStorage.removeItem("username");
  publish({ loggedIn: false, user: null, ready: true });
}
export const request = createClient({
  getToken: () => localStorage.getItem("token") || "",
  onUnauthorized: logout,
});
export async function refreshSession() {
  if (!localStorage.getItem("token")) {
    publish({ loggedIn: false, user: null, ready: true });
    return;
  }
  try {
    const user = await request("/users/me");
    publish({ loggedIn: true, user, ready: true });
  } catch (error) {
    publish({ ready: true });
    throw error;
  }
}
export async function login(username, password, register = false) {
  if (register)
    await request("/auth/register", {
      method: "POST",
      body: { username, password },
    });
  const body = new URLSearchParams({ username, password });
  const token = await request("/auth/login", { method: "POST", body });
  localStorage.setItem("token", token.access_token);
  localStorage.setItem("username", username);
  await refreshSession();
}
export function useRemote(path) {
  const session = useSession(),
    [revision, setRevision] = useState(0),
    [result, setResult] = useState({ data: null, error: "", loading: !!path });
  useEffect(() => {
    if (!path) {
      setResult({ data: null, error: "", loading: false });
      return;
    }
    const controller = new AbortController();
    setResult((previous) => ({ ...previous, error: "", loading: true }));
    request(path, { signal: controller.signal })
      .then((data) => setResult({ data, error: "", loading: false }))
      .catch((error) => {
        if (error.name !== "AbortError")
          setResult((previous) => ({
            ...previous,
            error: error.message,
            loading: false,
          }));
      });
    return () => controller.abort();
  }, [path, revision, session.loggedIn]);
  return { ...result, reload: () => setRevision((x) => x + 1) };
}
export function PrivateImage({ src, alt = "", ...props }) {
  const session = useSession(),
    [url, setUrl] = useState(""),
    [error, setError] = useState("");
  useEffect(() => {
    let object = "",
      alive = true;
    const controller = new AbortController();
    setError("");
    setUrl("");
    if (!src) return;
    if (!src.startsWith("/files/")) {
      setUrl(src);
      return;
    }
    fetch(src, {
      headers: localStorage.getItem("token")
        ? { Authorization: "Bearer " + localStorage.getItem("token") }
        : {},
      signal: controller.signal,
    })
      .then(async (res) => {
        if (!res.ok) throw new Error("图片加载失败");
        return res.blob();
      })
      .then((blob) => {
        if (alive) {
          object = URL.createObjectURL(blob);
          setUrl(object);
        }
      })
      .catch((e) => {
        if (alive && e.name !== "AbortError") setError(e.message);
      });
    return () => {
      alive = false;
      controller.abort();
      if (object) URL.revokeObjectURL(object);
    };
  }, [src, session.loggedIn]);
  return url ? (
    <img src={url} alt={alt} {...props} />
  ) : (
    <div className="image-placeholder" role="status">
      {error || "图片加载中…"}
    </div>
  );
}
export function saveBlob(blob, name) {
  const url = URL.createObjectURL(blob),
    a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export async function saveDownload(id, variant = "hd", share = false, signal) {
  const blob = await request(`/works/${id}/download?variant=${variant}`, {
    blob: true, signal,
  });
  if(signal?.aborted) return;
  const name = `AI照相馆-${id}-${variant}.${blob.type === "image/png" ? "png" : "jpg"}`;
  const file = new File([blob], name, { type: blob.type });
  if (share && navigator.canShare?.({ files: [file] })) {
    try {
      await navigator.share({ files: [file], title: "AI照相馆作品" });
    } catch (e) {
      if (e.name !== "AbortError") throw e;
    }
  } else saveBlob(blob, name);
}
export function ErrorNotice({ error }) {
  return error ? (
    <p className="notice live-error" role="alert">
      {error}
    </p>
  ) : null;
}
export function MockNotice({ children }) {
  return (
    <p className="notice mock-notice">
      功能未完成，暂时 Mock{children ? " · " + children : ""}
    </p>
  );
}

import { reactive, watch, onScopeDispose } from 'vue';
import { createClient, createSessionController } from '../lib/apiCore.js';

export const session = reactive({ loggedIn: false, user: null, ready: false, error: '', revision: 0 });
const auth = createSessionController({ state: session, storage: localStorage, request: (...args) => request(...args) });
export const logout = auth.logout;
export const refreshSession = auth.refreshSession;
export const login = auth.login;
export const request = createClient({ getToken: () => localStorage.getItem('token') || '', onUnauthorized: auth.expire });

// Tabs share localStorage, but their reactive user identities need explicit refresh.
window.addEventListener('storage', event => {
  if (event.storageArea === localStorage && (event.key === 'token' || event.key === null)) {
    refreshSession().catch(() => {});
  }
});

export function useRemote(path) {
  let controller, lastPath, lastRevision;
  const state = reactive({ data: null, error: '', loading: false, reload });
  async function reload() {
    controller?.abort();
    controller = new AbortController();
    const active = controller, revision = session.revision;
    const value = typeof path === 'function' ? path() : path?.value ?? path;
    if (value !== lastPath || revision !== lastRevision) {
      state.data = null;
      lastPath = value;
      lastRevision = revision;
    }
    if (!value) { Object.assign(state, { data: null, error: '', loading: false }); return; }
    Object.assign(state, { error: '', loading: true });
    try {
      const data = await request(value, { signal: active.signal });
      if (!active.signal.aborted && revision === session.revision) state.data = data;
    } catch (e) {
      if (!active.signal.aborted && revision === session.revision) state.error = e.message;
    } finally {
      if (!active.signal.aborted && revision === session.revision) state.loading = false;
    }
  }
  watch(() => [typeof path === 'function' ? path() : path?.value ?? path, session.loggedIn, session.revision], reload, { immediate: true, flush: 'sync' });
  onScopeDispose(() => controller?.abort());
  return state;
}

export async function saveDownload(id, variant = 'hd', share = false, signal) {
  const revision = session.revision;
  const blob = await request(`/works/${id}/download?variant=${variant}`, { blob: true, signal });
  if (signal?.aborted || revision !== session.revision) return;
  const file = new File([blob], `AI照相馆-${id}-${variant}.${blob.type === 'image/png' ? 'png' : 'jpg'}`, { type: blob.type });
  if (share && navigator.canShare?.({ files: [file] })) {
    try { await navigator.share({ files: [file], title: 'AI照相馆' }); return; }
    catch (error) { if (error.name === 'AbortError') return; }
  }
  if (signal?.aborted || revision !== session.revision) return;
  const url = URL.createObjectURL(blob), a = document.createElement('a');
  a.href = url; a.download = file.name; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function saveOrderDownload(id, orderNo = '', signal) {
  const revision = session.revision;
  const blob = await request(`/orders/${id}/download`, { blob: true, signal });
  if (signal?.aborted || revision !== session.revision) return;
  const url = URL.createObjectURL(blob), a = document.createElement('a');
  a.href = url;
  a.download = `AI照相馆-${orderNo || id}.${blob.type === 'image/png' ? 'png' : 'jpg'}`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export async function requestPreview(path, { body, signal } = {}) {
  const token = localStorage.getItem('token') || '';
  const headers = new Headers();
  if (token) headers.set('Authorization', 'Bearer ' + token);
  const encoded = body instanceof FormData ? body : JSON.stringify(body);
  if (typeof encoded === 'string') headers.set('Content-Type', 'application/json');
  const response = await fetch('/api' + path, { method: 'POST', body: encoded, headers, signal });
  if (token && token !== (localStorage.getItem('token') || '')) {
    throw new DOMException('登录账号已切换，请重试', 'AbortError');
  }
  if (!response.ok) {
    if (response.status === 401 && token) auth.expire();
    let detail;
    try { detail = (await response.json()).detail; } catch {}
    const error = new Error(
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
          ? detail.map(x => x.msg).join('；')
          : '实时预览请求失败，请稍后重试',
    );
    error.status = response.status;
    throw error;
  }
  const blob = await response.blob();
  return {
    blob,
    mock: response.headers.get('X-Preview-Mock') === 'true',
    rollBefore: response.headers.get('X-Roll-Before'),
    appliedAngle: response.headers.get('X-Applied-Angle'),
  };
}

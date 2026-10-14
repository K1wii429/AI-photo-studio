import React, { useEffect, useRef, useState } from "react";
import {
  Link,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router-dom";
import {
  request,
  useSession,
  login,
  logout,
  refreshSession,
  useRemote,
  PrivateImage,
  saveDownload,
} from "./LiveApi";
import "./user-pages.css";
import "./user-live.css";

const MOCK = "功能未完成，暂时 Mock";
const categoryNames = {
  general: "其他",
  idphoto: "证件照",
  professional: "职业照",
  portrait: "艺术写真",
  avatar: "头像",
  graduation: "毕业照",
  background: "背景素材",
};
const statusNames = { pending: "待支付", paid: "已支付", delivered: "已交付" };
const labelCategory = (value) => categoryNames[value] || value || "其他";
const money = (value) => Number(value || 0).toFixed(2);
const errorText = (error) =>
  typeof error === "string" ? error : error?.message || "请求失败，请稍后重试";

function Heading({ eyebrow, title, children }) {
  return (
    <header className="page-heading user-heading">
      <p className="eyebrow">{eyebrow}</p>
      <h1>{title}</h1>
      <p className="muted">{children}</p>
    </header>
  );
}
function Search({ value, onChange, placeholder, label = "搜索" }) {
  return (
    <label className="user-search">
      {label}
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
      />
    </label>
  );
}
function Notice({ error, message }) {
  return (
    <>
      {error && (
        <p className="user-error" role="alert">
          {errorText(error)}
        </p>
      )}
      {message && (
        <p className="notice" role="status">
          {message}
        </p>
      )}
    </>
  );
}
function RemoteState({ remote }) {
  return (
    <>
      {remote.loading && (
        <p className="muted" role="status">
          正在加载…
        </p>
      )}
      {remote.error && (
        <div className="live-user-error">
          <Notice error={remote.error} />
          <button className="button secondary" onClick={remote.reload}>
            重新加载
          </button>
        </div>
      )}
    </>
  );
}
function MockButton({ children, onClick }) {
  return (
    <button className="button secondary" title={MOCK} onClick={onClick}>
      {children} · {MOCK}
    </button>
  );
}
function AuthRequired({ ready }) {
  return (
    <main className="page user-page">
      <Heading
        eyebrow="YOUR PERSONAL SPACE"
        title={ready ? "登录后，继续你的创作。" : "正在恢复登录状态…"}
      >
        {ready ? "登录后可查看你的作品、订单与个人资料。" : ""}
      </Heading>
      {ready && (
        <Link
          className="button primary"
          to={"/login?next=" + encodeURIComponent(window.location.pathname)}
        >
          前往登录 ↗
        </Link>
      )}
    </main>
  );
}
function Dialog({ title, children, onClose }) {
  const ref = useRef(null),
    close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    const prior = document.activeElement;
    ref.current?.querySelector("input,button,a")?.focus();
    function key(e) {
      if (e.key === "Escape") close.current();
      if (e.key === "Tab") {
        const nodes = Array.from(
          ref.current?.querySelectorAll("button,input,a,textarea,select") || [],
        ).filter((node) => !node.disabled);
        if (!nodes.length) return;
        const first = nodes[0],
          last = nodes[nodes.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    }
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("keydown", key);
      prior?.focus();
    };
  }, []);
  return (
    <div
      className="modal-backdrop"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <section
        ref={ref}
        className="modal user-modal"
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <header>
          <h2>{title}</h2>
          <button
            className="button secondary"
            onClick={onClose}
            aria-label="关闭对话框"
          >
            关闭 ×
          </button>
        </header>
        {children}
      </section>
    </div>
  );
}

export function StylesPage() {
  const remote = useRemote("/templates"),
    nav = useNavigate(),
    [category, setCategory] = useState(""),
    [search, setSearch] = useState(""),
    [preview, setPreview] = useState(null);
  const items = (remote.data || []).filter(
    (t) =>
      (!category || t.category === category) && t.name.includes(search.trim()),
  );
  return (
    <main className="page user-page">
      <Heading eyebrow="THE STYLE COLLECTION" title="找到你的另一面。">
        光影、情绪与个性。挑选一个风格，让照片成为你的表达。
      </Heading>
      <div className="toolbar">
        <div className="segmented">
          {[["", "全部"], ...Object.entries(categoryNames)].map(
            ([code, name]) => (
              <button
                key={code}
                className={category === code ? "active" : ""}
                aria-pressed={category === code}
                onClick={() => setCategory(code)}
              >
                {name}
              </button>
            ),
          )}
        </div>
        <Search
          value={search}
          onChange={setSearch}
          label="搜索风格"
          placeholder="自然光、职业照…"
        />
      </div>
      <RemoteState remote={remote} />
      <div className="user-gallery">
        {items.map((t, i) => (
          <article
            className={
              "photo-card user-photo " + (i === 0 ? "user-featured" : "")
            }
            key={t.id}
          >
            <button
              className="user-image"
              onClick={() => setPreview(t)}
              aria-label={"预览" + t.name}
            >
              {t.image_path ? (
                <img src={t.image_path} alt={t.name} />
              ) : (
                <div className="live-image-placeholder">暂无风格预览</div>
              )}
              <span className="user-image-tag">
                {labelCategory(t.category)}
              </span>
            </button>
            <div className="user-card-bottom">
              <div>
                <span className="muted">{labelCategory(t.category)}</span>
                <h2>{t.name}</h2>
              </div>
              <button
                className="button secondary"
                onClick={() => nav("/studio?template=" + t.id)}
              >
                使用风格 ↗
              </button>
            </div>
          </article>
        ))}
      </div>
      {!remote.loading && !remote.error && !items.length && (
        <div className="empty-state">
          <h2>还没有匹配的风格</h2>
          <button
            className="button secondary"
            onClick={() => {
              setSearch("");
              setCategory("");
            }}
          >
            清除筛选
          </button>
        </div>
      )}
      {preview && (
        <Dialog title={preview.name} onClose={() => setPreview(null)}>
          <div className="user-preview">
            {preview.image_path ? (
              <img src={preview.image_path} alt={preview.name} />
            ) : (
              <div className="live-image-placeholder">暂无风格预览</div>
            )}
            <div>
              <p className="eyebrow">{labelCategory(preview.category)}</p>
              <h2>从这束光，开始。</h2>
              <p className="muted">
                效果仅供参考。在创作室上传照片后，可调整你的创作选项。
              </p>
              <button
                className="button primary"
                onClick={() => nav("/studio?template=" + preview.id)}
              >
                用这个风格创作 ↗
              </button>
            </div>
          </div>
        </Dialog>
      )}
    </main>
  );
}

export function WorksPage() {
  const session = useSession(),
    remote = useRemote(session.loggedIn ? "/works" : null),
    nav = useNavigate();
  const [search, setSearch] = useState(""),
    [category, setCategory] = useState(""),
    [dialog, setDialog] = useState(null),
    [draft, setDraft] = useState(""),
    [draftCategory, setDraftCategory] = useState("general"),
    [amount, setAmount] = useState("19.90"),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [message, setMessage] = useState("");
  if (!session.loggedIn) return <AuthRequired ready={session.ready} />;
  const all = remote.data || [],
    works = all.filter(
      (w) =>
        w.title.includes(search.trim()) &&
        (!category || w.category === category),
    );
  function open(kind, work) {
    setError("");
    setMessage("");
    setDialog({ kind, work });
    setDraft(work.title);
    setDraftCategory(work.category || "general");
  }
  async function action(run) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await run();
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }
  async function confirm(e) {
    e.preventDefault();
    await action(async () => {
      const { kind, work } = dialog;
      if (kind === "rename") {
        if (!draft.trim()) throw new Error("作品名称不能为空或仅包含空格");
        await request("/works/" + work.id, {
          method: "PUT",
          body: { title: draft.trim(), category: draftCategory },
        });
        setMessage("作品资料已保存");
      } else if (kind === "delete") {
        await request("/works/" + work.id, { method: "DELETE" });
        setMessage("作品已删除");
      } else {
        const value = Number(amount);
        if (!Number.isFinite(value) || value < 0)
          throw new Error("请输入有效的模拟订单金额");
        const order = await request("/orders", {
          method: "POST",
          body: { work_id: work.id, amount: value },
        });
        nav("/orders/" + order.id);
      }
      setDialog(null);
      remote.reload();
    });
  }
  return (
    <main className="page user-page">
      <Heading eyebrow="YOUR PERSONAL GALLERY" title="每一种你，都值得留下。">
        {all.length} 件作品 · 你的私人影像收藏
      </Heading>
      <div className="toolbar">
        <div className="segmented">
          <button
            className={!category ? "active" : ""}
            onClick={() => setCategory("")}
          >
            全部作品
          </button>
          <button title={MOCK} onClick={() => setMessage("收藏：" + MOCK)}>
            我的收藏 · Mock
          </button>
        </div>
        <Search
          value={search}
          onChange={setSearch}
          label="搜索作品"
          placeholder="输入作品名称"
        />
        <Link className="button primary" to="/studio">
          ＋ 创作新作品
        </Link>
      </div>
      <label className="live-category">
        作品分类
        <select value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">全部分类</option>
          {Object.entries(categoryNames).map(([code, name]) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <Notice error={error} message={message} />
      <RemoteState remote={remote} />
      <div className="user-gallery user-works-gallery">
        {works.map((w, i) => (
          <article
            key={w.id}
            className={
              "photo-card user-photo " + (i === 0 ? "user-featured" : "")
            }
          >
            <div className="user-image">
              <PrivateImage src={w.image_path} alt={w.title} />
              <button
                className="user-heart"
                aria-label={"收藏" + w.title + "，" + MOCK}
                title={MOCK}
                onClick={() => setMessage("收藏：" + MOCK)}
              >
                ♡
              </button>
              <span className="user-image-tag">
                {labelCategory(w.category)} / #{w.id}
                {w.source_work_id ? " · 编辑版本" : ""}
              </span>
            </div>
            <div className="user-work-bottom">
              <h2>{w.title}</h2>
              <div className="row-actions">
                <Link className="button secondary" to={"/editor/" + w.id}>
                  编辑
                </Link>
                <button
                  disabled={busy}
                  className="button secondary"
                  onClick={() =>
                    action(async () => {
                      await saveDownload(w.id);
                      setMessage("高清文件已下载");
                    })
                  }
                >
                  下载高清
                </button>
                <button
                  disabled={busy}
                  className="button primary"
                  onClick={() => open("order", w)}
                >
                  订购高清版
                </button>
                <button
                  disabled={busy}
                  className="button secondary"
                  onClick={() =>
                    action(async () => {
                      await saveDownload(w.id, "share", true);
                      setMessage("分享文件已准备");
                    })
                  }
                >
                  分享
                </button>
                {w.category === "idphoto" && (
                  <button
                    disabled={busy}
                    className="button secondary"
                    onClick={() =>
                      action(async () => {
                        await saveDownload(w.id, "sheet");
                        setMessage("打印排版文件已下载");
                      })
                    }
                  >
                    打印排版
                  </button>
                )}
              </div>
              <div className="user-minor">
                <button disabled={busy} onClick={() => open("rename", w)}>
                  重命名 / 分类
                </button>
                <button disabled={busy} onClick={() => open("delete", w)}>
                  删除作品
                </button>
              </div>
            </div>
          </article>
        ))}
      </div>
      {!remote.loading && !remote.error && !works.length && (
        <div className="empty-state">
          <h2>这里还没有作品</h2>
          <p>完成创作后，保存的作品会出现在这里。</p>
          <Link to="/studio" className="button primary">
            开始创作
          </Link>
        </div>
      )}
      {dialog && (
        <Dialog
          title={
            dialog.kind === "rename"
              ? "修改作品资料"
              : dialog.kind === "delete"
                ? "删除这件作品？"
                : "创建高清作品订单"
          }
          onClose={() => !busy && setDialog(null)}
        >
          <form onSubmit={confirm}>
            {dialog.kind === "rename" ? (
              <>
                <label className="field">
                  作品名称
                  <input
                    value={draft}
                    onChange={(e) => setDraft(e.target.value)}
                    maxLength={100}
                    required
                  />
                </label>
                <label className="field">
                  分类
                  <select
                    value={draftCategory}
                    onChange={(e) => setDraftCategory(e.target.value)}
                  >
                    {Object.entries(categoryNames).map(([code, name]) => (
                      <option key={code} value={code}>
                        {name}
                      </option>
                    ))}
                  </select>
                </label>
              </>
            ) : dialog.kind === "delete" ? (
              <p className="muted">
                将删除「{dialog.work.title}」。关联订单的作品无法删除。
              </p>
            ) : (
              <>
                <p className="notice">
                  支付：{MOCK}
                  。此处创建真实订单记录，尚未接入支付平台，不会扣款。
                </p>
                <label className="field">
                  模拟订单金额（元）
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={amount}
                    onChange={(e) => setAmount(e.target.value)}
                    required
                  />
                </label>
              </>
            )}
            <Notice error={error} />
            <div className="row-actions">
              <button
                className="button secondary"
                type="button"
                disabled={busy}
                onClick={() => setDialog(null)}
              >
                取消
              </button>
              <button
                disabled={busy}
                className={
                  "button " + (dialog.kind === "delete" ? "danger" : "primary")
                }
                type="submit"
              >
                {busy
                  ? "处理中…"
                  : dialog.kind === "rename"
                    ? "保存资料"
                    : dialog.kind === "delete"
                      ? "确认删除"
                      : "创建订单"}
              </button>
            </div>
          </form>
        </Dialog>
      )}
    </main>
  );
}

export function ProfilePage() {
  const session = useSession(),
    nav = useNavigate(),
    works = useRemote(session.loggedIn ? "/works" : null),
    orders = useRemote(session.loggedIn ? "/orders" : null);
  const [draft, setDraft] = useState({ display_name: "", email: "" }),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [message, setMessage] = useState("");
  useEffect(() => {
    if (session.user)
      setDraft({
        display_name: session.user.display_name || "",
        email: session.user.email || "",
      });
  }, [session.user]);
  if (!session.loggedIn) return <AuthRequired ready={session.ready} />;
  const user = session.user || {},
    name = user.display_name || user.username || "你";
  async function save(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await request("/users/me", {
        method: "PUT",
        body: {
          display_name: draft.display_name.trim(),
          email: draft.email.trim(),
        },
      });
      await refreshSession();
      setMessage("个人资料已保存");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="page user-page">
      <Heading eyebrow="A LITTLE ABOUT YOU" title={"你好，" + name + "。"}>
        让每一次创作，都更贴近自己。
      </Heading>
      <div className="user-profile-grid">
        <aside className="panel user-identity">
          <span className="user-avatar">{name.slice(0, 1)}</span>
          <h2>{name}</h2>
          <span className="badge">
            {user.role === "admin" ? "管理员" : "已登录"}
          </span>
          <p className="muted">{user.email || user.username}</p>
          <div className="user-stats">
            <Link to="/works">
              <strong>{works.data?.length ?? "—"}</strong>
              <span>我的作品</span>
            </Link>
            <Link to="/orders">
              <strong>{orders.data?.length ?? "—"}</strong>
              <span>我的订单</span>
            </Link>
          </div>
          <button
            className="button secondary"
            onClick={() => {
              logout();
              nav("/");
            }}
          >
            退出登录
          </button>
        </aside>
        <div className="user-settings">
          <form className="panel user-section" onSubmit={save}>
            <p className="eyebrow">PERSONAL INFO</p>
            <h2>个人资料</h2>
            <div className="form-grid">
              <label className="field">
                用户名
                <input value={user.username || ""} readOnly />
              </label>
              <label className="field">
                昵称
                <input
                  value={draft.display_name}
                  onChange={(e) =>
                    setDraft({ ...draft, display_name: e.target.value })
                  }
                  maxLength={50}
                  autoComplete="nickname"
                />
              </label>
              <label className="field">
                邮箱
                <input
                  type="email"
                  value={draft.email}
                  onChange={(e) =>
                    setDraft({ ...draft, email: e.target.value })
                  }
                  maxLength={120}
                  autoComplete="email"
                />
              </label>
              <label className="field">
                手机号
                <input disabled placeholder={MOCK} />
              </label>
            </div>
            <Notice error={error} message={message} />
            <div className="row-actions">
              <button className="button primary" disabled={busy}>
                {busy ? "保存中…" : "保存资料"}
              </button>
            </div>
          </form>
          <section className="panel user-section">
            <p className="eyebrow">PRIVACY & PREFERENCES</p>
            <h2>隐私与偏好</h2>
            <p className="notice">{MOCK}</p>
            {["保留原始照片偏好", "接收创作提醒", "允许作品展示"].map(
              (title) => (
                <label className="user-toggle" key={title}>
                  <span>
                    <strong>{title}</strong>
                    <small className="muted">{MOCK}</small>
                  </span>
                  <input type="checkbox" disabled checked={false} readOnly />
                </label>
              ),
            )}
            <Link className="user-privacy" to="/help?topic=privacy">
              了解照片与隐私说明 ↗
            </Link>
          </section>
        </div>
      </div>
    </main>
  );
}

export function LoginPage() {
  const nav = useNavigate(),
    [params] = useSearchParams(),
    [mode, setMode] = useState("login"),
    [show, setShow] = useState(false),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [form, setForm] = useState({
      username: "",
      password: "",
      confirm: "",
      agree: false,
    });
  const change = (key, value) => setForm({ ...form, [key]: value });
  function switchMode(value) {
    setMode(value);
    setError("");
    setForm({ ...form, password: "", confirm: "" });
  }
  async function submit(e) {
    e.preventDefault();
    setError("");
    if (mode === "register" && form.password !== form.confirm)
      return setError("两次密码输入不一致");
    if (mode === "register" && !form.agree)
      return setError("请阅读并同意照片与隐私说明");
    setBusy(true);
    try {
      await login(form.username.trim(), form.password, mode === "register");
      const next = params.get("next");
      nav(next?.startsWith("/") && !next.startsWith("//") ? next : "/studio", {
        replace: true,
      });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="page user-login-page">
      <section className="user-login-intro">
        <p className="eyebrow">A NEW WAY TO SEE YOURSELF</p>
        <h1>
          每一面，
          <br />
          都可以很出色。
        </h1>
        <p className="muted">留住自然的你，探索更多可能。</p>
        <div className="user-login-image">
          <img src="/images/portrait.png" alt="自然光人像示例" />
          <span>YOUR NEXT CHAPTER.</span>
        </div>
      </section>
      <section className="panel user-login-panel">
        <div className="user-login-tabs">
          {["login", "register"].map((value) => (
            <button
              disabled={busy}
              key={value}
              className={mode === value ? "selected" : ""}
              aria-pressed={mode === value}
              onClick={() => switchMode(value)}
            >
              {value === "login" ? "登录" : "注册"}
            </button>
          ))}
        </div>
        <h2>{mode === "login" ? "欢迎回来。" : "从这里认识新的你。"}</h2>
        <p className="muted">登录后，保存作品并管理你的创作。</p>
        <form onSubmit={submit}>
          <label className="field">
            用户名
            <input
              value={form.username}
              onChange={(e) => change("username", e.target.value)}
              minLength={mode === "register" ? 3 : 1}
              maxLength={50}
              required
              autoComplete="username"
              placeholder="输入用户名"
            />
          </label>
          <label className="field">
            密码
            <div className="user-password">
              <input
                type={show ? "text" : "password"}
                value={form.password}
                onChange={(e) => change("password", e.target.value)}
                minLength={mode === "register" ? 6 : 1}
                maxLength={64}
                required
                autoComplete={
                  mode === "register" ? "new-password" : "current-password"
                }
                placeholder={mode === "register" ? "至少 6 个字符" : "输入密码"}
              />
              <button
                type="button"
                aria-label={show ? "隐藏密码" : "显示密码"}
                onClick={() => setShow(!show)}
              >
                {show ? "隐藏" : "显示"}
              </button>
            </div>
          </label>
          {mode === "register" && (
            <>
              <label className="field">
                确认密码
                <input
                  type={show ? "text" : "password"}
                  value={form.confirm}
                  onChange={(e) => change("confirm", e.target.value)}
                  minLength={6}
                  maxLength={64}
                  required
                  autoComplete="new-password"
                  placeholder="再次输入密码"
                />
              </label>
              <label className="user-agreement">
                <input
                  type="checkbox"
                  checked={form.agree}
                  onChange={(e) => change("agree", e.target.checked)}
                />
                <span>
                  我已阅读<Link to="/help?topic=privacy">照片与隐私说明</Link>
                </span>
              </label>
            </>
          )}
          <Notice error={error} />
          <button
            disabled={busy}
            className="button primary user-full"
            type="submit"
          >
            {busy ? "处理中…" : mode === "login" ? "登录 ↗" : "创建账号 ↗"}
          </button>
        </form>
        <Link className="button secondary user-full user-guest" to="/styles">
          先浏览风格
        </Link>
        <p className="muted user-footnote">
          使用用户名登录。作品与个人资料会保存在你的账号下。
        </p>
      </section>
    </main>
  );
}

export function OrdersPage() {
  const session = useSession(),
    remote = useRemote(session.loggedIn ? "/orders" : null),
    works = useRemote(session.loggedIn ? "/works" : null),
    [status, setStatus] = useState(""),
    [search, setSearch] = useState("");
  if (!session.loggedIn) return <AuthRequired ready={session.ready} />;
  const workMap = new Map((works.data || []).map((work) => [work.id, work]));
  const orders = (remote.data || []).filter(
    (order) =>
      (!status || order.status === status) &&
      ((workMap.get(order.work_id)?.title || "") + order.id).includes(
        search.trim(),
      ),
  );
  return (
    <main className="page user-page">
      <Heading eyebrow="YOUR ORDERS" title="从期待，到拥有。">
        查看作品订单与交付进度。
      </Heading>
      <p className="notice">
        支付：{MOCK}。尚未接入支付平台，不会扣款。订单与交付记录保存在服务器。
      </p>
      <div className="toolbar">
        <div className="segmented">
          {[["", "全部"], ...Object.entries(statusNames)].map(
            ([code, name]) => (
              <button
                key={code}
                className={status === code ? "active" : ""}
                aria-pressed={status === code}
                onClick={() => setStatus(code)}
              >
                {name}
              </button>
            ),
          )}
        </div>
        <Search
          value={search}
          onChange={setSearch}
          label="搜索订单"
          placeholder="订单号或作品名称"
        />
      </div>
      <RemoteState remote={remote} />
      <RemoteState remote={works} />
      <div className="user-orders">
        {orders.map((order) => {
          const work = workMap.get(order.work_id);
          return (
            <Link
              key={order.id}
              to={"/orders/" + order.id}
              className="panel user-order"
            >
              {work && <PrivateImage src={work.image_path} alt={work.title} />}
              <div className="user-order-text">
                <p className="muted user-number">
                  订单 #{order.id} · 作品 #{order.work_id}
                </p>
                <h2>{work?.title || "作品 #" + order.work_id}</h2>
                <span className="badge">
                  {statusNames[order.status] || order.status}
                </span>
              </div>
              <div className="user-price">
                <strong>¥{money(order.amount)}</strong>
                <span className="muted">模拟支付金额 · 查看详情 ↗</span>
              </div>
            </Link>
          );
        })}
      </div>
      {!remote.loading && !remote.error && !orders.length && (
        <div className="empty-state">
          <h2>这里暂时没有订单</h2>
          <p>调整筛选，或为喜欢的作品创建订单。</p>
          <Link className="button primary" to="/works">
            查看我的作品
          </Link>
        </div>
      )}
    </main>
  );
}

export function OrderDetailPage() {
  const session = useSession(),
    { id } = useParams(),
    remote = useRemote(session.loggedIn ? "/orders" : null),
    order = (remote.data || []).find((item) => String(item.id) === id),
    work = useRemote(
      session.loggedIn && order ? "/works/" + order.work_id : null,
    );
  const [action, setAction] = useState(""),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [message, setMessage] = useState("");
  if (!session.loggedIn) return <AuthRequired ready={session.ready} />;
  if (!order)
    return (
      <main className="page user-page">
        <RemoteState remote={remote} />
        {!remote.loading && !remote.error && <h1>没有找到这个订单</h1>}
        <Link to="/orders" className="button primary">
          返回订单
        </Link>
      </main>
    );
  async function execute() {
    setBusy(true);
    setError("");
    try {
      if (action === "pay") {
        await request("/orders/" + order.id + "/pay", { method: "POST" });
        setMessage("模拟支付状态已保存，没有扣款");
      } else if (action === "deliver") {
        await request("/orders/" + order.id + "/deliver", { method: "POST" });
        setMessage("作品已交付，可下载高清文件");
      } else await saveDownload(order.work_id);
      remote.reload();
      setAction("");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }
  const title = work.data?.title || "作品 #" + order.work_id,
    steps = Object.entries(statusNames),
    progress = steps.findIndex(([code]) => code === order.status);
  return (
    <main className="page user-page">
      <Link className="muted" to="/orders">
        ← 返回订单
      </Link>
      <Heading eyebrow="ORDER DETAILS" title="你的影像，正在抵达。">
        订单 #{order.id}
      </Heading>
      <Notice error={error} message={message} />
      <RemoteState remote={remote} />
      <RemoteState remote={work} />
      <div className="user-detail-grid">
        <section className="panel user-order-summary">
          {work.data && <PrivateImage src={work.data.image_path} alt={title} />}
          <div>
            <span className="badge">
              {statusNames[order.status] || order.status}
            </span>
            <h2>{title}</h2>
            <p className="muted">作品 #{order.work_id}</p>
            <p className="user-amount">¥{money(order.amount)}</p>
            <p className="muted">高清数字文件 · 在线交付</p>
          </div>
        </section>
        <section className="panel user-next">
          <p className="eyebrow">NEXT STEP</p>
          <h2>
            {order.status === "pending"
              ? "让好照片成为你的。"
              : order.status === "delivered"
                ? "作品已准备好。"
                : "你的高清作品等待交付。"}
          </h2>
          <p className="notice">
            支付：{MOCK}
            。此接口仅模拟支付，不会扣款。交付与高清下载使用真实作品文件。
          </p>
          <div className="row-actions">
            {order.status === "pending" && (
              <button
                disabled={busy}
                className="button primary"
                onClick={() => {
                  setError("");
                  setAction("pay");
                }}
              >
                模拟支付 ¥{money(order.amount)}
              </button>
            )}
            {order.status === "paid" && (
              <button
                disabled={busy}
                className="button primary"
                onClick={() => {
                  setError("");
                  setAction("deliver");
                }}
              >
                确认电子交付
              </button>
            )}
            {order.status === "delivered" && (
              <button
                disabled={busy}
                className="button primary"
                onClick={async () => {
                  setBusy(true);
                  setError("");
                  try {
                    await saveDownload(order.work_id);
                    setMessage("高清文件已下载");
                  } catch (err) {
                    setError(err);
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                下载高清作品
              </button>
            )}
            <MockButton onClick={() => setMessage("取消订单：" + MOCK)}>
              取消订单
            </MockButton>
            <MockButton onClick={() => setMessage("退款：" + MOCK)}>
              申请退款
            </MockButton>
            <MockButton onClick={() => setMessage("重做：" + MOCK)}>
              申请重做
            </MockButton>
            <Link className="button secondary" to="/help">
              订单帮助
            </Link>
          </div>
        </section>
      </div>
      <section className="panel user-progress">
        <h2>订单进度</h2>
        <div className="user-steps">
          {steps.map(([code, name], i) => (
            <div key={code} className={progress >= i ? "done" : ""}>
              <span>{i + 1}</span>
              <strong>
                {name}
                {code === "paid" ? "（模拟）" : ""}
              </strong>
            </div>
          ))}
        </div>
      </section>
      {action && (
        <Dialog
          title={action === "pay" ? "确认模拟支付？" : "确认电子交付？"}
          onClose={() => !busy && setAction("")}
        >
          <p className="muted">
            {action === "pay"
              ? "支付：" + MOCK + "。将更新服务器订单状态，不会产生实际支付。"
              : "将订单标记为已交付，完成后可下载原始高清作品。"}
          </p>
          <Notice error={error} />
          <div className="row-actions">
            <button
              disabled={busy}
              className="button secondary"
              onClick={() => setAction("")}
            >
              返回
            </button>
            <button
              disabled={busy}
              className="button primary"
              onClick={execute}
            >
              {busy
                ? "处理中…"
                : action === "pay"
                  ? "确认模拟支付"
                  : "确认交付"}
            </button>
          </div>
        </Dialog>
      )}
    </main>
  );
}

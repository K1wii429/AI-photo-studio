import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Aperture,
  Users,
  Images,
  ShoppingBag,
  ShieldCheck,
  ChartNoAxesColumn,
  ScrollText,
  LayoutDashboard,
  Search,
  Plus,
  X,
  ClipboardCheck,
  Clock3,
  PackageCheck,
  ArrowUpRight,
} from "lucide-react";
import { request, useRemote, useSession, PrivateImage } from "./LiveApi";
import "./management.css";
import "./management-live.css";

const MOCK = "功能未完成，暂时 Mock";
const nav = [
  ["dashboard", "工作概览", LayoutDashboard],
  ["users", "用户管理", Users],
  ["templates", "风格模板", Images],
  ["orders", "订单管理", ShoppingBag],
  ["review", "内容审核", ShieldCheck],
  ["analytics", "数据统计", ChartNoAxesColumn],
  ["logs", "操作日志", ScrollText],
];
const categories = {
  idphoto: "证件照",
  professional: "职业照",
  portrait: "写真",
  avatar: "头像",
  graduation: "毕业照",
  background: "背景素材",
  general: "其他",
};
const demoOrders = [
  {
    id: "MOCK-001",
    title: "职业形象 · 高清数字版",
    img: "/images/professional-reference.png",
    price: 29,
    status: "已支付",
    createdAt: "示例日期",
  },
  {
    id: "MOCK-002",
    title: "自然写真 · 精修服务",
    img: "/images/portrait-reference.png",
    price: 59,
    status: "制作中",
    createdAt: "示例日期",
  },
];
const blank = () => ({
  name: "",
  category: "idphoto",
  image_path: "/images/professional-reference.png",
  prompt_hint: "",
});
function Status({ children }) {
  return <span className="badge management-status">{children}</span>;
}
function MockNotice() {
  return (
    <p className="management-live-mock" role="note">
      {MOCK} · 以下为独立示例数据，不会更新真实业务。
    </p>
  );
}
function MockButton({ label }) {
  return (
    <button
      className="management-text-button management-live-disabled"
      disabled
    >
      {label} · {MOCK}
    </button>
  );
}
function Access({ staff = false }) {
  return (
    <main className="page production-page">
      <section className="panel management-glass">
        <ShieldCheck size={30} />
        <h1>暂无访问权限</h1>
        <p className="muted">
          {staff
            ? "此工作台需要工作人员或管理员账户。"
            : "此工作台需要真实管理员账户。"}
        </p>
        <Link className="button primary" to="/login">
          前往登录
        </Link>
      </section>
    </main>
  );
}
function LoadState({ remote }) {
  return remote.loading ? (
    <p role="status" className="muted">
      正在读取服务数据…
    </p>
  ) : remote.error ? (
    <div className="management-live-error" role="alert">
      <p>{String(remote.error.message || remote.error)}</p>
      <button className="button secondary" onClick={remote.reload}>
        重新加载
      </button>
    </div>
  ) : null;
}

export function AdminPage() {
  const session = useSession();
  if (!session.ready)
    return (
      <main className="page">
        <p role="status">正在验证账户权限…</p>
      </main>
    );
  if (!session.loggedIn || session.user?.role !== "admin") return <Access />;
  return <AdminWorkspace />;
}
function AdminWorkspace() {
  const { section: routeSection } = useParams();
  const section = nav.some(([id]) => id === routeSection)
    ? routeSection
    : "dashboard";
  const title = nav.find(([id]) => id === section)[1];
  return (
    <main className="page management-page">
      <aside className="management-sidebar management-glass">
        <div className="management-workspace-label">
          <span /> STUDIO CONTROL
        </div>
        <div className="management-sidebar-brand">
          <Aperture size={30} strokeWidth={1} />
          <h2>管理工作台</h2>
        </div>
        <p className="management-sidebar-description">
          每一次创作背后，
          <br />
          都值得被认真照顾。
        </p>
        <nav aria-label="管理菜单">
          {nav.map(([id, label, Icon]) => (
            <Link
              key={id}
              to={id === "dashboard" ? "/admin" : "/admin/" + id}
              className={section === id ? "management-selected" : ""}
            >
              <Icon size={18} />
              {label}
            </Link>
          ))}
        </nav>
        <div className="management-sidebar-note">
          <ShieldCheck size={19} />
          <strong>已验证管理员权限</strong>
          <p>模板与用户列表连接真实服务。其余页面明确标记为 Mock。</p>
        </div>
      </aside>
      <section className="management-content">
        <div className="page-heading">
          <div>
            <p className="eyebrow">WORKSPACE / {section.toUpperCase()}</p>
            <h1>{title}</h1>
            <p className="muted">集中管理，保持每一个细节清晰有序。</p>
          </div>
          <span className="badge management-demo">
            {["templates", "users"].includes(section) ? "真实服务" : MOCK}
          </span>
        </div>
        {section === "templates" ? (
          <TemplateManagement />
        ) : section === "users" ? (
          <UserManagement />
        ) : (
          <MockAdminSection key={section} section={section} />
        )}
      </section>
    </main>
  );
}
function UserManagement() {
  const remote = useRemote("/admin/users");
  const [search, setSearch] = useState("");
  const users = (Array.isArray(remote.data) ? remote.data : []).filter((user) =>
    String(user.username).includes(search),
  );
  return (
    <>
      <div className="toolbar management-toolbar">
        <label className="management-search">
          <Search size={17} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="搜索真实用户名称"
            aria-label="搜索真实用户"
          />
        </label>
      </div>
      <LoadState remote={remote} />
      {!remote.loading && !remote.error && (
        <div className="panel management-glass table-wrap management-table">
          <table>
            <thead>
              <tr>
                <th>用户</th>
                <th>角色</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {users.map((user) => (
                <tr key={user.id}>
                  <td>
                    <div className="management-person">
                      <span>{String(user.username).slice(0, 1)}</span>
                      <div>
                        <strong>{user.username}</strong>
                        <small>ID {user.id}</small>
                      </div>
                    </div>
                  </td>
                  <td>
                    <Status>
                      {{ admin: "管理员", staff: "工作人员", user: "用户" }[
                        user.role
                      ] || user.role}
                    </Status>
                  </td>
                  <td>
                    <MockButton label="修改角色" />
                    <br />
                    <MockButton label="停用 / 恢复账户" />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {!users.length && <div className="empty-state">没有匹配的用户</div>}
        </div>
      )}
      <p className="management-demo-note muted">
        用户列表来自服务端。账户权限和禁用功能尚无接口：{MOCK}。
      </p>
    </>
  );
}
function TemplateManagement() {
  const remote = useRemote("/admin/templates");
  const [search, setSearch] = useState(""),
    [filter, setFilter] = useState("all"),
    [draft, setDraft] = useState(null),
    [busy, setBusy] = useState(false),
    [message, setMessage] = useState(""),
    [failure, setFailure] = useState("");
  const templates = (Array.isArray(remote.data) ? remote.data : []).filter(
    (t) =>
      t.name.includes(search) && (filter === "all" || t.category === filter),
  );
  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setFailure("");
    setMessage("");
    try {
      await request("/admin/templates", {
        method: "POST",
        body: { ...draft, name: draft.name.trim() },
      });
      setDraft(null);
      setMessage("模板已保存到服务端");
      remote.reload();
    } catch (error) {
      setFailure(error.message || "保存失败");
    } finally {
      setBusy(false);
    }
  }
  async function toggle(template) {
    setBusy(true);
    setFailure("");
    setMessage("");
    try {
      await request(`/admin/templates/${template.id}/toggle`, {
        method: "PATCH",
      });
      setMessage(template.active ? "模板已下架" : "模板已上架");
      remote.reload();
    } catch (error) {
      setFailure(error.message || "操作失败");
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="toolbar management-toolbar">
        <label className="management-search">
          <Search size={17} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="搜索模板名称"
            aria-label="搜索模板"
          />
        </label>
        <select
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          aria-label="模板分类"
        >
          <option value="all">全部</option>
          {[
            ...new Set([
              ...Object.keys(categories),
              ...(Array.isArray(remote.data) ? remote.data : []).map(
                (t) => t.category,
              ),
            ]),
          ].map((category) => (
            <option value={category} key={category}>
              {categories[category] || category}
            </option>
          ))}
        </select>
        <button
          className="button primary"
          disabled={busy}
          onClick={() => setDraft(blank())}
        >
          <Plus size={17} />
          新增模板
        </button>
      </div>
      {message && (
        <p className="management-live-success" role="status">
          {message}
        </p>
      )}
      {failure && (
        <p className="management-live-error" role="alert">
          {failure}
        </p>
      )}
      {draft && (
        <form
          className="panel management-glass management-template-form"
          onSubmit={save}
        >
          <div className="management-section-heading">
            <h2>创建新模板</h2>
            <button
              type="button"
              className="management-close"
              disabled={busy}
              onClick={() => setDraft(null)}
              aria-label="关闭新增模板"
            >
              <X size={19} />
            </button>
          </div>
          <div className="form-grid">
            <label className="field">
              模板名称
              <input
                value={draft.name}
                onChange={(e) => setDraft({ ...draft, name: e.target.value })}
                required
                maxLength={100}
              />
            </label>
            <label className="field">
              所属分类
              <select
                value={draft.category}
                onChange={(e) =>
                  setDraft({ ...draft, category: e.target.value })
                }
              >
                {Object.entries(categories).map(([id, label]) => (
                  <option value={id} key={id}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              封面示例
              <select
                value={draft.image_path}
                onChange={(e) =>
                  setDraft({ ...draft, image_path: e.target.value })
                }
              >
                <option value="/images/professional-reference.png">
                  职业形象
                </option>
                <option value="/images/portrait-reference.png">自然肖像</option>
                <option value="/images/graduation-reference.png">
                  毕业纪念
                </option>
                <option value="/images/hero-reference.png">日常头像</option>
              </select>
            </label>
            <label className="field">
              风格提示
              <input
                value={draft.prompt_hint}
                onChange={(e) =>
                  setDraft({ ...draft, prompt_hint: e.target.value })
                }
              />
            </label>
          </div>
          <p className="management-demo-note muted">
            上传模板图片：{MOCK}。可使用已有公共封面。
          </p>
          <button
            className="button primary"
            disabled={busy || !draft.name.trim()}
            type="submit"
          >
            {busy ? "正在保存…" : "保存模板"}
          </button>
        </form>
      )}
      <LoadState remote={remote} />
      {!remote.loading && !remote.error && (
        <>
          <div className="management-template-grid">
            {templates.map((t) => (
              <article
                className={
                  "management-template-card management-glass " +
                  (!t.active ? "management-hidden" : "")
                }
                key={t.id}
              >
                <div className="management-template-image">
                  {t.image_path ? (
                    <PrivateImage src={t.image_path} alt={t.name} />
                  ) : (
                    <div className="management-live-image-empty">暂无封面</div>
                  )}
                  <Status>{t.active ? "已上架" : "已下架"}</Status>
                </div>
                <div className="management-template-info">
                  <p className="eyebrow">
                    {categories[t.category] || t.category}
                  </p>
                  <h3>{t.name}</h3>
                  <div>
                    <MockButton label="编辑模板" />
                    <button
                      className="management-text-button"
                      disabled={busy}
                      onClick={() => toggle(t)}
                    >
                      {t.active ? "下架模板" : "上架模板"}
                    </button>
                  </div>
                </div>
              </article>
            ))}
          </div>
          {!templates.length && (
            <div className="empty-state">没有匹配的风格模板</div>
          )}
        </>
      )}
    </>
  );
}
function MockAdminSection({ section }) {
  if (section === "orders")
    return (
      <>
        <MockNotice />
        <div className="panel management-glass table-wrap management-table">
          <table>
            <thead>
              <tr>
                <th>订单 / 作品</th>
                <th>金额</th>
                <th>状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {demoOrders.map((order) => (
                <tr key={order.id}>
                  <td>
                    <div className="management-order">
                      <img src={order.img} alt={order.title} />
                      <div>
                        <strong>{order.title}</strong>
                        <small>{order.id} · 示例</small>
                      </div>
                    </div>
                  </td>
                  <td>¥{order.price}</td>
                  <td>
                    <Status>{order.status}</Status>
                  </td>
                  <td>
                    <MockButton label="支付 / 制作 / 交付 / 退款" />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </>
    );
  if (section === "review")
    return (
      <>
        <MockNotice />
        <div className="management-review-grid">
          {[
            {
              id: 1,
              title: "毕业照风格审核",
              img: "/images/graduation-reference.png",
            },
            {
              id: 2,
              title: "职业照作品审核",
              img: "/images/professional-reference.png",
            },
          ].map((item) => (
            <article
              className="panel management-glass management-review-card"
              key={item.id}
            >
              <img src={item.img} alt={item.title} />
              <div>
                <Status>待审核 · 示例</Status>
                <h2>{item.title}</h2>
                <p className="muted">
                  检查内容是否符合风格描述、肖像清晰度与使用规范。
                </p>
                <MockButton label="通过审核" />
                <br />
                <MockButton label="驳回" />
              </div>
            </article>
          ))}
        </div>
      </>
    );
  if (section === "logs")
    return (
      <>
        <MockNotice />
        <MockButton label="导出操作日志" />
        <div className="panel management-glass table-wrap management-table">
          <table>
            <thead>
              <tr>
                <th>时间</th>
                <th>操作者</th>
                <th>操作记录</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>示例时间</td>
                <td>演示系统</td>
                <td>载入示例数据（不记录真实操作）</td>
              </tr>
            </tbody>
          </table>
        </div>
      </>
    );
  return (
    <>
      <MockNotice />
      <div className="management-stats">
        {[
          { title: "示例用户", value: 3 },
          { title: "示例订单", value: 2 },
          { title: "示例金额", value: "¥88" },
          { title: "示例待审核", value: 2 },
        ].map((item) => (
          <div className="management-stat" key={item.title}>
            <span>{item.title}</span>
            <strong>{item.value}</strong>
            <p>{MOCK}</p>
          </div>
        ))}
      </div>
      {section === "analytics" ? (
        <div className="management-dashboard-grid">
          {["订单状态分布", "风格偏好"].map((title) => (
            <section
              className="panel management-glass management-chart"
              key={title}
            >
              <h2>{title}</h2>
              <p className="muted">示例图表 · {MOCK}</p>
              {["职业照", "写真"].map((label) => (
                <div className="management-bar-row" key={label}>
                  <span>{label}</span>
                  <div className="management-bar-track">
                    <div style={{ width: "50%" }} />
                  </div>
                  <strong>1</strong>
                </div>
              ))}
            </section>
          ))}
        </div>
      ) : (
        <div className="management-dashboard-grid">
          <section className="panel management-glass">
            <div className="management-section-heading">
              <h2>最近订单 · 示例</h2>
              <Link to="/admin/orders">
                查看全部 <ArrowUpRight size={15} />
              </Link>
            </div>
            {demoOrders.map((order) => (
              <div className="management-activity-row" key={order.id}>
                <img src={order.img} alt={order.title} />
                <div>
                  <strong>{order.title}</strong>
                  <p>{order.id}</p>
                </div>
                <Status>{order.status}</Status>
              </div>
            ))}
          </section>
          <section className="panel management-glass">
            <div className="management-section-heading">
              <h2>工作待办 · 示例</h2>
            </div>
            <Link to="/admin/review" className="management-todo">
              <span>
                <ShieldCheck size={19} />
                内容等待审核
              </span>
              <strong>2</strong>
            </Link>
            <Link to="/admin/templates" className="management-todo">
              <span>
                <Images size={19} />
                进入真实模板管理
              </span>
              <ArrowUpRight size={15} />
            </Link>
            <p className="management-quiet-note">
              此概览尚无统计接口，展示示例数字：{MOCK}。
            </p>
          </section>
        </div>
      )}
    </>
  );
}

export function StaffPage() {
  const session = useSession();
  if (!session.ready)
    return (
      <main className="page">
        <p role="status">正在验证账户权限…</p>
      </main>
    );
  if (!session.loggedIn || !["admin", "staff"].includes(session.user?.role))
    return <Access staff />;
  return <StaffDemo />;
}
function StaffDemo() {
  const [orders, setOrders] = useState(() =>
      demoOrders.map((order) => ({ ...order })),
    ),
    [selected, setSelected] = useState(null),
    [search, setSearch] = useState(""),
    [filter, setFilter] = useState("全部"),
    [checks, setChecks] = useState({});
  const active = orders.find((order) => order.id === selected);
  const checklist = checks[selected] || [false, false, false];
  const ready = checklist.every(Boolean);
  function progress(status) {
    setOrders((previous) =>
      previous.map((order) =>
        order.id === selected ? { ...order, status } : order,
      ),
    );
  }
  return (
    <main className="page production-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">STUDIO / PRODUCTION DESK</p>
          <h1>每一张，都认真对待。</h1>
          <p className="muted">从制作到交付，让好作品顺利抵达。</p>
        </div>
        <span className="badge management-demo">{MOCK}</span>
      </div>
      <MockNotice />
      <div className="production-stats">
        {[
          { status: "制作中", Icon: Clock3 },
          { status: "待交付", Icon: ClipboardCheck },
          { status: "已交付", Icon: PackageCheck },
        ].map(({ status, Icon }) => (
          <div className="management-glass" key={status}>
            <Icon size={20} />
            <span>{status} · 示例</span>
            <strong>
              {orders.filter((order) => order.status === status).length}
            </strong>
          </div>
        ))}
      </div>
      <div className="production-layout">
        <section className="panel management-glass production-queue">
          <div className="management-section-heading">
            <h2>示例订单队列</h2>
          </div>
          <div className="production-toolbar">
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="搜索示例订单"
              aria-label="搜索示例订单"
            />
            <select
              value={filter}
              onChange={(e) => setFilter(e.target.value)}
              aria-label="筛选示例订单"
            >
              <option>全部</option>
              {["已支付", "制作中", "待交付", "已交付"].map((status) => (
                <option key={status}>{status}</option>
              ))}
            </select>
          </div>
          {orders
            .filter(
              (order) =>
                (order.title + order.id).includes(search) &&
                (filter === "全部" || order.status === filter),
            )
            .map((order) => (
              <button
                className={
                  "production-queue-item " +
                  (selected === order.id ? "production-selected" : "")
                }
                key={order.id}
                onClick={() => setSelected(order.id)}
                aria-pressed={selected === order.id}
              >
                <img src={order.img} alt={order.title} />
                <div>
                  <Status>{order.status}</Status>
                  <h3>{order.title}</h3>
                  <p>{order.id}</p>
                  <small>
                    {order.createdAt}
                    <span>¥{order.price}</span>
                  </small>
                </div>
                <ArrowUpRight size={17} />
              </button>
            ))}
        </section>
        <section className="panel management-glass production-detail">
          {active ? (
            <>
              <div className="management-section-heading">
                <h2>制作详情 · 示例</h2>
                <Status>{active.status}</Status>
              </div>
              <div className="production-preview">
                <img src={active.img} alt={active.title} />
                <div>
                  <h3>{active.title}</h3>
                  <p className="muted">{active.id}</p>
                  <dl>
                    <div>
                      <dt>交付内容</dt>
                      <dd>高清数字作品 · 示例</dd>
                    </div>
                    <div>
                      <dt>制作标准</dt>
                      <dd>清晰自然 · 保留人物特征</dd>
                    </div>
                  </dl>
                </div>
              </div>
              <div className="production-workflow">
                {["制作", "质检", "交付"].map((label, i) => (
                  <div key={label}>
                    <span>0{i + 1}</span>
                    {label}
                  </div>
                ))}
              </div>
              {["制作中", "待交付"].includes(active.status) && (
                <div className="production-quality">
                  <div className="management-section-heading">
                    <h2>示例质量检查</h2>
                    <span className="muted">
                      {checklist.filter(Boolean).length} / 3
                    </span>
                  </div>
                  {[
                    "画面清晰，人物细节完整",
                    "尺寸与订单要求一致",
                    "作品风格与订单内容一致",
                  ].map((label, i) => (
                    <label className="production-check" key={label}>
                      <input
                        type="checkbox"
                        checked={checklist[i]}
                        onChange={(event) =>
                          setChecks((previous) => ({
                            ...previous,
                            [selected]: checklist.map((value, index) =>
                              index === i ? event.target.checked : value,
                            ),
                          }))
                        }
                      />
                      <span>{label}</span>
                    </label>
                  ))}
                  <p className="muted">质检确认：{MOCK}</p>
                </div>
              )}
              <div className="production-actions">
                {active.status === "已支付" && (
                  <button
                    className="button primary"
                    onClick={() => progress("制作中")}
                  >
                    模拟开始制作 · {MOCK}
                  </button>
                )}
                {active.status === "制作中" && (
                  <button
                    className="button primary"
                    disabled={!ready}
                    onClick={() => progress("待交付")}
                  >
                    模拟质检完成 · {MOCK}
                  </button>
                )}
                {active.status === "待交付" && (
                  <button
                    className="button primary"
                    disabled={!ready}
                    onClick={() => progress("已交付")}
                  >
                    模拟交付 · {MOCK}
                  </button>
                )}
                {active.status === "已交付" && (
                  <p className="production-complete">示例状态已交付 · {MOCK}</p>
                )}
              </div>
              <p className="management-demo-note production-disclaimer muted">
                {MOCK}
                。操作只改变本页独立示例状态；刷新后恢复，不发送文件或通知。
              </p>
            </>
          ) : (
            <div className="production-placeholder">
              <div>
                <ClipboardCheck size={35} strokeWidth={1} />
              </div>
              <p className="eyebrow">CRAFTED WITH CARE</p>
              <h2>选择一笔示例订单，开始工作。</h2>
              <p className="muted">{MOCK}</p>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}

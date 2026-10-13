import { useEffect, useRef, useState } from "react";
import {
  Link,
  NavLink,
  Routes,
  Route,
  useLocation,
  useNavigate,
} from "react-router-dom";
import { Aperture, ArrowUpRight, Menu, X } from "lucide-react";
import GlassSurface from "./components/GlassSurface";
import { useSession, refreshSession } from "./LiveApi";
import "./live.css";
import HomePage from "./HomePage";
import { StudioPage, TaskPage, TaskListPage } from "./LiveCreationPages";
import EditorPage from "./LiveEditorPage";
import {
  StylesPage,
  WorksPage,
  OrdersPage,
  OrderDetailPage,
  ProfilePage,
  LoginPage,
} from "./LiveUserPages";
import { AdminPage, StaffPage } from "./LiveManagementPages";
function HelpPage() {
  return (
    <main className="page">
      <header className="page-heading">
        <div>
          <p className="eyebrow">WE ARE HERE TO HELP</p>
          <h1>创作路上，为你解答。</h1>
        </div>
      </header>
      <section className="panel">
        <h2>照片与隐私</h2>
        <p className="muted">
          上传清晰的单人照片并授权处理。云端处理会发送至模型服务，私人作品需登录本人账号访问。
        </p>
        <h2>编辑与下载</h2>
        <p className="muted">
          保存修改会生成独立版本，原作品保留。下载的是已保存版本，证件照支持 6
          寸排版。
        </p>
        <h2>订单与反馈</h2>
        <p className="notice">
          功能未完成，暂时 Mock · 支付为模拟支付；客服反馈接口暂未实现。
        </p>
        <Link className="button primary" to="/studio">
          前往创作室 ↗
        </Link>
      </section>
    </main>
  );
}
export default function App() {
  const state = useSession(),
    location = useLocation(),
    navigate = useNavigate(),
    [menu, setMenu] = useState(false),
    [scrolled, setScrolled] = useState(false);
  const backdrop = useRef(null);
  const home = location.pathname === "/";
  useEffect(() => {
    refreshSession().catch(() => {});
  }, []);
  useEffect(() => {
    setMenu(false);
    window.scrollTo(0, 0);
  }, [location.pathname]);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 60);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);
  return (
    <div className={"app " + (home ? "is-home" : "is-tool")}>
      <img
        ref={backdrop}
        className="ambient-photo"
        src="/images/hero-reference.png"
        alt=""
      />
      <header className={"navigation " + (scrolled ? "scrolled" : "")}>
        <GlassSurface
          width="100%"
          height={78}
          borderRadius={44}
          backgroundOpacity={0.1}
          brightness={65}
          opacity={0.91}
          blur={14}
          distortionScale={-85}
          redOffset={3}
          greenOffset={0}
          blueOffset={-3}
          displace={1.4}
          saturation={1.2}
          className="navigation-glass"
        >
          <Link to="/" className="brand">
            <Aperture size={26} />
            <span>
              AI照相馆<small>AI PHOTO STUDIO</small>
            </span>
          </Link>
          <nav aria-label="主导航">
            <NavLink to="/">首页</NavLink>
            <NavLink to="/styles">风格探索</NavLink>
            <NavLink to="/studio">创作工作台</NavLink>
            <NavLink to="/works">我的作品</NavLink>
          </nav>
          <div className="nav-actions">
            <Link className="nav-contact" to="/help">
              联系我们 <ArrowUpRight size={14} />
            </Link>
            <Link
              className="nav-profile"
              to={state.loggedIn ? "/profile" : "/login"}
            >
              {state.user?.display_name || state.user?.username || "登录"}
            </Link>
            <button
              className="mobile-menu"
              aria-label={menu ? "关闭导航" : "展开导航"}
              aria-expanded={menu}
              onClick={() => setMenu(!menu)}
            >
              {menu ? <X /> : <Menu />}
            </button>
          </div>
        </GlassSurface>
        {menu && (
          <div className="mobile-nav panel">
            {[
              ["/", "首页"],
              ["/styles", "风格探索"],
              ["/studio", "创作工作台"],
              ["/works", "我的作品"],
              ["/orders", "我的订单"],
              ["/help", "联系我们"],
            ].map(([to, t]) => (
              <Link key={to} to={to}>
                {t}
                <ArrowUpRight size={16} />
              </Link>
            ))}
          </div>
        )}
      </header>
      <Routes key={location.pathname + location.search}>
        <Route path="/" element={<HomePage />} />
        <Route path="/styles" element={<StylesPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/studio" element={<StudioPage />} />
        <Route path="/tasks" element={<TaskListPage />} />
        <Route path="/tasks/:id" element={<TaskPage />} />
        <Route path="/editor/:id" element={<EditorPage />} />
        <Route path="/works/:id" element={<EditorPage />} />
        <Route path="/works" element={<WorksPage />} />
        <Route path="/orders" element={<OrdersPage />} />
        <Route path="/orders/:id" element={<OrderDetailPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/help" element={<HelpPage />} />
        <Route path="/staff" element={<StaffPage />} />
        <Route path="/admin/:section?" element={<AdminPage />} />
        <Route
          path="*"
          element={
            <main className="page">
              <h1>页面未找到</h1>
              <Link className="button primary" to="/">
                返回首页
              </Link>
            </main>
          }
        />
      </Routes>
      <footer className="site-footer">
        <Link className="brand" to="/">
          <Aperture size={20} />
          AI照相馆
        </Link>
        <p>记录真实，也探索可能。</p>
        <Link to="/orders">我的订单</Link>
        <Link to="/profile">个人中心</Link>
        <Link to="/help">帮助与隐私</Link>
        {state.user?.role === "admin" && <Link to="/admin">管理中心</Link>}
        {["admin", "staff"].includes(state.user?.role) && (
          <Link to="/staff">工作人员中心</Link>
        )}
      </footer>
    </div>
  );
}

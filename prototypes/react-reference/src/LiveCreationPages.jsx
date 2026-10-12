import { useEffect, useRef, useState } from "react";
import {
  Link,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router-dom";
import { Upload, Camera, Sparkles, Check, ArrowRight } from "lucide-react";
import {
  request,
  useRemote,
  useSession,
  PrivateImage,
  ErrorNotice,
  MockNotice,
} from "./LiveApi";
import "./creation.css";
const categories = [
  ["general", "全部"],
  ["idphoto", "证件照"],
  ["professional", "职业形象"],
  ["portrait", "自然写真"],
  ["avatar", "头像"],
  ["graduation", "毕业纪念"],
];
const covers = {
  idphoto: "/images/portrait-reference.png",
  professional: "/images/professional-reference.png",
  portrait: "/images/portrait-reference.png",
  graduation: "/images/graduation-reference.png",
};
export function StudioPage() {
  const session = useSession(),
    navigate = useNavigate(),
    [query] = useSearchParams(),
    templates = useRemote("/templates"),
    routes = useRemote(session.loggedIn ? "/tasks/routes" : null),
    [file, setFile] = useState(null),
    [photo, setPhoto] = useState(""),
    [template, setTemplate] = useState(Number(query.get("template")) || 0),
    [category, setCategory] = useState(query.get("category") || "general"),
    [route, setRoute] = useState("cloud"),
    [spec, setSpec] = useState("one_inch"),
    [background, setBackground] = useState("white"),
    [count, setCount] = useState(1),
    [instruction, setInstruction] = useState(""),
    [consent, setConsent] = useState(false),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [quality, setQuality] = useState(""),
    [camera, setCamera] = useState(false);
  const input = useRef(),
    video = useRef(),
    stream = useRef(),
    alive = useRef(true);
  useEffect(() => {
    if (routes.data) setRoute(routes.data.default);
  }, [routes.data]);
  useEffect(() => {
    const selected = templates.data?.find(
      (t) => t.id === Number(query.get("template")),
    );
    if (selected) setCategory(selected.category);
  }, [templates.data]);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      stream.current?.getTracks().forEach((t) => t.stop());
    };
  }, []);
  useEffect(() => {
    if (camera && video.current) {
      video.current.srcObject = stream.current;
      video.current.play().catch(() => {});
    }
  }, [camera]);
  useEffect(() => {
    if (!file) {
      setPhoto("");
      return;
    }
    const url = URL.createObjectURL(file);
    setPhoto(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  async function selectFile(value) {
    setError("");
    setQuality("");
    if (!value) return;
    if (
      !["image/jpeg", "image/png", "image/webp"].includes(value.type) ||
      value.size > 10485760
    ) {
      setError("请选择 10MB 以内的 JPG、PNG 或 WebP。");
      return;
    }
    try {
      const bitmap = await createImageBitmap(value);
      const valid =
        bitmap.width >= 128 &&
        bitmap.height >= 128 &&
        bitmap.width * bitmap.height <= 24000000 &&
        Math.max(bitmap.width, bitmap.height) <= 10000;
      bitmap.close();
      if (!valid)
        throw new Error(
          "图片边长至少 128 像素，最多 10000 像素且不超过 2400 万像素。",
        );
      setFile(value);
    } catch (e) {
      setError(e.message || "照片无法读取");
    }
  }
  async function startCamera() {
    try {
      const acquired = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user" },
        audio: false,
      });
      if (!alive.current) {
        acquired.getTracks().forEach((t) => t.stop());
        return;
      }
      stream.current?.getTracks().forEach((t) => t.stop());
      stream.current = acquired;
      setCamera(true);
    } catch {
      setError("摄像头无法访问，请检查权限或上传照片。");
    }
  }
  function closeCamera() {
    stream.current?.getTracks().forEach((t) => t.stop());
    setCamera(false);
  }
  function capture() {
    const canvas = document.createElement("canvas");
    canvas.width = video.current.videoWidth;
    canvas.height = video.current.videoHeight;
    if (!canvas.width) return;
    canvas.getContext("2d").drawImage(video.current, 0, 0);
    canvas.toBlob(
      (blob) => {
        selectFile(new File([blob], "camera.jpg", { type: "image/jpeg" }));
        closeCamera();
      },
      "image/jpeg",
      0.95,
    );
  }
  async function generate() {
    setError("");
    if (template && !templates.data?.some(item => item.id === template))
      return setError("模板尚未加载或已下架，请重新选择风格或刷新模板。");
    if (!session.loggedIn) return navigate("/login");
    if (!file) return setError("请先上传照片。");
    if (!consent) return setError("请先同意上传和处理照片。");
    setBusy(true);
    try {
      const body = new FormData();
      body.append("file", file);
      body.append("consent", "true");
      const uploaded = await request("/photos/upload", {
        method: "POST",
        body,
      });
      const checked = await request("/ai/check", {
        method: "POST",
        body: { photo_id: uploaded.id },
      });
      setQuality(
        checked.passed
          ? "人脸与照片质量检测通过"
          : (checked.issues || []).join("；"),
      );
      if (!checked.passed)
        throw new Error(
          (checked.issues || []).join("；") ||
            "照片未通过质量检测，请重新上传。",
        );
      const task = await request("/tasks", {
        method: "POST",
        body: {
          photo_id: uploaded.id,
          route: category === "idphoto" ? "local" : route,
          template_id: template || null,
          params: {
            category,
            spec: category === "idphoto" ? spec : null,
            background,
            n: count,
            instruction,
          },
        },
      });
      navigate("/tasks/" + task.id);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="page creation-page">
      <header className="page-heading">
        <div>
          <p className="eyebrow">YOUR CREATIVE SPACE</p>
          <h1>让下一张，更像你。</h1>
          <p className="muted">从一张照片开始，探索你的表达。</p>
        </div>
        <Link to="/tasks" className="button secondary">
          创作任务
        </Link>
      </header>
      <div className="creation-layout">
        <section className="panel upload-panel">
          <div className="creation-title">
            <span>01</span>
            <h3>你的原始照片</h3>
          </div>
          {photo ? (
            <div className="source-preview">
              <img src={photo} alt="上传照片预览" />
              <button
                className="button secondary"
                onClick={() => input.current.click()}
              >
                重新上传
              </button>
            </div>
          ) : (
            <button
              className="upload-zone"
              onClick={() => input.current.click()}
            >
              <Upload size={32} />
              <strong>点击上传照片</strong>
              <span>JPG / PNG / WebP · 最大 10MB</span>
            </button>
          )}
          <input
            ref={input}
            type="file"
            hidden
            accept="image/jpeg,image/png,image/webp"
            aria-label="上传照片文件"
            onChange={(e) => selectFile(e.target.files[0])}
          />
          <div className="upload-buttons">
            <button className="button secondary" onClick={startCamera}>
              <Camera size={16} />
              打开摄像头
            </button>
          </div>
          <div className="shoot-guide">
            <h4>拍摄小提示</h4>
            <p>
              面向镜头，露出完整五官。
              <br />
              选择均匀光线，避免逆光。
              <br />
              使用单人清晰照片。
            </p>
          </div>
          {quality && <p className="notice">{quality}</p>}
        </section>
        <section className="configuration">
          <div className="panel">
            <div className="creation-title">
              <span>02</span>
              <h3>找到适合你的风格</h3>
            </div>
            <div className="segmented">
              {categories.map(([code, label]) => (
                <button
                  key={code}
                  className={category === code ? "active" : ""}
                  onClick={() => {
                    setCategory(code);
                    setTemplate(0);
                  }}
                >
                  {label}
                </button>
              ))}
            </div>
            <ErrorNotice error={templates.error} />
            <div className="template-options">
              {(templates.data || [])
                .filter(
                  (t) => category === "general" || t.category === category,
                )
                .map((t) => (
                  <button
                    key={t.id}
                    className={
                      "template-option " + (template === t.id ? "selected" : "")
                    }
                    onClick={() => {
                      setTemplate(t.id);
                      setCategory(t.category);
                    }}
                  >
                    <PrivateImage
                      src={
                        t.image_path ||
                        covers[t.category] ||
                        "/images/hero-reference.png"
                      }
                      alt={t.name}
                    />
                    <span>{t.name}</span>
                    {template === t.id && <Check size={18} />}
                  </button>
                ))}
            </div>
            {category === "idphoto" && (
              <div className="form-grid">
                <label className="field">
                  尺寸规格
                  <select
                    value={spec}
                    onChange={(e) => setSpec(e.target.value)}
                  >
                    <option value="one_inch">一寸 · 25×35mm</option>
                    <option value="two_inch">二寸 · 35×49mm</option>
                    <option value="small_two_inch">小二寸 · 33×48mm</option>
                  </select>
                </label>
                <label className="field">
                  背景颜色
                  <select
                    value={background}
                    onChange={(e) => setBackground(e.target.value)}
                  >
                    <option value="white">白色</option>
                    <option value="blue">蓝色</option>
                    <option value="red">红色</option>
                  </select>
                </label>
              </div>
            )}
            <label className="field">
              创作描述
              <textarea
                maxLength={2000}
                value={instruction}
                onChange={(e) => setInstruction(e.target.value)}
                placeholder="自然的表情、柔和侧光，保留真实五官和年龄特征"
              />
            </label>
            <details>
              <summary className="advanced-toggle">细节设置 · 发型 / 服装 / 姿态</summary>
              <MockNotice>独立参数控件暂未接入；可在创作描述中表达这些要求</MockNotice>
              <div className="form-grid">
                {['发型','服装','姿态'].map(label=><label className="field" key={label}>{label}<select disabled><option>功能未完成，暂时 Mock</option></select></label>)}
              </div>
            </details>
          </div>
          <div className="panel engine-panel">
            <div className="creation-title">
              <span>03</span>
              <h3>把想法，变成作品。</h3>
            </div>
            <div className="form-grid">
              <label className="field">
                处理引擎
                <select
                  disabled={category === "idphoto"}
                  value={category === "idphoto" ? "local" : route}
                  onChange={(e) => setRoute(e.target.value)}
                >
                  {(
                    routes.data?.routes || [
                      { value: "cloud" },
                      { value: "local" },
                    ]
                  ).map((r) => (
                    <option key={r.value} value={r.value}>
                      {r.value === "cloud"
                        ? "千问云端"
                        : category === "idphoto"
                          ? "本地证件照 · 真实处理"
                          : "本地处理"}
                      {r.mock && category !== "idphoto" ? " · Mock" : ""}
                    </option>
                  ))}
                </select>
              </label>
              <label className="field">
                方案数量
                <select
                  value={count}
                  onChange={(e) => setCount(Number(e.target.value))}
                >
                  {[1, 2, 3, 4].map((n) => (
                    <option key={n} value={n}>
                      {n} 个方案
                    </option>
                  ))}
                </select>
              </label>
            </div>
            {category !== "idphoto" &&
              routes.data?.routes.find((r) => r.value === route)?.mock && (
                <MockNotice>当前服务端未配置真实生成服务</MockNotice>
              )}
            <ErrorNotice error={routes.error} />
            <label className="check-line">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
              />
              同意上传并处理本人照片，云端处理时会发送至模型服务。
            </label>
            <ErrorNotice error={error} />
            <button
              className="button primary generate-button"
                disabled={busy || (template > 0 && templates.loading)}
              onClick={generate}
            >
              <Sparkles size={17} />
              {busy ? "检测与创建任务中…" : "生成我的照片"}
              <ArrowRight size={17} />
            </button>
          </div>
        </section>
      </div>
      {camera && (
        <div className="modal-backdrop">
          <section
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-label="拍摄照片"
          >
            <header>
              <h3>拍摄照片</h3>
              <button onClick={closeCamera}>关闭</button>
            </header>
            <video
              ref={video}
              autoPlay
              muted
              playsInline
              style={{ width: "100%" }}
            />
            <button className="button primary" onClick={capture}>
              拍摄并使用
            </button>
          </section>
        </div>
      )}
    </main>
  );
}
export function TaskPage() {
  const { id } = useParams(),
    session = useSession(),
    navigate = useNavigate(),
    remote = useRemote(session.loggedIn ? "/tasks/" + id : null),
    [chosen, setChosen] = useState(0),
    [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  const task = remote.data;
  useEffect(() => {
    if (!task || !["pending", "running"].includes(task.status)) return;
    const timer = setTimeout(remote.reload, 1500);
    return () => clearTimeout(timer);
  }, [task, remote.error]);
  async function save(edit) {
    setBusy(true);
    try {
      const work = await request("/works", {
        method: "POST",
        body: {
          task_id: task.id,
          result_index: chosen,
          title: "AI照相馆 · 方案 " + (chosen + 1),
        },
      });
      navigate(edit ? "/editor/" + work.id : "/works");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function retry() {
    try {
      const next = await request("/tasks/" + id + "/retry", { method: "POST" });
      navigate("/tasks/" + next.id);
    } catch (e) {
      setError(e.message);
    }
  }
  return (
    <main className="page">
      <header className="page-heading">
        <div>
          <p className="eyebrow">PORTRAIT IN PROGRESS</p>
          <h1>
            {task?.status === "done" ? "选一张，更像你的。" : "作品正在准备"}
          </h1>
        </div>
        <Link to="/studio" className="button secondary">
          返回创作
        </Link>
      </header>
      <ErrorNotice error={remote.error || error} />
      {remote.error && (
        <button className="button secondary" onClick={remote.reload}>
          重新读取任务
        </button>
      )}
      {!session.loggedIn ? (
        <Link to="/login">请先登录</Link>
      ) : task ? (
        <>
          {task.mock && <MockNotice>本任务返回的是模拟生成结果</MockNotice>}
          {task.status === "done" ? (
            <>
              <div className="result-grid">
                {task.results.map((src, index) => (
                  <button
                    key={src}
                    className={
                      "result-card " + (chosen === index ? "selected" : "")
                    }
                    onClick={() => setChosen(index)}
                  >
                    <PrivateImage src={src} alt={"方案 " + (index + 1)} />
                    <div>
                      <span>方案 0{index + 1}</span>
                      {chosen === index && <Check size={16} />}
                    </div>
                  </button>
                ))}
              </div>
              <div className="result-actions">
                <button
                  className="button secondary"
                  disabled={busy}
                  onClick={() => save(false)}
                >
                  保存到作品
                </button>
                <button
                  className="button primary"
                  disabled={busy}
                  onClick={() => save(true)}
                >
                  继续编辑
                  <ArrowRight size={17} />
                </button>
              </div>
            </>
          ) : (
            <div className="processing panel">
              <Sparkles size={40} />
              <h2>
                {task.status === "failed" ? "处理失败" : "正在整理你的照片"}
              </h2>
              <div className="progress-track">
                <span style={{ width: task.progress + "%" }} />
              </div>
              <p>{task.progress}%</p>
              {task.status !== 'failed' && <><MockNotice>任务取消接口尚未实现</MockNotice><button className="button secondary" disabled>取消任务 · Mock</button></>}
              <ErrorNotice error={task.error} />
              {task.status === "failed" && (
                <button className="button primary" onClick={retry}>
                  重试任务
                </button>
              )}
            </div>
          )}
        </>
      ) : (
        <p className="notice">正在读取任务…</p>
      )}
    </main>
  );
}
export function TaskListPage() {
  const session = useSession(),
    remote = useRemote(session.loggedIn ? "/tasks" : null);
  return (
    <main className="page">
      <header className="page-heading">
        <div>
          <h1>我的创作任务</h1>
          <p className="muted">查看处理状态与生成方案。</p>
        </div>
        <Link className="button primary" to="/studio">
          新建创作
        </Link>
      </header>
      <ErrorNotice error={remote.error} />
      {!session.loggedIn ? (
        <Link to="/login">请先登录</Link>
      ) : (
        <div className="task-list">
          {(remote.data || []).map((t) => (
            <Link key={t.id} className="panel task" to={"/tasks/" + t.id}>
              <Sparkles />
              <div>
                <h3>创作 #{t.id}</h3>
                <p className="muted">
                  {t.params?.category} ·{" "}
                  {t.mock ? "功能未完成，暂时 Mock" : "真实处理"}
                </p>
              </div>
              <span className="badge">
                {
                  {
                    done: "已完成",
                    failed: "失败",
                    pending: "排队中",
                    running: "处理中",
                  }[t.status]
                }{" "}
                · {t.progress}%
              </span>
            </Link>
          ))}
          {remote.data?.length === 0 && (
            <div className="empty-state">还没有创作任务。</div>
          )}
        </div>
      )}
    </main>
  );
}

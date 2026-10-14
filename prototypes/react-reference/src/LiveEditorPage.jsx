import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  Undo2,
  Redo2,
  Download,
  Save,
  ZoomIn,
  ZoomOut,
  Share2,
} from "lucide-react";
import {
  request,
  useRemote,
  useSession,
  PrivateImage,
  saveDownload,
  ErrorNotice,
} from "./LiveApi";
import { createHistory } from "../lib/editHistory";
import "./editor.css";
const defaults = {
  brightness: 1,
  contrast: 1,
  beauty: 0,
  background: "original",
  crop_left: 0,
  crop_top: 0,
  crop_right: 0,
  crop_bottom: 0,
};
export default function EditorPage() {
  const { id } = useParams(),
    navigate = useNavigate(),
    session = useSession(),
    remote = useRemote(session.loggedIn ? "/works/" + id : null),
    work = remote.data,
    [params, setParams] = useState(defaults),
    [preview, setPreview] = useState(""),
    [beforePreview, setBeforePreview] = useState(""),
    [compare, setCompare] = useState(false),
    [split, setSplit] = useState(50),
    [zoom, setZoom] = useState(100),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [rendering, setRendering] = useState(false),
    [dirty, setDirty] = useState(false);
  const history = useRef(createHistory(defaults));
  useEffect(() => {
    if (work) {
      const initial = { ...defaults, ...work.edit_params };
      history.current = createHistory(initial);
      setParams(initial);
      setDirty(false);
    }
  }, [work]);
  useEffect(() => {
    if (!work) return;
    const controller = new AbortController();
    let object = "",
      beforeObject = "";
    setPreview("");
    setBeforePreview("");
    setRendering(true);
    const timer = setTimeout(async () => {
      setRendering(true);
      try {
        const crop = Object.fromEntries(
          Object.entries(params).filter(([key]) => key.startsWith("crop_")),
        );
        const [blob, before] = await Promise.all([
          request("/works/" + id + "/preview", {
            method: "POST",
            body: params,
            signal: controller.signal,
            blob: true,
          }),
          request("/works/" + id + "/preview", {
            method: "POST",
            body: { ...defaults, ...crop },
            signal: controller.signal,
            blob: true,
          }),
        ]);
        if (controller.signal.aborted) return;
        object = URL.createObjectURL(blob);
        beforeObject = URL.createObjectURL(before);
        setPreview(object);
        setBeforePreview(beforeObject);
        setError("");
      } catch (e) {
        if (e.name !== "AbortError") setError(e.message);
      } finally {
        if (!controller.signal.aborted) setRendering(false);
      }
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
      if (object) URL.revokeObjectURL(object);
      if (beforeObject) URL.revokeObjectURL(beforeObject);
    };
  }, [work, id, params]);
  function commit(next) {
    history.current.apply(next);
    setParams(next);
    setDirty(true);
  }
  function move(direction) {
    setParams(history.current[direction]());
    setDirty(true);
  }
  async function save() {
    setBusy(true);
    setError("");
    try {
      const next = await request("/works/" + id + "/edit", {
        method: "POST",
        body: params,
      });
      navigate("/editor/" + next.id);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function order() {
    setBusy(true);
    try {
      const created = await request("/orders", {
        method: "POST",
        body: { work_id: Number(id), amount: 0 },
      });
      navigate("/orders/" + created.id);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  const downloads=useRef(new Set());
  useEffect(()=>()=>downloads.current.forEach(c=>c.abort()),[]);
  async function download(variant, share = false) {
    const controller=new AbortController(),signal=controller.signal;downloads.current.add(controller);
    setError("");
    try {
      await saveDownload(id, variant, share, signal);
    } catch (e) {
      if(!signal.aborted)setError(e.message);
    }finally{downloads.current.delete(controller)}
  }
  return (
    <main className="page editor-page">
      <header className="page-heading">
        <div>
          <p className="eyebrow">REFINE YOUR PORTRAIT</p>
          <h1>细节，更合心意。</h1>
          <p className="muted">
            {work?.title || "照片编辑"} · 保存生成独立版本
          </p>
        </div>
        <div className="row-actions">
          <Link to="/works" className="button secondary">
            返回作品
          </Link>
          {work && (
            <button
              className="button primary"
              disabled={busy || rendering || !preview}
              onClick={save}
            >
              <Save size={16} />
              {busy ? "保存中…" : "保存新版本"}
            </button>
          )}
        </div>
      </header>
      <ErrorNotice error={remote.error || error} />
      {!session.loggedIn ? (
        <Link to="/login">请先登录</Link>
      ) : work ? (
        <div className="editor-layout">
          <section className="canvas-panel panel">
            <div className="canvas-tools">
              <button
                className="icon-button"
                aria-label="撤销"
                disabled={!history.current.canUndo}
                onClick={() => move("undo")}
              >
                <Undo2 size={17} />
              </button>
              <button
                className="icon-button"
                aria-label="重做"
                disabled={!history.current.canRedo}
                onClick={() => move("redo")}
              >
                <Redo2 size={17} />
              </button>
              <button
                className="link-button"
                onClick={() => commit({ ...defaults })}
              >
                恢复原始参数
              </button>
              <div className="zoom-controls">
                <button
                  className="icon-button"
                  aria-label="缩小"
                  onClick={() => setZoom(Math.max(50, zoom - 10))}
                >
                  <ZoomOut size={16} />
                </button>
                {zoom}%
                <button
                  className="icon-button"
                  aria-label="放大"
                  onClick={() => setZoom(Math.min(200, zoom + 10))}
                >
                  <ZoomIn size={16} />
                </button>
              </div>
            </div>
            <div className="canvas-stage">
              <div
                className="canvas-holder live-canvas"
                style={{ transform: `scale(${zoom / 100})` }}
              >
                {preview ? (
                  <img src={preview} alt="编辑结果预览" />
                ) : (
                  <PrivateImage src={work.image_path} alt="正在生成预览" />
                )}
                {compare && (
                  <>
                    <div
                      className="original-overlay"
                      style={{
                        width: "100%",
                        clipPath: `inset(0 ${100 - split}% 0 0)`,
                      }}
                    >
                      {beforePreview && (
                        <img src={beforePreview} alt="相同裁剪的原始照片对比" />
                      )}
                    </div>
                    <div
                      className="compare-divider"
                      style={{ left: split + "%" }}
                    />
                  </>
                )}
              </div>
            </div>
            <div className="compare-controls">
              <label className="check-line">
                <input
                  type="checkbox"
                  checked={compare}
                  onChange={(e) => setCompare(e.target.checked)}
                />
                左右对比
              </label>
              {compare && (
                <input
                  type="range"
                  aria-label="前后对比分界位置"
                  min="0"
                  max="100"
                  value={split}
                  onChange={(e) => setSplit(Number(e.target.value))}
                />
              )}
              <span className="image-meta" role="status">
                {rendering
                  ? "预览更新中…"
                  : dirty
                    ? "修改尚未保存"
                    : "已保存版本"}
              </span>
            </div>
          </section>
          <aside className="panel controls">
            <h3>掌握每一处细节。</h3>
            {[
              ["brightness", "亮度", 0.5, 1.5, 0.01],
              ["contrast", "对比度", 0.5, 1.5, 0.01],
              ["beauty", "美颜", 0, 1, 0.01],
              ["crop_left", "左侧裁剪", 0, 0.45, 0.01],
              ["crop_top", "顶部裁剪", 0, 0.45, 0.01],
              ["crop_right", "右侧裁剪", 0, 0.45, 0.01],
              ["crop_bottom", "底部裁剪", 0, 0.45, 0.01],
            ].map(([key, title, min, max, step]) => (
              <label key={key} className="field">
                <span>
                  {title}
                  <b>{Math.round(params[key] * 100)}%</b>
                </span>
                <input
                  aria-label={title}
                  type="range"
                  min={min}
                  max={max}
                  step={step}
                  value={params[key]}
                  onChange={(e) =>
                    commit({ ...params, [key]: Number(e.target.value) })
                  }
                />
              </label>
            ))}
            <label className="field">
              背景替换
              <select
                value={params.background}
                onChange={(e) =>
                  commit({ ...params, background: e.target.value })
                }
              >
                <option value="original">原始背景</option>
                <option value="white">白色</option>
                <option value="blue">蓝色</option>
                <option value="red">红色</option>
              </select>
            </label>
            <p className="notice">
              预览和保存均由服务端处理。下载当前已保存版本；修改后请先保存。
            </p>
            <div className="divider" />
            <button
              className="button primary"
              disabled={dirty || busy}
              onClick={() => download("hd")}
            >
              <Download size={16} />
              下载高清作品
            </button>
            {work.category === "idphoto" && (
              <button
                className="button secondary"
                disabled={dirty || busy}
                onClick={() => download("sheet")}
              >
                下载 6 寸证件照排版
              </button>
            )}
            <button
              className="button secondary"
              disabled={dirty || busy}
              onClick={() => download("share", true)}
            >
              <Share2 size={16} />
              分享 / 下载分享图
            </button>
            <button
              className="link-button"
              disabled={busy || dirty}
              onClick={order}
            >
              创建数字作品订单 →
            </button>
          </aside>
        </div>
      ) : (
        <p className="notice">正在读取作品…</p>
      )}
    </main>
  );
}

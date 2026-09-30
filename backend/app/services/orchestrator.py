"""F39 生成路线选择与任务状态机（成员A 的核心模块）。

状态流转：pending → running → done / failed
进度约定：10 提交 → 40 路由到引擎 → 100 完成；失败时 error 落库。
用 FastAPI BackgroundTasks 执行（骨架够用），并发需求出现后可整体换 Celery。
"""
from pathlib import Path

from ..core.config import settings
from ..core.database import SessionLocal
from ..models import Photo, Task, Template
from ..providers import get_provider


def build_instruction(task: Task, photo: Photo, template: Template | None) -> str:
    """把模板/参数拼成引擎指令。成员A 可继续细化（F08 构图、F17 证件照规格等）。"""
    params = task.params or {}
    if params.get("instruction"):
        return str(params["instruction"])
    if template is not None and template.prompt_hint:
        return template.prompt_hint
    return "优化这张照片：保持人物身份特征不变，改善构图与画质"


def run_task(task_id: int) -> None:
    """后台执行：由 API 层用 BackgroundTasks 调度，自带独立会话。"""
    db: SessionLocal = SessionLocal()
    try:
        task = db.get(Task, task_id)
        if task is None or task.status != "pending":
            return
        task.status, task.progress = "running", 10
        db.commit()

        photo = db.get(Photo, task.photo_id)
        template = db.get(Template, task.template_id) if task.template_id else None
        local_path = settings_path(photo.path)
        instruction = build_instruction(task, photo, template)

        provider = get_provider(task.route)
        task.progress = 40
        db.commit()

        results = provider.edit_image(local_path, instruction, params=task.params or {})
        task.results = [to_web_path(p) for p in results]
        task.status, task.progress = "done", 100
        db.commit()
    except Exception as exc:  # noqa: BLE001 —— 骨架阶段把错误完整落库便于排查
        failed = db.get(Task, task_id)
        if failed is not None:
            failed.status = "failed"
            failed.error = f"{type(exc).__name__}: {exc}"
            db.commit()
    finally:
        db.close()


def settings_path(web_path: str) -> str:
    """/files/uploads/xxx -> 本地路径（供引擎读取）。"""
    name = Path(web_path).name
    if web_path.startswith("/files/outputs"):
        return str(settings.OUTPUT_DIR / name)
    return str(settings.UPLOAD_DIR / name)


def to_web_path(local_path: str) -> str:
    return f"/files/outputs/{Path(local_path).name}"

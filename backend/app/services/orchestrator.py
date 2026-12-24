"""学生1：持久化双引擎任务状态、进度和失败信息。"""

from pathlib import Path

from ..core.config import settings
from ..core.database import SessionLocal
from ..models import Photo, Task, Template
from ..providers import get_provider
from ..providers.cloud_client import CloudImageError, CloudResultUnknownError, CloudTaskPendingError
from .studio_generation import generate


def build_instruction(task: Task, photo: Photo, template: Template | None) -> str:
    params = task.params or {}
    pieces = [template.prompt_hint] if template and template.prompt_hint else []
    if params.get("instruction"):
        pieces.append(params["instruction"])
    return "；".join(pieces) or "保持人物身份特征不变，改善构图与画质"


def _is_cancelled(db, task_id: int) -> bool:
    db.expire_all()
    return db.query(Task.status).filter(Task.id == task_id).scalar() == "cancelled"


def run_task(task_id: int) -> None:
    db = SessionLocal()
    try:
        # 原子认领，避免同一任务重复执行或覆盖已取消的任务。
        claimed = (
            db.query(Task)
            .filter(Task.id == task_id, Task.status == "pending")
            .update({"status": "running", "progress": 10}, synchronize_session=False)
        )
        db.commit()
        if not claimed:
            return
        task = db.get(Task, task_id)
        photo = db.get(Photo, task.photo_id)
        if photo is None or photo.user_id != task.user_id:
            raise ValueError("原始照片已删除或不可用，请重新上传")
        template = db.get(Template, task.template_id) if task.template_id else None
        if task.template_id and (template is None or not template.active):
            raise ValueError("模板已下架，请返回工作台重新选择")
        if task.route == "cloud" and not photo.consent:
            raise ValueError("照片未获得上云授权")
        if _is_cancelled(db, task_id):
            return
        provider = get_provider(task.route)
        if task.route == 'cloud' and hasattr(provider, 'client'):
            provider.client.resume_job = (task.params or {}).get('_cloud_job')
            def record_job(job):
                if _is_cancelled(db, task_id):
                    return
                task.params = {**(task.params or {}), '_cloud_job': job}
                db.commit()
            provider.client.on_accepted = record_job
        task.mock = False if (task.params or {}).get('category') == 'idphoto' else bool(provider.mock_mode)
        task.progress = 40
        db.commit()
        results, task.mock = generate(
            settings_path(photo.path),
            build_instruction(task, photo, template),
            params={**(task.params or {}), "consent": photo.consent},
            provider=provider,
            template=template,
        )
        if _is_cancelled(db, task_id):
            return
        if not results:
            raise ValueError("生成引擎未返回图片，请重试或选择其他路线")
        task.progress = 90
        db.commit()
        if _is_cancelled(db, task_id):
            return
        task.results = [to_web_path(path) for path in results]
        task.status, task.progress, task.error = "done", 100, None
        db.commit()
    except Exception as exc:
        db.rollback()
        failed = db.get(Task, task_id)
        if failed is not None and failed.status != "cancelled":
            failed.status = "failed"
            failed.error = (
                "此路线的真实生成引擎尚未接入，请联系对应成员完成引擎接入"
                if isinstance(exc, NotImplementedError)
                else "生成失败，请重试；如持续失败，请联系维护人员检查引擎和图片文件"
            )
            if isinstance(exc, CloudResultUnknownError):
                failed.error = '云端连接异常，任务结果未知；请先检查云端记录，确认后再重试'
            if isinstance(exc, (CloudTaskPendingError, CloudImageError)):
                failed.error = str(exc)
            # 服务器记录详情；避免把带密钥的 SDK 异常返回给客户端。
            import logging

            logging.getLogger(__name__).exception("任务 %s 执行失败", task_id)
            db.commit()
    finally:
        db.close()


def settings_path(web_path: str) -> str:
    for prefix, directory in (
        ("/files/uploads/", settings.UPLOAD_DIR),
        ("/files/outputs/", settings.OUTPUT_DIR),
    ):
        if web_path.startswith(prefix):
            name = web_path.removeprefix(prefix)
            if not name or Path(name).name != name:
                break
            path = directory / name
            if path.is_file() and path.resolve().parent == directory.resolve():
                return str(path)
    raise ValueError("图片文件不存在或路径无效")


def to_web_path(local_path: str) -> str:
    path = Path(local_path).resolve()
    if (
        path.parent != settings.OUTPUT_DIR.resolve()
        or not path.is_file()
        or not path.stat().st_size
    ):
        raise ValueError("生成引擎返回的图片文件无效")
    return f"/files/outputs/{path.name}"

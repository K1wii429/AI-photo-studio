"""F26 作品保存与相册（F25 多方案保存、F27 下载分享由前端直连图片地址实现）。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..core.deps import get_current_user, get_db
from ..models import Task, User, Work
from ..schemas import WorkCreateIn, WorkOut

router = APIRouter(prefix="/api/works", tags=["works"])


@router.post("", response_model=WorkOut)
def create_work(
    body: WorkCreateIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """把任务结果保存为作品（F26）。取该任务的第一个结果图，多方案可多次保存。"""
    task = db.get(Task, body.task_id)
    if task is None or task.user_id != user.id:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status != "done" or not task.results:
        raise HTTPException(status_code=400, detail="任务尚未完成，无法保存作品")
    work = Work(user_id=user.id, task_id=task.id, title=body.title, image_path=task.results[0])
    db.add(work)
    db.commit()
    db.refresh(work)
    return work


@router.get("", response_model=list[WorkOut])
def my_works(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """F26 相册列表（按时间倒序）。"""
    return db.query(Work).filter(Work.user_id == user.id).order_by(Work.id.desc()).all()


@router.delete("/{work_id}")
def delete_work(
    work_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F26 删除作品。TODO(成员D)：按数据保存策略同步清理原始文件。"""
    work = db.get(Work, work_id)
    if work is None or work.user_id != user.id:
        raise HTTPException(status_code=404, detail="作品不存在")
    db.delete(work)
    db.commit()
    return {"deleted": work_id}

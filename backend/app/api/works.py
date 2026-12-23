"""成员 C：选中方案保存、作品版本、高清/排版/分享下载。"""

import io
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from PIL import Image
from sqlalchemy.orm import Session

from ..core.deps import get_current_user, get_db
from ..models import Order, Photo, Task, Template, User, Work
from ..schemas import EditParams, LocalWorkCreateIn, WorkCreateIn, WorkOut, WorkUpdateIn
from ..services.orchestrator import settings_path, to_web_path
from ..services.studio_editing import render_edit
from ..services.studio_images import print_sheet, save_output, share_image

router = APIRouter(prefix='/api/works', tags=['works'])


def own_work(db, user, work_id):
    work = db.get(Work, work_id)
    if work is None or work.user_id != user.id:
        raise HTTPException(404, '作品不存在')
    return work


@router.post('/local', response_model=WorkOut)
def create_local_work(body: LocalWorkCreateIn, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    photo = db.get(Photo, body.processed_id)
    if photo is None or photo.user_id != user.id:
        raise HTTPException(404, '处理结果不存在')
    if photo.status.endswith('_mock'):
        raise HTTPException(400, '模拟结果仅供预览，真实处理完成后才能保存作品')
    if photo.status not in ('matting', 'beautify', 'background', 'retouch', 'pose', 'style', 'heal'):
        raise HTTPException(400, '请先处理照片再保存作品')
    settings_path(photo.path)
    work = Work(user_id=user.id, title=body.title.strip() or '未命名作品',
                image_path=photo.path, source_path=photo.path,
                category='background' if photo.status == 'background' else 'general',
                edit_params={})
    db.add(work)
    db.commit()
    db.refresh(work)
    return work


@router.post('', response_model=WorkOut)
def create_work(body: WorkCreateIn, user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    task = db.get(Task, body.task_id)
    if task is None or task.user_id != user.id:
        raise HTTPException(404, '任务不存在')
    if task.status != 'done' or not task.results:
        raise HTTPException(400, '任务尚未完成，无法保存作品')
    if body.result_index >= len(task.results):
        raise HTTPException(400, '所选方案不存在')
    image_path = task.results[body.result_index]
    settings_path(image_path)
    template = db.get(Template, task.template_id) if task.template_id else None
    category = (task.params or {}).get('category') or (template.category if template else 'general')
    work = Work(user_id=user.id, task_id=task.id, title=body.title.strip() or '未命名作品',
                image_path=image_path, source_path=image_path, result_index=body.result_index,
                category=category)
    db.add(work)
    db.commit()
    db.refresh(work)
    return work


@router.get('', response_model=list[WorkOut])
def my_works(category: str | None = None, user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    query = db.query(Work).filter(Work.user_id == user.id)
    if category:
        query = query.filter(Work.category == category)
    return query.order_by(Work.id.desc()).all()


@router.get('/{work_id}', response_model=WorkOut)
def detail(work_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return own_work(db, user, work_id)


@router.put('/{work_id}', response_model=WorkOut)
def update(work_id: int, body: WorkUpdateIn, user: User = Depends(get_current_user),
           db: Session = Depends(get_db)):
    work = own_work(db, user, work_id)
    work.title, work.category = body.title.strip() or '未命名作品', body.category
    db.commit()
    db.refresh(work)
    return work


@router.post('/{work_id}/edit', response_model=WorkOut)
def edit(work_id: int, body: EditParams, user: User = Depends(get_current_user),
         db: Session = Depends(get_db)):
    work = own_work(db, user, work_id)
    source = work.source_path or work.image_path
    try:
        path = save_output(render_edit(settings_path(source), body.model_dump()), 'edited')
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    version = Work(user_id=user.id, task_id=work.task_id, title=work.title + ' · 编辑',
                   image_path=to_web_path(path), source_path=source, source_work_id=work.id,
                   category=work.category, result_index=work.result_index,
                   edit_params=body.model_dump())
    try:
        db.add(version)
        db.commit()
        db.refresh(version)
    except Exception:
        from pathlib import Path
        Path(path).unlink(missing_ok=True)
        raise
    return version


@router.get('/{work_id}/download')
def download(work_id: int, variant: Literal['hd', 'share', 'sheet'] = 'hd',
             user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    work = own_work(db, user, work_id)
    path = settings_path(work.image_path)
    if variant == 'hd':
        return FileResponse(path, filename=f'AI-photo-{work.id}-HD' + __import__('pathlib').Path(path).suffix,
                            headers={'Cache-Control': 'private, no-store'})
    with Image.open(path) as image:
        std_sizes = ((295, 413), (413, 579), (390, 567))
        size_ok = any(
            abs(image.width - sw) <= 2 and abs(image.height - sh) <= 2
            for sw, sh in std_sizes
        )
        if variant == 'sheet' and (work.category != 'idphoto' or not size_ok):
            raise HTTPException(400, '打印排版仅支持标准证件照作品')
        rendered = share_image(image) if variant == 'share' else print_sheet(image)
        stream = io.BytesIO()
        rendered.save(stream, 'JPEG', quality=95, dpi=(300, 300))
    return Response(stream.getvalue(), media_type='image/jpeg', headers={
        'Content-Disposition': f'attachment; filename="AI-photo-{work.id}-{variant}.jpg"',
        'Cache-Control': 'private, no-store',
    })


@router.post('/{work_id}/preview')
def preview(work_id: int, body: EditParams, user: User = Depends(get_current_user),
            db: Session = Depends(get_db)):
    work = own_work(db, user, work_id)
    try:
        rendered = render_edit(settings_path(work.source_path or work.image_path), body.model_dump())
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    rendered.thumbnail((900, 900), Image.Resampling.LANCZOS)
    stream = io.BytesIO()
    transparent = 'A' in rendered.getbands()
    rendered.save(stream, 'PNG' if transparent else 'JPEG', quality=90)
    return Response(stream.getvalue(), media_type='image/png' if transparent else 'image/jpeg',
                    headers={'Cache-Control': 'private, no-store'})


@router.delete('/{work_id}')
def delete_work(work_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    work = own_work(db, user, work_id)
    if db.query(Order).filter(Order.work_id == work_id).first():
        raise HTTPException(409, '作品关联订单，请先通过订单/售后流程处理')
    path = work.image_path
    # 保留派生作品及其他任务仍引用的文件；删除父记录不破坏版本来源图片。
    db.query(Work).filter(Work.source_work_id == work_id).update({'source_work_id': None})
    db.delete(work)
    db.commit()
    work_refs = db.query(Work).filter((Work.image_path == path) | (Work.source_path == path)).first()
    task_refs = any(path in (task.results or []) for task in db.query(Task).all())
    photo_refs = db.query(Photo).filter(Photo.path == path).first()
    if not work_refs and not task_refs and not photo_refs:
        try:
            from pathlib import Path
            Path(settings_path(path)).unlink(missing_ok=True)
        except ValueError:
            pass
    return {'deleted': work_id}

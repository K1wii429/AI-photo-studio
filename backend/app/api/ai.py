"""学生1质检和任务入口；保留学生2的抠图接口。"""

import io
import tempfile
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.deps import get_current_user, get_db
from ..models import Photo, Task, Template, User
from ..providers import get_provider
from ..schemas import (
    BeautifyIn,
    BeautifyOut,
    BlemishHealIn,
    BlemishHealOut,
    LocalPreviewIn,
    MattingIn,
    MattingOut,
    OutfitReplaceIn,
    PhotoCheckIn,
    PoseOptimizeIn,
    PoseOptimizeOut,
    QualityOut,
    ReplaceBackgroundIn,
    ReplaceBackgroundOut,
    RetouchFeaturesIn,
    RetouchFeaturesOut,
    StyleTransferIn,
    StyleTransferOut,
    TaskCreateIn,
    TaskOut,
)
from ..services import imaging, portrait_enhance
from ..services.orchestrator import run_task, settings_path
from ..services.photo_tools import MAX_SIZE, decode_image
from .photos import inspect_photo, own_photo

router = APIRouter(prefix="/api/ai", tags=["ai"])
tasks_router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.post("/check", response_model=QualityOut)
def check_quality(
    body: PhotoCheckIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return inspect_photo(db, own_photo(db, user, body.photo_id), mode=body.mode)


@router.post("/matting", response_model=MattingOut)
def matting(
    body: MattingIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    photo = own_photo(db, user, body.photo_id)
    if body.hair_refine:
        web_path, is_mock = imaging.run_matting(settings_path(photo.path), hair_refine=True)
    else:
        web_path, is_mock = imaging.run_matting(settings_path(photo.path))
    derived = register_processed(db, user, photo, web_path, 'matting', is_mock)
    return MattingOut(image_path=web_path, mock=is_mock, processed_id=derived.id)


def register_processed(db, user, photo, web_path, status, is_mock=False):
    """Track every local output in the existing private resource ownership table."""
    derived = Photo(user_id=user.id, filename=photo.filename, path=web_path,
                    consent=photo.consent, status=status + ('_mock' if is_mock else ''),
                    width=photo.width, height=photo.height)
    db.add(derived)
    db.commit()
    db.refresh(derived)
    return derived


@router.post('/beautify', response_model=BeautifyOut)
def beautify(body: BeautifyIn, user: User = Depends(get_current_user),
             db: Session = Depends(get_db)):
    photo = own_photo(db, user, body.photo_id)
    web_path = imaging.beautify(settings_path(photo.path), smooth=body.smooth,
                               brightness=body.brightness, contrast=body.contrast,
                               whiten=body.whiten, highlights=body.highlights,
                               shadows=body.shadows, warmth=body.warmth,
                               saturation=body.saturation, sharpness=body.sharpness)
    derived = register_processed(db, user, photo, web_path, 'beautify')
    return BeautifyOut(image_path=web_path, processed_id=derived.id)


@router.post('/replace-background', response_model=ReplaceBackgroundOut)
def replace_background(body: ReplaceBackgroundIn, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    photo = own_photo(db, user, body.photo_id)
    background_image = None
    if body.template_id:
        template = db.get(Template, body.template_id)
        if not template or not template.active or (
            template.category != 'background' and not getattr(template, 'is_background', False)
        ):
            raise HTTPException(400, '请选择已上架的背景模板')
        prefix = '/files/templates/'
        name = (template.image_path or '').removeprefix(prefix)
        path = settings.TEMPLATE_DIR / name
        if (not (template.image_path or '').startswith(prefix) or not name
                or '/' in name or '\\' in name or Path(name).name != name
                or path.resolve().parent != settings.TEMPLATE_DIR.resolve() or not path.is_file()):
            raise HTTPException(400, '背景素材不存在或路径无效')
        background_image = str(path)
    bg_kwargs = {
        'color': body.color,
        'background_image': background_image,
        'tone_match': body.tone_match,
        'shadow': body.shadow,
    }
    if body.hair_refine:
        bg_kwargs['hair_refine'] = True
    web_path, is_mock = imaging.replace_background(settings_path(photo.path), **bg_kwargs)
    derived = register_processed(db, user, photo, web_path, 'background', is_mock)
    return ReplaceBackgroundOut(image_path=web_path, mock=is_mock, processed_id=derived.id)


@router.post('/replace-background-custom', response_model=ReplaceBackgroundOut)
async def replace_background_custom(
    photo_id: int = Form(..., gt=0),
    background_file: UploadFile = File(...),
    tone_match: float = Form(0.7),
    shadow: bool = Form(True),
    hair_refine: bool = Form(True),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F10 自定义背景上传替换：校验用户背景图并与抠图前景合成。"""
    photo = own_photo(db, user, photo_id)
    if not 0.0 <= tone_match <= 1.0:
        raise HTTPException(400, '色调协调强度须在 0 到 1 之间')
    data = await background_file.read(MAX_SIZE + 1)
    await background_file.close()
    if len(data) > MAX_SIZE:
        raise HTTPException(413, '背景图片不能超过 10MB')
    bg_img = decode_image(data)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as tmp:
            tmp_path = Path(tmp.name)
        bg_img.save(tmp_path, format='JPEG', quality=95)
        web_path, is_mock = imaging.replace_background(
            settings_path(photo.path),
            background_image=str(tmp_path),
            tone_match=tone_match,
            shadow=shadow,
            hair_refine=hair_refine,
        )
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    derived = register_processed(db, user, photo, web_path, 'background', is_mock)
    return ReplaceBackgroundOut(image_path=web_path, mock=is_mock, processed_id=derived.id)


@router.post('/retouch-features', response_model=RetouchFeaturesOut)
def retouch_features(
    body: RetouchFeaturesIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F12 五官精修：基于 MediaPipe 478 点的大眼/瘦脸/鼻翼/亮眼/唇色局部微调。"""
    photo = own_photo(db, user, body.photo_id)
    try:
        web_path, applied = portrait_enhance.retouch_features(
            settings_path(photo.path),
            eye_enlarge=body.eye_enlarge,
            face_slim=body.face_slim,
            eye_brighten=body.eye_brighten,
            lip_enhance=body.lip_enhance,
            nose_refine=body.nose_refine,
        )
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    derived = register_processed(db, user, photo, web_path, 'retouch')
    return RetouchFeaturesOut(image_path=web_path, processed_id=derived.id, applied=applied)


@router.post('/pose-optimize', response_model=PoseOptimizeOut)
def pose_optimize(
    body: PoseOptimizeIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F16 姿态智能优化：自动测量头部倾角并水平扶正、居中对齐构图。"""
    photo = own_photo(db, user, body.photo_id)
    try:
        web_path, roll_before, applied_angle = portrait_enhance.optimize_pose(
            settings_path(photo.path),
            auto_level=body.auto_level,
            center_face=body.center_face,
            angle_override=body.angle_override,
        )
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    derived = register_processed(db, user, photo, web_path, 'pose')
    return PoseOptimizeOut(
        image_path=web_path,
        processed_id=derived.id,
        roll_before=roll_before,
        applied_angle=applied_angle,
    )


@router.get('/styles')
def list_style_presets():
    """F21 返回全部本地保身份艺术风格预设。"""
    return [{'key': k, **v} for k, v in portrait_enhance.STYLE_PRESETS.items()]


@router.post('/style-transfer', response_model=StyleTransferOut)
def style_transfer(
    body: StyleTransferIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F21 本地即时风格迁移：保持人物五官特征，转换指定视觉风格。"""
    photo = own_photo(db, user, body.photo_id)
    try:
        web_path = portrait_enhance.apply_style_transfer(
            settings_path(photo.path), style=body.style, intensity=body.intensity
        )
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    derived = register_processed(db, user, photo, web_path, 'style')
    return StyleTransferOut(
        image_path=web_path, processed_id=derived.id, style=body.style, intensity=body.intensity
    )


@router.get('/outfits')
def list_outfit_presets():
    """F15 返回全部 AI 服装替换预设清单。"""
    return [
        {'key': k, 'name': v['name'], 'category': v['category']}
        for k, v in portrait_enhance.OUTFIT_PRESETS.items()
    ]


@router.post('/outfit-replace', response_model=TaskOut)
def outfit_replace(
    body: OutfitReplaceIn,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """F15 AI 服装替换专用入口：自动匹配预设指令与模板并提交异步任务。"""
    preset = portrait_enhance.OUTFIT_PRESETS[body.outfit_preset]
    instruction = preset['instruction']
    if body.custom_note.strip():
        instruction = instruction + '；' + body.custom_note.strip()
    template = (
        db.query(Template)
        .filter(
            Template.active.is_(True),
            Template.image_path == f"/files/templates/{preset['template_file']}",
        )
        .first()
    )
    return create_task(
        TaskCreateIn(
            photo_id=body.photo_id,
            route=body.route,
            template_id=template.id if template else None,
            params={
                'category': preset['category'],
                'instruction': instruction,
                'n': body.n,
            },
        ),
        background,
        user,
        db,
    )


@router.post('/blemish-heal', response_model=BlemishHealOut)
def blemish_heal(
    body: BlemishHealIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """F44 局部修瑕：基于点选坐标与半径精准修复小范围瑕疵，不改变人物五官身份。"""
    photo = own_photo(db, user, body.photo_id)
    try:
        web_path = portrait_enhance.blemish_heal(
            settings_path(photo.path),
            [spot.model_dump() for spot in body.spots],
        )
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    derived = register_processed(db, user, photo, web_path, 'heal')
    return BlemishHealOut(
        image_path=web_path, processed_id=derived.id, spot_count=len(body.spots)
    )


def _encode_preview_response(image, meta: dict) -> Response:
    stream = io.BytesIO()
    transparent = 'A' in image.getbands()
    image.save(stream, 'PNG' if transparent else 'JPEG', quality=88)
    headers = {
        'Cache-Control': 'private, no-store',
        'X-Preview-Mock': 'true' if meta.get('mock') else 'false',
    }
    if 'roll_before' in meta:
        headers['X-Roll-Before'] = str(meta['roll_before'])
    if 'applied_angle' in meta:
        headers['X-Applied-Angle'] = str(meta['applied_angle'])
    return Response(
        stream.getvalue(),
        media_type='image/png' if transparent else 'image/jpeg',
        headers=headers,
    )


@router.post('/preview-local')
def preview_local(
    body: LocalPreviewIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """实时滑块预览：按最长边 960px 在内存中快速渲染 7 种本地处理，不写盘、不产生数据库垃圾。"""
    photo = own_photo(db, user, body.photo_id)
    background_image = None
    if body.mode == 'background' and body.params.get('template_id'):
        template = db.get(Template, int(body.params['template_id']))
        if not template or not template.active or (
            template.category != 'background' and not getattr(template, 'is_background', False)
        ):
            raise HTTPException(400, '请选择已上架的背景模板')
        prefix = '/files/templates/'
        name = (template.image_path or '').removeprefix(prefix)
        path = settings.TEMPLATE_DIR / name
        if (not (template.image_path or '').startswith(prefix) or not name
                or '/' in name or '\\' in name or Path(name).name != name
                or path.resolve().parent != settings.TEMPLATE_DIR.resolve() or not path.is_file()):
            raise HTTPException(400, '背景素材不存在或路径无效')
        background_image = str(path)
    try:
        rendered, meta = portrait_enhance.render_local_preview(
            settings_path(photo.path),
            body.mode,
            body.params,
            background_image=background_image,
            max_side=960,
        )
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    return _encode_preview_response(rendered, meta)


@router.post('/preview-background-custom')
async def preview_background_custom(
    photo_id: int = Form(..., gt=0),
    background_file: UploadFile = File(...),
    tone_match: float = Form(0.7),
    shadow: bool = Form(True),
    hair_refine: bool = Form(True),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """自定义背景图实时预览（不写盘、不建库记录）。"""
    photo = own_photo(db, user, photo_id)
    if not 0.0 <= tone_match <= 1.0:
        raise HTTPException(400, '色调协调强度须在 0 到 1 之间')
    data = await background_file.read(MAX_SIZE + 1)
    await background_file.close()
    if len(data) > MAX_SIZE:
        raise HTTPException(413, '背景图片不能超过 10MB')
    bg_img = decode_image(data)
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix='.jpg', delete=False) as tmp:
            tmp_path = Path(tmp.name)
        bg_img.save(tmp_path, format='JPEG', quality=90)
        rendered, meta = portrait_enhance.render_local_preview(
            settings_path(photo.path),
            'background',
            {'tone_match': tone_match, 'shadow': shadow, 'hair_refine': hair_refine},
            background_image=str(tmp_path),
            max_side=960,
        )
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return _encode_preview_response(rendered, meta)


@tasks_router.get("/routes")
def routes(user: User = Depends(get_current_user)):
    cloud = get_provider("cloud")
    return {
        "default": settings.AI_DEFAULT_ROUTE,
        "routes": [
            {"value": "cloud", "mock": bool(cloud.mock_mode),
             "provider": cloud.provider, "model": cloud.edit_model},
            {"value": "local", "mock": bool(get_provider("local").mock_mode)},
        ],
    }


@tasks_router.post("", response_model=TaskOut)
@router.post("/tasks", response_model=TaskOut)
def create_task(
    body: TaskCreateIn,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    photo = own_photo(db, user, body.photo_id)
    template = None
    if body.template_id:
        template = db.get(Template, body.template_id)
        if template is None or not template.active:
            raise HTTPException(400, "模板不存在或已下架，请重新选择")
    params = body.params.model_dump(exclude_none=True)
    if params.get('category') == 'general':
        params['category'] = ''
    if template and params.get('category') and params['category'] != template.category:
        raise HTTPException(400, "模板类型与照片类型不一致，请重新选择模板")
    if not params.get('category') and template:
        params['category'] = template.category
    if params.get('category') == 'children' and not params.get('guardian_consent'):
        raise HTTPException(403, '儿童照需由监护人或获监护人授权者确认后创作')
    id_photo = params.get('category') == 'idphoto'
    if id_photo and params.get('spec') not in (None, 'one_inch', 'two_inch', 'small_two_inch'):
        raise HTTPException(400, "证件照仅支持一寸、二寸或小二寸规格")
    outfit_change = id_photo and params.get('outfit', 'original') != 'original'
    if params.get('outfit', 'original') != 'original' and not id_photo:
        raise HTTPException(400, '证件照服装选项只能用于证件照任务')
    if outfit_change and template:
        raise HTTPException(400, '证件照换装请使用专用服装参考，不要叠加其他模板')
    selected = ('cloud' if outfit_change else 'local') if id_photo else (body.route or settings.AI_DEFAULT_ROUTE)
    provider = get_provider(selected)
    if selected == "cloud" and not photo.consent:
        raise HTTPException(403, "原图上云前必须取得授权，请重新上传并勾选授权")
    if outfit_change and provider.mock_mode:
        raise HTTPException(503, '千问图像编辑服务未配置，暂时无法真实换装')
    quality = inspect_photo(db, photo, mode="strict" if id_photo else "creative")
    if not quality["passed"]:
        raise HTTPException(400, "照片未通过质检：" + "；".join(quality["issues"]))
    task = Task(
        user_id=user.id,
        photo_id=photo.id,
        route=selected,
        template_id=body.template_id,
        params=params,
        mock=False if id_photo else bool(provider.mock_mode),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    background.add_task(run_task, task.id)
    return task


@tasks_router.get("", response_model=list[TaskOut])
def list_tasks(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return db.query(Task).filter(Task.user_id == user.id).order_by(Task.id.desc()).limit(50).all()


def own_task(db: Session, user: User, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if task is None or task.user_id != user.id:
        raise HTTPException(404, "任务不存在")
    return task


@tasks_router.get("/{task_id}", response_model=TaskOut)
@router.get("/tasks/{task_id}", response_model=TaskOut)
def get_task(task_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return own_task(db, user, task_id)


@tasks_router.post("/{task_id}/cancel", response_model=TaskOut)
@router.post("/tasks/{task_id}/cancel", response_model=TaskOut)
def cancel_task(
    task_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """取消排队中或处理中的创作任务。"""
    task = own_task(db, user, task_id)
    if task.status not in ("pending", "running"):
        raise HTTPException(400, "仅排队中或处理中的任务可以取消")
    updated = (
        db.query(Task)
        .filter(Task.id == task.id, Task.status.in_(["pending", "running"]))
        .update({"status": "cancelled", "error": "用户已取消任务"}, synchronize_session=False)
    )
    db.commit()
    db.refresh(task)
    if not updated and task.status != "cancelled":
        raise HTTPException(400, "任务状态已变化，无法取消")
    return task


@tasks_router.post("/{task_id}/retry", response_model=TaskOut)
def retry_task(
    task_id: int,
    background: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    old = own_task(db, user, task_id)
    if old.status not in ("failed", "cancelled"):
        raise HTTPException(400, "仅失败或已取消的任务可以重试")
    params = {k: v for k, v in old.params.items() if k != '_cloud_job'}
    new = create_task(
        TaskCreateIn(
            photo_id=old.photo_id, route=old.route, template_id=old.template_id, params=params
        ),
        background,
        user,
        db,
    )
    job = old.params.get('_cloud_job')
    if job and job.get('state') not in ('FAILED', 'CANCELED'):
        new.params = {**new.params, '_cloud_job': job}
        db.commit()
        db.refresh(new)
    return new

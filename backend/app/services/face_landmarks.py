"""Offline CPU facial landmarks, eyelid geometry, blink scores and head pose.

The official model is prepared explicitly, checksum verified, never fetched at runtime.
"""

import atexit
import hashlib
from contextlib import suppress
from functools import lru_cache
from pathlib import Path
from threading import Lock

import cv2
import numpy as np

from ..core.config import settings

MODEL_URL = ('https://storage.googleapis.com/mediapipe-models/face_landmarker/'
             'face_landmarker/float16/1/face_landmarker.task')
MODEL_SHA256 = '64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff'
SETUP_HINT = '高级人脸质检未就绪，请在 backend 目录运行 python -m scripts.prepare_face_quality'


class FaceQualityUnavailable(RuntimeError):
    pass


def _close_runner(runner):
    # MediaPipe may already have stopped its dispatcher during interpreter shutdown.
    with suppress(RuntimeError):
        runner.close()


@lru_cache(maxsize=2)
def _load_runner(model_path: str):
    try:
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision

        data = Path(model_path).read_bytes()
        if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
            raise FaceQualityUnavailable(SETUP_HINT + '（模型校验失败）')
        options = vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=data, delegate=BaseOptions.Delegate.CPU),
            num_faces=4, min_face_detection_confidence=0.45, min_face_presence_confidence=0.45,
            output_face_blendshapes=True, output_facial_transformation_matrixes=True,
        )
        runner = vision.FaceLandmarker.create_from_options(options)
        atexit.register(_close_runner, runner)
        return mp, runner, Lock()
    except FaceQualityUnavailable:
        raise
    except (ImportError, OSError, ValueError, RuntimeError) as exc:
        raise FaceQualityUnavailable(SETUP_HINT) from exc


def eye_aspect_ratio(points: np.ndarray, indices: list[int]) -> float:
    eye = points[indices, :2]
    width = np.linalg.norm(eye[0] - eye[3])
    return float((np.linalg.norm(eye[1] - eye[5]) + np.linalg.norm(eye[2] - eye[4]))
                 / max(2 * width, 0.000001))


def _detect_faces_raw(rgb: np.ndarray, mp, runner, lock):
    """运行 MediaPipe 检测；对宽画幅/长竖图或远景小脸若整图未检出，自动分块重检并映射回原图坐标。"""
    height, width = rgb.shape[:2]
    with lock:
        result = runner.detect(mp.Image(image_format=mp.ImageFormat.SRGB,
                                        data=np.ascontiguousarray(rgb)))
    entries = []
    for idx, face in enumerate(result.face_landmarks):
        pts = np.asarray([(p.x * width, p.y * height, p.z * width) for p in face], dtype=np.float64)
        left, top = max(0, round(float(pts[:, 0].min()))), max(0, round(float(pts[:, 1].min())))
        right, bottom = min(width, round(float(pts[:, 0].max()))), min(height, round(float(pts[:, 1].max())))
        entries.append((
            {'x': left, 'y': top, 'width': max(1, right - left), 'height': max(1, bottom - top)},
            pts,
            result.face_blendshapes[idx],
            result.facial_transformation_matrixes[idx],
        ))
    if entries:
        return entries

    # 构造重叠分块窗口（解决宽幅多人/长竖图/远景半身照在 192px 缩放下人脸过小的问题）
    tiles: list[tuple[int, int, int, int]] = []
    if width >= height * 1.4:
        tile_w = min(width, max(height, round(width * 0.6)))
        tiles.extend([(0, 0, tile_w, height), (width - tile_w, 0, width, height)])
    elif height >= width * 1.4:
        tile_h = min(height, max(width, round(height * 0.6)))
        tiles.extend([(0, 0, width, tile_h), (0, height - tile_h, width, height)])
    # 远景中上部放大窗口（覆盖常见半身/全身照头部区域）
    tiles.append((round(width * 0.15), 0, round(width * 0.85), round(height * 0.7)))

    def _iou(a: dict, b: dict) -> float:
        iw = max(0, min(a['x'] + a['width'], b['x'] + b['width']) - max(a['x'], b['x']))
        ih = max(0, min(a['y'] + a['height'], b['y'] + b['height']) - max(a['y'], b['y']))
        inter = iw * ih
        if inter <= 0:
            return 0.0
        return inter / max(a['width'] * a['height'] + b['width'] * b['height'] - inter, 1)

    for x0, y0, x1, y1 in tiles:
        tw, th = x1 - x0, y1 - y0
        if tw < 64 or th < 64:
            continue
        crop = np.ascontiguousarray(rgb[y0:y1, x0:x1])
        with lock:
            sub = runner.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=crop))
        for idx, face in enumerate(sub.face_landmarks):
            pts = np.asarray([(x0 + p.x * tw, y0 + p.y * th, p.z * tw) for p in face], dtype=np.float64)
            left, top = max(0, round(float(pts[:, 0].min()))), max(0, round(float(pts[:, 1].min())))
            right, bottom = min(width, round(float(pts[:, 0].max()))), min(height, round(float(pts[:, 1].max())))
            box = {'x': left, 'y': top, 'width': max(1, right - left), 'height': max(1, bottom - top)}
            if any(_iou(box, prev[0]) >= 0.35 for prev in entries):
                continue
            entries.append((box, pts, sub.face_blendshapes[idx], sub.facial_transformation_matrixes[idx]))
    return entries


def inspect_landmarks(rgb: np.ndarray, *, strict: bool = True) -> dict:
    mp, runner, lock = _load_runner(str(settings.FACE_QUALITY_MODEL.resolve()))
    height, width = rgb.shape[:2]
    entries = _detect_faces_raw(rgb, mp, runner, lock)
    count = len(entries)
    report = {'face_count': count, 'landmarks': [], 'faces': [e[0] for e in entries],
              'metrics': {}, 'issues': [], 'warnings': []}
    primary_idx = 0
    if count == 0:
        report['issues'].append('无法识别完整五官，请面向镜头并移开口罩、手或头发等遮挡')
        return report
    if count > 1:
        # 创意模式若存在明显主画面人物与极小背景路人，自动锁定主体人物并仅作提示
        areas = [(idx, box['width'] * box['height']) for idx, box in enumerate(report['faces'])]
        areas.sort(key=lambda item: item[1], reverse=True)
        if not strict and areas[0][1] > 0 and areas[1][1] < areas[0][1] * 0.35:
            primary_idx = areas[0][0]
            report['faces'] = [report['faces'][primary_idx]]
            report['face_count'] = 1
            report['warnings'].append('检测到背景中存在较小路人人脸，已自动锁定画面主体人物')
        else:
            return report
    _, points, blendshapes, xform = entries[primary_idx]
    blink = {item.category_name: item.score for item in blendshapes}
    left_ear = eye_aspect_ratio(points, [33, 160, 158, 133, 153, 144])
    right_ear = eye_aspect_ratio(points, [362, 385, 387, 263, 373, 380])
    left_blink = float(blink.get('eyeBlinkLeft', 0))
    right_blink = float(blink.get('eyeBlinkRight', 0))
    pitch, yaw, roll = cv2.RQDecomp3x3(xform[:3, :3])[0]
    report['metrics'] = {
        'landmark_count': len(points), 'left_eye_aspect_ratio': round(left_ear, 3),
        'right_eye_aspect_ratio': round(right_ear, 3), 'left_eye_blink': round(left_blink, 3),
        'right_eye_blink': round(right_blink, 3), 'pitch_degrees': round(pitch, 2),
        'yaw_degrees': round(yaw, 2), 'roll_degrees': round(roll, 2),
    }
    anchors = {'left_eye': 468, 'right_eye': 473, 'nose': 1, 'mouth_left': 61,
               'mouth_right': 291, 'chin': 152, 'forehead': 10}
    names = {index: name for name, index in anchors.items()}
    report['landmarks'] = [{'index': index, 'name': names.get(index, f'point_{index}'),
                            'x': round(point[0]), 'y': round(point[1]),
                            'z': round(point[2], 2)} for index, point in enumerate(points)]
    if strict:
        if min(left_ear, right_ear) < 0.17 or max(left_blink, right_blink) >= 0.55:
            report['issues'].append('检测到闭眼或眼睑开合不足，请睁开双眼后重新拍摄')
        if abs(roll) > 12 or abs(yaw) > 20 or abs(pitch) > 25:
            report['issues'].append('头部姿态偏离正面，请摆正头部、平视镜头，避免歪头或低头仰头')
        # Include the face oval, since an in-frame nose alone cannot prove a complete face.
        critical = points[[10, 152, 234, 454, *anchors.values()], :2]
        if (critical[:, 0].min() <= 0 or critical[:, 0].max() >= width - 1
                or critical[:, 1].min() <= 0 or critical[:, 1].max() >= height - 1):
            report['issues'].append('面部或头部不完整，请退后并保留完整头部空间')
    else:
        # 创意工作台 / 人像精修宽松策略：仅拦截明显闭眼、极端侧脸或核心五官出画，其余转为非阻断提示
        if min(left_ear, right_ear) < 0.12 and max(left_blink, right_blink) >= 0.65:
            report['issues'].append('检测到明显闭眼，请睁开双眼或更换更清晰的照片')
        elif min(left_ear, right_ear) < 0.17 or max(left_blink, right_blink) >= 0.55:
            report['warnings'].append('检测到眼部微眯或自然微笑，创意模式允许继续生成')
        if abs(roll) > 30 or abs(yaw) > 42 or abs(pitch) > 38:
            report['issues'].append('头部角度偏转过大，请使用较接近正面的清晰人像')
        elif abs(roll) > 14 or abs(yaw) > 22 or abs(pitch) > 25:
            report['warnings'].append('检测到轻微侧头或角度偏移，创意模式允许继续，制作证件照建议正面平视')
        inner = points[[468, 473, 1, 61, 291], :2]
        oval = points[[10, 152, 234, 454], :2]
        if (inner[:, 0].min() <= 0 or inner[:, 0].max() >= width - 1
                or inner[:, 1].min() <= 0 or inner[:, 1].max() >= height - 1):
            report['issues'].append('核心五官超出画面范围，请更换包含完整五官的照片')
        elif (oval[:, 0].min() <= 0 or oval[:, 0].max() >= width - 1
                or oval[:, 1].min() <= 0 or oval[:, 1].max() >= height - 1):
            report['warnings'].append('脸部边缘较贴近画框，建议预留更多头部空间以获得更佳构图')
    # A landmark model can infer a feature behind a solid obstruction. Reject obvious
    # flat dark/white blocks over the eyes, nose or mouth as an additional local gate.
    # This is deliberately an obstruction heuristic, not a general occlusion classifier.
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    radius = max(2, round(np.linalg.norm(points[468, :2] - points[473, :2]) * 0.10))
    for index in (468, 473, 1, 13):
        x, y = np.rint(points[index, :2]).astype(int)
        patch = gray[max(0, y - radius):min(height, y + radius + 1),
                     max(0, x - radius):min(width, x + radius + 1)]
        if patch.size and patch.std() < 5 and (patch.mean() < 25 or patch.mean() > 235):
            report['issues'].append('五官区域存在明显遮挡或细节缺失，请移开口罩、手、头发或其他遮挡')
            break
    return report

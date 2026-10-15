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
            num_faces=4, min_face_detection_confidence=0.6, min_face_presence_confidence=0.6,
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


def inspect_landmarks(rgb: np.ndarray) -> dict:
    mp, runner, lock = _load_runner(str(settings.FACE_QUALITY_MODEL.resolve()))
    with lock:
        result = runner.detect(mp.Image(image_format=mp.ImageFormat.SRGB,
                                        data=np.ascontiguousarray(rgb)))
    count = len(result.face_landmarks)
    report = {'face_count': count, 'landmarks': [], 'faces': [], 'metrics': {}, 'issues': []}
    height, width = rgb.shape[:2]
    for face in result.face_landmarks:
        xs, ys = [point.x * width for point in face], [point.y * height for point in face]
        left, top = max(0, round(min(xs))), max(0, round(min(ys)))
        right, bottom = min(width, round(max(xs))), min(height, round(max(ys)))
        report['faces'].append({'x': left, 'y': top, 'width': right - left,
                                'height': bottom - top})
    if count != 1:
        if count == 0:
            report['issues'].append('无法识别完整五官，请正面拍摄并移开口罩、手或头发等遮挡')
        return report
    points = np.asarray([(point.x * width, point.y * height, point.z * width)
                         for point in result.face_landmarks[0]])
    blink = {item.category_name: item.score for item in result.face_blendshapes[0]}
    left_ear = eye_aspect_ratio(points, [33, 160, 158, 133, 153, 144])
    right_ear = eye_aspect_ratio(points, [362, 385, 387, 263, 373, 380])
    left_blink = float(blink.get('eyeBlinkLeft', 0))
    right_blink = float(blink.get('eyeBlinkRight', 0))
    pitch, yaw, roll = cv2.RQDecomp3x3(result.facial_transformation_matrixes[0][:3, :3])[0]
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
    if min(left_ear, right_ear) < 0.17 or max(left_blink, right_blink) >= 0.55:
        report['issues'].append('检测到闭眼或眼睑开合不足，请睁开双眼后重新拍摄')
    if abs(roll) > 12 or abs(yaw) > 20 or abs(pitch) > 25:
        report['issues'].append('头部姿态偏离正面，请摆正头部、平视镜头，避免歪头或低头仰头')
    # Include the face oval, since an in-frame nose alone cannot prove a complete face.
    critical = points[[10, 152, 234, 454, *anchors.values()], :2]
    if (critical[:, 0].min() <= 0 or critical[:, 0].max() >= width - 1
            or critical[:, 1].min() <= 0 or critical[:, 1].max() >= height - 1):
        report['issues'].append('面部或头部不完整，请退后并保留完整头部空间')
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

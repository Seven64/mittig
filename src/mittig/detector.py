"""Gesichtserkennung mit YuNet (OpenCV Zoo, MIT). Läuft auf der CPU und ohne Internet."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from .tracking import Face

MODEL = Path(__file__).parent / "assets" / "face_detection_yunet_2023mar.onnx"
INPUT_WIDTH = 480  # reicht für Gesichter ab etwa 3 % der Bildhöhe und hält die CPU ruhig


class FaceDetector:
    def __init__(self, min_score: float = 0.7) -> None:
        # Als Speicherblock statt als Pfad: OpenCV öffnet unter Windows keine Pfade mit Umlauten.
        model = np.frombuffer(MODEL.read_bytes(), np.uint8)
        self._net = cv2.FaceDetectorYN.create(
            "onnx", model, np.empty(0, np.uint8), (INPUT_WIDTH, 270), min_score, 0.3, 50
        )

    def detect(self, frame: np.ndarray) -> list[Face]:
        height, width = frame.shape[:2]
        scale = min(1.0, INPUT_WIDTH / width)
        w, h = max(32, round(width * scale)), max(32, round(height * scale))
        small = cv2.resize(frame, (w, h), interpolation=cv2.INTER_AREA) if scale < 1 else frame
        self._net.setInputSize((small.shape[1], small.shape[0]))
        _, rows = self._net.detect(small)
        if rows is None:
            return []
        w, h = small.shape[1], small.shape[0]
        return [
            Face(float(r[0]) / w, float(r[1]) / h, float(r[2]) / w, float(r[3]) / h, float(r[-1]))
            for r in rows
            if r[2] > 0 and r[3] > 0
        ]

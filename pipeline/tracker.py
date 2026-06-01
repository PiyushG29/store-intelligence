import time
import uuid
from collections import deque
from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np


@dataclass
class VisitorAssignment:
    visitor_id: str
    is_reentry: bool
    is_new: bool


class ReIDTracker:
    def __init__(
        self,
        similarity_threshold: float = 0.75,
        reentry_window_seconds: int = 300,
        max_exited_sessions: int = 50,
        use_osnet: bool = True,
    ):
        self.threshold = similarity_threshold
        self.reentry_window = reentry_window_seconds
        self.active_sessions: dict[int, dict[str, Any]] = {}
        self.exited_sessions: deque[dict[str, Any]] = deque(maxlen=max_exited_sessions)
        self.model = None
        self.transforms = None

        if use_osnet:
            self._load_osnet_if_available()

    def _load_osnet_if_available(self) -> None:
        try:
            import torch
            import torchreid
            from torchvision import transforms

            self.torch = torch
            self.transforms = transforms.Compose(
                [
                    transforms.ToPILImage(),
                    transforms.Resize((256, 128)),
                    transforms.ToTensor(),
                    transforms.Normalize(
                        mean=[0.485, 0.456, 0.406],
                        std=[0.229, 0.224, 0.225],
                    ),
                ]
            )
            self.model = torchreid.models.build_model(
                name="osnet_x0_25",
                num_classes=1000,
                pretrained=True,
            )
            self.model.eval()
        except Exception:
            self.model = None
            self.transforms = None

    def get_embedding(self, crop_bgr: np.ndarray) -> np.ndarray:
        if crop_bgr is None or crop_bgr.size == 0:
            return np.zeros(512, dtype=np.float32)

        if self.model is not None and self.transforms is not None:
            crop_rgb = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2RGB)
            tensor = self.transforms(crop_rgb).unsqueeze(0)
            with self.torch.no_grad():
                feature = self.model(tensor)
            return feature.squeeze().detach().cpu().numpy().astype(np.float32)

        return self._color_histogram_embedding(crop_bgr)

    def assign_visitor_id(
        self,
        track_id: int,
        crop: np.ndarray,
        timestamp: float | None = None,
    ) -> VisitorAssignment:
        if track_id in self.active_sessions:
            visitor_id = self.active_sessions[track_id]["visitor_id"]
            embedding = self.get_embedding(crop)
            self.active_sessions[track_id]["embeddings"].append(embedding)
            return VisitorAssignment(visitor_id, False, False)

        embedding = self.get_embedding(crop)
        now = timestamp or time.time()

        for exited in self.exited_sessions:
            time_gap = now - exited["exit_time"]
            if time_gap > self.reentry_window:
                continue

            similarity = self._cosine_similarity(embedding, exited["embedding"])
            if similarity > self.threshold:
                visitor_id = exited["visitor_id"]
                self.active_sessions[track_id] = {
                    "visitor_id": visitor_id,
                    "embeddings": [embedding],
                    "is_reentry": True,
                    "zone_history": set(),
                }
                return VisitorAssignment(visitor_id, True, False)

        visitor_id = f"VIS_{uuid.uuid4().hex[:6].upper()}"
        self.active_sessions[track_id] = {
            "visitor_id": visitor_id,
            "embeddings": [embedding],
            "is_reentry": False,
            "zone_history": set(),
        }
        return VisitorAssignment(visitor_id, False, True)

    def remember_zone(self, track_id: int, zone_id: str | None) -> int:
        if zone_id and track_id in self.active_sessions:
            self.active_sessions[track_id].setdefault("zone_history", set()).add(zone_id)
            return len(self.active_sessions[track_id]["zone_history"])
        return 0

    def on_exit(self, track_id: int, timestamp: float | None = None) -> None:
        if track_id not in self.active_sessions:
            return

        session = self.active_sessions.pop(track_id)
        embeddings = session.get("embeddings") or [np.zeros(512, dtype=np.float32)]
        avg_embedding = np.mean(np.asarray(embeddings), axis=0)
        self.exited_sessions.append(
            {
                "visitor_id": session["visitor_id"],
                "embedding": avg_embedding,
                "exit_time": timestamp or time.time(),
            }
        )

    def _color_histogram_embedding(self, crop_bgr: np.ndarray) -> np.ndarray:
        crop = cv2.resize(crop_bgr, (128, 256))
        hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([hsv], [0, 1, 2], None, [16, 8, 4], [0, 180, 0, 256, 0, 256])
        hist = cv2.normalize(hist, hist).flatten().astype(np.float32)
        if hist.size >= 512:
            return hist[:512]
        return np.pad(hist, (0, 512 - hist.size))

    def _cosine_similarity(self, first: np.ndarray, second: np.ndarray) -> float:
        if not np.any(first) or not np.any(second):
            return 0.0
        denominator = float(np.linalg.norm(first) * np.linalg.norm(second))
        if denominator == 0.0:
            return 0.0
        return float(np.dot(first, second) / denominator)

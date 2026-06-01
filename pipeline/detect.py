import argparse
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np

from emit import EventEmitter, build_event
from staff_classifier import StaffClassifier
from tracker import ReIDTracker


def crossed_entry_line(prev_cy: float, curr_cy: float, line_y: float, direction: str = "in") -> bool:
    if direction == "in":
        return prev_cy < line_y <= curr_cy
    return prev_cy >= line_y > curr_cy


def point_in_polygon(x: float, y: float, polygon: list[list[float]]) -> bool:
    inside = False
    j = len(polygon) - 1
    for i, point in enumerate(polygon):
        xi, yi = point
        xj, yj = polygon[j]
        intersects = ((yi > y) != (yj > y)) and (
            x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-9) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def classify_zone(cx: float, cy: float, zones: list[dict[str, Any]]) -> str | None:
    for zone in zones:
        if point_in_polygon(cx, cy, zone["polygon"]):
            return zone["zone_id"]
    return None


class DwellTracker:
    def __init__(self, interval_seconds: int = 30):
        self.interval_seconds = interval_seconds
        self.zone_start: dict[tuple[int, str], int] = {}
        self.last_dwell_emit: dict[tuple[int, str], float] = {}

    def update(
        self,
        track_id: int,
        zone_id: str | None,
        frame_num: int,
        fps: float,
        emit_fn: Callable[[str, int, str | None, int], None],
    ) -> None:
        if zone_id is None:
            stale_keys = [key for key in self.zone_start if key[0] == track_id]
            for key in stale_keys:
                self.zone_start.pop(key, None)
                self.last_dwell_emit.pop(key, None)
            return

        key = (track_id, zone_id)
        if key not in self.zone_start:
            self.zone_start[key] = frame_num
            return

        elapsed_s = (frame_num - self.zone_start[key]) / max(fps, 1.0)
        last_emit_s = self.last_dwell_emit.get(key, 0.0)
        if int(elapsed_s / self.interval_seconds) > int(last_emit_s / self.interval_seconds):
            emit_fn("ZONE_DWELL", track_id, zone_id, int(elapsed_s * 1000))
            self.last_dwell_emit[key] = elapsed_s


def crop_bbox(frame: np.ndarray, bbox: list[float]) -> np.ndarray:
    height, width = frame.shape[:2]
    x1, y1, x2, y2 = [int(round(value)) for value in bbox]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(width, x2), min(height, y2)
    if x2 <= x1 or y2 <= y1:
        return np.empty((0, 0, 3), dtype=frame.dtype)
    return frame[y1:y2, x1:x2]


def load_layout(layout_path: str | Path) -> dict[str, Any]:
    with Path(layout_path).open("r", encoding="utf-8") as layout_file:
        return json.load(layout_file)


def process_clip(args: argparse.Namespace) -> None:
    from ultralytics import YOLO

    layout = load_layout(args.layout)
    zones = layout["zones"]
    entry_line_y = args.entry_line_y or layout.get("entry_line", {}).get("y", 100)
    uniform_range = tuple(layout.get("staff_uniform_hue_range", [100, 130]))

    model = YOLO(args.model)
    capture = cv2.VideoCapture(args.clip)
    if not capture.isOpened():
        raise FileNotFoundError(f"Could not open video clip: {args.clip}")

    fps = capture.get(cv2.CAP_PROP_FPS) or 15.0
    emitter = EventEmitter(args.output)
    reid_tracker = ReIDTracker(
        similarity_threshold=args.reid_threshold,
        reentry_window_seconds=args.reentry_window_seconds,
    )
    staff_classifier = StaffClassifier(uniform_hue_range=uniform_range)
    dwell_tracker = DwellTracker(interval_seconds=args.dwell_interval_seconds)

    prev_centroids: dict[int, tuple[float, float]] = {}
    prev_zones: dict[int, str | None] = {}
    visitor_for_track: dict[int, str] = {}
    staff_for_track: dict[int, bool] = {}
    active_tracks_seen: set[int] = set()
    base_time = datetime.now(timezone.utc)
    frame_num = 0

    def emit_state(event_type: str, track_id: int, zone_id: str | None, dwell_ms: int = 0) -> None:
        visitor_id = visitor_for_track.get(track_id, f"TRACK_{track_id}")
        timestamp = base_time + timedelta(seconds=frame_num / max(fps, 1.0))
        event = build_event(
            store_id=args.store_id,
            camera_id=args.camera_id,
            visitor_id=visitor_id,
            event_type=event_type,
            timestamp=timestamp,
            zone_id=zone_id,
            dwell_ms=dwell_ms,
            is_staff=staff_for_track.get(track_id, False),
            confidence=0.9,
            metadata_extra={"track_id": track_id, "frame_num": frame_num},
        )
        emitter.emit(event)

    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frame_num += 1
        current_tracks: set[int] = set()

        results = model.track(
            frame,
            persist=True,
            classes=[0],
            conf=0.35,
            iou=0.45,
            tracker="bytetrack.yaml",
            verbose=False,
        )

        if not results or results[0].boxes is None or results[0].boxes.id is None:
            continue

        boxes = results[0].boxes
        xyxy = boxes.xyxy.cpu().numpy()
        track_ids = boxes.id.cpu().numpy().astype(int)
        confidences = boxes.conf.cpu().numpy() if boxes.conf is not None else np.ones(len(track_ids))

        for bbox, track_id, confidence in zip(xyxy, track_ids, confidences):
            current_tracks.add(track_id)
            person_crop = crop_bbox(frame, bbox.tolist())
            assignment = reid_tracker.assign_visitor_id(track_id, person_crop, timestamp=time.time())
            visitor_for_track[track_id] = assignment.visitor_id

            x1, y1, x2, y2 = bbox
            cx = float((x1 + x2) / 2)
            cy = float((y1 + y2) / 2)
            zone_id = classify_zone(cx, cy, zones)
            zones_visited = reid_tracker.remember_zone(track_id, zone_id)

            is_staff, staff_confidence = staff_classifier.is_staff(person_crop, zones_visited=zones_visited)
            if staff_confidence >= 0.2:
                staff_for_track[track_id] = is_staff
            else:
                staff_for_track.setdefault(track_id, False)

            if assignment.is_new:
                emit_state("ENTRY", track_id, zone_id)
            elif assignment.is_reentry:
                emit_state("REENTRY", track_id, zone_id)

            if track_id in prev_centroids:
                _, prev_cy = prev_centroids[track_id]
                if crossed_entry_line(prev_cy, cy, entry_line_y, "in"):
                    emit_state("ENTRY", track_id, zone_id)
                elif crossed_entry_line(prev_cy, cy, entry_line_y, "out"):
                    emit_state("EXIT", track_id, zone_id)
                    reid_tracker.on_exit(track_id, timestamp=time.time())

            previous_zone = prev_zones.get(track_id)
            if zone_id != previous_zone:
                if previous_zone is not None:
                    emit_state("ZONE_EXIT", track_id, previous_zone)
                if zone_id is not None:
                    emit_state("ZONE_ENTER", track_id, zone_id)

            dwell_tracker.update(track_id, zone_id, frame_num, fps, emit_state)
            prev_centroids[track_id] = (cx, cy)
            prev_zones[track_id] = zone_id

        disappeared_tracks = active_tracks_seen - current_tracks
        for disappeared_track in disappeared_tracks:
            if disappeared_track in visitor_for_track:
                emit_state("EXIT", disappeared_track, prev_zones.get(disappeared_track))
                reid_tracker.on_exit(disappeared_track, timestamp=time.time())
                prev_centroids.pop(disappeared_track, None)
                prev_zones.pop(disappeared_track, None)
                visitor_for_track.pop(disappeared_track, None)
                staff_for_track.pop(disappeared_track, None)

        active_tracks_seen = current_tracks

    capture.release()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run YOLOv11n + ByteTrack retail CCTV event extraction.")
    parser.add_argument("--clip", required=True, help="Path to input video clip.")
    parser.add_argument("--store-id", required=True, help="Store id, e.g. ST1008.")
    parser.add_argument("--camera-id", required=True, help="Camera id, e.g. CAM_ENTRY_01.")
    parser.add_argument("--layout", default="data/store_layout.json", help="Path to store layout JSON.")
    parser.add_argument("--output", default="data/events.jsonl", help="Output JSONL event path.")
    parser.add_argument("--model", default="yolo11n.pt", help="Ultralytics YOLO model name/path.")
    parser.add_argument("--entry-line-y", type=float, default=None, help="Override entry/exit line y-coordinate.")
    parser.add_argument("--reid-threshold", type=float, default=0.75, help="Cosine similarity re-entry threshold.")
    parser.add_argument("--reentry-window-seconds", type=int, default=300, help="Re-entry matching time window.")
    parser.add_argument("--dwell-interval-seconds", type=int, default=30, help="ZONE_DWELL emission interval.")
    return parser.parse_args()


if __name__ == "__main__":
    process_clip(parse_args())

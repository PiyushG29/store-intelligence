#!/usr/bin/env python3
"""
Direct test of detect.py to see actual errors
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "pipeline"))

from pipeline.detect import process_clip, parse_args
import argparse

# Test with first camera
camera_file = Path("data/CAM 1.mp4")
if not camera_file.exists():
    print(f"❌ {camera_file} not found")
    sys.exit(1)

print(f"Testing with {camera_file}...")

# Create test args
class Args:
    clip = str(camera_file)
    store_id = "ST1008"
    camera_id = "CAM 1"
    layout = "data/store_layout.json"
    output = "data/test_events.jsonl"
    model = "yolo11n.pt"
    entry_line_y = None
    reid_threshold = 0.75
    reentry_window_seconds = 300
    dwell_interval_seconds = 30

try:
    process_clip(Args())
    print("✅ Success!")
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()

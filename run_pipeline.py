#!/usr/bin/env python3
"""
Windows-compatible pipeline runner for processing camera recordings.
Processes all CAM *.mp4 files from the data folder and generates events.jsonl.
"""

import subprocess
import sys
from pathlib import Path


def run_pipeline() -> bool:
    project_root = Path(__file__).parent
    data_dir = project_root / "data"
    layout_file = data_dir / "store_layout.json"
    output_file = data_dir / "events.jsonl"
    pipeline_dir = project_root / "pipeline"

    output_file.write_text("", encoding="utf-8")

    camera_files = sorted(data_dir.glob("CAM *.mp4"))
    if not camera_files:
        print("[ERROR] No camera recordings found in data/ folder")
        return False

    print(f"[INFO] Found {len(camera_files)} camera recordings")
    print(f"[INFO] Processing folder: {data_dir}")
    print(f"[INFO] Output file: {output_file}\n")

    success_count = 0
    for cam_file in camera_files:
        store_id = "ST1008"
        camera_id = cam_file.stem

        print(f"[RUN] Processing {cam_file.name}...")
        print(f"   Store: {store_id}, Camera: {camera_id}")

        cmd = [
            sys.executable,
            str(pipeline_dir / "detect.py"),
            "--clip",
            str(cam_file),
            "--store-id",
            store_id,
            "--camera-id",
            camera_id,
            "--layout",
            str(layout_file),
            "--output",
            str(output_file),
        ]

        try:
            result = subprocess.run(
                cmd,
                cwd=str(pipeline_dir),
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=300,
            )
            if result.returncode == 0:
                print("   [OK] Success\n")
                success_count += 1
            else:
                print(f"   [ERROR] Failed with return code {result.returncode}")
                if result.stderr and result.stderr.strip():
                    print(f"   Error: {result.stderr[:200]}\n")
                else:
                    print()
        except subprocess.TimeoutExpired:
            print("   [ERROR] Timeout (>5 minutes)\n")
        except Exception as exc:
            print(f"   [ERROR] Exception: {exc}\n")

    print("=" * 60)
    print(f"[INFO] Pipeline Summary: {success_count}/{len(camera_files)} cameras processed")
    if output_file.exists():
        event_count = output_file.read_text(encoding="utf-8").count("\n")
        print(f"[INFO] Events generated: {event_count}")
        print(f"[INFO] Events file: {output_file}")
    print("=" * 60)
    return success_count > 0


if __name__ == "__main__":
    success = run_pipeline()
    sys.exit(0 if success else 1)

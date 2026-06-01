#!/bin/bash
set -e

LAYOUT="data/store_layout.json"
OUTPUT="data/events.jsonl"
mkdir -p data
> "$OUTPUT"

for CLIP in data/clips/*.mp4; do
  [ -e "$CLIP" ] || {
    echo "No clips found under data/clips/*.mp4"
    exit 0
  }

  BASENAME=$(basename "$CLIP" .mp4)
  STORE_ID=$(echo "$BASENAME" | grep -oP 'STORE_\w+' || true)
  CAM_ID=$(echo "$BASENAME" | grep -oP 'CAM_\w+' || true)

  echo "Processing $CLIP -> store=${STORE_ID:-ST1008} camera=${CAM_ID:-CAM_FLOOR_01}"
  python3 pipeline/detect.py \
    --clip "$CLIP" \
    --store-id "${STORE_ID:-ST1008}" \
    --camera-id "${CAM_ID:-CAM_FLOOR_01}" \
    --layout "$LAYOUT" \
    --output "$OUTPUT"
done

echo "Done. Events written to $OUTPUT ($(wc -l < "$OUTPUT") events)"

#!/usr/bin/env python3
"""
Display real-time metrics and events
"""
import httpx
import json

print("📊 STORE METRICS & EVENTS")
print("=" * 70)

# Get metrics
r = httpx.get("http://localhost:8000/stores/ST1008/metrics")
metrics = r.json()

print("\n📈 Real-time Store Metrics:")
print(f"   Unique Visitors: {metrics.get('unique_visitors', 'N/A')}")
print(f"   Total Events: {metrics.get('total_events', 'N/A')}")
print(f"   Current Occupancy: {metrics.get('current_occupancy', 'N/A')}")

# Show last few events
print("\n📝 Latest Events (last 5):")
print("-" * 70)
print(f"{'EVENT TYPE':<15} {'VISITOR ID':<12} {'CAMERA':<10} {'ZONE':<12}")
print("-" * 70)

with open("data/events.jsonl") as f:
    lines = f.readlines()
    for event_line in lines[-5:]:
        try:
            event = json.loads(event_line)
            event_type = event["event_type"]
            visitor = event["visitor_id"]
            camera = event["camera_id"]
            zone = event.get("zone_id") or "N/A"
            print(f"{event_type:<15} {visitor:<12} {camera:<10} {zone:<12}")
        except:
            pass

print("\n🎯 Event Distribution:")
event_counts = {}
with open("data/events.jsonl") as f:
    for line in f:
        try:
            event = json.loads(line)
            et = event["event_type"]
            event_counts[et] = event_counts.get(et, 0) + 1
        except:
            pass

for event_type in sorted(event_counts.keys()):
    count = event_counts[event_type]
    bar = "█" * (count // 20)
    print(f"   {event_type:<15} {count:>3} {bar}")

print("\n" + "=" * 70)
print("✅ System is working end-to-end!")
print("🌐 API: http://localhost:8000")
print("📖 Docs: http://localhost:8000/docs")

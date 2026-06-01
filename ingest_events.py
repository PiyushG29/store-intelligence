#!/usr/bin/env python3
"""
Ingest events from events.jsonl into the FastAPI server
"""
import json
import asyncio
from pathlib import Path
import httpx

async def ingest_events():
    """Read events from events.jsonl and POST them to the API"""
    events_file = Path("data/events.jsonl")
    
    if not events_file.exists():
        print("❌ events.jsonl not found")
        return
    
    # Read all events
    events = []
    with open(events_file, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    print(f"⚠️  Skipping invalid JSON line")
    
    if not events:
        print("❌ No events found in events.jsonl")
        return
    
    print(f"📥 Ingesting {len(events)} events...")
    
    async with httpx.AsyncClient(timeout=30.0) as client:
        # Batch events in chunks of 100
        batch_size = 100
        total_accepted = 0
        total_rejected = 0
        total_duplicates = 0
        
        for i in range(0, len(events), batch_size):
            batch = events[i:i+batch_size]
            print(f"   Batch {i//batch_size + 1}: {len(batch)} events...", end=" ", flush=True)
            
            try:
                response = await client.post(
                    "http://localhost:8000/events/ingest",
                    json={"events": batch},
                    timeout=30.0
                )
                
                if response.status_code == 200:
                    result = response.json()
                    total_accepted += result.get("accepted", 0)
                    total_rejected += result.get("rejected", 0)
                    total_duplicates += result.get("duplicates", 0)
                    print(f"✅ {result['accepted']} accepted")
                else:
                    print(f"❌ Status {response.status_code}")
                    print(response.text)
            except Exception as e:
                print(f"❌ Error: {e}")
        
        print(f"\n📊 Ingestion Summary:")
        print(f"   Accepted:  {total_accepted}")
        print(f"   Rejected:  {total_rejected}")
        print(f"   Duplicates: {total_duplicates}")

if __name__ == "__main__":
    asyncio.run(ingest_events())

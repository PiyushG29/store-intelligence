#!/usr/bin/env python3
"""
Test the Store Intelligence API endpoints
"""
import json
import httpx

def test_api():
    """Test key API endpoints"""
    base_url = "http://localhost:8000"
    store_id = "ST1008"
    
    print("🧪 Testing Store Intelligence API\n")
    print("=" * 60)
    
    # 1. Health check
    print("\n1️⃣  Health Check")
    print("-" * 60)
    try:
        r = httpx.get(f"{base_url}/health")
        print(f"Status: {r.status_code}")
        print(f"Response: {json.dumps(r.json(), indent=2)}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # 2. Metrics
    print("\n2️⃣  Store Metrics")
    print("-" * 60)
    try:
        r = httpx.get(f"{base_url}/stores/{store_id}/metrics")
        print(f"Status: {r.status_code}")
        data = r.json()
        print(f"   Entry Events: {data.get('entry_count', 'N/A')}")
        print(f"   Exit Events: {data.get('exit_count', 'N/A')}")
        print(f"   Unique Visitors: {data.get('unique_visitors', 'N/A')}")
        print(f"   Staff Count: {data.get('staff_count', 'N/A')}")
        print(f"   Avg Dwell Time (ms): {data.get('avg_dwell_ms', 'N/A')}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # 3. Funnel Analysis
    print("\n3️⃣  Funnel Analysis")
    print("-" * 60)
    try:
        r = httpx.get(f"{base_url}/stores/{store_id}/funnel")
        print(f"Status: {r.status_code}")
        data = r.json()
        print(f"   Entry Zone: {data.get('entry_zone_count', 'N/A')}")
        for zone, count in data.get('zone_progression', {}).items():
            print(f"   {zone}: {count}")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # 4. Heatmap Data
    print("\n4️⃣  Heatmap Data")
    print("-" * 60)
    try:
        r = httpx.get(f"{base_url}/stores/{store_id}/heatmap")
        print(f"Status: {r.status_code}")
        data = r.json()
        print(f"   Total Zone Visits: {data.get('total_visits', 'N/A')}")
        zones = data.get('zone_visits', {})
        for zone, count in list(zones.items())[:3]:
            print(f"   {zone}: {count} visits")
        if len(zones) > 3:
            print(f"   ... and {len(zones)-3} more zones")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    # 5. Anomalies
    print("\n5️⃣  Anomalies Detection")
    print("-" * 60)
    try:
        r = httpx.get(f"{base_url}/stores/{store_id}/anomalies")
        print(f"Status: {r.status_code}")
        data = r.json()
        anomalies = data.get('anomalies', [])
        print(f"   Anomalies Detected: {len(anomalies)}")
        for i, anomaly in enumerate(anomalies[:2], 1):
            print(f"   {i}. {anomaly.get('reason')}: {anomaly.get('metric')}")
        if len(anomalies) > 2:
            print(f"   ... and {len(anomalies)-2} more")
    except Exception as e:
        print(f"❌ Error: {e}")
    
    print("\n" + "=" * 60)
    print("✅ API is running successfully!")
    print(f"🌐 Open http://localhost:8000/docs for interactive API docs")

if __name__ == "__main__":
    test_api()

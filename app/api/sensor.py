from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import requests

from app.storage.memory import (
    sensor_values,
    analytics_output,
    control_targets
)
from app.core.analytics import compute_analytics
from app.core.llm import infer_control_targets

router = APIRouter()

# =====================================================
# CONFIG
# =====================================================
WINDOW_SIZE = 30
FUZZY_SERVER_URL = "https://e479224043bf.ngrok-free.app/run-fuzzy"


# =====================================================
# FLEXIBLE REQUEST SCHEMA
# =====================================================
class SensorPayload(BaseModel):
    temp: Optional[float] = None        # streaming mode
    values: Optional[List[float]] = None  # batch mode


# =====================================================
# SENSOR INGESTION ENDPOINT
# =====================================================
@router.post("/sensor/data")
def receive_sensor_data(payload: SensorPayload):

    # =====================================================
    # MODE 1️⃣: BATCH INPUT (360 values at once)
    # =====================================================
    if payload.values is not None:

        if len(payload.values) != WINDOW_SIZE:
            raise HTTPException(
                status_code=400,
                detail=f"Batch mode requires exactly {WINDOW_SIZE} values"
            )

        window = payload.values.copy()

        print(f"📦 Received batch input of {len(window)} samples")

    # =====================================================
    # MODE 2️⃣: STREAMING INPUT (one value at a time)
    # =====================================================
    elif payload.temp is not None:

        sensor_values.append(payload.temp)

        print(f"📥 Received sensor value: {payload.temp}")
        print(f"📊 Current buffer size: {len(sensor_values)}")

        if len(sensor_values) < WINDOW_SIZE:
            return {
                "status": "collecting",
                "mode": "streaming",
                "received": payload.temp,
                "current_window_size": len(sensor_values)
            }

        window = sensor_values.copy()
        sensor_values.clear()

        print("📦 Streaming window completed")

    # =====================================================
    # INVALID PAYLOAD
    # =====================================================
    else:
        raise HTTPException(
            status_code=400,
            detail="Payload must contain either 'temp' or 'values'"
        )

    # =====================================================
    # 1️⃣ DETERMINISTIC ANALYTICS
    # =====================================================
    analytics = compute_analytics(window)
    analytics_output.clear()
    analytics_output.update(analytics)

    print("\n================ SENSOR ANALYTICS (MATH) ================")
    for k, v in analytics.items():
        print(f"{k:25s}: {v}")

    # =====================================================
    # 2️⃣ SENSORLM (HYBRID LLM)
    # =====================================================
    llm_out = infer_control_targets(analytics)
    control_targets.clear()
    control_targets.update(llm_out)

    print("\n================ SENSORLM OUTPUT ================")
    for k, v in llm_out.items():
        print(f"{k:25s}: {v}")

    # =====================================================
    # 3️⃣ BUILD FUZZY PAYLOAD
    # =====================================================
    reference_stream = {
        "time": list(range(len(window))),
        "values": window
    }

    fuzzy_payload = {
        "reference_stream": reference_stream,
        "control_targets": {
            "Ts_des": llm_out["Ts_des"],
            "PM_des": llm_out["PM_des"]
        }
    }

    print("\n================ SENDING TO FUZZY SERVER ================")
    print(fuzzy_payload)

    try:
        response = requests.post(
            FUZZY_SERVER_URL,
            json=fuzzy_payload,
            timeout=5
        )
        print("✅ Fuzzy server response:", response.status_code)
    except Exception as e:
        print("⚠️ Fuzzy server unreachable:", e)

    print("\n=========================================================\n")

    # =====================================================
    # RESPONSE
    # =====================================================
    return {
        "status": "processed",
        "mode": "batch" if payload.values is not None else "streaming",
        "window_size": WINDOW_SIZE,
        "Ts_des": llm_out["Ts_des"],
        "PM_des": llm_out["PM_des"]
    }

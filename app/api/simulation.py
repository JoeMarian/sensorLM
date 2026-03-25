from fastapi import APIRouter, HTTPException
import requests
import app.storage.memory as memory
from app.core.loop_selector import select_best_loop

router = APIRouter()

TEAMMATE_WEBHOOK_URL = "https://aeae89c27d8b.ngrok-free.app/webhook/control/updated-fis"


@router.post("/simulation/loops")
def receive_simulation(payload: dict):
    """
    Accepts BOTH payload formats:

    Format A:
    {
        "timestamp": "...",
        "metrics": {
            "loop1": {...},
            "loop2": {...}
        }
    }

    Format B:
    {
        "loop1": {...},
        "loop2": {...}
    }
    """

    # -------------------------------
    # 1️⃣ Normalize payload structure
    # -------------------------------
    metrics = payload["metrics"] if "metrics" in payload else payload

    if "loop1" not in metrics or "loop2" not in metrics:
        raise HTTPException(
            status_code=400,
            detail="Payload must contain loop1 and loop2"
        )

    loop1 = metrics["loop1"]
    loop2 = metrics["loop2"]

    # -------------------------------
    # 2️⃣ Store simulation loops
    # -------------------------------
    memory.simulation_loops.clear()
    memory.simulation_loops["loop1"] = loop1
    memory.simulation_loops["loop2"] = loop2

    # -------------------------------
    # 3️⃣ Select best loop
    # -------------------------------
    best = select_best_loop(loop1, loop2)

    print("\n================ LOOP SELECTION =================")
    print(f"Selected best loop: {best}")
    print("=================================================\n")

    # -------------------------------
    # 4️⃣ Extract FULL FIS content
    # -------------------------------
    ruleset = metrics[best].get("ruleset", {})
    full_fis_content = ruleset.get("content")

    if not full_fis_content:
        raise HTTPException(
            status_code=400,
            detail=f"ruleset.content missing in {best}"
        )

    # Save locally
    memory.final_fis_content = full_fis_content

    # -------------------------------
    # 5️⃣ PUSH UPDATED FIS TO TEAMMATE 🔥
    # -------------------------------
    webhook_payload = {
        "selected_loop": best,
        "fis_content": full_fis_content
    }

    try:
        resp = requests.post(
            TEAMMATE_WEBHOOK_URL,
            json=webhook_payload,
            timeout=5
        )
        print("📡 Webhook sent → status:", resp.status_code)

    except Exception as e:
        print("⚠️ Failed to notify teammate:", e)

    # -------------------------------
    # 6️⃣ Return response
    # -------------------------------
    return {
        "status": "success",
        "selected_loop": best,
        "fis_sent_to_teammate": True
    }


@router.get("/control/updated-fis")
def get_updated_fis():
    return {
        "content": memory.final_fis_content
    }

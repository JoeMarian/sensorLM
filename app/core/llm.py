from ollama import Client
import json

client = Client()
MODEL_NAME = "gemma:2b"


# --------------------------------------------------
# 1️⃣ Deterministic baseline (CONTROL THEORY)
# --------------------------------------------------
def baseline_control_targets(analytics: dict):
    sse = analytics.get("steady_state_error", 0.0)
    osc = analytics.get("oscillation_index", 0.0)
    var = analytics.get("variance", 0.0)
    dT = analytics.get("dT_dt", 0.0)

    # ---- Settling time baseline
   
    Ts = 1.2

    if sse > 25:
        Ts += 0.4
    elif sse > 15:
        Ts += 0.2

    if var < 1.0 and osc == 0:
        Ts -= 0.3

    if dT < 0:
        Ts += 0.2

    Ts = min(max(Ts, 0.3), 2.0)

    # ---- Phase margin baseline

    PM = 55.0

    if osc > 0:
        PM += 10

    if sse > 15:
        PM += 5

    if var < 1.0:
        PM -= 5

    PM = min(max(PM, 45), 75)

    return Ts, PM


# --------------------------------------------------
# 2️⃣ Hybrid SensorLM (SAFE + GUARANTEED)
# --------------------------------------------------
def infer_control_targets(analytics: dict):
    Ts_base, PM_base = baseline_control_targets(analytics)

    prompt = f"""
You are SensorLM, an expert control-systems intelligence agent.

Sensor analytics (DO NOT recompute):
{json.dumps(analytics, indent=2)}

Baseline control targets:
- Ts_base = {Ts_base:.2f} seconds
- PM_base = {PM_base:.1f} degrees

Rules:
- Ts_des ∈ [0.3, 2.0]
- PM_des ∈ [45, 75]
- Ts_des within ±20% of Ts_base
- PM_des within ±10° of PM_base
- Increase PM if oscillation exists
- Increase Ts if steady-state error is high
- Never output anything except valid JSON

Return STRICT JSON:
{{
  "Ts_des": <float>,
  "PM_des": <float>
}}
"""

    try:
        response = client.chat(
            model=MODEL_NAME,
            messages=[{"role": "user", "content": prompt}]
        )

        raw = response["message"]["content"]

        # ---------- JSON sanitization ----------
        start = raw.find("{")
        end = raw.rfind("}") + 1

        if start == -1 or end == -1:
            raise ValueError("LLM response is not JSON")

        clean_json = raw[start:end]
        result = json.loads(clean_json)

        Ts_des = float(result["Ts_des"])
        PM_des = float(result["PM_des"])

    except Exception as e:
        # ---------- SAFETY FALLBACK ----------
        print("⚠️ SensorLM fallback to baseline:", e)
        Ts_des, PM_des = Ts_base, PM_base

    # ---------- Final absolute clamp ----------
    Ts_des = min(max(Ts_des, 0.3), 2.0)
    PM_des = min(max(PM_des, 45), 75)

    return {
        "Ts_des": round(Ts_des, 2),
        "PM_des": round(PM_des, 1)
    }

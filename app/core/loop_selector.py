from ollama import Client
import json

client = Client()
MODEL_NAME = "gemma:2b"

# -------------------------------
# Default penalties (tunable)
# -------------------------------
DEFAULT_OVERSHOOT = 100.0
DEFAULT_SSE = 100.0
DEFAULT_SETTLING = 20.0


# --------------------------------------------------
# Utility: safe metric fetch
# --------------------------------------------------
def safe(value, default):
    return default if value is None else value


# --------------------------------------------------
# 1️⃣ Deterministic stability filter
# --------------------------------------------------
def is_stable(loop):
    """
    Hard stability checks based on control theory.
    Any loop failing here is considered unsafe.
    """
    m = loop.get("metrics", {})

    overshoot = safe(m.get("overshoot"), DEFAULT_OVERSHOOT)
    sse = safe(m.get("steady_state_error"), DEFAULT_SSE)
    settling_time = m.get("settling_time")

    # Excessive overshoot → unstable
    if overshoot > 10:
        return False

    # Large steady-state error → poor regulation
    if sse > 30:
        return False

    # No settling time → system did not converge
    if settling_time is None:
        return False

    return True


# --------------------------------------------------
# 2️⃣ Deterministic numeric scoring
# --------------------------------------------------
def score_loop(loop):
    """
    Lower score = better loop.
    Missing values are penalized.
    """
    m = loop.get("metrics", {})

    overshoot = safe(m.get("overshoot"), DEFAULT_OVERSHOOT)
    sse = safe(m.get("steady_state_error"), DEFAULT_SSE)
    settling_time = safe(m.get("settling_time"), DEFAULT_SETTLING)

    score = (
        0.5 * overshoot +
        0.3 * sse +
        0.2 * settling_time
    )

    return score


# --------------------------------------------------
# 3️⃣ LLM tie-breaker (ONLY if needed)
# --------------------------------------------------
def llm_tie_breaker(loop1, loop2):
    """
    Used ONLY when deterministic scores are very close.
    Includes safety fallback.
    """
    def summarize(loop):
        m = loop.get("metrics", {})
        return {
            "overshoot": safe(m.get("overshoot"), DEFAULT_OVERSHOOT),
            "settling_time": safe(m.get("settling_time"), DEFAULT_SETTLING),
            "steady_state_error": safe(m.get("steady_state_error"), DEFAULT_SSE)
        }

    summary = {
        "loop1": summarize(loop1),
        "loop2": summarize(loop2)
    }

    prompt = f"""
You are SensorLM acting as a control performance evaluator.

Two control loops have already passed stability checks.
Their performance metrics are provided below.

Metrics:
{json.dumps(summary, indent=2)}

Decision guidance:ß
- Prefer lower overshoot
- Prefer lower steady-state error
- Prefer faster settling time ONLY if overshoot is low

Return STRICT JSON ONLY:
{{
  "selected_loop": "loop1" or "loop2"
}}
"""

    try:
        response = client.chat(
            model=MODEL_NAME,
            messages=[{"role": "user", "content": prompt}]
        )

        raw = response["message"]["content"]

        # --- Safe JSON extraction
        start = raw.find("{")
        end = raw.rfind("}") + 1
        clean_json = raw[start:end]

        return json.loads(clean_json)["selected_loop"]

    except Exception as e:
        # Fallback: deterministic choice
        print("⚠️ LLM tie-breaker failed, fallback used:", e)
        return "loop1"


# --------------------------------------------------
# 4️⃣ Hybrid selector (MAIN ENTRY)
# --------------------------------------------------
def select_best_loop(loop1, loop2):
    """
    Final hybrid loop selection logic.
    """

    stable1 = is_stable(loop1)
    stable2 = is_stable(loop2)

    # --- Hard stability decisions
    if stable1 and not stable2:
        return "loop1"

    if stable2 and not stable1:
        return "loop2"

    # --- If both unstable → choose lower overshoot
    if not stable1 and not stable2:
        o1 = safe(loop1.get("metrics", {}).get("overshoot"), DEFAULT_OVERSHOOT)
        o2 = safe(loop2.get("metrics", {}).get("overshoot"), DEFAULT_OVERSHOOT)
        return "loop1" if o1 < o2 else "loop2"

    # --- Deterministic scoring
    score1 = score_loop(loop1)
    score2 = score_loop(loop2)

    # --- Clear numeric winner
    if abs(score1 - score2) > 1.0:
        return "loop1" if score1 < score2 else "loop2"

    # --- Very close → LLM tie-breaker
    return llm_tie_breaker(loop1, loop2)

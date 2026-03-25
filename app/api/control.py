from fastapi import APIRouter
from app.storage.memory import control_targets

router = APIRouter()

@router.get("/control/targets")
def get_control_targets():
    return {
        "Ts_des": control_targets.get("Ts_des"),
        "PM_des": control_targets.get("PM_des")
    }

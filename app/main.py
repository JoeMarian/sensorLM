from fastapi import FastAPI
from app.api import sensor, control, simulation

app = FastAPI(title="SensorLM")

app.include_router(sensor.router)
app.include_router(control.router)
app.include_router(simulation.router)

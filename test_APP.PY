from fastapi import FastAPI

app = FastAPI()


@app.get("/api/dashboard")
def dashboard():
	return {"status": "ok", "open_alerts": 0, "flagged_exposure": 0, "events": []}
from fastapi import FastAPI

app = FastAPI()

@app.get("/api/dashboard")
def dashboard():
    return {"status": "ok", "open_alerts": 0, "flagged_exposure": 0, "events": []}
    
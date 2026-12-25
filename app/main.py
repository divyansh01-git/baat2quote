from fastapi import FastAPI

app = FastAPI(title="Baat2Quote API")


@app.get("/")
def home():
    return {
        "message": "Welcome to Baat2Quote",
        "status": "running"
    }
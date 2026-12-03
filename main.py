from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def home():
    return {"message": "Financial Rating AI is working!"}
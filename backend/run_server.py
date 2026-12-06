"""Production runner for PM2."""
import os
import uvicorn

if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "4008"))
    uvicorn.run("app.main:app", host=host, port=port)

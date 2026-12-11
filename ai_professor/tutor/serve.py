"""Run only the UE 101 tutor.

From the repo root:

    python -m ai_professor.tutor.serve
"""

from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ai_professor.api.routes.tutor import router

app = FastAPI(title="HEP UE 101 tutor", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router, prefix="/api/v1/tutor")


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "ue-101-tutor"}


def main() -> None:
    import uvicorn

    host = os.getenv("API_HOST", "127.0.0.1")
    port = int(os.getenv("API_PORT", "8000"))
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()

"""
Main FastAPI application for AI Professor platform.
"""

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
import structlog
import uvicorn
import os

# Import centralized configuration
try:
    from config import get_config
    config = get_config()
    CONFIG_AVAILABLE = True
except ImportError:
    CONFIG_AVAILABLE = False
    from dotenv import load_dotenv
    load_dotenv()

# Import route modules
from ai_professor.api.routes import chat, documents, modules, anchor_chat, quiz_chat, internship, tutor

logger = structlog.get_logger(__name__)

# Create FastAPI app
app = FastAPI(
    title="AI Professor API",
    description="Read-only AI conversational platform for medical education using existing Pinecone knowledge base",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Get configuration from centralized config or environment variables
if CONFIG_AVAILABLE:
    # Use centralized configuration (PREFERRED)
    environment = config.environment
    api_host = config.api_host
    api_port = config.api_port
    log_level = config.log_level
    logger.info("Using centralized configuration for API settings")
else:
    # Fallback to direct environment variable reading
    environment = os.getenv("ENVIRONMENT", "development")
    api_host = os.getenv("API_HOST", "0.0.0.0")
    api_port = int(os.getenv("API_PORT", "8000"))
    log_level = os.getenv("LOG_LEVEL", "INFO")
    logger.warning("Centralized config not available, using direct environment variables")

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["*"]  # Configure appropriately for production
)


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup."""
    logger.info("Starting AI Professor API")

    # Initialize database connections
    # Initialize vector store
    # Setup monitoring

    logger.info("AI Professor API started successfully")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown."""
    logger.info("Shutting down AI Professor API")


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "environment": environment
    }


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "message": "Welcome to AI Professor API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health"
    }


# Include route modules
app.include_router(chat.router, prefix="/api/v1/chat", tags=["chat"])
app.include_router(documents.router, prefix="/api/v1/search", tags=["search"])
app.include_router(modules.router, prefix="/api/v1/modules", tags=["modules"])
app.include_router(anchor_chat.router, prefix="/api/v1/chat/anchor", tags=["anchor-chat"])
app.include_router(quiz_chat.router, prefix="/api/v1/chat/quiz", tags=["quiz-chat"])
app.include_router(internship.router, prefix="/api/v1/internship", tags=["internship"])
app.include_router(tutor.router, prefix="/api/v1/tutor", tags=["tutor"])

# QA routes are included in chat.router under /api/v1/chat/qa/


if __name__ == "__main__":
    uvicorn.run(
        "ai_professor.api.main:app",
        host=api_host,
        port=api_port,
        reload=environment == "development",
        log_level=log_level.lower()
    )
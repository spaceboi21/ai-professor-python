#!/usr/bin/env python3
"""
Server Startup Script for AI Professor Platform.
Works for both development and production environments.
"""

import uvicorn
from config import config, log_startup_info

def main():
    """Start the AI Professor server."""
    
    # Setup logging based on environment
    config.setup_logging()
    
    # Log startup information
    log_startup_info()
    
    # Get uvicorn configuration
    uvicorn_config = config.get_uvicorn_config()
    
    # Start the server
    uvicorn.run(
        "ai_professor.api.main:app",
        **uvicorn_config
    )


if __name__ == "__main__":
    main() 
"""
Configuration Management for AI Professor Platform.
Works for both development and production environments.
"""

import os
import warnings
import structlog
from typing import Dict, Any, Optional
from dotenv import load_dotenv

# Suppress specific warnings that are not critical
warnings.filterwarnings("ignore", message="torch.utils._pytree._register_pytree_node is deprecated")
warnings.filterwarnings("ignore", message="`resume_download` is deprecated")
warnings.filterwarnings("ignore", category=FutureWarning, module="huggingface_hub")
warnings.filterwarnings("ignore", message="Failed to initialize NumPy: _ARRAY_API not found")
warnings.filterwarnings("ignore", message="A module that was compiled using NumPy 1.x cannot be run in NumPy 2")

# Load environment variables
load_dotenv()

logger = structlog.get_logger(__name__)


class Config:
    """Unified configuration for development and production."""
    
    def __init__(self):
        """Initialize configuration from environment variables."""
        
        # Environment Detection
        self.environment = os.getenv("ENVIRONMENT", "development")
        self.is_production = self.environment.lower() == "production"
        
        # Core API Configuration
        self.api_host = os.getenv("API_HOST", "0.0.0.0" if self.is_production else "127.0.0.1")
        self.api_port = int(os.getenv("API_PORT", "8000"))
        self.log_level = os.getenv("LOG_LEVEL", "INFO" if self.is_production else "DEBUG")
        
        # OpenAI Configuration
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "")
        self.default_chat_model = os.getenv("DEFAULT_CHAT_MODEL", "gpt-4o")
        self.default_embedding_model = os.getenv("DEFAULT_EMBEDDING_MODEL", "text-embedding-3-small")
        
        # Pinecone Configuration
        self.pinecone_api_key = os.getenv("PINECONE_API_KEY", "")
        self.pinecone_index_name = os.getenv("PINECONE_INDEX_NAME", "ai-professor-vectors")
        
        # Multi-index support for different content types
        self.clinical_index_name = os.getenv("CLINICAL_INDEX_NAME", "clinical-scientific-corpus")
        self.literary_index_name = os.getenv("LITERARY_INDEX_NAME", "literary-philosophical-corpus")
        
        # AWS S3 Configuration for Document Storage
        self.aws_access_key_id = os.getenv("AWS_ACCESS_KEY_ID", "")
        self.aws_secret_access_key = os.getenv("AWS_SECRET_ACCESS_KEY", "")
        self.aws_s3_bucket_name = os.getenv("AWS_S3_BUCKET_NAME", "")
        self.aws_region = os.getenv("AWS_REGION", "us-east-1")
        
        # Index selection strategy
        self.enable_multi_index = os.getenv("ENABLE_MULTI_INDEX", "true").lower() == "true"
        self.default_index = os.getenv("DEFAULT_INDEX", "clinical")  # clinical, literary, or auto
        
        # Knowledge Base Settings
        self.strict_knowledge_base = os.getenv("STRICT_KNOWLEDGE_BASE", "true" if self.is_production else "false").lower() == "true"
        self.knowledge_base_min_similarity = float(os.getenv("KNOWLEDGE_BASE_MIN_SIMILARITY", "0.7" if self.is_production else "0.4"))
        self.knowledge_base_min_docs = int(os.getenv("KNOWLEDGE_BASE_MIN_DOCS", "1"))
        
        # Performance Configuration
        self.max_concurrent_requests = int(os.getenv("MAX_CONCURRENT_REQUESTS", "10" if self.is_production else "5"))
        self.request_timeout = int(os.getenv("REQUEST_TIMEOUT", "30"))
        self.retry_attempts = int(os.getenv("RETRY_ATTEMPTS", "3"))
        self.vector_search_top_k = int(os.getenv("VECTOR_SEARCH_TOP_K", "20"))
        
        # Security Configuration
        self.secret_key = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
        
        # Development Features
        self.debug_mode = os.getenv("DEBUG", "true" if not self.is_production else "false").lower() == "true"
        self.skip_patient_scenario_validation = os.getenv("SKIP_PATIENT_SCENARIO_VALIDATION", "false").lower() == "true"
        
        # Validation
        self._validate_config()
    
    def _validate_config(self) -> None:
        """Validate essential configuration."""
        errors = []
        
        # Check required keys for production
        if self.is_production:
            if not self.pinecone_api_key:
                errors.append("PINECONE_API_KEY is required for production")
            if not self.openai_api_key:
                errors.append("OPENAI_API_KEY is required for production")
            if self.secret_key == "dev-secret-key-change-in-production":
                errors.append("SECRET_KEY must be changed for production")
        
        # Basic validation for all environments
        if not self.pinecone_index_name:
            errors.append("PINECONE_INDEX_NAME cannot be empty")
        
        if errors:
            logger.error("Configuration validation failed", errors=errors)
            if self.is_production:
                raise ValueError(f"Configuration errors: {', '.join(errors)}")
            else:
                logger.warning("Configuration warnings (development mode)", warnings=errors)
    
    def get_uvicorn_config(self) -> Dict[str, Any]:
        """Get uvicorn server configuration."""
        return {
            "host": self.api_host,
            "port": self.api_port,
            "log_level": self.log_level.lower(),
            "access_log": True,
            "reload": not self.is_production,  # Auto-reload for development
            "workers": 1,  # Always use 1 worker (Redis handles concurrency)
            "timeout_keep_alive": 120,  # Increase keep-alive timeout
            "limit_concurrency": 100,  # Limit concurrent requests
            "backlog": 2048,  # Connection backlog
        }
    
    def setup_logging(self) -> None:
        """Configure structured logging based on environment."""
        if self.is_production:
            # Production: JSON logging
            structlog.configure(
                processors=[
                    structlog.stdlib.filter_by_level,
                    structlog.stdlib.add_logger_name,
                    structlog.stdlib.add_log_level,
                    structlog.stdlib.PositionalArgumentsFormatter(),
                    structlog.processors.TimeStamper(fmt="iso"),
                    structlog.processors.StackInfoRenderer(),
                    structlog.processors.format_exc_info,
                    structlog.processors.UnicodeDecoder(),
                    structlog.processors.JSONRenderer()
                ],
                context_class=dict,
                logger_factory=structlog.stdlib.LoggerFactory(),
                wrapper_class=structlog.stdlib.BoundLogger,
                cache_logger_on_first_use=True,
            )
        else:
            # Development: Human-readable logging
            structlog.configure(
                processors=[
                    structlog.stdlib.filter_by_level,
                    structlog.stdlib.add_logger_name,
                    structlog.stdlib.add_log_level,
                    structlog.stdlib.PositionalArgumentsFormatter(),
                    structlog.processors.TimeStamper(fmt="%Y-%m-%d %H:%M:%S"),
                    structlog.processors.StackInfoRenderer(),
                    structlog.processors.format_exc_info,
                    structlog.processors.UnicodeDecoder(),
                    structlog.dev.ConsoleRenderer(colors=True)
                ],
                context_class=dict,
                logger_factory=structlog.stdlib.LoggerFactory(),
                wrapper_class=structlog.stdlib.BoundLogger,
                cache_logger_on_first_use=True,
            )


# Global configuration instance
config = Config()


def get_config() -> Config:
    """Get the global configuration instance."""
    return config


def log_startup_info() -> None:
    """Log startup information."""
    logger.info(
        "🚀 AI Professor Platform Starting",
        environment=config.environment,
        host=config.api_host,
        port=config.api_port,
        debug=config.debug_mode,
        pinecone_index=config.pinecone_index_name,
        strict_kb=config.strict_knowledge_base
    ) 
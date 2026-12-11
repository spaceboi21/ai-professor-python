#!/usr/bin/env python3
"""
Configuration Validation Script for AI Professor Platform.
Verifies that all environment variables are properly configured and validated.
"""

import os
import sys
from typing import Dict, List, Any
import structlog
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure basic logging for validation
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="%Y-%m-%d %H:%M:%S"),
        structlog.dev.ConsoleRenderer(colors=True)
    ],
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


def validate_environment_variables() -> Dict[str, Any]:
    """Validate all required environment variables."""
    
    logger.info("🔍 Validating environment variables configuration...")
    
    validation_results = {
        "valid": True,
        "errors": [],
        "warnings": [],
        "environment": os.getenv("ENVIRONMENT", "development"),
        "using_centralized_config": False
    }
    
    # Test centralized configuration import
    try:
        from config import get_config
        config = get_config()
        validation_results["using_centralized_config"] = True
        logger.info("✅ Centralized configuration loaded successfully")
        
        # Validate through centralized config
        return validate_centralized_config(config, validation_results)
        
    except Exception as e:
        logger.error("❌ Failed to load centralized configuration", error=str(e))
        validation_results["errors"].append(f"Centralized config import failed: {str(e)}")
        
        # Fallback to direct environment variable validation
        return validate_direct_environment_variables(validation_results)


def validate_centralized_config(config, validation_results: Dict[str, Any]) -> Dict[str, Any]:
    """Validate configuration through centralized config system."""
    
    logger.info("📋 Validating through centralized configuration system...")
    
    # Check if validation already ran during config initialization
    environment = config.environment
    is_production = config.is_production
    
    logger.info(f"🌍 Environment: {environment}")
    logger.info(f"🏭 Production mode: {is_production}")
    
    # Core validation checks
    validation_checks = [
        ("PINECONE_API_KEY", config.pinecone_api_key, True),
        ("PINECONE_INDEX_NAME", config.pinecone_index_name, True),
        ("OPENAI_API_KEY", config.openai_api_key, is_production),
        ("SECRET_KEY", config.secret_key, True),
        ("DEFAULT_CHAT_MODEL", config.default_chat_model, False),
        ("STRICT_KNOWLEDGE_BASE", str(config.strict_knowledge_base), False),
    ]
    
    for var_name, var_value, is_required in validation_checks:
        if is_required and not var_value:
            validation_results["errors"].append(f"{var_name} is required but not set")
            validation_results["valid"] = False
        elif is_required and var_name == "SECRET_KEY" and var_value == "dev-secret-key-change-in-production" and is_production:
            validation_results["errors"].append("SECRET_KEY must be changed for production")
            validation_results["valid"] = False
        elif var_value:
            if var_name in ["PINECONE_API_KEY", "OPENAI_API_KEY"]:
                logger.info(f"✅ {var_name}: {'*' * min(len(str(var_value)), 8)}...")
            else:
                logger.info(f"✅ {var_name}: {var_value}")
        else:
            logger.info(f"⚠️  {var_name}: Not set (optional)")
    
    # Additional configuration checks
    logger.info(f"📊 Knowledge base settings:")
    logger.info(f"   - Strict mode: {config.strict_knowledge_base}")
    logger.info(f"   - Min similarity: {config.knowledge_base_min_similarity}")
    logger.info(f"   - Min documents: {config.knowledge_base_min_docs}")
    
    return validation_results


def validate_direct_environment_variables(validation_results: Dict[str, Any]) -> Dict[str, Any]:
    """Validate environment variables directly (fallback method)."""
    
    logger.warning("⚠️  Using fallback direct environment variable validation")
    
    environment = os.getenv("ENVIRONMENT", "development")
    is_production = environment.lower() == "production"
    
    required_vars = [
        "PINECONE_API_KEY",
        "PINECONE_INDEX_NAME"
    ]
    
    if is_production:
        required_vars.extend(["OPENAI_API_KEY", "SECRET_KEY"])
    
    for var in required_vars:
        value = os.getenv(var)
        if not value:
            validation_results["errors"].append(f"{var} is required but not set")
            validation_results["valid"] = False
        else:
            if var in ["PINECONE_API_KEY", "OPENAI_API_KEY"]:
                logger.info(f"✅ {var}: {'*' * min(len(value), 8)}...")
            else:
                logger.info(f"✅ {var}: {value}")
    
    # Check SECRET_KEY in production
    secret_key = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    if is_production and secret_key == "dev-secret-key-change-in-production":
        validation_results["errors"].append("SECRET_KEY must be changed for production")
        validation_results["valid"] = False
    
    return validation_results


def test_agent_configuration():
    """Test that agents can load configuration properly."""
    
    logger.info("🤖 Testing agent configuration loading...")
    
    try:
        # Test supervisor agent
        from ai_professor.agents.supervisor_agent import SupervisorAgent
        supervisor = SupervisorAgent()
        logger.info("✅ SupervisorAgent: Configuration loaded successfully")
    except Exception as e:
        logger.error("❌ SupervisorAgent: Failed to load configuration", error=str(e))
        return False
    
    try:
        # Test professor agent
        from ai_professor.agents.professor_agent import ProfessorAgent
        professor = ProfessorAgent()
        logger.info("✅ ProfessorAgent: Configuration loaded successfully")
    except Exception as e:
        logger.error("❌ ProfessorAgent: Failed to load configuration", error=str(e))
        return False
    
    try:
        # Test patient agent (requires parameters)
        from ai_professor.agents.patient_agent import PatientAgent
        patient = PatientAgent("Test Module", "Test Description", "Test Scenario")
        logger.info("✅ PatientAgent: Configuration loaded successfully")
    except Exception as e:
        logger.error("❌ PatientAgent: Failed to load configuration", error=str(e))
        return False
    
    return True


def main():
    """Main validation function."""
    
    print("🎓 AI Professor Platform - Configuration Validation")
    print("=" * 60)
    
    # Validate environment variables
    results = validate_environment_variables()
    
    # Test agent configuration
    agents_valid = test_agent_configuration()
    
    # Print summary
    print("\n" + "=" * 60)
    print("📊 VALIDATION SUMMARY")
    print("=" * 60)
    
    print(f"Environment: {results['environment']}")
    print(f"Using centralized config: {results['using_centralized_config']}")
    print(f"Configuration valid: {results['valid'] and agents_valid}")
    
    if results["errors"]:
        print("\n❌ ERRORS:")
        for error in results["errors"]:
            print(f"   • {error}")
    
    if results["warnings"]:
        print("\n⚠️  WARNINGS:")
        for warning in results["warnings"]:
            print(f"   • {warning}")
    
    if results["valid"] and agents_valid:
        print("\n✅ All validations passed! Your configuration is properly set up.")
        return 0
    else:
        print("\n❌ Validation failed! Please fix the errors above.")
        return 1


if __name__ == "__main__":
    sys.exit(main()) 
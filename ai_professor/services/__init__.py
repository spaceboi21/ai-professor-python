"""
Internship services for AI Professor Platform.
"""

import structlog

logger = structlog.get_logger(__name__)

# Smart session manager loader - uses Redis if available, falls back to in-memory
def get_session_manager():
    """
    Get session manager instance.
    Tries Redis first (production), falls back to in-memory (development).
    """
    try:
        from ai_professor.services.redis_session_manager import get_redis_session_manager
        manager = get_redis_session_manager()
        logger.info("Using Redis session manager (production mode)")
        return manager
    except Exception as e:
        logger.warning(
            "Redis session manager not available, using in-memory sessions",
            error=str(e),
            fallback="in-memory"
        )
        from ai_professor.services.session_manager import get_session_manager as _memory_manager
        return _memory_manager()

# Import other services
from ai_professor.services.patient_simulator import PatientSimulator, get_patient_simulator
from ai_professor.services.therapist_simulator import TherapistSimulator, get_therapist_simulator
from ai_professor.services.supervisor_service import SupervisorService, get_supervisor_service
from ai_professor.services.case_ingestion_service import CaseIngestionService, get_case_ingestion_service
from ai_professor.services.case_retrieval_service import CaseRetrievalService, get_case_retrieval_service

__all__ = [
    "get_session_manager",
    "PatientSimulator",
    "get_patient_simulator",
    "TherapistSimulator",
    "get_therapist_simulator",
    "SupervisorService",
    "get_supervisor_service",
    "CaseIngestionService",
    "get_case_ingestion_service",
    "CaseRetrievalService",
    "get_case_retrieval_service",
]

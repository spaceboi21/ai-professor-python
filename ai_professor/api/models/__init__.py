"""
Pydantic models for AI Professor API.
"""

from ai_professor.api.models.internship_models import (
    # Patient models
    PatientProfile,
    ScenarioConfig,
    PatientInitializeRequest,
    PatientInitializeResponse,
    PatientMessageRequest,
    PatientMessageResponse,
    # Therapist models
    TherapistInitializeRequest,
    TherapistInitializeResponse,
    TherapistMessageRequest,
    TherapistMessageResponse,
    # Supervisor models
    SupervisorRealtimeTipsRequest,
    SupervisorRealtimeTipsResponse,
    GenerateFeedbackRequest,
    GenerateFeedbackResponse,
    # Session analysis models
    AnalyzeSessionRequest,
    AnalyzeSessionResponse,
    EndSessionRequest,
    EndSessionResponse,
)

__all__ = [
    "PatientProfile",
    "ScenarioConfig",
    "PatientInitializeRequest",
    "PatientInitializeResponse",
    "PatientMessageRequest",
    "PatientMessageResponse",
    "TherapistInitializeRequest",
    "TherapistInitializeResponse",
    "TherapistMessageRequest",
    "TherapistMessageResponse",
    "SupervisorRealtimeTipsRequest",
    "SupervisorRealtimeTipsResponse",
    "GenerateFeedbackRequest",
    "GenerateFeedbackResponse",
    "AnalyzeSessionRequest",
    "AnalyzeSessionResponse",
    "EndSessionRequest",
    "EndSessionResponse",
]


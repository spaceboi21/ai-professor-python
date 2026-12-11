"""
Pydantic models for Internship AI endpoints.
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from enum import Enum


class PatientOpenness(str, Enum):
    """Patient openness levels."""
    VERY_GUARDED = "very_guarded"
    GUARDED = "guarded"
    MODERATELY_FORTHCOMING = "moderately_forthcoming"
    OPEN = "open"
    VERY_OPEN = "very_open"


class ScenarioType(str, Enum):
    """Types of clinical scenarios."""
    INITIAL_CLINICAL_INTERVIEW = "initial_clinical_interview"
    FOLLOW_UP_SESSION = "follow_up_session"
    CRISIS_INTERVENTION = "crisis_intervention"
    ASSESSMENT_SESSION = "assessment_session"
    THERAPY_SESSION = "therapy_session"


class DifficultyLevel(str, Enum):
    """Difficulty levels for scenarios."""
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


class InterviewFocus(str, Enum):
    """Focus areas for clinical interviews."""
    ASSESSMENT_AND_DIAGNOSIS = "assessment_and_diagnosis"
    RAPPORT_BUILDING = "rapport_building"
    SYMPTOM_EXPLORATION = "symptom_exploration"
    TREATMENT_PLANNING = "treatment_planning"
    CRISIS_MANAGEMENT = "crisis_management"


# Patient Simulation Models
class PatientProfile(BaseModel):
    """Patient profile for simulation."""
    age: int
    gender: str
    name: str
    condition: str
    severity: str
    duration: str
    triggers: List[str]
    symptoms: List[str]
    history: str
    medication: str
    social_context: str


class ScenarioConfig(BaseModel):
    """Scenario configuration."""
    scenario_type: ScenarioType
    difficulty_level: DifficultyLevel
    interview_focus: InterviewFocus
    patient_openness: PatientOpenness


class PatientInitializeRequest(BaseModel):
    """Request to initialize patient simulation."""
    case_id: str
    patient_profile: PatientProfile
    scenario_config: ScenarioConfig


class InitialContext(BaseModel):
    """Initial context for patient session."""
    patient_state: str
    opening_statement: str
    key_symptoms_to_explore: List[str]
    suggested_approach: str


class PatientInitializeResponse(BaseModel):
    """Response from patient initialization."""
    session_id: str
    initial_context: InitialContext
    success: bool
    message: str


class MessageContext(BaseModel):
    """Context for message exchange."""
    message_number: int
    elapsed_time_minutes: int


class PatientMessageRequest(BaseModel):
    """Request to send message to patient."""
    session_id: str
    student_message: str
    context: MessageContext
    therapist_actions: Optional[List[str]] = Field(
        default_factory=list,
        description="Non-verbal actions taken by therapist (e.g., 'offered tissue', 'maintained eye contact', 'nodded supportively')"
    )


class ClinicalSignal(BaseModel):
    """Clinical signal detected in conversation."""
    signal_type: str
    description: str
    severity: str
    dsm5_relevance: str


class PatientMessageResponse(BaseModel):
    """
    Response from patient message.
    
    Enhanced with detailed observations for realistic clinical training:
    - somatic_sensations: Body-based symptoms patient describes
    - behavioral_observations: Categorized behavioral cues for systematic observation
    """
    patient_response: str
    clinical_signals: List[ClinicalSignal]
    emotional_state: str
    non_verbal_cues: List[str]
    somatic_sensations: List[str] = Field(default_factory=list, description="Body-based sensations described by patient")
    behavioral_observations: List[str] = Field(default_factory=list, description="Categorized behavioral observations")
    rapport_level: int
    success: bool
    message: str


# Therapist Simulation Models
class ConversationMessage(BaseModel):
    """Conversation message."""
    role: str
    content: str
    timestamp: str


class StudentContext(BaseModel):
    """Student context information."""
    student_id: str
    year_level: int
    previous_cases_completed: int


class TherapistInitializeRequest(BaseModel):
    """Request to initialize therapist session."""
    case_id: str
    session_history: List[ConversationMessage]
    student_context: StudentContext


class TherapistInitialContext(BaseModel):
    """Initial context for therapist session."""
    session_analysis: str
    areas_identified: List[str]
    therapist_greeting: str


class TherapistInitializeResponse(BaseModel):
    """Response from therapist initialization."""
    session_id: str
    initial_context: TherapistInitialContext
    success: bool
    message: str


class TherapistMessageRequest(BaseModel):
    """Request to send message to therapist."""
    session_id: str
    student_message: str


class TherapistMessageResponse(BaseModel):
    """Response from therapist message."""
    therapist_response: str
    pedagogical_insights: List[str]
    suggested_techniques: List[str]
    recommended_resources: List[str]
    success: bool
    message: str


# Supervisor Models
class SupervisorRealtimeTipsRequest(BaseModel):
    """Request for real-time supervisor tips."""
    session_id: str
    current_message: str
    conversation_history: List[ConversationMessage]


class SupervisorRealtimeTipsResponse(BaseModel):
    """Response with real-time tips."""
    should_show_tip: bool
    tip_content: Optional[str] = None
    tip_category: Optional[str] = None
    priority: Optional[str] = None
    reasoning: Optional[str] = None
    alternative_approach: Optional[str] = None
    success: bool
    message: str


class EvaluationCriterion(BaseModel):
    """Evaluation criterion."""
    criterion: str
    weight: int


class SessionData(BaseModel):
    """Session data for feedback generation."""
    messages: List[ConversationMessage]
    session_type: str
    started_at: str
    ended_at: str
    session_duration_minutes: int


class TechnicalAssessment(BaseModel):
    """Technical assessment details."""
    score: int
    details: str
    specific_feedback: Dict[str, Any]


class CommunicationAssessment(BaseModel):
    """Communication assessment details."""
    score: int
    details: str
    specific_feedback: Dict[str, Any]


class ClinicalReasoning(BaseModel):
    """Clinical reasoning assessment."""
    score: int
    details: str
    specific_feedback: Dict[str, Any]


class ComprehensiveFeedback(BaseModel):
    """Comprehensive feedback structure."""
    overall_score: int
    strengths: List[str]
    areas_for_improvement: List[str]
    technical_assessment: TechnicalAssessment
    communication_assessment: CommunicationAssessment
    clinical_reasoning: ClinicalReasoning
    generated_at: str


class GenerateFeedbackRequest(BaseModel):
    """Request to generate comprehensive feedback."""
    case_id: str
    session_data: SessionData
    evaluation_criteria: List[EvaluationCriterion]


class GenerateFeedbackResponse(BaseModel):
    """Response with comprehensive feedback."""
    feedback: ComprehensiveFeedback
    score: int
    percentile_rank: Optional[int] = None
    comparison: Optional[str] = None
    success: bool
    message: str


# Session Analysis Models
class SkillBreakdown(BaseModel):
    """Breakdown of skills."""
    rapport_building: int
    systematic_assessment: int
    clinical_reasoning: int
    communication: int
    empathy: int
    professionalism: int


class ConversationFlowAnalysis(BaseModel):
    """Analysis of conversation flow."""
    total_exchanges: int
    student_questions: int
    patient_responses: int
    open_ended_ratio: float
    empathic_responses: int
    average_response_time: str
    conversation_structure: str


class OverallPerformance(BaseModel):
    """Overall performance summary."""
    score: int
    level: str
    description: str


class AnalyzeSessionRequest(BaseModel):
    """Request to analyze session."""
    session_id: str
    session_transcript: List[ConversationMessage]
    evaluation_rubric: List[EvaluationCriterion]


class AnalyzeSessionResponse(BaseModel):
    """Response with session analysis."""
    overall_performance: OverallPerformance
    skill_breakdown: SkillBreakdown
    conversation_flow_analysis: ConversationFlowAnalysis
    recommendations: List[str]
    learning_objectives_met: List[str]
    learning_objectives_partial: List[str]
    learning_objectives_not_met: List[str]
    success: bool
    message: str


# End Session Models
class EndSessionRequest(BaseModel):
    """Request to end session."""
    session_id: str
    session_type: str


class EndSessionResponse(BaseModel):
    """Response from ending session."""
    success: bool
    message: str
    session_duration_minutes: Optional[int] = None
    total_messages: Optional[int] = None


# Session Lifecycle Models
class PauseSessionRequest(BaseModel):
    """Request to pause a session."""
    session_id: str


class PauseSessionResponse(BaseModel):
    """Response from pausing session."""
    success: bool
    message: str
    paused_at: Optional[str] = None
    can_resume_until: Optional[str] = None


class ResumeSessionRequest(BaseModel):
    """Request to resume a paused session."""
    session_id: str


class ResumeSessionResponse(BaseModel):
    """Response from resuming session."""
    success: bool
    message: str
    pause_duration_minutes: Optional[float] = None
    session_context: Optional[Dict[str, Any]] = None


class SessionStatusRequest(BaseModel):
    """Request to get session status."""
    session_id: str


class SessionStatusResponse(BaseModel):
    """Response with session status."""
    success: bool
    session_id: str
    state: str
    created_at: str
    last_accessed: str
    expires_at: str
    message_count: int
    is_resumable: bool
    metadata: Dict[str, Any]


# Case Ingestion Models
class CaseDocument(BaseModel):
    """Case document model."""
    url: str
    type: str = "application/pdf"
    name: str


class CaseIngestionRequest(BaseModel):
    """Request to ingest a case into Pinecone."""
    case_id: str
    case_title: str
    case_content: str
    case_documents: List[CaseDocument] = []
    metadata: dict = {}


class CaseIngestionResponse(BaseModel):
    """Response from case ingestion."""
    success: bool
    case_id: str
    chunks_created: Optional[int] = None
    documents_processed: Optional[int] = None
    vectors_uploaded: Optional[int] = None
    message: str
    error: Optional[str] = None


class CaseDeleteRequest(BaseModel):
    """Request to delete a case."""
    case_id: str


class CaseDeleteResponse(BaseModel):
    """Response from case deletion."""
    success: bool
    case_id: str
    message: str
    error: Optional[str] = None


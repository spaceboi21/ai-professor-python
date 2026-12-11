"""
Assessment Models for Post-Session Evaluation - Backend API Spec Compliant.

These models match the exact specification provided by the backend team.
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum


class CaseType(str, Enum):
    """Case type for internship steps."""
    ISOLATED = "isolated"  # Step 1: 5 distinct patients, 1 session each
    PROGRESSIVE = "progressive"  # Step 2: Same patient, EMDR protocol progression
    REALISTIC = "realistic"  # Step 3: Same patient, non-linear evolution


# ============================================================================
# ASSESSMENT CRITERIA MODELS
# ============================================================================

class AssessmentCriterion(BaseModel):
    """Single assessment criterion for evaluating student performance."""
    criterion_id: str = Field(..., description="Unique criterion ID (e.g., 'anamnesis')")
    name: str = Field(..., description="Criterion name (e.g., 'Anamnesis')")
    description: str = Field(..., description="What this criterion assesses")
    max_points: int = Field(..., ge=0, le=100, description="Maximum points for this criterion")
    reference_literature: str = Field(..., description="Literature reference (e.g., 'Shapiro EMDR Manual p.145-148')")
    ko_example: str = Field(..., description="Example of failure")
    ok_example: str = Field(..., description="Example of success")


class LiteratureReference(BaseModel):
    """Literature reference for assessment."""
    title: str = Field(..., description="Title (e.g., 'Shapiro EMDR Manual')")
    type: str = Field(..., description="Type: 'book', 'article', 'manual'")
    relevant_pages: str = Field(..., description="Relevant pages (e.g., 'p.145-150')")
    pinecone_namespace: str = Field(..., description="Pinecone namespace for vector search")
    priority: str = Field(..., description="'primary' or 'secondary'")


# ============================================================================
# SESSION DATA MODELS
# ============================================================================

class ConversationMessage(BaseModel):
    """Single conversation message."""
    role: str = Field(..., description="'student' or 'ai_patient'")
    content: str = Field(..., description="Full message text")
    timestamp: str = Field(..., description="ISO 8601 datetime string")


class SessionData(BaseModel):
    """Complete session data for assessment."""
    session_number: int = Field(..., description="Attempt number, starts at 1")
    duration_minutes: int = Field(..., description="Actual session duration")
    full_conversation: List[ConversationMessage] = Field(..., description="Complete transcript")
    started_at: str = Field(..., description="ISO 8601 datetime")
    ended_at: str = Field(..., description="ISO 8601 datetime")


class PreviousAttempt(BaseModel):
    """Previous attempt on same case."""
    attempt_number: int = Field(..., description="0 if first attempt")
    score: Optional[float] = Field(None, description="Score from previous attempt")
    key_mistakes: List[str] = Field(default_factory=list, description="Main mistakes from previous attempt")
    date: Optional[str] = Field(None, description="ISO 8601 datetime")


class CrossSessionMemory(BaseModel):
    """Student memory across all sessions."""
    total_sessions: int = Field(0, description="Total sessions completed")
    techniques_learned: List[str] = Field(default_factory=list, description="Techniques mastered")
    strengths_so_far: List[str] = Field(default_factory=list, description="Cumulative strengths")
    improvement_areas: List[str] = Field(default_factory=list, description="Ongoing improvement areas")
    average_score: float = Field(0.0, description="Average score across all sessions")


class StudentHistory(BaseModel):
    """Student history for evolution tracking."""
    previous_attempts_this_case: List[PreviousAttempt] = Field(default_factory=list)
    cross_session_memory: CrossSessionMemory = Field(default_factory=CrossSessionMemory)


class PatientBase(BaseModel):
    """Base patient information."""
    name: str = Field(..., description="Patient name")
    age: int = Field(..., description="Patient age")
    trauma_summary: str = Field(..., description="Complete trauma history summary")
    key_symptoms: List[str] = Field(..., description="Key symptoms list")
    current_sud_voc: Dict[str, Dict[str, Any]] = Field(..., description="Current SUD/VOC per target")


# ============================================================================
# ASSESSMENT OUTPUT MODELS
# ============================================================================

class CriterionScore(BaseModel):
    """Score and feedback for a single criterion."""
    criterion_id: str
    criterion_name: str
    points_earned: int = Field(..., description="Points earned")
    points_max: int = Field(..., description="Maximum possible points")
    percentage: float = Field(..., description="Percentage score (0-100)")
    feedback: str = Field(..., description="Detailed feedback for this criterion")
    evidence_from_conversation: List[str] = Field(default_factory=list, description="Quotes from transcript with message numbers")


class MemoryUpdate(BaseModel):
    """Updates to student memory."""
    techniques_observed: List[str] = Field(default_factory=list, description="EMDR techniques student used")
    student_skills_demonstrated: Dict[str, int] = Field(default_factory=dict, description="Skill name -> score (0-100)")
    areas_for_student_growth: List[str] = Field(default_factory=list, description="Growth areas")


class NextSteps(BaseModel):
    """Next steps and progression."""
    can_progress_to_next_case: bool = Field(..., description="Can student move to next case")
    retry_recommended: bool = Field(..., description="Should student retry this case")
    retry_reason: Optional[str] = Field(None, description="Reason for retry recommendation")
    suggested_case_next: Optional[str] = Field(None, description="Next case ID suggestion")


class ProcessingMetadata(BaseModel):
    """Processing metadata for monitoring."""
    processing_time_seconds: float
    conversation_length: int
    model_used: str
    prompt_tokens: int
    completion_tokens: int


class Assessment(BaseModel):
    """Main assessment object."""
    overall_score: int = Field(..., ge=0, le=100, description="Total score out of 100")
    grade: str = Field(..., description="Letter grade: A, B, C, D, F")
    pass_fail: str = Field(..., description="'PASS' or 'FAIL'")
    pass_threshold: int = Field(70, description="Minimum score to pass")
    criteria_scores: List[CriterionScore]
    strengths: List[str] = Field(..., description="Specific strengths with evidence")
    areas_for_improvement: List[str] = Field(..., description="Specific weaknesses with evidence")
    recommendations_next_session: List[str] = Field(..., description="Actionable recommendations")
    evolution_vs_previous_attempts: str = Field(..., description="Comparison with past attempts")
    literature_adherence: Dict[str, str] = Field(..., description="How well student followed each reference")


# ============================================================================
# REQUEST/RESPONSE MODELS
# ============================================================================

class ComprehensiveAssessmentRequest(BaseModel):
    """Request to generate comprehensive assessment."""
    case_id: str
    step: int = Field(..., ge=1, le=3, description="Internship step (1, 2, or 3)")
    case_type: CaseType
    student_id: str
    internship_id: str
    session_data: SessionData
    assessment_criteria: List[AssessmentCriterion]
    literature_references: List[LiteratureReference]
    student_history: StudentHistory
    patient_base: PatientBase


class ComprehensiveAssessmentResponse(BaseModel):
    """Response with generated assessment."""
    success: bool
    assessment: Optional[Assessment] = None
    memory_update: Optional[MemoryUpdate] = None
    next_steps: Optional[NextSteps] = None
    processing_metadata: Optional[ProcessingMetadata] = None
    error: Optional[str] = None
    message: Optional[str] = None
    degraded_mode: Optional[bool] = Field(None, description="True if fallback/simplified assessment used")


# ============================================================================
# PATIENT PROGRESSION MODELS (Steps 2-3)
# ============================================================================

class PatientState(BaseModel):
    """Patient state at a point in time."""
    sud: Optional[int] = Field(None, ge=0, le=10, description="Subjective Units of Distress")
    voc: Optional[int] = Field(None, ge=1, le=7, description="Validity of Cognition")
    safe_place_established: bool = False
    trauma_targets_resolved: List[str] = Field(default_factory=list)
    techniques_mastered: List[str] = Field(default_factory=list)


class ProgressionHistoryItem(BaseModel):
    """Single item in patient progression history."""
    case_id: str
    step: int
    sequence_in_step: int
    emdr_phase_focus: str = Field(..., description="e.g., 'Phase 1-2', 'Phase 3-4'")
    session_date: str = Field(..., description="ISO 8601 datetime")
    patient_state_before: PatientState
    patient_state_after: PatientState
    student_performance: Dict[str, Any] = Field(..., description="Score and pass/fail")


class PatientProgressionResponse(BaseModel):
    """Response for patient progression tracking."""
    success: bool
    patient_base_id: str
    student_id: str
    progression_history: List[ProgressionHistoryItem]
    current_case: str
    expected_patient_state: PatientState
    patient_narrative: str = Field(..., description="Description of patient evolution")


# ============================================================================
# MEMORY SAVE MODELS
# ============================================================================

class SaveAssessmentRequest(BaseModel):
    """Request to save assessment to memory."""
    case_id: str
    step: int = Field(..., ge=1, le=3)
    session_number: int = Field(..., ge=1)
    assessment_result: Dict[str, Any] = Field(..., description="Full assessment object")


class SaveAssessmentResponse(BaseModel):
    """Response from saving assessment."""
    success: bool
    memory_updated: bool
    total_assessments: int
    average_score_so_far: float
    progression_status: str = Field(..., description="'on_track', 'needs_improvement', 'excellent'")
    strengths_cumulative: List[str]
    improvement_areas_cumulative: List[str]

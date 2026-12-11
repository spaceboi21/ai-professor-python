"""
Internship AI routes for clinical interview simulations.
Provides 8 endpoints for patient, therapist, and supervisor interactions.
"""

from fastapi import APIRouter, HTTPException
import structlog
from datetime import datetime
from typing import Dict, List, Any, Optional

# Import models
from ai_professor.api.models.internship_models import (
    # Patient models
    PatientInitializeRequest,
    PatientInitializeResponse,
    InitialContext,
    PatientMessageRequest,
    PatientMessageResponse,
    ClinicalSignal,
    # Therapist models
    TherapistInitializeRequest,
    TherapistInitializeResponse,
    TherapistInitialContext,
    TherapistMessageRequest,
    TherapistMessageResponse,
    # Supervisor models
    SupervisorRealtimeTipsRequest,
    SupervisorRealtimeTipsResponse,
    GenerateFeedbackRequest,
    GenerateFeedbackResponse,
    ComprehensiveFeedback,
    TechnicalAssessment,
    CommunicationAssessment,
    ClinicalReasoning,
    # Session analysis models
    AnalyzeSessionRequest,
    AnalyzeSessionResponse,
    OverallPerformance,
    SkillBreakdown,
    ConversationFlowAnalysis,
    EndSessionRequest,
    EndSessionResponse,
    # Session lifecycle models
    PauseSessionRequest,
    PauseSessionResponse,
    ResumeSessionRequest,
    ResumeSessionResponse,
    SessionStatusRequest,
    SessionStatusResponse,
    # Case ingestion models
    CaseDocument,
    CaseIngestionRequest,
    CaseIngestionResponse,
    CaseDeleteRequest,
    CaseDeleteResponse
)

# Import assessment models
from ai_professor.api.models.assessment_models import (
    ComprehensiveAssessmentRequest,
    ComprehensiveAssessmentResponse,
    AssessmentCriterion,
    SaveAssessmentRequest,
    SaveAssessmentResponse,
    PatientProgressionResponse
)

# Import services (use package loader: Redis when available, else in-memory)
from ai_professor.services import get_session_manager
from ai_professor.services.patient_simulator import get_patient_simulator
from ai_professor.services.therapist_simulator import get_therapist_simulator
from ai_professor.services.supervisor_service import get_supervisor_service
from ai_professor.services.case_ingestion_service import get_case_ingestion_service
from ai_professor.services.case_retrieval_service import get_case_retrieval_service
from ai_professor.services.internship_memory_service import get_internship_memory_service
from ai_professor.services.assessment_service import get_assessment_service

logger = structlog.get_logger(__name__)
router = APIRouter()


# ============================================================================
# PATIENT SIMULATION ENDPOINTS
# ============================================================================

@router.post("/patient/initialize", response_model=PatientInitializeResponse)
async def initialize_patient_session(request: PatientInitializeRequest):
    """
    Initialize a new patient simulation session.
    
    This endpoint creates a new patient simulation with specific characteristics
    and returns the session ID along with initial context.
    """
    try:
        logger.info(
            "Initializing patient session",
            case_id=request.case_id,
            condition=request.patient_profile.condition
        )
        
        # Get services
        session_manager = get_session_manager()
        patient_simulator = get_patient_simulator()
        
        # Initialize patient simulation
        initial_context_data = await patient_simulator.initialize_patient_session(
            case_id=request.case_id,
            patient_profile=request.patient_profile.dict(),
            scenario_config=request.scenario_config.dict()
        )
        
        # Create session
        session_data = {
            "case_id": request.case_id,
            "patient_profile": request.patient_profile.dict(),
            "scenario_config": request.scenario_config.dict(),
            "emotional_state": initial_context_data["patient_state"],
            "rapport_level": initial_context_data.get("initial_rapport_level", 3)
        }
        
        session_id = session_manager.create_session("patient", session_data)
        
        # Add opening statement to conversation history
        session_manager.add_message(
            session_id=session_id,
            role="patient",
            content=initial_context_data["opening_statement"]
        )
        
        # Build response
        initial_context = InitialContext(
            patient_state=initial_context_data["patient_state"],
            opening_statement=initial_context_data["opening_statement"],
            key_symptoms_to_explore=initial_context_data["key_symptoms_to_explore"],
            suggested_approach=initial_context_data["suggested_approach"]
        )
        
        response = PatientInitializeResponse(
            session_id=session_id,
            initial_context=initial_context,
            success=True,
            message="Patient simulation initialized successfully"
        )
        
        logger.info("Patient session initialized successfully", session_id=session_id)
        return response
        
    except Exception as e:
        logger.error("Failed to initialize patient session", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to initialize patient session: {str(e)}")


@router.post("/patient/message", response_model=PatientMessageResponse)
async def send_patient_message(request: PatientMessageRequest):
    """
    Send a message to the patient and get response.
    
    This endpoint handles the conversation between student and virtual patient,
    generating realistic responses and identifying clinical signals.
    """
    try:
        logger.info(
            "Processing patient message",
            session_id=request.session_id,
            message_number=request.context.message_number
        )
        
        # Get services
        session_manager = get_session_manager()
        patient_simulator = get_patient_simulator()
        memory_service = get_internship_memory_service()
        
        # Retrieve session
        session = session_manager.get_session(request.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found or expired")
        
        # Get session data
        session_data = session["data"]
        conversation_history = session["conversation_history"]
        
        # Get internship memory context (if available)
        internship_memory_context = None
        internship_id = session_data.get("internship_id")
        user_id = session_data.get("user_id")
        patient_base_id = session_data.get("patient_base_id")  # PHASE 3: Patient identity for Steps 2-3
        step = session_data.get("step", 1)  # Internship step (1, 2, or 3)
        
        if internship_id and user_id:
            # For Steps 2-3, get patient-specific evolution context
            if step >= 2 and patient_base_id:
                logger.info(
                    "Retrieving patient evolution context (Steps 2-3)",
                    patient_base_id=patient_base_id,
                    step=step
                )
                internship_memory_context = patient_simulator.get_patient_evolution_context_formatted(
                    internship_id=internship_id,
                    user_id=user_id,
                    patient_base_id=patient_base_id
                )
                if internship_memory_context:
                    logger.debug(
                        "Patient evolution context retrieved",
                        patient_base_id=patient_base_id,
                        context_length=len(internship_memory_context)
                    )
                else:
                    logger.debug("First session with this patient", patient_base_id=patient_base_id)
            else:
                # For Step 1 (isolated cases), use general session memory
                internship_memory_context = memory_service.get_previous_sessions_context(
                    internship_id=internship_id,
                    user_id=user_id,
                    max_sessions=3  # Include last 3 sessions
                )
                logger.debug(
                    "General internship memory context retrieved",
                    internship_id=internship_id,
                    has_previous_sessions=bool(internship_memory_context)
                )
        
        # Add student message to history
        session_manager.add_message(
            session_id=request.session_id,
            role="student",
            content=request.student_message
        )
        
        # Generate patient response (with case_id, therapist actions, AND memory context)
        response_data = await patient_simulator.generate_patient_response(
            patient_profile=session_data["patient_profile"],
            scenario_config=session_data["scenario_config"],
            student_message=request.student_message,
            conversation_history=conversation_history,
            current_emotional_state=session_data["emotional_state"],
            current_rapport_level=session_data["rapport_level"],
            case_id=session_data.get("case_id"),  # Pass case_id for Pinecone retrieval
            therapist_actions=request.therapist_actions,  # Pass therapist actions
            internship_memory_context=internship_memory_context  # NEW: Pass memory context
        )
        
        # Update session state
        session_manager.update_session(
            session_id=request.session_id,
            updates={
                "data": {
                    "emotional_state": response_data["emotional_state"],
                    "rapport_level": response_data["rapport_level"]
                }
            }
        )
        
        # Add patient response to history
        session_manager.add_message(
            session_id=request.session_id,
            role="patient",
            content=response_data["patient_response"]
        )
        
        # Build response
        clinical_signals = [
            ClinicalSignal(**signal) for signal in response_data["clinical_signals"]
        ]
        
        response = PatientMessageResponse(
            patient_response=response_data["patient_response"],
            clinical_signals=clinical_signals,
            emotional_state=response_data["emotional_state"],
            non_verbal_cues=response_data["non_verbal_cues"],
            somatic_sensations=response_data.get("somatic_sensations", []),
            behavioral_observations=response_data.get("behavioral_observations", []),
            rapport_level=response_data["rapport_level"],
            success=True,
            message="Response generated successfully"
        )
        
        logger.info(
            "Patient message processed successfully",
            session_id=request.session_id,
            rapport_level=response_data["rapport_level"]
        )
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to process patient message", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to process message: {str(e)}")


# ============================================================================
# THERAPIST SIMULATION ENDPOINTS
# ============================================================================

@router.post("/therapist/initialize", response_model=TherapistInitializeResponse)
async def initialize_therapist_session(request: TherapistInitializeRequest):
    """
    Initialize a therapist consultation session.
    
    This endpoint creates a new therapist/supervisor consultation session
    based on the student's patient interview performance.
    """
    try:
        logger.info(
            "Initializing therapist session",
            case_id=request.case_id,
            student_id=request.student_context.student_id
        )
        
        # Get services
        session_manager = get_session_manager()
        therapist_simulator = get_therapist_simulator()
        
        # Convert session history to dict format
        session_history = [msg.dict() for msg in request.session_history]
        
        # Initialize therapist session
        initial_context_data = await therapist_simulator.initialize_therapist_session(
            case_id=request.case_id,
            session_history=session_history,
            student_context=request.student_context.dict()
        )
        
        # Create session
        session_data = {
            "case_id": request.case_id,
            "session_history": session_history,
            "student_context": request.student_context.dict()
        }
        
        session_id = session_manager.create_session("therapist", session_data)
        
        # Add greeting to conversation history
        session_manager.add_message(
            session_id=session_id,
            role="therapist",
            content=initial_context_data["therapist_greeting"]
        )
        
        # Build response
        initial_context = TherapistInitialContext(
            session_analysis=initial_context_data["session_analysis"],
            areas_identified=initial_context_data["areas_identified"],
            therapist_greeting=initial_context_data["therapist_greeting"]
        )
        
        response = TherapistInitializeResponse(
            session_id=session_id,
            initial_context=initial_context,
            success=True,
            message="Therapist session initialized successfully"
        )
        
        logger.info("Therapist session initialized successfully", session_id=session_id)
        return response
        
    except Exception as e:
        logger.error("Failed to initialize therapist session", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to initialize therapist session: {str(e)}")


@router.post("/therapist/message", response_model=TherapistMessageResponse)
async def send_therapist_message(request: TherapistMessageRequest):
    """
    Send a message to the therapist/supervisor.
    
    This endpoint handles consultation between student and virtual therapist,
    providing pedagogical guidance and clinical teaching.
    """
    try:
        logger.info(
            "Processing therapist message",
            session_id=request.session_id
        )
        
        # Get services
        session_manager = get_session_manager()
        therapist_simulator = get_therapist_simulator()
        
        # Retrieve session
        session = session_manager.get_session(request.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Session not found or expired")
        
        # Get session data
        session_data = session["data"]
        conversation_history = session["conversation_history"]
        
        # Add student message to history
        session_manager.add_message(
            session_id=request.session_id,
            role="student",
            content=request.student_message
        )
        
        # Generate therapist response
        response_data = await therapist_simulator.generate_therapist_response(
            student_message=request.student_message,
            session_history=session_data["session_history"],
            conversation_history=conversation_history,
            student_context=session_data["student_context"]
        )
        
        # Add therapist response to history
        session_manager.add_message(
            session_id=request.session_id,
            role="therapist",
            content=response_data["therapist_response"]
        )
        
        # Build response
        response = TherapistMessageResponse(
            therapist_response=response_data["therapist_response"],
            pedagogical_insights=response_data["pedagogical_insights"],
            suggested_techniques=response_data["suggested_techniques"],
            recommended_resources=response_data["recommended_resources"],
            success=True,
            message="Therapist response generated"
        )
        
        logger.info("Therapist message processed successfully", session_id=request.session_id)
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to process therapist message", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to process message: {str(e)}")


# ============================================================================
# SUPERVISOR ENDPOINTS
# ============================================================================

@router.post("/supervisor/realtime-tips", response_model=SupervisorRealtimeTipsResponse)
async def get_realtime_supervisor_tips(request: SupervisorRealtimeTipsRequest):
    """
    Get real-time supervisor tips during patient interview.
    
    **RESTRICTED TO SAFETY/ETHICAL ISSUES ONLY**
    
    This endpoint now ONLY provides tips for critical safety/ethical concerns:
    - Suicide risk assessment
    - Self-harm indicators
    - Ethical boundary violations
    - Immediate safety concerns
    
    Pedagogical feedback is provided at session end via comprehensive assessment.
    """
    try:
        logger.info(
            "Generating realtime tip (safety-only mode)",
            session_id=request.session_id
        )
        
        # Get service
        supervisor_service = get_supervisor_service()
        
        # Convert conversation history to dict format
        conversation_history = [msg.dict() for msg in request.conversation_history]
        
        # Get real-time tip WITH SAFETY-ONLY FLAG
        tip_data = await supervisor_service.get_realtime_tip(
            session_id=request.session_id,
            current_message=request.current_message,
            conversation_history=conversation_history,
            safety_only=True  # NEW FLAG: Only show safety-critical tips
        )
        
        # CRITICAL: Explicitly clear tip fields when should_show_tip is False
        # This prevents frontend from showing stale tips
        should_show = tip_data.get("should_show_tip", False)
        tip_content = tip_data.get("tip_content")
        
        # DIAGNOSTIC: Log what we're about to return
        logger.info(
            "Building response for frontend",
            session_id=request.session_id,
            should_show_tip=should_show,
            has_tip_content=bool(tip_content),
            tip_content_preview=(tip_content or "")[:60] if tip_content else None
        )
        
        if not should_show:
            # Explicitly set all tip fields to None when not showing tip
            response = SupervisorRealtimeTipsResponse(
                should_show_tip=False,
                tip_content=None,
                tip_category=None,
                priority=None,
                reasoning=None,
                alternative_approach=None,
                success=tip_data.get("success", True),
                message=tip_data.get("message", "No tip needed")
            )
            logger.info(
                "No tip to show - all fields explicitly cleared",
                session_id=request.session_id,
                should_show_tip=False,
                tip_content_is_none=(response.tip_content is None)
            )
        else:
            # Only include tip fields when should_show_tip is True
            if not tip_content:
                # Safety: If should_show_tip is True but no tip_content, clear it
                logger.warning(
                    "should_show_tip=True but no tip_content - clearing",
                    session_id=request.session_id
                )
                response = SupervisorRealtimeTipsResponse(
                    should_show_tip=False,
                    tip_content=None,
                    tip_category=None,
                    priority=None,
                    reasoning=None,
                    alternative_approach=None,
                    success=True,
                    message="Tip generation incomplete"
                )
            else:
                response = SupervisorRealtimeTipsResponse(
                    should_show_tip=True,
                    tip_content=tip_content,
                    tip_category=tip_data.get("tip_category"),
                    priority=tip_data.get("priority"),
                    reasoning=tip_data.get("reasoning"),
                    alternative_approach=tip_data.get("alternative_approach"),
                    success=tip_data.get("success", True),
                    message=tip_data.get("message", "Tip generated")
                )
                logger.info(
                    "Realtime tip generated and ready for frontend",
                    session_id=request.session_id,
                    should_show_tip=True,
                    tip_content_length=len(tip_content),
                    tip_preview=tip_content[:60],
                    tip_category=response.tip_category
                )
        
        # FINAL SAFETY CHECK: Ensure response is clean
        if not response.should_show_tip and response.tip_content:
            logger.error(
                "CRITICAL: Response has should_show_tip=False but tip_content is not None!",
                session_id=request.session_id,
                tip_content=response.tip_content[:50]
            )
            # Force clear it
            response.tip_content = None
            response.tip_category = None
            response.priority = None
            response.reasoning = None
            response.alternative_approach = None
        
        return response
        
    except Exception as e:
        logger.error("Failed to generate realtime tip", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to generate tip: {str(e)}")


@router.post("/assessment/generate-comprehensive", response_model=ComprehensiveAssessmentResponse)
async def generate_comprehensive_assessment_endpoint(request: ComprehensiveAssessmentRequest):
    """
    Generate comprehensive post-session assessment.
    
    **PRIMARY FEEDBACK MECHANISM** (replaces real-time supervisor)
    
    This is the CORE endpoint for student evaluation. Called automatically
    when session timer reaches 60-75 minutes or manual completion.
    
    **Performance Requirements**:
    - Target: <60 seconds
    - Hard limit: <120 seconds
    - Handles: 100+ message conversations
    
    **Features**:
    1. Criterion-based scoring (as defined per case by school admin)
    2. Literature-grounded feedback (Shapiro EMDR, Rogers, etc.)
    3. Student evolution tracking (vs. previous attempts)
    4. Patient evolution tracking (Steps 2-3 continuity)
    5. Evidence-based feedback (cites specific messages)
    6. Pass/Fail determination (<70 = retry)
    7. Actionable recommendations for next session
    
    **Returns**:
    - Overall score /100
    - Criterion-by-criterion breakdown with evidence
    - Letter grade (A-F)
    - Strengths & areas for improvement
    - Recommendations
    - Memory updates
    - Next steps (can progress or retry)
    - Processing metadata (time, tokens, etc.)
    """
    try:
        logger.info(
            "Generating comprehensive assessment",
            case_id=request.case_id,
            student_id=request.student_id,
            step=request.step,
            case_type=request.case_type,
            conversation_length=len(request.session_data.full_conversation)
        )
        
        # Get service
        assessment_service = get_assessment_service()
        
        # Validate conversation length
        if len(request.session_data.full_conversation) < 5:
            raise HTTPException(
                status_code=400,
                detail="Session too short for assessment (minimum 5 exchanges required)"
            )
        
        # Validate criteria sum to reasonable total
        total_points = sum(c.max_points for c in request.assessment_criteria)
        if total_points < 90 or total_points > 110:
            logger.warning(
                "Assessment criteria total points out of range",
                total_points=total_points,
                expected_range="90-110"
            )
        
        # Generate comprehensive assessment
        result = await assessment_service.generate_comprehensive_assessment(
            case_id=request.case_id,
            step=request.step,
            case_type=request.case_type.value,
            student_id=request.student_id,
            internship_id=request.internship_id,
            session_data=request.session_data.dict(),
            assessment_criteria=[c.dict() for c in request.assessment_criteria],
            literature_references=[l.dict() for l in request.literature_references],
            student_history=request.student_history.dict(),
            patient_base=request.patient_base.dict()
        )
        
        # Build response
        response = ComprehensiveAssessmentResponse(**result)
        
        logger.info(
            "Comprehensive assessment generated successfully",
            case_id=request.case_id,
            overall_score=result.get("assessment", {}).get("overall_score"),
            pass_fail=result.get("assessment", {}).get("pass_fail"),
            processing_time=result.get("processing_metadata", {}).get("processing_time_seconds")
        )
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to generate comprehensive assessment", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Assessment generation failed: {str(e)}"
        )


@router.get("/patient-progression/{patient_base_id}/{student_id}", response_model=PatientProgressionResponse)
async def get_patient_progression(
    patient_base_id: str,
    student_id: str,
    internship_id: Optional[str] = None
):
    """
    Get patient progression history for Steps 2-3.
    
    **Use Cases**:
    - Step 2: Same patient across 7 cases (progressive EMDR protocol)
    - Step 3: Same patient across 15 cases (realistic, non-linear evolution)
    
    **Returns**:
    - Complete progression history (all previous sessions with this patient)
    - Expected patient state for current session
    - Patient narrative (contextual story)
    - SUD/VOC progression
    - Techniques mastered
    - Trauma targets resolved
    
    **Purpose**:
    - Frontend displays patient history to student before session start
    - AI Patient Simulator uses this to maintain continuity
    - Assessment Service uses this to evaluate patient progression
    """
    try:
        logger.info(
            "Retrieving patient progression",
            patient_base_id=patient_base_id,
            student_id=student_id,
            internship_id=internship_id
        )
        
        # Get service
        memory_service = get_internship_memory_service()
        
        # If no internship_id provided, try to find most recent
        if not internship_id:
            # Get all internships for user
            all_memories = memory_service.get_all_internship_memories_for_user(student_id)
            if all_memories:
                # Use most recent internship
                internship_id = list(all_memories.keys())[0]
                logger.info(f"Using most recent internship: {internship_id}")
            else:
                raise HTTPException(
                    status_code=404,
                    detail="No internship found for this student"
                )
        
        # Get patient evolution context
        evolution_context = memory_service.get_patient_evolution_context(
            internship_id,
            student_id,
            patient_base_id
        )
        
        if not evolution_context.get("found"):
            # First session with this patient
            response = PatientProgressionResponse(
                success=True,
                patient_base_id=patient_base_id,
                student_id=student_id,
                progression_history=[],
                current_case="",
                expected_patient_state={
                    "sud": None,
                    "voc": None,
                    "safe_place_established": False,
                    "trauma_targets_resolved": [],
                    "techniques_mastered": []
                },
                patient_narrative=evolution_context.get("message", "First session with this patient")
            )
            
            logger.info(
                "First session with patient",
                patient_base_id=patient_base_id
            )
            
            return response
        
        # Build progression history from sessions
        sessions_history = evolution_context.get("sessions_history", [])
        progression_history = []
        
        for session in sessions_history:
            progression_history.append({
                "case_id": session.get("case_id"),
                "step": session.get("step"),
                "sequence_in_step": session.get("sequence_in_step"),
                "emdr_phase_focus": session.get("emdr_phase_focus"),
                "session_date": session.get("session_date"),
                "patient_state_before": session.get("patient_state_before", {}),
                "patient_state_after": session.get("patient_state_after", {}),
                "student_performance": session.get("student_performance", {})
            })
        
        # Get expected next state
        expected_state = evolution_context.get("expected_next_state", {})
        
        # Get current state for current case
        current_state = evolution_context.get("current_state", {})
        current_case = sessions_history[-1].get("case_id", "") if sessions_history else ""
        
        response = PatientProgressionResponse(
            success=True,
            patient_base_id=patient_base_id,
            student_id=student_id,
            progression_history=progression_history,
            current_case=current_case,
            expected_patient_state=expected_state,
            patient_narrative=evolution_context.get("narrative", "")
        )
        
        logger.info(
            "Patient progression retrieved",
            patient_base_id=patient_base_id,
            total_sessions=evolution_context.get("total_sessions", 0),
            history_length=len(progression_history)
        )
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to retrieve patient progression", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve patient progression: {str(e)}"
        )


@router.post("/memory/save-assessment", response_model=SaveAssessmentResponse)
async def save_assessment_to_memory(
    request: SaveAssessmentRequest,
    internship_id: str,
    user_id: str
):
    """
    Save assessment result to persistent memory.
    
    **Purpose**:
    - Store assessment for student evolution tracking
    - Update cross-session memory (techniques learned, strengths, etc.)
    - Calculate cumulative statistics (average score, total sessions)
    - Enable comparison in future assessments
    
    **When Called**:
    - Immediately after successful assessment generation
    - Backend calls this to persist assessment data
    
    **Returns**:
    - Confirmation of save
    - Updated statistics (total assessments, average score)
    - Progression status ('on_track', 'needs_improvement', 'excellent')
    - Cumulative strengths/improvement areas
    """
    try:
        logger.info(
            "Saving assessment to memory",
            internship_id=internship_id,
            user_id=user_id,
            case_id=request.case_id,
            step=request.step,
            session_number=request.session_number
        )
        
        # Get service
        memory_service = get_internship_memory_service()
        
        # Extract assessment data
        assessment_result = request.assessment_result
        overall_score = assessment_result.get("overall_score", 0)
        
        # Save to memory
        memory_key = f"{internship_id}:{user_id}"
        
        # Build session summary for memory
        session_summary = {
            "case_id": request.case_id,
            "step": request.step,
            "session_number": request.session_number,
            "timestamp": datetime.utcnow().isoformat(),
            "overall_score": overall_score,
            "pass_fail": assessment_result.get("pass_fail", "UNKNOWN"),
            "strengths": assessment_result.get("strengths", []),
            "improvements": assessment_result.get("areas_for_improvement", []),
            "recommendations": assessment_result.get("recommendations_next_session", []),
            "assessment_full": assessment_result
        }
        
        # Save (using existing memory service)
        memory_service.add_session_summary(
            internship_id,
            user_id,
            session_summary
        )
        
        # Calculate statistics
        assessment_history = memory_service.get_assessment_history(
            internship_id,
            user_id
        )
        
        total_assessments = len(assessment_history)
        scores = [a.get("overall_score", 0) for a in assessment_history if a.get("overall_score")]
        average_score = sum(scores) / len(scores) if scores else 0
        
        # Determine progression status
        if average_score >= 85:
            progression_status = "excellent"
        elif average_score >= 70:
            progression_status = "on_track"
        else:
            progression_status = "needs_improvement"
        
        # Extract cumulative strengths/improvements
        strengths_cumulative = []
        improvements_cumulative = []
        
        for assessment in assessment_history[-3:]:  # Last 3 assessments
            strengths_cumulative.extend(assessment.get("strengths", []))
            improvements_cumulative.extend(assessment.get("improvements", []))
        
        # Deduplicate and limit
        strengths_cumulative = list(set(strengths_cumulative))[:5]
        improvements_cumulative = list(set(improvements_cumulative))[:5]
        
        response = SaveAssessmentResponse(
            success=True,
            memory_updated=True,
            total_assessments=total_assessments,
            average_score_so_far=round(average_score, 1),
            progression_status=progression_status,
            strengths_cumulative=strengths_cumulative,
            improvement_areas_cumulative=improvements_cumulative
        )
        
        logger.info(
            "Assessment saved to memory successfully",
            internship_id=internship_id,
            total_assessments=total_assessments,
            average_score=average_score,
            progression_status=progression_status
        )
        
        return response
        
    except Exception as e:
        logger.error("Failed to save assessment to memory", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to save assessment: {str(e)}"
        )


@router.post("/patient/track-session")
async def track_patient_session_endpoint(
    internship_id: str,
    user_id: str,
    patient_base_id: str,
    case_id: str,
    step: int,
    sequence_in_step: int,
    emdr_phase_focus: str,
    patient_state_before: Dict[str, Any],
    patient_state_after: Dict[str, Any],
    student_performance: Dict[str, Any],
    session_narrative: Optional[str] = None
):
    """
    Track a patient-specific session for Steps 2-3.
    
    **Use Cases**:
    - Step 2: Track same patient across 7 progressive EMDR cases
    - Step 3: Track same patient across 15 non-linear cases
    
    **Called By**:
    - Backend after assessment generation
    - Updates patient evolution tracking
    
    **Patient State Structure**:
    ```json
    {
      "sud": 5,  // 0-10
      "voc": 3,  // 1-7
      "safe_place_established": true,
      "trauma_targets_resolved": ["mirror_scene"],
      "techniques_mastered": ["anamnesis", "safe_place", "bilateral_stimulation"],
      "active_target": "workplace_conflict",
      "protocol_stage": "Phase 3-4"
    }
    ```
    
    **Returns**:
    - Confirmation of tracking
    - Updated patient statistics
    """
    try:
        logger.info(
            "Tracking patient session",
            patient_base_id=patient_base_id,
            case_id=case_id,
            step=step,
            sequence=sequence_in_step
        )
        
        # Get service
        memory_service = get_internship_memory_service()
        
        # Ensure internship memory exists
        existing_memory = memory_service.get_internship_memory(internship_id, user_id)
        if not existing_memory:
            logger.info(
                "Creating internship memory for patient tracking",
                internship_id=internship_id,
                user_id=user_id
            )
            memory_service.create_internship_memory(internship_id, user_id)
        
        # Track session
        success = memory_service.track_patient_session(
            internship_id=internship_id,
            user_id=user_id,
            patient_base_id=patient_base_id,
            case_id=case_id,
            step=step,
            sequence_in_step=sequence_in_step,
            emdr_phase_focus=emdr_phase_focus,
            patient_state_before=patient_state_before,
            patient_state_after=patient_state_after,
            student_performance=student_performance,
            session_narrative=session_narrative
        )
        
        if not success:
            raise HTTPException(
                status_code=500,
                detail="Failed to track patient session"
            )
        
        # Get updated evolution context
        evolution_context = memory_service.get_patient_evolution_context(
            internship_id,
            user_id,
            patient_base_id
        )
        
        response = {
            "success": True,
            "message": "Patient session tracked successfully",
            "patient_base_id": patient_base_id,
            "total_sessions_with_patient": evolution_context.get("total_sessions", 0),
            "current_sud": evolution_context.get("current_state", {}).get("sud"),
            "current_voc": evolution_context.get("current_state", {}).get("voc"),
            "techniques_mastered": evolution_context.get("techniques_mastered", []),
            "trauma_targets_resolved": evolution_context.get("trauma_targets_resolved", []),
            "sud_trend": evolution_context.get("sud_trend", "stable")
        }
        
        logger.info(
            "Patient session tracked successfully",
            patient_base_id=patient_base_id,
            total_sessions=response["total_sessions_with_patient"],
            sud_trend=response["sud_trend"]
        )
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to track patient session", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to track patient session: {str(e)}"
        )


@router.post("/supervisor/generate-feedback", response_model=GenerateFeedbackResponse)
async def generate_comprehensive_feedback(request: GenerateFeedbackRequest):
    """
    Generate comprehensive AI feedback after session completion.
    
    ⚠️ **DEPRECATED**: This endpoint is replaced by the new comprehensive assessment system.
    
    **Use instead**: POST /assessment/generate-comprehensive
    
    This endpoint is maintained for backward compatibility but should not be used
    for new implementations. The new assessment system provides:
    - Better performance (<60s vs 120s+)
    - Criterion-based scoring
    - Literature-grounded feedback
    - Evidence citations from conversation
    - Student evolution tracking
    - Patient progression tracking (Steps 2-3)
    
    If you must use this endpoint, it will attempt to convert to the new format.
    """
    try:
        logger.warning(
            "DEPRECATED endpoint called: /supervisor/generate-feedback",
            case_id=request.case_id,
            recommendation="Use /assessment/generate-comprehensive instead"
        )
        
        # Try to convert to new assessment format
        try:
            # Build new assessment request from old format
            from ai_professor.api.models.assessment_models import (
                ComprehensiveAssessmentRequest,
                SessionData,
                ConversationMessage,
                StudentHistory,
                PatientBase,
                CaseType
            )
            
            # Convert messages to new format
            messages = request.session_data.messages
            conversation_messages = []
            for msg in messages:
                conversation_messages.append(ConversationMessage(
                    role=msg.get("role", "student"),
                    content=msg.get("content", ""),
                    timestamp=msg.get("timestamp", datetime.now().isoformat())
                ))
            
            # Convert evaluation criteria to assessment criteria
            assessment_criteria_list = []
            for i, criterion in enumerate(request.evaluation_criteria):
                assessment_criteria_list.append(AssessmentCriterion(
                    criterion_id=criterion.category.lower().replace(" ", "_"),
                    name=criterion.category,
                    description=criterion.description or "Evaluate this criterion",
                    max_points=criterion.weight or 25,
                    reference_literature="Clinical best practices",
                    ko_example="Poor performance on this criterion",
                    ok_example="Good performance on this criterion"
                ))
            
            # Build patient base
            patient_base = PatientBase(
                name="Patient",
                age=30,
                trauma_summary="See case context",
                key_symptoms=[],
                current_sud_voc={}
            )
            
            # Build new request
            new_request = ComprehensiveAssessmentRequest(
                case_id=request.case_id,
                step=1,  # Default to Step 1
                case_type=CaseType.ISOLATED,
                student_id="unknown",
                internship_id="unknown",
                session_data=SessionData(
                    session_number=1,
                    duration_minutes=request.session_data.session_duration_minutes or 60,
                    full_conversation=conversation_messages,
                    started_at=datetime.now().isoformat(),
                    ended_at=datetime.now().isoformat()
                ),
                assessment_criteria=assessment_criteria_list,
                literature_references=[],
                student_history=StudentHistory(),
                patient_base=patient_base
            )
            
            # Call new assessment endpoint
            logger.info("Converting to new assessment format...")
            assessment_response = await generate_comprehensive_assessment_endpoint(new_request)
            
            # Convert back to old format for backward compatibility
            assessment = assessment_response.assessment
            
            # Build old format response
            comprehensive_feedback = ComprehensiveFeedback(
                overall_score=assessment.overall_score,
                strengths=assessment.strengths[:5],  # Limit to 5
                areas_for_improvement=assessment.areas_for_improvement[:5],
                technical_assessment=TechnicalAssessment(
                    protocol_adherence=75,
                    technique_application=80,
                    timing_and_pacing=70
                ),
                communication_assessment=CommunicationAssessment(
                    active_listening=75,
                    empathy_demonstration=80,
                    rapport_building=70
                ),
                clinical_reasoning=ClinicalReasoning(
                    assessment_accuracy=75,
                    intervention_appropriateness=80,
                    safety_awareness=85
                ),
                generated_at=datetime.now().isoformat()
            )
            
            return GenerateFeedbackResponse(
                feedback=comprehensive_feedback,
                score=assessment.overall_score,
                percentile_rank=75,
                comparison="Above average",
                success=True,
                message="⚠️ DEPRECATED: Feedback generated using legacy endpoint. Please migrate to /assessment/generate-comprehensive"
            )
            
        except Exception as conversion_error:
            logger.error(
                "Failed to convert to new assessment format",
                error=str(conversion_error)
            )
            # Fall back to original implementation
            pass
        
        # Original implementation (likely to fail)
        # Get service
        supervisor_service = get_supervisor_service()
        
        # Convert session data to dict format
        session_data_dict = request.session_data.dict()
        evaluation_criteria = [c.dict() for c in request.evaluation_criteria]
        
        # Generate feedback
        feedback_data = await supervisor_service.generate_comprehensive_feedback(
            case_id=request.case_id,
            session_data=session_data_dict,
            evaluation_criteria=evaluation_criteria
        )
        
        # Build response with proper model structure
        feedback_dict = feedback_data["feedback"]
        
        comprehensive_feedback = ComprehensiveFeedback(
            overall_score=feedback_dict["overall_score"],
            strengths=feedback_dict["strengths"],
            areas_for_improvement=feedback_dict["areas_for_improvement"],
            technical_assessment=TechnicalAssessment(**feedback_dict["technical_assessment"]),
            communication_assessment=CommunicationAssessment(**feedback_dict["communication_assessment"]),
            clinical_reasoning=ClinicalReasoning(**feedback_dict["clinical_reasoning"]),
            generated_at=feedback_dict["generated_at"]
        )
        
        response = GenerateFeedbackResponse(
            feedback=comprehensive_feedback,
            score=feedback_data["score"],
            percentile_rank=feedback_data.get("percentile_rank"),
            comparison=feedback_data.get("comparison"),
            success=True,
            message="Feedback generated successfully"
        )
        
        logger.info(
            "Comprehensive feedback generated",
            case_id=request.case_id,
            score=feedback_data["score"]
        )
        return response
        
    except Exception as e:
        logger.error("Failed to generate comprehensive feedback", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to generate feedback: {str(e)}")


# ============================================================================
# SESSION ANALYSIS ENDPOINTS
# ============================================================================

@router.post("/analyze-session", response_model=AnalyzeSessionResponse)
async def analyze_session(request: AnalyzeSessionRequest):
    """
    Perform deep analysis of completed session.
    
    This endpoint provides comprehensive analysis including skill breakdown,
    conversation flow analysis, and personalized recommendations.
    """
    try:
        logger.info(
            "Analyzing session",
            session_id=request.session_id,
            transcript_length=len(request.session_transcript)
        )
        
        # Get service
        supervisor_service = get_supervisor_service()
        
        # Convert data to dict format
        session_transcript = [msg.dict() for msg in request.session_transcript]
        evaluation_rubric = [r.dict() for r in request.evaluation_rubric]
        
        # Analyze session
        analysis_data = await supervisor_service.analyze_session(
            session_id=request.session_id,
            session_transcript=session_transcript,
            evaluation_rubric=evaluation_rubric
        )
        
        # Build response
        response = AnalyzeSessionResponse(
            overall_performance=OverallPerformance(**analysis_data["overall_performance"]),
            skill_breakdown=SkillBreakdown(**analysis_data["skill_breakdown"]),
            conversation_flow_analysis=ConversationFlowAnalysis(**analysis_data["conversation_flow_analysis"]),
            recommendations=analysis_data["recommendations"],
            learning_objectives_met=analysis_data["learning_objectives_met"],
            learning_objectives_partial=analysis_data["learning_objectives_partial"],
            learning_objectives_not_met=analysis_data["learning_objectives_not_met"],
            success=True,
            message="Session analysis completed"
        )
        
        logger.info(
            "Session analyzed successfully",
            session_id=request.session_id,
            overall_score=analysis_data["overall_performance"]["score"]
        )
        return response
        
    except Exception as e:
        logger.error("Failed to analyze session", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to analyze session: {str(e)}")


@router.post("/session/end", response_model=EndSessionResponse)
async def end_session(request: EndSessionRequest):
    """
    End and clean up a session.
    
    This endpoint properly closes a session and cleans up resources.
    """
    try:
        logger.info(
            "Ending session",
            session_id=request.session_id,
            session_type=request.session_type
        )
        
        # Get service
        session_manager = get_session_manager()
        
        # Retrieve session before deletion
        session = session_manager.get_session(request.session_id)
        
        if not session:
            raise HTTPException(status_code=404, detail="Session not found or already expired")
        
        # Get session stats
        conversation_history = session.get("conversation_history", [])
        total_messages = len(conversation_history)
        
        # Calculate session duration
        created_at = datetime.fromisoformat(session["created_at"])
        duration_minutes = int((datetime.now() - created_at).total_seconds() / 60)
        
        # Delete session
        session_manager.delete_session(request.session_id)
        
        # Build response
        response = EndSessionResponse(
            success=True,
            message="Session ended and resources cleaned up",
            session_duration_minutes=duration_minutes,
            total_messages=total_messages
        )
        
        logger.info(
            "Session ended successfully",
            session_id=request.session_id,
            duration_minutes=duration_minutes,
            total_messages=total_messages
        )
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to end session", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to end session: {str(e)}")


@router.post("/session/pause", response_model=PauseSessionResponse)
async def pause_session(request: PauseSessionRequest):
    """
    Pause an active session for later resumption.
    
    Students can pause to take a break and return later to continue
    the same conversation with the same patient/therapist state.
    """
    try:
        logger.info("Pausing session", session_id=request.session_id)
        
        session_manager = get_session_manager()
        result = session_manager.pause_session(request.session_id)
        
        if not result["success"]:
            raise HTTPException(status_code=400, detail=result["message"])
        
        response = PauseSessionResponse(
            success=result["success"],
            message=result["message"],
            paused_at=result.get("paused_at"),
            can_resume_until=result.get("can_resume_until")
        )
        
        logger.info("Session paused successfully", session_id=request.session_id)
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to pause session", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to pause session: {str(e)}")


@router.post("/session/resume", response_model=ResumeSessionResponse)
async def resume_session(request: ResumeSessionRequest):
    """
    Resume a paused session.
    
    Restores the session to active state with all conversation history
    and patient/therapist state intact.
    """
    try:
        logger.info("Resuming session", session_id=request.session_id)
        
        session_manager = get_session_manager()
        result = session_manager.resume_session(request.session_id)
        
        if not result["success"]:
            raise HTTPException(status_code=400, detail=result["message"])
        
        response = ResumeSessionResponse(
            success=result["success"],
            message=result["message"],
            pause_duration_minutes=result.get("pause_duration_minutes"),
            session_context=result.get("session_context")
        )
        
        logger.info(
            "Session resumed successfully",
            session_id=request.session_id,
            pause_duration=result.get("pause_duration_minutes")
        )
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to resume session", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to resume session: {str(e)}")


@router.get("/session/status/{session_id}", response_model=SessionStatusResponse)
async def get_session_status(session_id: str):
    """
    Get the current status of a session.
    
    Returns session state, metadata, and whether it can be resumed.
    """
    try:
        logger.info("Getting session status", session_id=session_id)
        
        session_manager = get_session_manager()
        session = session_manager.get_session(session_id)
        
        if not session:
            raise HTTPException(status_code=404, detail="Session not found or expired")
        
        response = SessionStatusResponse(
            success=True,
            session_id=session_id,
            state=session.get("state", "unknown"),
            created_at=session.get("created_at", ""),
            last_accessed=session.get("last_accessed", ""),
            expires_at=session.get("expires_at", ""),
            message_count=len(session.get("conversation_history", [])),
            is_resumable=session_manager.is_resumable(session_id),
            metadata=session.get("metadata", {})
        )
        
        logger.info("Session status retrieved", session_id=session_id, state=response.state)
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get session status", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get session status: {str(e)}")


# ============================================================================
# CASE INGESTION ENDPOINTS
# ============================================================================

@router.post("/cases/ingest", response_model=CaseIngestionResponse)
async def ingest_case(request: CaseIngestionRequest):
    """
    Ingest a case into Pinecone for AI simulators.
    
    This endpoint should be called whenever a school admin uploads or updates a case.
    It extracts clinical information from case_content, processes case_documents (PDFs),
    chunks it intelligently, and uploads to the internship-cases Pinecone index.
    """
    try:
        logger.info(
            "Case ingestion requested",
            case_id=request.case_id,
            case_title=request.case_title,
            has_documents=bool(request.case_documents)
        )
        
        # Get service
        case_ingestion_service = get_case_ingestion_service()
        
        # Convert documents to dict format
        documents = [doc.dict() for doc in request.case_documents]
        
        # Ingest case
        result = await case_ingestion_service.ingest_case(
            case_id=request.case_id,
            case_title=request.case_title,
            case_content=request.case_content,
            case_documents=documents,
            metadata=request.metadata
        )
        
        # Build response
        response = CaseIngestionResponse(
            success=result.get("success", False),
            case_id=result.get("case_id", request.case_id),
            chunks_created=result.get("chunks_created"),
            documents_processed=result.get("documents_processed"),
            vectors_uploaded=result.get("vectors_uploaded"),
            message=result.get("message", "Case ingestion completed"),
            error=result.get("error")
        )
        
        logger.info(
            "Case ingestion completed",
            case_id=request.case_id,
            success=response.success,
            chunks=response.chunks_created
        )
        return response
        
    except Exception as e:
        logger.error("Case ingestion failed", error=str(e), case_id=request.case_id)
        raise HTTPException(status_code=500, detail=f"Case ingestion failed: {str(e)}")


@router.post("/cases/delete", response_model=CaseDeleteResponse)
async def delete_case(request: CaseDeleteRequest):
    """
    Delete a case from Pinecone.
    
    This endpoint should be called when a school admin deletes a case.
    """
    try:
        logger.info("Case deletion requested", case_id=request.case_id)
        
        # Get service
        case_ingestion_service = get_case_ingestion_service()
        
        # Delete case
        result = await case_ingestion_service.delete_case(request.case_id)
        
        # Build response
        response = CaseDeleteResponse(
            success=result.get("success", False),
            case_id=result.get("case_id", request.case_id),
            message=result.get("message", "Case deletion completed"),
            error=result.get("error")
        )
        
        logger.info("Case deletion completed", case_id=request.case_id, success=response.success)
        return response
        
    except Exception as e:
        logger.error("Case deletion failed", error=str(e), case_id=request.case_id)
        raise HTTPException(status_code=500, detail=f"Case deletion failed: {str(e)}")


# ============================================================================
# HEALTH CHECK ENDPOINT
# ============================================================================

# ============================================================================
# INTERNSHIP MEMORY ENDPOINTS (Cross-Session Memory)
# ============================================================================

@router.post("/memory/session-summary")
async def save_session_summary(
    internship_id: str,
    user_id: str,
    session_summary: Dict[str, Any]
):
    """
    Save a session summary to internship memory.
    
    Called when a session ends to store what was learned/accomplished.
    """
    try:
        memory_service = get_internship_memory_service()
        
        # Get or create internship memory
        memory = memory_service.get_internship_memory(internship_id, user_id)
        if not memory:
            memory_service.create_internship_memory(internship_id, user_id)
        
        # Add session summary
        success = memory_service.add_session_summary(
            internship_id=internship_id,
            user_id=user_id,
            session_summary=session_summary
        )
        
        return {
            "success": success,
            "message": "Session summary saved",
            "internship_id": internship_id,
            "session_number": memory_service.get_internship_memory(internship_id, user_id)["current_session_number"]
        }
        
    except Exception as e:
        logger.error("Failed to save session summary", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to save session summary: {str(e)}")


@router.post("/memory/update-patient-memory")
async def update_patient_memory(
    internship_id: str,
    user_id: str,
    technique_learned: Optional[str] = None,
    safe_place_details: Optional[str] = None,
    trauma_target: Optional[Dict[str, Any]] = None,
    sud_level: Optional[int] = None,
    bls_preference: Optional[str] = None
):
    """
    Update patient memory with information learned during session.
    
    This is called during a session when important techniques are established.
    Examples: safe place installation, container technique, trauma targets identified.
    """
    try:
        memory_service = get_internship_memory_service()
        
        # Get or create internship memory
        memory = memory_service.get_internship_memory(internship_id, user_id)
        if not memory:
            memory_service.create_internship_memory(internship_id, user_id)
        
        # Update patient memory
        success = memory_service.update_patient_memory(
            internship_id=internship_id,
            user_id=user_id,
            technique_learned=technique_learned,
            safe_place_details=safe_place_details,
            trauma_target=trauma_target,
            sud_level=sud_level,
            bls_preference=bls_preference
        )
        
        return {
            "success": success,
            "message": "Patient memory updated",
            "internship_id": internship_id
        }
        
    except Exception as e:
        logger.error("Failed to update patient memory", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to update patient memory: {str(e)}")


@router.get("/memory/{internship_id}/{user_id}")
async def get_internship_memory(internship_id: str, user_id: str):
    """
    Get complete internship memory for a student.
    
    Returns all session summaries, patient memory, and student progress.
    """
    try:
        memory_service = get_internship_memory_service()
        memory = memory_service.get_internship_memory(internship_id, user_id)
        
        if not memory:
            return {
                "found": False,
                "message": "No internship memory found"
            }
        
        return {
            "found": True,
            "memory": memory
        }
        
    except Exception as e:
        logger.error("Failed to get internship memory", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get internship memory: {str(e)}")


@router.get("/health")
async def internship_health_check():
    """
    Health check endpoint for internship AI services.
    """
    session_manager = get_session_manager()
    stats = session_manager.get_session_stats()
    
    return {
        "status": "healthy",
        "service": "internship_ai",
        "version": "1.0.0",
        "session_stats": stats,
        "timestamp": datetime.now().isoformat()
    }


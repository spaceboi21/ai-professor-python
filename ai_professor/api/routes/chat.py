"""
Chat routes for AI Professor agents.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
import structlog
import datetime

from ai_professor.agents.patient_agent import PatientAgent
from ai_professor.agents.supervisor_agent import SupervisorAgent
from ai_professor.agents.professor_agent import ProfessorAgent
from ai_professor.utils import create_language_detector

logger = structlog.get_logger(__name__)
router = APIRouter()

# Global agent instances
patient_agent = None
supervisor_agent = None
professor_agent = None


def get_patient_agent(module_title: str, module_description: str, scenario: str):
    """Create PatientAgent with required parameters."""
    return PatientAgent(
        module_title=module_title,
        module_description=module_description,
        scenario=scenario,
    )


def get_supervisor_agent():
    global supervisor_agent
    if supervisor_agent is None:
        supervisor_agent = SupervisorAgent()
    return supervisor_agent


def get_professor_agent():
    global professor_agent
    if professor_agent is None:
        professor_agent = ProfessorAgent()
    return professor_agent


# Request/Response Models
class ChatMessage(BaseModel):
    role: str  # "user", "assistant", "system"
    content: str
    timestamp: Optional[str] = None


class PatientChatRequest(BaseModel):
    message: str
    patient_context: Optional[Dict[str, Any]] = None
    conversation_history: List[ChatMessage] = []


class PatientStartRequest(BaseModel):
    module_title: Optional[str] = "Medical Consultation"
    module_description: Optional[str] = "General patient consultation"
    scenario: Optional[str] = "You are a patient seeking medical help."
    patient_context: Optional[Dict[str, Any]] = None


class ScenarioGenerationRequest(BaseModel):
    module_title: str
    module_description: str


class ScenarioGenerationResponse(BaseModel):
    scenario: str
    module_title: str
    module_description: str


class SupervisorAnalysisRequest(BaseModel):
    conversation_history: List[ChatMessage]


class ProfessorResourceRequest(BaseModel):
    feedback: Dict[str, Any]
    keywords: List[str] = []
    module_context: Optional[str] = None


class ChatResponse(BaseModel):
    message: str
    agent_type: str
    metadata: Optional[Dict[str, Any]] = None


# Module Validation Models
class ModuleValidationRequest(BaseModel):
    module_title: str
    module_subject: Optional[str] = None
    module_description: str
    module_category: Optional[str] = None


class ModuleValidationResponse(BaseModel):
    module_exists: bool
    confidence_score: float
    index_used: str
    message: str
    module_title: str
    module_description: str
    validation_details: Dict[str, Any]


# Quiz Validation Models
class QuizQuestion(BaseModel):
    question: str
    question_type: str  # "SINGLE_SELECT", "MULTIPLE_SELECT", "SHORT_ANSWER", "SCENARIO"
    options: Optional[List[str]] = None
    user_answer: Optional[str] = None
    user_answers: Optional[List[str]] = None  # For multiple select

# Quiz Generation Models
class GeneratedQuizQuestion(BaseModel):
    question: str
    type: str  # "SINGLE_SELECT", "MULTI_SELECT", "SCENARIO_BASED"
    options: Optional[List[str]] = None
    sequence: int
    tags: List[str]

class QuizGenerationRequest(BaseModel):
    question_count: int = Field(ge=1, le=20, description="Number of questions to generate (1-20)")
    subject: str = Field(..., description="Subject area for the quiz")
    category: str = Field(..., description="Specific category within the subject")
    difficulty: str = Field(..., description="Difficulty level: BEGINNER, INTERMEDIATE, ADVANCED")
    question_types: List[str] = Field(..., description="List of question types to include")
    description: str = Field(..., description="Description of the content to base questions on")
    content_context: Optional[str] = Field(None, description="Additional context for question generation")
    module_title: Optional[str] = Field(None, description="Module title for context")
    module_description: Optional[str] = Field(None, description="Module description for context")
    chapter_title: Optional[str] = Field(None, description="Chapter title for context")
    chapter_content: Optional[str] = Field(None, description="Chapter content for context")
    bibliography_references: Optional[str] = Field(None, description="Bibliography or references")
    language: Optional[str] = Field("french", description="Language for quiz generation: french, english")
    # Additional fields from the request payload
    quiz_type: Optional[str] = Field(None, description="Type of quiz (e.g., MODULE)")
    module_id: Optional[str] = Field(None, description="Module ID for context")
    chapter_id: Optional[str] = Field(None, description="Chapter ID for context")
    time_left: Optional[int] = Field(None, description="Time remaining for the quiz")
    quiz_group_id: Optional[str] = Field(None, description="Quiz group ID for organization")

class QuizGenerationResponse(BaseModel):
    questions: List[GeneratedQuizQuestion]
    total_questions: int
    subject: str
    category: str
    difficulty: str
    question_types_used: List[str]
    generation_metadata: Dict[str, Any]


class QuizValidationRequest(BaseModel):
    module_title: str
    module_description: str
    module_context: Optional[str] = None
    questions: List[QuizQuestion]
    max_results: int = 1


class QuizValidationResponse(BaseModel):
    total_questions: int
    correct_answers: int
    score_percentage: float
    questions_results: List[Dict[str, Any]]
    overall_feedback: str
    knowledge_available: bool
    module_title: str
    module_description: str


# Patient Agent Routes
@router.post("/patient/start", response_model=ChatResponse)
async def start_patient_conversation(request: PatientStartRequest):
    """Start a new conversation with a patient agent."""
    try:
        if (
            request.module_title is None
            or request.module_description is None
            or request.scenario is None
        ):
            raise ValueError("Module title, description, and scenario are required")

        agent = get_patient_agent(
            module_title=request.module_title,
            module_description=request.module_description,
            scenario=request.scenario,
        )

        # Detect language from module title and description for initial greeting
        language_detector = create_language_detector()

        # Combine module info for language detection
        combined_text = f"{request.module_title} {request.module_description} {request.scenario}"
        detected_language = language_detector.detect_language(combined_text)

        # Generate initial patient greeting with language awareness
        initial_message = await agent.generate_initial_greeting(request.patient_context, detected_language)

        return ChatResponse(
            message=initial_message,
            agent_type="patient",
            metadata={
                "context": request.patient_context,
                "conversation_started": True,
                "detected_language": detected_language
            },
        )
    except ValueError as e:
        # Handle medical scenario validation errors
        logger.warning("Invalid scenario provided", error=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("Failed to start patient conversation", error=str(e))
        raise HTTPException(
            status_code=500, detail=f"Failed to start conversation: {str(e)}"
        )


@router.post("/patient/generate-scenario", response_model=ScenarioGenerationResponse)
async def generate_patient_scenario(request: ScenarioGenerationRequest):
    """Generate a realistic patient scenario based on module title and description."""
    try:
        # Create a temporary patient agent to generate the scenario
        agent = get_patient_agent(
            module_title=request.module_title,
            module_description=request.module_description,
            scenario="You are a patient seeking medical help.",  # Placeholder
        )

        # Detect language from module title and description
        language_detector = create_language_detector()
        combined_text = f"{request.module_title} {request.module_description}"
        detected_language = language_detector.detect_language(combined_text)

        # Generate a realistic scenario based on the module content with language awareness
        scenario = await agent.generate_scenario_for_module(
            module_title=request.module_title,
            module_description=request.module_description,
            detected_language=detected_language
        )

        return ScenarioGenerationResponse(
            scenario=scenario,
            module_title=request.module_title,
            module_description=request.module_description
        )
    except Exception as e:
        logger.error("Failed to generate patient scenario", error=str(e))
        raise HTTPException(
            status_code=500, detail=f"Scenario generation failed: {str(e)}"
        )


@router.post("/patient/chat", response_model=ChatResponse)
async def chat_with_patient(request: PatientChatRequest):
    """Send a message to the patient agent."""
    try:
        # DEBUG: Log what we're receiving
        logger.info(
            "Patient chat request received",
            message=request.message[:50],
            history_length=len(request.conversation_history),
            has_context=bool(request.patient_context)
        )
        
        # Extract patient context for agent creation
        context = request.patient_context or {}
        if (
            context.get("module_title") is None
            or context.get("module_description") is None
            or context.get("scenario") is None
        ):
            raise ValueError("Module title, description, and scenario are required")

        agent = get_patient_agent(
            module_title=str(context.get("module_title")),
            module_description=str(context.get("module_description")),
            scenario=str(context.get("scenario")),
        )

        # Detect language from user message
        language_detector = create_language_detector()
        detected_language = language_detector.detect_language(request.message)

        # CRITICAL FIX: Convert ChatMessage list to LangChain message format for external history
        from langchain_core.messages import HumanMessage as LCHumanMessage, AIMessage as LCAIMessage
        external_history = []
        for msg in request.conversation_history:
            if msg.role == "user":
                external_history.append(LCHumanMessage(content=msg.content))
            elif msg.role == "assistant":
                external_history.append(LCAIMessage(content=msg.content))
        
        logger.info(
            "Patient chat external history prepared",
            history_count=len(external_history),
            scenario_preview=str(context.get("scenario"))[:100]
        )

        # Generate patient response with language awareness AND conversation history
        response = await agent.respond(request.message, detected_language, external_history=external_history)

        return ChatResponse(
            message=response,
            agent_type="patient",
            metadata={
                "user_message": request.message,
                "detected_language": detected_language
            },
        )
    except ValueError as e:
        # Handle medical scenario validation errors
        logger.warning("Invalid scenario provided for chat", error=str(e))
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("Failed to chat with patient", error=str(e))
        raise HTTPException(status_code=500, detail=f"Chat failed: {str(e)}")


# Supervisor Agent Routes
@router.post("/supervisor/analyze", response_model=Dict[str, Any])
async def analyze_conversation(request: SupervisorAnalysisRequest):
    """
    Analyze a student-patient conversation and provide feedback.

    Returns:
        Dictionary containing:
        - overall_score: Overall performance score (1-10)
        - communication_score: Communication skills score (1-10)
        - clinical_score: Clinical skills score (1-10)
        - professionalism_score: Professionalism score (1-10)
        - strengths: List of observed strengths
        - areas_for_improvement: List of areas needing improvement
        - missed_opportunities: List of missed opportunities
        - suggestions: List of actionable suggestions
        - keywords_for_learning: List of learning keywords
        - skill_gaps: List of one-word skill deficiencies (e.g., "empathy", "confidence", "clarity")
    """
    try:
        agent = get_supervisor_agent()

        # Format conversation history - fix parameter signature
        conversation = [
            {"role": msg.role, "content": msg.content}
            for msg in request.conversation_history
        ]

        # Detect language from the STUDENT messages specifically (not AI_PATIENT)
        language_detector = create_language_detector()
        student_messages = [msg.content for msg in request.conversation_history if msg.role == "STUDENT"]
        last_student_message = student_messages[-1] if student_messages else ""

        # If no student messages, fall back to the last user message
        if not last_student_message:
            user_messages = [msg.content for msg in request.conversation_history if msg.role == "user"]
            last_student_message = user_messages[-1] if user_messages else ""

        detected_language = language_detector.detect_language(last_student_message)

        logger.info("Supervisor analysis language detection",
                   detected_language=detected_language,
                   last_student_message=last_student_message[:100],
                   total_student_messages=len(student_messages))

        # Generate analysis with language awareness (includes smart module selection)
        analysis = await agent.analyze_conversation(conversation_history=conversation, detected_language=detected_language)

        # Add detected language to analysis result
        analysis["detected_language"] = detected_language

        return analysis
    except Exception as e:
        logger.error("Failed to analyze conversation", error=str(e))
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


# Professor Agent Routes
@router.post("/professor/resources", response_model=Dict[str, Any])
async def get_learning_resources(request: ProfessorResourceRequest):
    """Get personalized learning resources based on feedback and keywords."""
    try:
        professor = get_professor_agent()

        # Create enhanced context for index selection based on module context and keywords
        context = None
        if request.module_context:
            context = {
                "module_title": request.module_context,
                "module_description": request.module_context,
                "module_category": "medical_education"
            }
        elif request.keywords:
            # Create context from keywords to help with index selection
            keywords_text = " ".join(request.keywords)
            context = {
                "module_title": keywords_text,
                "module_description": keywords_text,
                "module_category": "auto"  # Let the index selector decide
            }

        # Extract user message from feedback for language detection
        user_message = ""
        if request.feedback:
            # Look for text in various feedback fields
            feedback_text = str(request.feedback)
            if "areas_for_improvement" in request.feedback:
                user_message += str(request.feedback.get("areas_for_improvement", "")) + " "
            if "strengths" in request.feedback:
                user_message += str(request.feedback.get("strengths", "")) + " "
            if "suggestions" in request.feedback:
                user_message += str(request.feedback.get("suggestions", "")) + " "
            if "overall_feedback" in request.feedback:
                user_message += str(request.feedback.get("overall_feedback", "")) + " "

        # Detect language from keywords first, then user message, then module context
        language_detector = create_language_detector()
        if request.keywords:
            # Use keywords for language detection since they're more reliable
            keywords_text = " ".join(request.keywords)
            detected_language = language_detector.detect_language(keywords_text)
        elif user_message.strip():
            detected_language = language_detector.detect_language(user_message)
        else:
            detected_language = language_detector.detect_language(request.module_context or "")

        # Get learning resources with language awareness
        result = await professor.get_learning_resources(
            keywords=request.keywords,
            feedback=request.feedback,
            module_context=request.module_context,
            context=context,
            detected_language=detected_language
        )

        # Add detected language to result
        result["detected_language"] = detected_language

        return result

    except Exception as e:
        logger.error("Failed to get learning resources", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to get learning resources")


@router.post("/professor/keywords", response_model=Dict[str, List[str]])
async def extract_keywords(request: Dict[str, str]):
    """Extract learning keywords from text."""
    try:
        agent = get_professor_agent()

        # Fix parameter name - should be 'text' not just the string
        keywords = await agent.extract_keywords_from_text(request["text"])

        return {"keywords": keywords}
    except Exception as e:
        logger.error("Failed to extract keywords", error=str(e))
        raise HTTPException(
            status_code=500, detail=f"Keyword extraction failed: {str(e)}"
        )


# Knowledge Base Q&A Routes
class QARequest(BaseModel):
    question: str
    module_context: Optional[str] = None
    max_results: int = 5


class QAResponse(BaseModel):
    question: str
    answer: str
    sources_used: List[Dict[str, Any]]
    knowledge_available: bool
    similarity_scores: List[float] = []


@router.post("/qa/ask", response_model=QAResponse)
async def ask_knowledge_base_question(request: QARequest):
    """Ask a question using the knowledge base."""
    try:
        professor = get_professor_agent()

        # Create enhanced context for index selection based on module context and question
        context = None
        if request.module_context:
            context = {
                "module_title": request.module_context,
                "module_description": request.module_context,
                "module_category": "medical_education"
            }
        else:
            # Create context from question to help with index selection
            context = {
                "module_title": request.question[:100],  # Use first 100 chars of question
                "module_description": request.question,
                "module_category": "auto"  # Let the index selector decide
            }

        # Answer question with context-aware index selection
        answer = await professor.answer_question(
            question=request.question,
            module_context=request.module_context,
            context=context
        )

        # For now, return a simplified response
        # In a full implementation, you might want to return the actual sources used
        return QAResponse(
            question=request.question,
            answer=answer,
            sources_used=[],  # Could be enhanced to return actual sources
            knowledge_available=True,
            similarity_scores=[]
        )

    except Exception as e:
        logger.error("Failed to answer question", error=str(e), question=request.question)
        raise HTTPException(status_code=500, detail="Failed to answer question")


@router.post("/module/validate", response_model=ModuleValidationResponse)
async def validate_module_knowledge(request: ModuleValidationRequest):
    """
    Validate if a module exists in the knowledge base.
    Checks both clinical and literary indexes for comprehensive coverage.
    """
    try:
        professor = get_professor_agent()
        if not professor.knowledge_validator:
            return ModuleValidationResponse(
                module_exists=False,
                confidence_score=0.0,
                index_used="none",
                message="Knowledge base validation not available. Please contact system administrator.",
                module_title=request.module_title,
                module_description=request.module_description,
                validation_details={
                    "error": "Knowledge validator not available",
                    "available_indexes": []
                }
            )

        search_query = f"{request.module_title} {request.module_subject or ''} {request.module_description}"

        # Validate against clinical index
        clinical_context = {
            "module_title": request.module_title,
            "module_description": request.module_description,
            "module_category": "clinical"
        }
        clinical_validation = await professor.knowledge_validator.validate_topic_knowledge(
            query=search_query,
            context=clinical_context,
            top_k=10
        )

        # Validate against literary index
        literary_context = {
            "module_title": request.module_title,
            "module_description": request.module_description,
            "module_category": "humanities"
        }
        literary_validation = await professor.knowledge_validator.validate_topic_knowledge(
            query=search_query,
            context=literary_context,
            top_k=10
        )

        clinical_exists = clinical_validation.get("has_knowledge", False)
        literary_exists = literary_validation.get("has_knowledge", False)
        clinical_score = clinical_validation.get("max_similarity", 0.0)
        literary_score = literary_validation.get("max_similarity", 0.0)
        clinical_docs = clinical_validation.get("relevant_docs", [])
        literary_docs = literary_validation.get("relevant_docs", [])

        module_exists = clinical_exists or literary_exists
        max_similarity = max(clinical_score, literary_score)
        if clinical_score >= literary_score:
            index_used = "clinical-scientific-corpus"
            primary_docs = clinical_docs
        else:
            index_used = "literary-philosophical-corpus"
            primary_docs = literary_docs

        if module_exists:
            if clinical_exists and literary_exists:
                message = f"Module '{request.module_title}' is covered in both clinical and humanities knowledge bases. You can proceed with creating this module."
            elif clinical_exists:
                message = f"Module '{request.module_title}' is covered in our clinical knowledge base. You can proceed with creating this module."
            else:
                message = f"Module '{request.module_title}' is covered in our humanities knowledge base. You can proceed with creating this module."
        else:
            message = f"Module '{request.module_title}' is not sufficiently covered in our knowledge bases. Please contact the system administrator or choose a different module topic."

        validation_details = {
            "total_documents_found": len(clinical_docs) + len(literary_docs),
            "max_similarity_score": max_similarity,
            "min_similarity_threshold": professor.knowledge_validator.min_similarity_threshold,
            "search_query": search_query,
            "clinical_index": {
                "exists": clinical_exists,
                "score": clinical_score,
                "documents_found": len(clinical_docs),
                "document_titles": [doc.get("title", "Untitled") for doc in clinical_docs[:3]]
            },
            "literary_index": {
                "exists": literary_exists,
                "score": literary_score,
                "documents_found": len(literary_docs),
                "document_titles": [doc.get("title", "Untitled") for doc in literary_docs[:3]]
            },
            "primary_index": index_used,
            "coverage_type": "dual_index" if clinical_exists and literary_exists else "single_index" if module_exists else "none"
        }

        logger.info(
            "Module validation completed (dual-index)",
            module_title=request.module_title,
            module_exists=module_exists,
            clinical_exists=clinical_exists,
            literary_exists=literary_exists,
            clinical_score=clinical_score,
            literary_score=literary_score,
            primary_index=index_used
        )

        return ModuleValidationResponse(
            module_exists=module_exists,
            confidence_score=max_similarity,
            index_used=index_used,
            message=message,
            module_title=request.module_title,
            module_description=request.module_description,
            validation_details=validation_details
        )

    except Exception as e:
        logger.error("Module validation failed", error=str(e), module_title=request.module_title)
        return ModuleValidationResponse(
            module_exists=False,
            confidence_score=0.0,
            index_used="error",
            message="Module validation failed. Please contact system administrator.",
            module_title=request.module_title,
            module_description=request.module_description,
            validation_details={
                "error": str(e),
                "error_type": "validation_failure"
            }
        )


@router.post("/qa/validate-quiz", response_model=QuizValidationResponse)
async def validate_quiz(request: QuizValidationRequest):
    """
    Validate quiz questions and user answers, providing scoring and feedback.

    Supports multiple question types:
    - SINGLE_SELECT: Multiple choice with one correct answer
    - MULTIPLE_SELECT: Multiple choice with multiple correct answers
    - SHORT_ANSWER: Text-based answers that need semantic validation
    - SCENARIO: Complex scenario-based questions
    """
    try:
        professor = get_professor_agent()

        if not professor.knowledge_validator:
            return QuizValidationResponse(
                total_questions=len(request.questions),
                correct_answers=0,
                score_percentage=0.0,
                questions_results=[],
                overall_feedback="This topic is not part of the current knowledge base.",
                knowledge_available=False,
                module_title=request.module_title,
                module_description=request.module_description
            )

        questions_results = []
        correct_count = 0
        total_questions = len(request.questions)

        for i, question in enumerate(request.questions):
            question_result = {
                "question_index": i + 1,
                "question": question.question,
                "question_type": question.question_type,
                "user_answer": question.user_answer or question.user_answers,
                "is_correct": False,
                "correct_answer": None,
                "explanation": None,
                "feedback": "",
                "score": 0.0
            }

            # Use AI to determine correct answer from knowledge base
            try:
                if question.question_type == "SINGLE_SELECT":
                    # Create prompt to get correct answer from knowledge base
                    validation_prompt = f"""
                    Module: {request.module_title}
                    Description: {request.module_description}
                    Context: {request.module_context or ""}

                    Question: {question.question}
                    Options: {', '.join(question.options or [])}

                    Based on the knowledge base for this module, what is the correct answer to this question?
                    Respond with only the correct option text (exactly as it appears in the options).
                    """

                    ai_correct_answer = await professor._generate_ai_response(validation_prompt)
                    ai_correct_answer = ai_correct_answer.strip()

                    # Determine if user answer is correct
                    user_answer = question.user_answer or ""
                    is_correct = user_answer.lower() == ai_correct_answer.lower()

                    question_result["correct_answer"] = ai_correct_answer
                    question_result["is_correct"] = is_correct
                    question_result["score"] = 1.0 if is_correct else 0.0

                    if is_correct:
                        correct_count += 1
                        question_result["feedback"] = "Correct! Well done."
                    else:
                        question_result["feedback"] = f"Incorrect. The correct answer is: {ai_correct_answer}"

                elif question.question_type == "MULTIPLE_SELECT":
                    # For multiple select, get correct answers from AI
                    validation_prompt = f"""
                    Module: {request.module_title}
                    Description: {request.module_description}
                    Context: {request.module_context or ""}

                    Question: {question.question}
                    Options: {', '.join(question.options or [])}

                    Based on the knowledge base for this module, what are the correct answers to this question?
                    Respond with only the correct option texts separated by commas (exactly as they appear in the options).
                    """

                    ai_correct_answers_text = await professor._generate_ai_response(validation_prompt)
                    ai_correct_answers = [ans.strip() for ans in ai_correct_answers_text.split(',')]

                    user_answers = question.user_answers or []
                    if question.user_answer and not user_answers:
                        user_answers = [question.user_answer]

                    # Compare user answers with AI-determined correct answers
                    user_set = set([ans.lower() for ans in user_answers])
                    correct_set = set([ans.lower() for ans in ai_correct_answers])
                    is_correct = user_set == correct_set

                    question_result["correct_answer"] = ai_correct_answers
                    question_result["is_correct"] = is_correct
                    question_result["score"] = 1.0 if is_correct else 0.0

                    if is_correct:
                        correct_count += 1
                        question_result["feedback"] = "Correct! All answers are right."
                    else:
                        question_result["feedback"] = f"Partially correct. Correct answers: {', '.join(ai_correct_answers)}"

                elif question.question_type in ["SHORT_ANSWER", "SCENARIO", "SCENARIO_BASED"]:
                    # For short answer and scenario questions, use semantic validation
                    validation_prompt = f"""
                    Module: {request.module_title}
                    Description: {request.module_description}
                    Context: {request.module_context or ""}

                    Question: {question.question}
                    User Answer: {question.user_answer}

                    Based on the knowledge base for this module, evaluate if the user's answer is correct.

                    Consider:
                    1. Semantic similarity to the expected answer
                    2. Key concepts and terminology accuracy
                    3. Medical/scientific accuracy and relevance
                    4. Completeness of the answer

                    Respond with only: CORRECT, INCORRECT, or PARTIALLY_CORRECT
                    """

                    validation_response = await professor._generate_ai_response(validation_prompt)
                    validation_result = validation_response.strip().upper()

                    # Also get the expected correct answer for reference
                    correct_answer_prompt = f"""
                    Module: {request.module_title}
                    Description: {request.module_description}
                    Context: {request.module_context or ""}

                    Question: {question.question}

                    Based on the knowledge base for this module, what is the correct answer to this question?
                    Respond with only the correct answer in a concise manner.
                    """

                    try:
                        expected_answer = await professor._generate_ai_response(correct_answer_prompt)
                        expected_answer = expected_answer.strip()
                    except Exception:
                        expected_answer = "Unable to determine"

                    if validation_result == "CORRECT":
                        is_correct = True
                        score = 1.0
                        feedback = "Correct! Your answer demonstrates good understanding."
                    elif validation_result == "PARTIALLY_CORRECT":
                        is_correct = False
                        score = 0.5
                        feedback = f"Partially correct. The expected answer is: {expected_answer}"
                    else:  # INCORRECT
                        is_correct = False
                        score = 0.0
                        feedback = f"Incorrect. The correct answer is: {expected_answer}"

                    question_result["is_correct"] = is_correct
                    question_result["score"] = score
                    question_result["feedback"] = feedback
                    question_result["correct_answer"] = expected_answer

                    if is_correct:
                        correct_count += 1
                    elif score == 0.5:
                        correct_count += 0.5

            except Exception as e:
                logger.error(f"Failed to validate question {i+1}", error=str(e))
                question_result["feedback"] = "Unable to validate answer. Please review the material."
                question_result["score"] = 0.0

            questions_results.append(question_result)

        # Calculate overall score
        score_percentage = (correct_count / total_questions) * 100 if total_questions > 0 else 0.0

        # Generate overall feedback
        if score_percentage >= 90:
            overall_feedback = "Excellent performance! You have a strong understanding of this topic."
        elif score_percentage >= 70:
            overall_feedback = "Good work! You have a solid grasp of the material with room for improvement."
        elif score_percentage >= 50:
            overall_feedback = "Fair performance. Consider reviewing the key concepts to improve your understanding."
        else:
            overall_feedback = "You may need additional study on this topic. Focus on the areas where you struggled."

        return QuizValidationResponse(
            total_questions=total_questions,
            correct_answers=int(correct_count),
            score_percentage=round(score_percentage, 2),
            questions_results=questions_results,
            overall_feedback=overall_feedback,
            knowledge_available=True,
            module_title=request.module_title,
            module_description=request.module_description
        )

    except Exception as e:
        logger.error("Failed to validate quiz", error=str(e))
        raise HTTPException(
            status_code=500, detail=f"Quiz validation failed: {str(e)}"
        )


@router.post("/qa/validate-quiz-from-context", response_model=QuizValidationResponse)
async def validate_quiz_from_context(request: QuizValidationRequest):
    """
    Validate quiz questions parsed from module_context string.

    This endpoint specifically handles the format where questions are embedded in module_context
    and uses the knowledge base to determine correct answers.
    """
    try:
        professor = get_professor_agent()

        if not professor.knowledge_validator:
            return QuizValidationResponse(
                total_questions=0,
                correct_answers=0,
                score_percentage=0.0,
                questions_results=[],
                overall_feedback="This topic is not part of the current knowledge base.",
                knowledge_available=False,
                module_title=request.module_title,
                module_description=request.module_description
            )

        # Parse and validate questions from module_context
        validation_result = await professor.parse_and_validate_quiz_questions(
            module_context=request.module_context or "",
            module_title=request.module_title,
            module_description=request.module_description
        )

        if not validation_result.get("knowledge_available", False):
            return QuizValidationResponse(
                total_questions=0,
                correct_answers=0,
                score_percentage=0.0,
                questions_results=[],
                overall_feedback="This topic is not part of the current knowledge base.",
                knowledge_available=False,
                module_title=request.module_title,
                module_description=request.module_description
            )

        questions_results = []
        correct_count = 0
        total_questions = len(validation_result.get("questions", []))

        for i, question in enumerate(validation_result.get("questions", [])):
            question_result = {
                "question_index": i + 1,
                "question": question.get("question", ""),
                "question_type": question.get("question_type", "SINGLE_SELECT"),
                "user_answer": question.get("user_answer"),
                "is_correct": question.get("is_correct", False),
                "correct_answer": question.get("correct_answer"),
                "options": question.get("options", []),
                "feedback": question.get("feedback", ""),
                "score": question.get("score", 0.0)
            }

            if question.get("is_correct", False):
                correct_count += 1

            questions_results.append(question_result)

        # Calculate overall score
        score_percentage = (correct_count / total_questions) * 100 if total_questions > 0 else 0.0

        # Generate overall feedback
        if score_percentage >= 90:
            overall_feedback = "Excellent performance! You have a strong understanding of this topic."
        elif score_percentage >= 70:
            overall_feedback = "Good work! You have a solid grasp of the material with room for improvement."
        elif score_percentage >= 50:
            overall_feedback = "Fair performance. Consider reviewing the key concepts to improve your understanding."
        else:
            overall_feedback = "You may need additional study on this topic. Focus on the areas where you struggled."

        return QuizValidationResponse(
            total_questions=total_questions,
            correct_answers=int(correct_count),
            score_percentage=round(score_percentage, 2),
            questions_results=questions_results,
            overall_feedback=overall_feedback,
            knowledge_available=True,
            module_title=request.module_title,
            module_description=request.module_description
        )

    except Exception as e:
        logger.error("Failed to validate quiz from context", error=str(e))
        raise HTTPException(
            status_code=500, detail=f"Quiz validation failed: {str(e)}"
        )


# Resource Content Retrieval Routes
class ResourceContentResponse(BaseModel):
    resource_id: str
    title: str
    content: str
    metadata: Dict[str, Any]
    similarity_score: Optional[float] = None
    index_used: Optional[str] = None
    retrieved_at: str


class ResourceSummaryResponse(BaseModel):
    resource_id: str
    title: str
    content_preview: str
    metadata: Dict[str, Any]
    similarity_score: Optional[float] = None
    index_used: Optional[str] = None


@router.get("/resources", response_model=List[ResourceSummaryResponse])
async def get_all_resources(
    limit: int = 50,
    index_name: Optional[str] = None,
    namespace: Optional[str] = None
):
    """Get a list of all available resources with previews."""
    try:
        professor = get_professor_agent()

        if not professor.knowledge_validator or not professor.knowledge_validator.vector_store:
            raise HTTPException(
                status_code=500,
                detail="Knowledge base not available"
            )

        try:
            # Get all resources from the vector store
            # Use a generic query that will match most documents
            generic_query = "medical education psychology therapy development"
            results = await professor.knowledge_validator.vector_store.similarity_search(
                query=generic_query,
                top_k=limit,
                filter_metadata=None,
                namespace=namespace
            )

            # Format the response
            resources = []
            for result in results:
                content_preview = result.get("text", "")[:500]  # Primary field in HEP modules
                if not content_preview:
                    content_preview = result.get("content", "")[:500]  # Alternative field name

                if not content_preview:
                    content_preview = "Content preview not available"

                resources.append(ResourceSummaryResponse(
                    resource_id=result.get("id", ""),
                    title=result.get("module_title", result.get("title", "Untitled Resource")),
                    content_preview=content_preview + "..." if len(content_preview) >= 500 else content_preview,
                    metadata={
                        "source": result.get("source"),
                        "module": result.get("module"),
                        "difficulty": result.get("difficulty"),
                        "tags": result.get("tags", []),
                        "author": result.get("author"),
                        "teaching_unit": result.get("teaching_unit"),
                        "index_used": result.get("index_used"),
                        "index_dimension": result.get("index_dimension")
                    },
                    similarity_score=result.get("score"),
                    index_used=result.get("index_used")
                ))

            return resources

        except Exception as e:
            logger.error(f"Failed to retrieve all resources", error=str(e))
            raise HTTPException(
                status_code=500,
                detail=f"Failed to retrieve resources: {str(e)}"
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get all resources", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get resources: {str(e)}"
        )


@router.get("/resources/{resource_id}/content", response_model=ResourceContentResponse)
async def get_resource_content(resource_id: str):
    """Get the full content of a specific resource by ID."""
    try:
        professor = get_professor_agent()

        if not professor.knowledge_validator or not professor.knowledge_validator.vector_store:
            raise HTTPException(
                status_code=500,
                detail="Knowledge base not available"
            )

        try:
            # Use the same approach as the list endpoint to ensure consistency
            logger.info(f"Searching for resource with ID: {resource_id}")

            # Step 1: Try multiple search strategies to maximize chances of finding the resource
            target_resource = None
            generic_query = "medical education psychology therapy development"

            # Strategy 1: Search with high top_k to get a large pool
            logger.info(f"Strategy 1: Broad search with high top_k")
            results = await professor.knowledge_validator.vector_store.similarity_search(
                query=generic_query,
                top_k=200,  # Increase to get more results
                filter_metadata=None
            )

            logger.info(f"Broad search returned {len(results)} results")
            for result in results:
                if result.get("id") == resource_id:
                    target_resource = result
                    logger.info(f"✅ Found resource in broad search")
                    break

            # Strategy 2: If not found, try with different queries
            if not target_resource:
                logger.info(f"Strategy 2: Trying different search queries")
                alternative_queries = [
                    "psychologie développement",
                    "education psychology",
                    "learning modules",
                    "medical training"
                ]

                for alt_query in alternative_queries:
                    logger.info(f"Trying query: {alt_query}")
                    alt_results = await professor.knowledge_validator.vector_store.similarity_search(
                        query=alt_query,
                        top_k=100,
                        filter_metadata=None
                    )

                    logger.info(f"Query '{alt_query}' returned {len(alt_results)} results")
                    for result in alt_results:
                        if result.get("id") == resource_id:
                            target_resource = result
                            logger.info(f"✅ Found resource with query: {alt_query}")
                            break

                    if target_resource:
                        break

            # Strategy 3: Metadata search as final fallback
            if not target_resource:
                logger.info(f"Strategy 3: Metadata search fallback")
                try:
                    results = await professor.knowledge_validator.vector_store.search_by_metadata(
                        filters={"id": resource_id},
                        top_k=1
                    )
                    if results:
                        target_resource = results[0]
                        logger.info(f"✅ Found resource via metadata search")
                except Exception as meta_error:
                    logger.warning(f"Metadata search failed: {meta_error}")

            if not target_resource:
                raise HTTPException(
                    status_code=404,
                    detail=f"Resource with ID '{resource_id}' not found"
                )

            # Get the full content - try different field names
            content = target_resource.get("text", "")  # Primary field in HEP modules
            if not content:
                content = target_resource.get("content", "")  # Alternative field name

            if not content:
                content = "Content not available for this resource"

            logger.info(f"Retrieved content for resource {resource_id}: {len(content)} characters")

            # Format the response
            return ResourceContentResponse(
                resource_id=resource_id,
                title=target_resource.get("module_title", target_resource.get("title", "Untitled Resource")),
                content=content,
                metadata={
                    "source": target_resource.get("source"),
                    "module": target_resource.get("module"),
                    "difficulty": target_resource.get("difficulty"),
                    "tags": target_resource.get("tags", []),
                    "author": target_resource.get("author"),
                    "teaching_unit": target_resource.get("teaching_unit"),
                    "index_used": target_resource.get("index_used"),
                    "index_dimension": target_resource.get("index_dimension")
                },
                similarity_score=target_resource.get("score"),
                index_used=target_resource.get("index_used"),
                retrieved_at=datetime.datetime.now().isoformat()
            )

        except HTTPException:
            # Re-raise HTTP exceptions (like 404)
            raise
        except Exception as e:
            logger.error(f"Failed to retrieve resource content for ID {resource_id}", error=str(e), exc_info=True)
            raise HTTPException(
                status_code=500,
                detail=f"Failed to retrieve resource content: {str(e)}"
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get resource content", error=str(e), resource_id=resource_id)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get resource content: {str(e)}"
        )


# Combined Workflow Routes
@router.post("/workflow/complete-session")
async def complete_learning_session(
    conversation_history: List[ChatMessage],
    patient_context: Optional[Dict[str, Any]] = None,
    module_context: Optional[str] = None,
):
    """Complete a full learning session: analyze conversation and get resources."""
    try:
        supervisor = get_supervisor_agent()
        professor = get_professor_agent()

        # Format conversation
        conversation = [
            {"role": msg.role, "content": msg.content} for msg in conversation_history
        ]

        # Step 1: Analyze conversation - remove patient_context parameter
        analysis = await supervisor.analyze_conversation(
            conversation_history=conversation
        )

        # Step 2: Extract keywords from feedback
        feedback_text = " ".join(
            [
                *analysis.get("areas_for_improvement", []),
                *analysis.get("missed_opportunities", []),
            ]
        )

        keywords = (
            await professor.extract_keywords_from_text(feedback_text)
            if feedback_text
            else []
        )

        # Step 3: Get learning resources
        resources = await professor.get_learning_resources(
            keywords=keywords, feedback=analysis, module_context=module_context
        )

        return {"analysis": analysis, "resources": resources, "session_complete": True}
    except Exception as e:
        logger.error("Failed to complete learning session", error=str(e))
        raise HTTPException(
            status_code=500, detail=f"Session completion failed: {str(e)}"
        )


@router.post("/quiz/generate", response_model=QuizGenerationResponse)
async def generate_quiz_questions(request: QuizGenerationRequest):
    """
    Generate quiz questions based on provided content and specifications.

    Creates pedagogically sound questions that test understanding, not just memorization.
    Supports multiple question types and difficulty levels.
    """
    try:
        logger.info("Starting quiz generation",
                   question_count=request.question_count,
                   subject=request.subject,
                   category=request.category,
                   difficulty=request.difficulty,
                   quiz_type=request.quiz_type,
                   module_id=request.module_id)

        professor = get_professor_agent()

        # Generate quiz questions using the professor agent
        generated_questions = await professor.generate_quiz_questions(
            question_count=request.question_count,
            subject=request.subject,
            category=request.category,
            difficulty=request.difficulty,
            question_types=request.question_types,
            description=request.description,
            content_context=request.content_context,
            module_title=request.module_title,
            module_description=request.module_description,
            chapter_title=request.chapter_title,
            chapter_content=request.chapter_content,
            bibliography_references=request.bibliography_references,
            language=request.language or "french"
        )

        # Check if questions were actually generated
        questions = generated_questions.get("questions", [])
        if not questions:
            logger.warning("No questions generated",
                          metadata=generated_questions.get("metadata", {}),
                          request_data=request.dict())
            raise HTTPException(
                status_code=422,
                detail="No questions were generated. Please check your input parameters and try again."
            )

        logger.info("Quiz generation successful",
                   questions_generated=len(questions),
                   subject=request.subject)

        return QuizGenerationResponse(
            questions=questions,
            total_questions=len(questions),
            subject=request.subject,
            category=request.category,
            difficulty=request.difficulty,
            question_types_used=request.question_types,
            generation_metadata=generated_questions.get("metadata", {})
        )

    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        logger.error("Failed to generate quiz questions",
                    error=str(e),
                    error_type=type(e).__name__,
                    request_data=request.dict())
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate quiz questions: {str(e)}"
        )

"""
Quiz Chat API Routes

This module provides API endpoints for quiz chat sessions, separate from anchor chat sessions.
Quiz sessions provide general quiz preparation guidance without specific content references.
"""

from datetime import datetime
from typing import List, Optional, Dict, Any, Union
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, validator, model_validator
import structlog

from ai_professor.agents.professor_agent import ProfessorAgent
from ai_professor.utils import create_language_detector

logger = structlog.get_logger(__name__)
router = APIRouter()

def get_professor_agent() -> ProfessorAgent:
    """Get professor agent instance."""
    return ProfessorAgent()


# Pydantic Models for Quiz Chat
class QuizQuestion(BaseModel):
    _id: str
    question: str
    type: str  # "MULTIPLE_CHOICE", "TRUE_FALSE", "SHORT_ANSWER", etc.
    options: Optional[List[str]] = None
    answer: List[str]  # Correct answers
    explanation: str
    sequence: int
    tags: List[str]

class UserAnswer(BaseModel):
    question_id: str
    user_answer: List[str]  # User's answers
    time_spent_seconds: int
    attempt_number: int
    score_percentage: float
    is_passed: bool
    completed_at: str

class QuizChatStartRequest(BaseModel):
    module_title: str
    quiz_subject: Optional[str] = None
    quiz_questions: Optional[List[QuizQuestion]] = None
    user_answers: Optional[List[UserAnswer]] = None

class QuizDetails(BaseModel):
    module_title: str
    quiz_subject: Optional[str] = None
    quiz_questions: Optional[List[QuizQuestion]] = None
    user_answers: Optional[List[UserAnswer]] = None

class QuizConversationHistory(BaseModel):
    role: str  # "STUDENT" | "QUIZ_ASSISTANT" | "AI_RESOURCE_ADVISOR"
    content: str
    timestamp: Union[datetime, str]

    @validator('timestamp', pre=True)
    def parse_timestamp(cls, v):
        if isinstance(v, str):
            try:
                # Try parsing ISO format timestamp
                return datetime.fromisoformat(v.replace('Z', '+00:00'))
            except ValueError:
                # If that fails, try other common formats
                try:
                    return datetime.strptime(v, '%Y-%m-%dT%H:%M:%S.%fZ')
                except ValueError:
                    try:
                        return datetime.strptime(v, '%Y-%m-%dT%H:%M:%SZ')
                    except ValueError:
                        raise ValueError(f"Unable to parse timestamp: {v}")
        return v

class QuizChatRequest(BaseModel):
    message: str
    conversation_history: List[QuizConversationHistory]
    quiz_details: QuizDetails

class QuizChatResponse(BaseModel):
    message: str
    metadata: Dict[str, Any]

class QuizResourceRequest(BaseModel):
    quiz_details: Optional[QuizDetails] = None
    conversation_history: List[QuizConversationHistory]
    keywords: List[str]

    # Support for flat structure (for backward compatibility)
    module_title: Optional[str] = None
    quiz_subject: Optional[str] = None
    quiz_questions: Optional[List[QuizQuestion]] = None
    user_answers: Optional[List[UserAnswer]] = None

    @model_validator(mode='before')
    @classmethod
    def create_quiz_details(cls, values):
        # If quiz_details is provided, use it
        if isinstance(values, dict) and values.get('quiz_details') is not None:
            return values

        # Otherwise, create from flat structure
        if isinstance(values, dict) and values.get('module_title') is not None:
            values['quiz_details'] = QuizDetails(
                module_title=values.get('module_title'),
                quiz_subject=values.get('quiz_subject'),
                quiz_questions=values.get('quiz_questions'),
                user_answers=values.get('user_answers')
            )
            return values

        # If neither is provided, raise validation error
        raise ValueError("Either quiz_details or module_title must be provided")

class QuizResource(BaseModel):
    title: str
    type: str
    description: str
    url: str
    difficulty: str
    estimated_time: str
    tags: List[str]

class QuizResourceResponse(BaseModel):
    resources: List[QuizResource]
    recommendations: str
    total_found: int
    knowledge_available: bool
    keywords: List[str]

async def generate_quiz_welcome_message(quiz_details: QuizDetails) -> QuizChatResponse:
    """Generate welcome message for quiz chat session."""
    try:
        # Detect language from module title
        detector = create_language_detector()
        detected_language = detector.detect_language(quiz_details.module_title)
        logger.info("Language detected for quiz session", language=detected_language)
    except Exception as e:
        logger.error("Error in language detection, using default", error=str(e))
        detected_language = "french"

    try:
        # Analyze quiz context for personalized welcome message
        has_questions = quiz_details.quiz_questions and len(quiz_details.quiz_questions) > 0
        has_user_answers = quiz_details.user_answers and len(quiz_details.user_answers) > 0

        # Calculate performance metrics if user answers are available
        performance_context = ""
        if has_user_answers:
            total_questions = len(quiz_details.user_answers)
            correct_answers = sum(1 for answer in quiz_details.user_answers if answer.is_passed)
            avg_score = sum(answer.score_percentage for answer in quiz_details.user_answers) / total_questions
            performance_context = f" (Score: {avg_score:.1f}%, {correct_answers}/{total_questions} correct)"

        # Generate language-appropriate welcome message with context
        if detected_language == "french":
            if has_questions and has_user_answers:
                message = f"Bonjour ! Je suis là pour vous aider à améliorer votre performance au quiz sur '{quiz_details.quiz_subject or quiz_details.module_title}'{performance_context}. J'ai accès aux questions du quiz et à vos réponses précédentes. Comment puis-je vous aider à mieux comprendre les concepts ?"
            elif has_questions:
                message = f"Bonjour ! Je suis là pour vous aider à préparer votre quiz sur '{quiz_details.quiz_subject or quiz_details.module_title}'. J'ai accès aux questions du quiz pour vous donner des conseils ciblés. Avez-vous des questions spécifiques ?"
            elif quiz_details.quiz_subject:
                message = f"Bonjour ! Je suis là pour vous aider à préparer votre quiz sur '{quiz_details.quiz_subject}' dans le module '{quiz_details.module_title}'. Avez-vous des questions sur ce sujet ou souhaitez-vous des conseils pour votre préparation ?"
            else:
                message = f"Bonjour ! Je suis là pour vous aider à préparer votre quiz sur le module '{quiz_details.module_title}'. Avez-vous des questions sur ce module ou souhaitez-vous des conseils pour votre préparation ?"
        else:  # Default to English
            if has_questions and has_user_answers:
                message = f"Hello! I'm here to help you improve your quiz performance on '{quiz_details.quiz_subject or quiz_details.module_title}'{performance_context}. I have access to the quiz questions and your previous answers. How can I help you better understand the concepts?"
            elif has_questions:
                message = f"Hello! I'm here to help you prepare for your quiz on '{quiz_details.quiz_subject or quiz_details.module_title}'. I have access to the quiz questions to give you targeted advice. Do you have any specific questions?"
            elif quiz_details.quiz_subject:
                message = f"Hello! I'm here to help you prepare for your quiz on '{quiz_details.quiz_subject}' in Module '{quiz_details.module_title}'. Do you have any questions about this topic or would you like some preparation tips?"
            else:
                message = f"Hello! I'm here to help you prepare for your quiz on Module '{quiz_details.module_title}'. Do you have any questions about this module or would you like some preparation tips?"

        metadata = {
            "session_type": "quiz",
            "conversation_type": "quiz_preparation",
            "has_quiz_questions": has_questions,
            "has_user_answers": has_user_answers,
            "total_questions": len(quiz_details.quiz_questions) if has_questions else 0,
            "detected_language": detected_language,
            "conversation_language": detected_language
        }

        return QuizChatResponse(message=message, metadata=metadata)

    except Exception as e:
        logger.error("Failed to generate quiz welcome message, using fallback", error=str(e))
        # Simple fallback message
        if detected_language == "french":
            fallback_message = f"Bonjour ! Je suis là pour vous aider avec votre quiz sur '{quiz_details.module_title}'. Avez-vous des questions ?"
        else:
            fallback_message = f"Hello! I'm here to help you with your quiz on '{quiz_details.module_title}'. Do you have any questions?"

        return QuizChatResponse(
            message=fallback_message,
            metadata={
                "session_type": "quiz",
                "conversation_type": "fallback",
                "detected_language": detected_language,
                "conversation_language": detected_language,
                "error": str(e)
            }
        )

async def generate_quiz_ai_response(
    message: str,
    quiz_details: QuizDetails,
    conversation_history: List[QuizConversationHistory],
    professor: ProfessorAgent = None,
    detected_language: str = "french"
) -> QuizChatResponse:
    """Generate AI response for quiz chat conversation."""
    try:
        if professor is None:
            professor = get_professor_agent()

        # Build conversation context
        conversation_context = ""
        if conversation_history:
            conversation_context = "\n\nPrevious conversation:\n"
            for msg in conversation_history[-5:]:  # Last 5 messages for context
                if msg.role == "STUDENT":
                    role_name = "Student"
                elif msg.role in ["QUIZ_ASSISTANT", "AI_RESOURCE_ADVISOR"]:
                    role_name = "Quiz Assistant"
                else:
                    role_name = "Assistant"
                conversation_context += f"{role_name}: {msg.content}\n"

        # Language instruction
        language_instruction = "Respond in French." if detected_language == "french" else "Respond in English."

        # Build comprehensive quiz context
        quiz_subject_context = f" on {quiz_details.quiz_subject}" if quiz_details.quiz_subject else ""

        # Add quiz questions context if available
        quiz_questions_context = ""
        if quiz_details.quiz_questions:
            quiz_questions_context = "\n\nQuiz Questions Available:\n"
            for i, q in enumerate(quiz_details.quiz_questions[:5], 1):  # Show first 5 questions
                quiz_questions_context += f"{i}. {q.question}\n"
                if q.options:
                    quiz_questions_context += f"   Options: {', '.join(q.options)}\n"
                quiz_questions_context += f"   Correct Answer: {', '.join(q.answer)}\n"
                quiz_questions_context += f"   Explanation: {q.explanation}\n"
                quiz_questions_context += f"   Tags: {', '.join(q.tags)}\n\n"

        # Add user performance context if available
        user_performance_context = ""
        if quiz_details.user_answers:
            user_performance_context = "\n\nUser's Previous Performance:\n"
            total_questions = len(quiz_details.user_answers)
            correct_answers = sum(1 for answer in quiz_details.user_answers if answer.is_passed)
            avg_score = sum(answer.score_percentage for answer in quiz_details.user_answers) / total_questions

            user_performance_context += f"- Overall Score: {avg_score:.1f}% ({correct_answers}/{total_questions} correct)\n"
            user_performance_context += f"- Attempt Number: {max(answer.attempt_number for answer in quiz_details.user_answers)}\n"

            # Show incorrect answers for targeted help
            incorrect_answers = [answer for answer in quiz_details.user_answers if not answer.is_passed]
            if incorrect_answers:
                user_performance_context += f"- Areas needing improvement: {len(incorrect_answers)} questions\n"
                for answer in incorrect_answers[:3]:  # Show first 3 incorrect
                    question = next((q for q in quiz_details.quiz_questions if q._id == answer.question_id), None)
                    if question:
                        user_performance_context += f"  * Question: {question.question}\n"
                        user_performance_context += f"    User's Answer: {', '.join(answer.user_answer)}\n"
                        user_performance_context += f"    Correct Answer: {', '.join(question.answer)}\n"

        context_prompt = f"""
        You are an intelligent quiz preparation assistant helping a student improve their quiz performance{quiz_subject_context} in Module: {quiz_details.module_title}.

        Your role is to provide:
        - Targeted quiz preparation guidance based on available questions
        - Specific help with areas where the student struggled (if performance data available)
        - Study strategies tailored to the quiz content
        - Explanations of concepts they got wrong
        - General learning recommendations
        - Encouragement and motivation

        Educational Context:
        - Module: {quiz_details.module_title}
        - Quiz Subject: {quiz_details.quiz_subject or "General module content"}
        - Session Type: Quiz preparation with comprehensive context
        {quiz_questions_context}{user_performance_context}{conversation_context}

        Student's question: {message}

        Provide a direct, concise answer focused on quiz preparation. Use the available quiz questions and performance data to give targeted advice. Be brief and to the point. Do not ask any questions.
        {language_instruction}
        """

        ai_response = await professor._generate_ai_response(context_prompt)
        message_response = ai_response

        metadata = {
            "phase": "quiz_preparation",
            "session_type": "quiz",
            "topic_focus": quiz_details.quiz_subject or quiz_details.module_title,
            "has_quiz_questions": bool(quiz_details.quiz_questions),
            "has_user_answers": bool(quiz_details.user_answers),
            "total_questions": len(quiz_details.quiz_questions) if quiz_details.quiz_questions else 0,
            "detected_language": detected_language
        }

        return QuizChatResponse(message=message_response, metadata=metadata)

    except Exception as e:
        logger.error("Failed to generate quiz AI response", error=str(e))

        # Fallback response
        conversation_summary = ""
        if conversation_history:
            recent_messages = [msg.content for msg in conversation_history[-3:]]
            conversation_summary = f" Based on our previous discussion about {', '.join(recent_messages[:2])}, "

        topic = quiz_details.quiz_subject or quiz_details.module_title
        if detected_language == "french":
            message_response = f"Je comprends que vous avez des questions sur {topic}.{conversation_summary}Je suis là pour vous aider avec votre préparation de quiz. Veuillez me faire savoir ce que vous aimeriez savoir sur ce sujet."
        else:
            message_response = f"I understand you have questions about {topic}.{conversation_summary}I'm here to help with your quiz preparation. Please let me know what you'd like to know about this topic."

        metadata = {
            "phase": "fallback_response",
            "session_type": "quiz",
            "error": str(e),
            "detected_language": detected_language
        }

        return QuizChatResponse(message=message_response, metadata=metadata)


@router.post("/start")
async def start_quiz_chat_session(request: QuizChatStartRequest) -> QuizChatResponse:
    """
    Start a new quiz chat session.

    This endpoint is specifically designed for quiz preparation sessions,
    providing general guidance without specific content references.
    """
    try:
        # Validate request data
        if not request.module_title:
            raise HTTPException(
                status_code=400,
                detail="module_title is required"
            )

        # Create quiz details with comprehensive context
        quiz_details = QuizDetails(
            module_title=request.module_title,
            quiz_subject=request.quiz_subject,
            quiz_questions=request.quiz_questions,
            user_answers=request.user_answers
        )

        # Generate welcome message
        response = await generate_quiz_welcome_message(quiz_details)

        return response

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to start quiz chat session", error=str(e))

        # Ultra-simple fallback
        fallback_message = f"Hello! I'm here to help you with your quiz on '{request.module_title}'. Do you have any questions?"

        return QuizChatResponse(
            message=fallback_message,
            metadata={
                "session_type": "quiz",
                "conversation_type": "emergency_fallback",
                "error": str(e)
            }
        )

@router.post("/chat")
async def quiz_chat_conversation(request: QuizChatRequest) -> QuizChatResponse:
    """
    Handle ongoing quiz chat conversation.

    Provides quiz preparation guidance and general learning support.
    """
    try:
        # Detect language from conversation history (prioritize first AI message)
        detected_language = "french"  # Default
        try:
            detector = create_language_detector()
            # Look for first AI message to maintain language consistency
            for msg in request.conversation_history:
                if msg.role in ["QUIZ_ASSISTANT", "AI_RESOURCE_ADVISOR"]:
                    detected_language = detector.detect_language(msg.content)
                    break
            # If no AI messages found, detect from current message
            if not any(msg.role in ["QUIZ_ASSISTANT", "AI_RESOURCE_ADVISOR"] for msg in request.conversation_history):
                detected_language = detector.detect_language(request.message)
        except Exception as e:
            logger.error("Error in language detection, using default", error=str(e))
            detected_language = "french"

        # Generate AI response
        response = await generate_quiz_ai_response(
            message=request.message,
            quiz_details=request.quiz_details,
            conversation_history=request.conversation_history,
            detected_language=detected_language
        )

        # Add session type to metadata
        response.metadata["session_type"] = "quiz"

        return response

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to process quiz chat conversation", error=str(e))
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process quiz chat conversation: {str(e)}"
        )

@router.get("/health")
async def health_check():
    """Health check endpoint for quiz chat."""
    return {"status": "healthy", "service": "quiz-chat"}

@router.post("/resources")
async def generate_quiz_resources(request: QuizResourceRequest) -> QuizResourceResponse:
    """
    Generate learning resources for quiz preparation based on quiz details and conversation context.
    Uses the same professor agent functionality as anchor chat.
    """
    try:
        import time
        start_time = time.time()
        logger.info("Generating quiz resources - START",
                   module_title=request.quiz_details.module_title,
                   quiz_subject=request.quiz_details.quiz_subject,
                   keywords_count=len(request.keywords))

        # Quick response option - return basic resources immediately if requested
        if len(request.keywords) == 0 and not request.conversation_history:
            logger.info("Quick response requested - returning basic resources")
            detected_language = "french"  # Default
            if request.quiz_details.module_title:
                try:
                    language_detector = create_language_detector()
                    detected_language = language_detector.detect_language(request.quiz_details.module_title)
                except:
                    pass

            # Return basic resources immediately
            basic_resources = [
                QuizResource(
                    title=f"Guide d'étude: {request.quiz_details.module_title}" if detected_language == "french" else f"Study Guide: {request.quiz_details.module_title}",
                    type="study_guide",
                    description=f"Guide complet pour préparer votre quiz sur {request.quiz_details.module_title}" if detected_language == "french" else f"Comprehensive guide to prepare for your quiz on {request.quiz_details.module_title}",
                    url="",
                    difficulty="intermediate",
                    estimated_time="30 minutes",
                    tags=[request.quiz_details.module_title]
                ),
                QuizResource(
                    title=f"Questions pratiques: {request.quiz_details.module_title}" if detected_language == "french" else f"Practice Questions: {request.quiz_details.module_title}",
                    type="practice_quiz",
                    description=f"Questions d'entraînement pour tester vos connaissances" if detected_language == "french" else "Practice questions to test your knowledge",
                    url="",
                    difficulty="intermediate",
                    estimated_time="20 minutes",
                    tags=[request.quiz_details.module_title]
                )
            ]

            return QuizResourceResponse(
                resources=basic_resources,
                recommendations="Ressources de base pour votre préparation de quiz." if detected_language == "french" else "Basic resources for your quiz preparation.",
                total_found=2,
                knowledge_available=True,
                keywords=[request.quiz_details.module_title]
            )

        # Use provided keywords directly (no extraction from conversation to improve speed)
        step_start = time.time()
        enhanced_keywords = request.keywords.copy()
        language_detector = create_language_detector()
        logger.info("Step 1: Keywords and language detector setup",
                   duration=time.time() - step_start,
                   keywords_count=len(enhanced_keywords))

        # Simple language detection from module title only (for speed)
        step_start = time.time()
        detected_language = "french"  # Default to French
        try:
            if request.quiz_details.module_title:
                detected_language = language_detector.detect_language(request.quiz_details.module_title)
                logger.info("Language detected from module title for quiz resources",
                           language=detected_language,
                           module_title=request.quiz_details.module_title[:50])
        except Exception as e:
            logger.warning("Failed to detect language, using default", error=str(e))
        logger.info("Step 2: Language detection completed",
                   duration=time.time() - step_start,
                   detected_language=detected_language)

        # Use professor agent's get_learning_resources method (same as anchor chat)
        step_start = time.time()
        professor = get_professor_agent()
        logger.info("Step 3: Professor agent initialized",
                   duration=time.time() - step_start)

        # Create simplified feedback context for faster processing
        step_start = time.time()
        feedback_context = {
            "quiz_subject": request.quiz_details.quiz_subject or request.quiz_details.module_title,
            "module_title": request.quiz_details.module_title,
            "quiz_preparation": True  # Indicate this is for quiz preparation
        }
        logger.info("Step 4: Feedback context created",
                   duration=time.time() - step_start,
                   context_keys=list(feedback_context.keys()))

        # Use professor agent's get_learning_resources method with shorter timeout
        step_start = time.time()
        logger.info("Step 5: Starting professor.get_learning_resources call",
                   duration=time.time() - step_start,
                   keywords=enhanced_keywords[:3],  # Log first 3 keywords
                   module_context=request.quiz_details.quiz_subject or request.quiz_details.module_title)

        try:
            import asyncio
            resource_result = await asyncio.wait_for(
                professor.get_learning_resources(
                    keywords=enhanced_keywords,
                    feedback=feedback_context,
                    module_context=request.quiz_details.quiz_subject or request.quiz_details.module_title,
                    limit=5,  # Reduced limit for faster response
                    context={"quiz_chat": True},  # Add context to identify this as quiz chat
                    detected_language=detected_language
                ),
                timeout=15.0  # Reduced to 15 second timeout
            )
            logger.info("Step 5: Professor.get_learning_resources completed successfully",
                       duration=time.time() - step_start,
                       resources_found=len(resource_result.get("resources", [])))
        except asyncio.TimeoutError:
            logger.error("TIMEOUT: Professor.get_learning_resources timed out after 15 seconds",
                        duration=time.time() - step_start,
                        total_duration=time.time() - start_time)
            # Return a fallback response with basic resources
            resource_result = {
                "resources": [
                    {
                        "title": f"Guide d'étude: {request.quiz_details.module_title}" if detected_language == "french" else f"Study Guide: {request.quiz_details.module_title}",
                        "type": "study_guide",
                        "content_preview": f"Guide complet pour préparer votre quiz sur {request.quiz_details.module_title}" if detected_language == "french" else f"Comprehensive guide to prepare for your quiz on {request.quiz_details.module_title}",
                        "url": "",
                        "metadata": {"difficulty": "intermediate", "tags": enhanced_keywords[:3]}
                    },
                    {
                        "title": f"Questions pratiques: {request.quiz_details.module_title}" if detected_language == "french" else f"Practice Questions: {request.quiz_details.module_title}",
                        "type": "practice_quiz",
                        "content_preview": f"Questions d'entraînement pour tester vos connaissances" if detected_language == "french" else "Practice questions to test your knowledge",
                        "url": "",
                        "metadata": {"difficulty": "intermediate", "tags": enhanced_keywords[:3]}
                    }
                ],
                "recommendations": "Ressources générées rapidement. Pour des ressources plus détaillées, veuillez réessayer plus tard." if detected_language == "french" else "Quick resources generated. For more detailed resources, please try again later.",
                "total_found": 2,
                "knowledge_available": True
            }
        except Exception as e:
            logger.error("ERROR: Professor.get_learning_resources failed",
                        error=str(e),
                        duration=time.time() - step_start,
                        total_duration=time.time() - start_time)
            # Return a fallback response with basic resources
            resource_result = {
                "resources": [
                    {
                        "title": f"Guide d'étude: {request.quiz_details.module_title}" if detected_language == "french" else f"Study Guide: {request.quiz_details.module_title}",
                        "type": "study_guide",
                        "content_preview": f"Guide complet pour préparer votre quiz sur {request.quiz_details.module_title}" if detected_language == "french" else f"Comprehensive guide to prepare for your quiz on {request.quiz_details.module_title}",
                        "url": "",
                        "metadata": {"difficulty": "intermediate", "tags": enhanced_keywords[:3]}
                    }
                ],
                "recommendations": "Une erreur s'est produite. Ressources de base fournies." if detected_language == "french" else "An error occurred. Basic resources provided.",
                "total_found": 1,
                "knowledge_available": False
            }

        # Convert professor agent's resource format to our QuizResource model
        step_start = time.time()
        formatted_resources = []
        for resource_data in resource_result.get("resources", []):
            formatted_resources.append(QuizResource(
                title=resource_data.get("title", "Untitled Resource"),
                type=resource_data.get("type", "document"),
                description=resource_data.get("content_preview", "No description available"),
                url=resource_data.get("url", ""),
                difficulty=resource_data.get("metadata", {}).get("difficulty", "intermediate"),
                estimated_time="30 minutes",  # Default since not provided by professor agent
                tags=resource_data.get("metadata", {}).get("tags", [])
            ))
        logger.info("Step 6: Resources formatted",
                   duration=time.time() - step_start,
                   formatted_count=len(formatted_resources))

        # Enhance keywords with quiz context
        enhanced_keywords = request.keywords.copy()
        if request.quiz_details.quiz_subject and request.quiz_details.quiz_subject.lower() not in [k.lower() for k in enhanced_keywords]:
            enhanced_keywords.insert(0, request.quiz_details.quiz_subject)
        elif request.quiz_details.module_title.lower() not in [k.lower() for k in enhanced_keywords]:
            enhanced_keywords.insert(0, request.quiz_details.module_title)

        step_start = time.time()
        response = QuizResourceResponse(
            resources=formatted_resources,
            recommendations=resource_result.get("recommendations", ""),
            total_found=resource_result.get("total_found", 0),
            knowledge_available=resource_result.get("knowledge_available", False),
            keywords=enhanced_keywords
        )

        total_duration = time.time() - start_time
        logger.info("Step 7: Final response created - COMPLETED",
                   duration=time.time() - step_start,
                   total_duration=total_duration,
                   resource_count=len(formatted_resources))
        return response

    except Exception as e:
        total_duration = time.time() - start_time if 'start_time' in locals() else 0
        logger.error("CRITICAL ERROR: Failed to generate quiz resources",
                    error=str(e),
                    total_duration=total_duration,
                    error_type=type(e).__name__)
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate resources: {str(e)}"
        )

@router.post("/test")
async def test_endpoint():
    """Simple test endpoint to verify basic functionality."""
    try:
        return {
            "status": "success",
            "message": "Quiz chat test endpoint working",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        logger.error("Test endpoint failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Test failed: {str(e)}")

@router.post("/debug-professor")
async def debug_professor_agent():
    """Debug endpoint to test professor agent initialization and basic functionality."""
    import time
    start_time = time.time()

    try:
        logger.info("Debug: Starting professor agent test")

        # Test 1: Initialize professor agent
        step_start = time.time()
        professor = get_professor_agent()
        init_duration = time.time() - step_start
        logger.info("Debug: Professor agent initialized", duration=init_duration)

        # Test 2: Test basic functionality
        step_start = time.time()
        test_keywords = ["test", "debug"]
        test_feedback = {"module_title": "Test Module", "quiz_preparation": True}

        # Try a simple call with very short timeout
        import asyncio
        try:
            result = await asyncio.wait_for(
                professor.get_learning_resources(
                    keywords=test_keywords,
                    feedback=test_feedback,
                    module_context="Test Module",
                    limit=1,  # Very small limit
                    context={"debug": True},
                    detected_language="english"
                ),
                timeout=5.0  # Very short timeout for debugging
            )
            call_duration = time.time() - step_start
            logger.info("Debug: Professor agent call successful",
                       duration=call_duration,
                       resources_found=len(result.get("resources", [])))

            return {
                "status": "success",
                "message": "Professor agent working",
                "init_duration": init_duration,
                "call_duration": call_duration,
                "total_duration": time.time() - start_time,
                "resources_found": len(result.get("resources", [])),
                "timestamp": datetime.now().isoformat()
            }

        except asyncio.TimeoutError:
            call_duration = time.time() - step_start
            logger.error("Debug: Professor agent call timed out",
                        duration=call_duration,
                        total_duration=time.time() - start_time)
            return {
                "status": "timeout",
                "message": "Professor agent call timed out",
                "init_duration": init_duration,
                "call_duration": call_duration,
                "total_duration": time.time() - start_time,
                "timestamp": datetime.now().isoformat()
            }

    except Exception as e:
        total_duration = time.time() - start_time
        logger.error("Debug: Professor agent test failed",
                    error=str(e),
                    total_duration=total_duration)
        return {
            "status": "error",
            "message": f"Professor agent test failed: {str(e)}",
            "total_duration": total_duration,
            "timestamp": datetime.now().isoformat()
        }

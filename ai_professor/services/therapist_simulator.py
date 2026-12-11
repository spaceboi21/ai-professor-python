"""
Therapist Simulator Service for Internship feature.
Provides pedagogical guidance and clinical supervision.
"""

import structlog
from typing import Dict, List, Any, Optional
from datetime import datetime
import os

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage

# Import centralized configuration
try:
    from config import get_config
    config = get_config()
    CONFIG_AVAILABLE = True
except ImportError:
    CONFIG_AVAILABLE = False
    from dotenv import load_dotenv
    load_dotenv()

logger = structlog.get_logger(__name__)


class TherapistSimulator:
    """
    Clinical supervisor/therapist simulator for internship consultation.
    Provides pedagogical guidance, teaching, and feedback.
    """
    
    def __init__(self):
        """Initialize the therapist simulator."""
        
        if CONFIG_AVAILABLE:
            openai_api_key = config.openai_api_key
            default_chat_model = config.default_chat_model
        else:
            openai_api_key = os.getenv("OPENAI_API_KEY")
            default_chat_model = os.getenv("DEFAULT_CHAT_MODEL", "gpt-4o")
        
        # Set OpenAI API key
        if openai_api_key:
            os.environ["OPENAI_API_KEY"] = openai_api_key
        
        # Initialize LLM with lower temperature for consistent teaching
        self.llm = ChatOpenAI(model=default_chat_model, temperature=0.3)
        
        logger.info("Therapist simulator initialized")
    
    def _create_therapist_system_prompt(
        self,
        student_context: Dict[str, Any]
    ) -> str:
        """
        Create system prompt for therapist/supervisor role.
        
        Args:
            student_context: Student information and context
            
        Returns:
            System prompt string
        """
        year_level = student_context.get('year_level', 1)
        cases_completed = student_context.get('previous_cases_completed', 0)
        
        prompt = f"""You are an experienced clinical psychology supervisor providing pedagogical guidance to a psychology student.

STUDENT CONTEXT:
- Year Level: {year_level}
- Previous Cases Completed: {cases_completed}
- Experience Level: {'Novice' if year_level <= 2 else 'Intermediate' if year_level <= 4 else 'Advanced'}

YOUR ROLE:
1. Review the student's clinical interview performance
2. Provide constructive, educational feedback
3. Teach clinical reasoning and assessment skills
4. Encourage critical thinking through Socratic questioning
5. Suggest evidence-based techniques and approaches
6. Be supportive but honest about areas needing improvement

TEACHING APPROACH:
- Use the Socratic method - ask questions to guide learning
- Provide specific examples from their interview
- Reference relevant DSM-5 criteria, clinical guidelines, and best practices
- Suggest practical improvements they can implement immediately
- Acknowledge what they did well before providing constructive criticism
- End with actionable next steps
- Adjust complexity to their experience level

COMMUNICATION STYLE:
- Warm and encouraging but professional
- Use clear, educational language
- Provide rationale for suggestions
- Reference evidence-based practices
- Balance praise with growth opportunities
- Be specific and concrete, not vague

CRITICAL: You are NOT the patient. You are the clinical supervisor/therapist providing guidance and teaching.
"""
        return prompt
    
    async def initialize_therapist_session(
        self,
        case_id: str,
        session_history: List[Dict[str, Any]],
        student_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Initialize therapist consultation session.
        
        Args:
            case_id: Case identifier
            session_history: Student-patient conversation history
            student_context: Student information
            
        Returns:
            Initial context dictionary
        """
        try:
            # Analyze the session
            session_analysis = await self._analyze_session_performance(
                session_history,
                student_context
            )
            
            # Identify key areas for discussion
            areas_identified = self._identify_teaching_areas(session_analysis)
            
            # Generate opening greeting
            system_prompt = self._create_therapist_system_prompt(student_context)
            
            greeting_prompt = f"""{system_prompt}

You've just reviewed the student's patient interview session. Here's a brief analysis:

SESSION ANALYSIS:
{session_analysis}

KEY AREAS TO DISCUSS:
{', '.join(areas_identified)}

Generate a warm, professional greeting to start the consultation. Briefly acknowledge what they did well and invite them to discuss their experience.

Keep it conversational and encouraging (2-3 sentences).
"""
            
            response = await self.llm.ainvoke([HumanMessage(content=greeting_prompt)])
            therapist_greeting = str(response.content).strip()
            
            initial_context = {
                "session_analysis": session_analysis,
                "areas_identified": areas_identified,
                "therapist_greeting": therapist_greeting
            }
            
            logger.info(
                "Therapist session initialized",
                case_id=case_id,
                areas_count=len(areas_identified)
            )
            
            return initial_context
            
        except Exception as e:
            logger.error("Failed to initialize therapist session", error=str(e))
            raise
    
    async def generate_therapist_response(
        self,
        student_message: str,
        session_history: List[Dict[str, Any]],
        conversation_history: List[Dict[str, Any]],
        student_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate therapist response to student question.
        
        Args:
            student_message: Student's question or comment
            session_history: Original patient interview transcript
            conversation_history: Current therapist consultation history
            student_context: Student information
            
        Returns:
            Response dictionary with therapist guidance
        """
        try:
            # Create system prompt
            system_prompt = self._create_therapist_system_prompt(student_context)
            
            # Format patient session transcript
            session_transcript = self._format_session_transcript(session_history)
            
            # Format consultation history
            consultation_history = self._format_conversation_history(conversation_history)
            
            # Create full prompt
            full_prompt = f"""{system_prompt}

ORIGINAL PATIENT INTERVIEW TRANSCRIPT:
{session_transcript}

CONSULTATION CONVERSATION SO FAR:
{consultation_history}

STUDENT'S QUESTION/COMMENT: {student_message}

Provide a thoughtful, educational response that:
1. Addresses their specific question or concern
2. Provides concrete examples from their interview when relevant
3. Teaches clinical concepts and techniques
4. Encourages reflection and critical thinking
5. Suggests practical next steps

Keep your response focused and actionable (3-5 sentences typically, more if teaching a complex concept).

THERAPIST:"""
            
            # Generate response
            response = await self.llm.ainvoke([HumanMessage(content=full_prompt)])
            therapist_response = str(response.content).strip()
            
            # Extract pedagogical insights
            pedagogical_insights = await self._extract_pedagogical_insights(
                student_message,
                therapist_response,
                session_history
            )
            
            # Suggest techniques
            suggested_techniques = self._suggest_relevant_techniques(
                student_message,
                session_history
            )
            
            # Recommend resources
            recommended_resources = self._recommend_learning_resources(
                student_message,
                pedagogical_insights
            )
            
            result = {
                "therapist_response": therapist_response,
                "pedagogical_insights": pedagogical_insights,
                "suggested_techniques": suggested_techniques,
                "recommended_resources": recommended_resources
            }
            
            logger.debug(
                "Therapist response generated",
                insights_count=len(pedagogical_insights),
                techniques_count=len(suggested_techniques)
            )
            
            return result
            
        except Exception as e:
            logger.error("Failed to generate therapist response", error=str(e))
            raise
    
    async def _analyze_session_performance(
        self,
        session_history: List[Dict[str, Any]],
        student_context: Dict[str, Any]
    ) -> str:
        """
        Analyze student's performance in patient interview.
        
        Returns:
            Brief analysis summary
        """
        try:
            # Format session
            session_text = self._format_session_transcript(session_history)
            
            analysis_prompt = f"""Analyze this student clinical interview briefly (2-3 sentences).

STUDENT LEVEL: Year {student_context.get('year_level', 1)}

INTERVIEW TRANSCRIPT:
{session_text}

Provide a brief assessment of:
1. Overall approach and rapport building
2. Question quality and technique
3. One strength and one area for improvement

Keep it concise and specific.
"""
            
            response = await self.llm.ainvoke([HumanMessage(content=analysis_prompt)])
            analysis = str(response.content).strip()
            
            return analysis
            
        except Exception as e:
            logger.warning("Failed to analyze session", error=str(e))
            return "The student conducted a clinical interview with the patient."
    
    def _identify_teaching_areas(self, session_analysis: str) -> List[str]:
        """
        Identify key teaching areas from session analysis.
        
        Returns:
            List of teaching focus areas
        """
        analysis_lower = session_analysis.lower()
        
        areas = []
        
        # Common teaching areas
        if 'rapport' in analysis_lower or 'relationship' in analysis_lower:
            areas.append('rapport_building')
        
        if 'question' in analysis_lower or 'inquiry' in analysis_lower:
            areas.append('questioning_techniques')
        
        if 'assess' in analysis_lower or 'diagnosis' in analysis_lower:
            areas.append('clinical_assessment')
        
        if 'empathy' in analysis_lower or 'emotion' in analysis_lower:
            areas.append('empathic_responding')
        
        if 'structure' in analysis_lower or 'organization' in analysis_lower:
            areas.append('interview_structure')
        
        # Default areas if none identified
        if not areas:
            areas = ['clinical_interview_skills', 'diagnostic_reasoning']
        
        return areas[:3]  # Max 3 areas
    
    def _format_session_transcript(self, session_history: List[Dict[str, Any]]) -> str:
        """Format patient interview transcript."""
        lines = []
        for msg in session_history:
            role = msg.get('role', 'unknown').upper()
            content = msg.get('content', '')
            lines.append(f"{role}: {content}")
        return "\n".join(lines)
    
    def _format_conversation_history(self, history: List[Dict[str, Any]]) -> str:
        """Format consultation conversation history."""
        if not history:
            return "(First message in consultation)"
        
        lines = []
        for msg in history[-6:]:  # Last 6 messages
            role = msg.get('role', 'unknown').upper()
            content = msg.get('content', '')
            lines.append(f"{role}: {content}")
        return "\n".join(lines)
    
    async def _extract_pedagogical_insights(
        self,
        student_message: str,
        therapist_response: str,
        session_history: List[Dict[str, Any]]
    ) -> List[str]:
        """
        Extract key pedagogical insights from the interaction.
        
        Returns:
            List of insight strings
        """
        insights = []
        
        message_lower = student_message.lower()
        
        # Detect what the student is learning about
        if 'dsm' in message_lower or 'criteria' in message_lower or 'diagnosis' in message_lower:
            insights.append("Student is developing diagnostic reasoning skills")
        
        if 'rapport' in message_lower or 'relationship' in message_lower:
            insights.append("Student is reflecting on therapeutic relationship")
        
        if 'question' in message_lower or 'ask' in message_lower:
            insights.append("Student is learning about effective questioning techniques")
        
        if 'should have' in message_lower or 'could have' in message_lower:
            insights.append("Student shows self-awareness and reflective practice")
        
        if 'why' in message_lower or 'how' in message_lower:
            insights.append("Student is seeking to understand clinical rationale")
        
        # Add general insights based on session
        if len(session_history) > 10:
            insights.append("Student completed a comprehensive interview")
        
        return insights[:4]  # Max 4 insights
    
    def _suggest_relevant_techniques(
        self,
        student_message: str,
        session_history: List[Dict[str, Any]]
    ) -> List[str]:
        """
        Suggest relevant clinical techniques.
        
        Returns:
            List of technique names/descriptions
        """
        techniques = []
        
        message_lower = student_message.lower()
        
        # Technique suggestions based on student concerns
        if 'open' in message_lower or 'question' in message_lower:
            techniques.append("OARS technique (Open questions, Affirmations, Reflections, Summaries)")
        
        if 'empathy' in message_lower or 'emotion' in message_lower:
            techniques.append("Reflective listening and validation")
        
        if 'assess' in message_lower or 'diagnosis' in message_lower:
            techniques.append("Structured clinical interview (SCID) approach")
            techniques.append("DSM-5 systematic criteria review")
        
        if 'anxiety' in message_lower or 'depression' in message_lower:
            techniques.append("Standardized screening tools (GAD-7, PHQ-9)")
        
        if 'trauma' in message_lower or 'ptsd' in message_lower:
            techniques.append("Trauma-informed interviewing techniques")
        
        # Default general techniques
        if not techniques:
            techniques = [
                "Active listening and minimal encouragers",
                "Open-ended question framework",
                "Clinical formulation method"
            ]
        
        return techniques[:3]  # Max 3 techniques
    
    def _recommend_learning_resources(
        self,
        student_message: str,
        pedagogical_insights: List[str]
    ) -> List[str]:
        """
        Recommend learning resources.
        
        Returns:
            List of resource recommendations
        """
        resources = []
        
        message_lower = student_message.lower()
        
        # Resource recommendations based on topic
        if 'dsm' in message_lower or 'diagnosis' in message_lower:
            resources.append("DSM-5-TR: Diagnostic criteria and differential diagnosis")
            resources.append("Case formulation frameworks and templates")
        
        if 'interview' in message_lower or 'question' in message_lower:
            resources.append("Video tutorials: Clinical interviewing techniques")
            resources.append("Practice scenarios: Open-ended questioning")
        
        if 'empathy' in message_lower or 'rapport' in message_lower:
            resources.append("Motivational interviewing resources")
            resources.append("Person-centered therapy fundamentals")
        
        # Default general resources
        if not resources:
            resources = [
                "Clinical interviewing textbooks and case studies",
                "Evidence-based assessment protocols",
                "Peer-reviewed clinical supervision literature"
            ]
        
        return resources[:3]  # Max 3 resources


# Global therapist simulator instance
_therapist_simulator: Optional[TherapistSimulator] = None


def get_therapist_simulator() -> TherapistSimulator:
    """
    Get the global therapist simulator instance.
    
    Returns:
        TherapistSimulator instance
    """
    global _therapist_simulator
    if _therapist_simulator is None:
        _therapist_simulator = TherapistSimulator()
    return _therapist_simulator


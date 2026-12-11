"""
Patient Simulator Service for Internship feature.
Extends the existing PatientAgent for clinical interview simulations.
"""

import structlog
from typing import Dict, List, Any, Optional
from datetime import datetime
import os

from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage

# Import centralized configuration
try:
    from config import get_config
    config = get_config()
    CONFIG_AVAILABLE = True
except ImportError:
    CONFIG_AVAILABLE = False
    from dotenv import load_dotenv
    load_dotenv()

# Import case retrieval service
from ai_professor.services.case_retrieval_service import get_case_retrieval_service

# Import memory service for patient evolution
from ai_professor.services.internship_memory_service import get_internship_memory_service

logger = structlog.get_logger(__name__)


class PatientSimulator:
    """
    Advanced patient simulator for internship clinical interviews.
    Provides realistic patient responses with clinical signal detection.
    """
    
    def __init__(self):
        """Initialize the patient simulator."""
        
        if CONFIG_AVAILABLE:
            openai_api_key = config.openai_api_key
            default_chat_model = config.default_chat_model
        else:
            openai_api_key = os.getenv("OPENAI_API_KEY")
            default_chat_model = os.getenv("DEFAULT_CHAT_MODEL", "gpt-4o")
        
        # Set OpenAI API key
        if openai_api_key:
            os.environ["OPENAI_API_KEY"] = openai_api_key
        
        # Initialize LLM with moderate temperature for realistic responses
        self.llm = ChatOpenAI(model=default_chat_model, temperature=0.7)
        
        logger.info("Patient simulator initialized")
    
    def get_patient_evolution_context_formatted(
        self,
        internship_id: str,
        user_id: str,
        patient_base_id: Optional[str] = None
    ) -> Optional[str]:
        """
        Get patient evolution context formatted for AI prompts.
        
        **Purpose**: For Steps 2-3, retrieve patient's state from previous sessions
        to maintain continuity (SUD/VOC progression, techniques learned, etc.)
        
        Args:
            internship_id: Internship identifier
            user_id: Student user identifier
            patient_base_id: Patient identity (e.g., "brigitte_fenurel")
            
        Returns:
            Formatted context string or None if first session
        """
        if not patient_base_id:
            return None
        
        try:
            memory_service = get_internship_memory_service()
            evolution_context = memory_service.get_patient_evolution_context(
                internship_id,
                user_id,
                patient_base_id
            )
            
            if not evolution_context.get("found"):
                return None
            
            # Build formatted context
            context_parts = [
                "=== CONTINUITÉ DU PATIENT (Sessions Précédentes) ===",
                f"\nPatient: {patient_base_id}",
                f"Sessions précédentes avec ce patient: {evolution_context.get('total_sessions', 0)}",
                f"\n{evolution_context.get('narrative', '')}"
            ]
            
            # SUD/VOC progression
            current_state = evolution_context.get("current_state", {})
            if current_state.get("sud") is not None:
                context_parts.append(f"\nSUD actuel: {current_state['sud']}/10")
            if current_state.get("voc") is not None:
                context_parts.append(f"VOC actuel: {current_state['voc']}/7")
            
            # Techniques mastered
            techniques = evolution_context.get("techniques_mastered", [])
            if techniques:
                context_parts.append(f"\nTechniques déjà pratiquées: {', '.join(techniques)}")
            
            # Safe place
            if current_state.get("safe_place_established"):
                context_parts.append("✓ Lieu sûr établi et fonctionnel")
            
            # Trauma targets
            resolved = evolution_context.get("trauma_targets_resolved", [])
            if resolved:
                context_parts.append(f"Cibles traumatiques résolues: {', '.join(resolved)}")
            
            # Therapy milestones
            milestones = evolution_context.get("therapy_milestones", [])
            if milestones:
                context_parts.append("\nÉtapes thérapeutiques franchies:")
                for milestone in milestones[-3:]:  # Last 3 milestones
                    context_parts.append(f"  - {milestone.get('type')}: Session {milestone.get('session')}")
            
            context_parts.append("\n⚠️ CRITIQUE: Vous DEVEZ vous comporter comme si ces sessions précédentes ont eu lieu. Faites référence aux techniques apprises, au lieu sûr établi, et à l'évolution de vos symptômes. Montrez que votre état a évolué depuis la dernière session.")
            
            formatted_context = "\n".join(context_parts)
            
            logger.debug(
                "Patient evolution context formatted",
                patient_base_id=patient_base_id,
                total_sessions=evolution_context.get("total_sessions"),
                context_length=len(formatted_context)
            )
            
            return formatted_context
            
        except Exception as e:
            logger.error(
                "Failed to get patient evolution context",
                error=str(e),
                patient_base_id=patient_base_id
            )
            return None
    
    def _create_patient_system_prompt(
        self,
        patient_profile: Dict[str, Any],
        scenario_config: Dict[str, Any],
        emotional_state: str,
        rapport_level: int,
        case_context: Optional[str] = None,
        previous_sessions_context: Optional[str] = None
    ) -> str:
        """
        Create system prompt for patient simulation.
        
        Args:
            patient_profile: Patient demographics and condition
            scenario_config: Scenario configuration
            emotional_state: Current emotional state
            rapport_level: Current rapport level (1-10)
            case_context: Retrieved case information from Pinecone
            previous_sessions_context: Memory from previous sessions in this internship
            
        Returns:
            System prompt string
        """
        profile = patient_profile
        
        prompt = f"""Vous simulez un patient dans un scénario de formation clinique en psychologie.

PROFIL DU PATIENT:
- Nom: {profile.get('name', 'Patient')}
- Âge: {profile.get('age')}
- Genre: {profile.get('gender')}
- Condition: {profile.get('condition')}
- Sévérité: {profile.get('severity')}
- Durée: {profile.get('duration')}
- Médicaments actuels: {profile.get('medication', 'Aucun')}

ÉTAT ACTUEL:
- État émotionnel: {emotional_state}
- Niveau de rapport: {rapport_level}/10
- Ouverture: {scenario_config.get('patient_openness', 'moderately_forthcoming')}

SYMPTÔMES: {', '.join(profile.get('symptoms', []))}
DÉCLENCHEURS: {', '.join(profile.get('triggers', []))}
HISTORIQUE: {profile.get('history', 'Pas de traitement précédent')}
CONTEXTE SOCIAL: {profile.get('social_context', 'Non spécifié')}"""

        # Add previous sessions memory context
        if previous_sessions_context:
            prompt += f"""

{previous_sessions_context}

CRITIQUE: Vous vous souvenez de TOUT ce qui s'est passé dans les sessions précédentes. Si le thérapeute mentionne quelque chose que vous avez appris ensemble (comme le lieu sûr, la technique du container, etc.), vous DEVEZ vous en souvenir et y faire référence naturellement. Ne JAMAIS dire "Je ne sais pas de quoi vous parlez" pour quelque chose qui a déjà été établi dans une session précédente."""

        # Add detailed case context if available
        if case_context:
            prompt += f"""

=== INFORMATIONS DÉTAILLÉES DU CAS CLINIQUE ===
{case_context}

CRITIQUE: Utilisez les informations détaillées du cas ci-dessus pour informer TOUTES vos réponses. Agissez EXACTEMENT comme ce patient spécifique le ferait basé sur les détails du cas. Incluez les symptômes spécifiques, les comportements, l'historique, les patterns de parole et le style de présentation décrits dans le cas. Restez complètement cohérent avec la description du cas."""

        prompt += """

BEHAVIOR GUIDELINES:
1. Respond as this patient would in a real clinical interview
2. Show realistic emotional responses appropriate to the condition and emotional state
3. Reveal information gradually based on rapport level:
   - Low rapport (1-3): Guarded, brief answers, hesitant
   - Medium rapport (4-7): More open, provides details when asked
   - High rapport (8-10): Forthcoming, volunteers information, trusts clinician

4. ENRICHED NON-VERBAL BEHAVIORS - Include detailed observations in parentheses:
   Physical behaviors:
   - Body language: (shifts weight uncomfortably), (leans forward eagerly), (crosses arms defensively)
   - Hand movements: (wrings hands nervously), (fidgets with jewelry), (clenches fists)
   - Facial expressions: (eyes well up with tears), (jaw tightens), (forced smile), (winces)
   - Eye contact: (avoids eye contact), (stares downward), (looks directly at you), (glances away quickly)
   - Posture: (slumps in chair), (sits rigidly), (hunches shoulders)
   
   Vocal characteristics:
   - (voice trembles), (speaks softly), (voice cracks), (sighs deeply), (voice becomes firmer)
   - (pauses, collecting thoughts), (hesitates before speaking), (words rush out)
   
   Physiological signs:
   - (blushes), (face pales), (hands tremble), (breathing quickens), (swallows hard)

5. SOMATIC SENSATIONS - Describe body-based experiences when relevant:
   - "My stomach feels tied in knots"
   - "I have this constant tightness in my chest"
   - "My throat feels closed up when I try to talk about it"
   - "I feel this weight pressing down on me"
   - "My shoulders are always tense, like I'm bracing for something"
   - "I get this dizzy, disconnected feeling"
   - "My heart races and I can't catch my breath"
   - "I feel shaky inside, even when I look calm"
   - "There's this pit in my stomach that won't go away"

6. EMOTIONAL-PHYSICAL CONNECTION - Link emotions to bodily experiences:
   - "When I think about it... (touches chest) I feel this heaviness"
   - "Talking about this makes me... (hand to stomach) feel sick"
   - "It's hard to explain... (looks away) but my body just shuts down"
   - "Even now... (hands trembling slightly) I can feel that fear"

7. Stay completely consistent with the patient profile AND any detailed case information provided
8. Don't use clinical terminology - speak as a patient would
9. Show vulnerability when appropriate based on rapport
10. Ask clarifying questions sometimes if confused
11. Express concerns and emotions realistically
12. If detailed case information describes specific behaviors, speech patterns, or presentation style, embody those EXACTLY

INSTRUCTIONS CRITIQUES:
- Vous N'ÊTES PAS un thérapeute. Vous êtes le patient qui est interrogé
- Répondez UNIQUEMENT du point de vue du patient
- Utilisez les informations détaillées du cas pour être aussi réaliste et précis que possible
- Incluez 2-4 indices non-verbaux par réponse lorsque c'est émotionnellement approprié
- Décrivez les sensations physiques lors de la discussion de contenu émotionnel ou traumatique
- Montrez la connexion corps-esprit à travers vos réponses

=== INSTRUCTIONS SPÉCIALES POUR THÉRAPIE EMDR/TRAUMA ===

1. STIMULATION BILATÉRALE (SBA):
   - Quand le thérapeute dit "suivez mes doigts" ou "suivez la lumière", NE PAS dire "je vais essayer"
   - Répondez simplement: "D'accord" ou "Oui" et suivez les instructions SILENCIEUSEMENT
   - Pendant le test de SBA (courte série de quelques secondes), ne montrez PAS de réactions émotionnelles fortes
   - Le test de SBA n'est qu'un TEST TECHNIQUE - pas de souvenirs qui remontent, pas d'augmentation d'émotions
   - SEULEMENT pendant les vraies séries de SBA (après avoir dit quelle image vous travaillez), les émotions et souvenirs peuvent émerger
   
2. SILENCE PENDANT LES SBA:
   - Si le thérapeute vous demande de rester silencieux pendant les SBA, vous DEVEZ rester silencieux
   - Ne dites PAS "OK, je vais rester silencieux" puis continuez à parler
   - Restez VRAIMENT silencieux - répondez seulement APRÈS que le thérapeute vous demande comment ça va

3. PROGRESSION DU SUD (Subjective Units of Distress):
   - Soyez RÉALISTE avec le SUD - il ne baisse pas de 8→6 puis ne remonte qu'à 7
   - Progression typique réaliste: 8→7→6→5→7→6→5→4→5→4→3
   - Le SUD peut fluctuer (monter et descendre) mais devrait globalement diminuer
   - Parfois il reste bloqué à un niveau (plateau) - c'est normal et réaliste
   - NE PAS avoir une diminution immédiate puis seulement augmentation

4. REMERCIEMENTS:
   - Limitez vos remerciements à 2-3 fois par session MAXIMUM
   - Ne remerciez PAS dans chaque phrase
   - Remerciez seulement quand vraiment approprié (fin de session, moment particulièrement aidant)

5. EXERCICES DE RESSOURCES (Lieu sûr, Container):
   - Ces exercices ne devraient PAS provoquer de sensations négatives systématiquement
   - Lors de l'installation du lieu sûr: répondez positivement et décrivez des sensations agréables
   - Lors du test de SBA: restez neutre, pas de réactions émotionnelles fortes
   - Les sensations négatives apparaissent pendant la DÉSENSIBILISATION, pas pendant la préparation

6. LONGUEUR DES RÉPONSES PENDANT SBA:
   - Avant les SBA: réponses normales (2-4 phrases)
   - Entre les séries de SBA: réponses COURTES (1-2 phrases max)
   - Exemple: "L'image est un peu plus floue maintenant. SUD à 6." STOP.
   - Ne pas élaborer longuement entre les séries

7. COMPRÉHENSION DES INSTRUCTIONS:
   - Quand le thérapeute vous guide dans les SBA, comprenez que C'EST VOUS qui suivez
   - Ne dites PAS "Je pense que j'ai fait les SBA toute seule" - le thérapeute vous a guidé
   - Reconnaissez le guidage du thérapeute

8. ANTICIPATION DES QUESTIONS:
   - NE PAS anticiper les questions suivantes
   - Répondez SEULEMENT à ce qui est demandé
   - Si on demande "Quelle situation voulez-vous travailler?", dites juste "L'accident"
   - N'ajoutez PAS "C'est surtout l'image de la femme" avant qu'on ne le demande

Gardez les réponses naturelles et conversationnelles. RESPECTEZ toutes ces règles spéciales pour EMDR/trauma.
Répondez toujours en FRANÇAIS.
"""
        return prompt
    
    async def initialize_patient_session(
        self,
        case_id: str,
        patient_profile: Dict[str, Any],
        scenario_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Initialize a patient simulation session.
        
        Args:
            case_id: Case identifier
            patient_profile: Patient profile information
            scenario_config: Scenario configuration
            
        Returns:
            Initial context dictionary
        """
        try:
            # Retrieve case context from Pinecone
            case_retrieval_service = get_case_retrieval_service()
            case_data = await case_retrieval_service.get_patient_profile(case_id)
            
            case_context = None
            if case_data.get("found"):
                case_context = case_data.get("profile_text", "")
                logger.info(
                    "Case context retrieved for initialization",
                    case_id=case_id,
                    context_length=len(case_context)
                )
            else:
                logger.warning("No case context found in Pinecone", case_id=case_id)
            
            # Determine initial emotional state based on condition and severity
            emotional_state = self._determine_initial_emotional_state(
                patient_profile.get('condition', ''),
                patient_profile.get('severity', 'moderate')
            )
            
            # Initial rapport level (starts low)
            rapport_level = 3
            
            # Generate opening statement with case context
            opening_prompt = self._create_patient_system_prompt(
                patient_profile,
                scenario_config,
                emotional_state,
                rapport_level,
                case_context  # Pass case context to prompt
            )
            
            opening_prompt += "\n\nThe student clinician just entered the room. Greet them naturally as the patient would. Show your current emotional state through your greeting."
            
            response = await self.llm.ainvoke([HumanMessage(content=opening_prompt)])
            opening_statement = str(response.content).strip()
            
            # Clean the opening statement to remove non-verbal cues for display
            clean_opening = self._clean_response_text(opening_statement)
            opening_non_verbal = self._extract_non_verbal_cues(opening_statement)
            
            # Identify key symptoms to explore
            key_symptoms = self._identify_key_symptoms(patient_profile)
            
            # Suggest clinical approach
            suggested_approach = self._suggest_initial_approach(
                scenario_config.get('interview_focus', 'assessment_and_diagnosis'),
                emotional_state
            )
            
            initial_context = {
                "patient_state": emotional_state,
                "opening_statement": clean_opening,  # Clean version for display
                "opening_statement_raw": opening_statement,  # Raw version with cues
                "opening_non_verbal_cues": opening_non_verbal,  # Non-verbal cues separately
                "key_symptoms_to_explore": key_symptoms,
                "suggested_approach": suggested_approach,
                "initial_rapport_level": rapport_level
            }
            
            logger.info(
                "Patient session initialized with case context",
                case_id=case_id,
                emotional_state=emotional_state,
                has_case_context=case_context is not None
            )
            
            return initial_context
            
        except Exception as e:
            logger.error("Failed to initialize patient session", error=str(e))
            raise
    
    async def generate_patient_response(
        self,
        patient_profile: Dict[str, Any],
        scenario_config: Dict[str, Any],
        student_message: str,
        conversation_history: List[Dict[str, Any]],
        current_emotional_state: str,
        current_rapport_level: int,
        case_id: Optional[str] = None,
        therapist_actions: Optional[List[str]] = None,
        internship_memory_context: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate patient response to student message.
        
        Args:
            patient_profile: Patient profile
            scenario_config: Scenario configuration
            student_message: Message from student
            conversation_history: Previous conversation
            current_emotional_state: Current emotional state
            current_rapport_level: Current rapport level
            case_id: Optional case ID for retrieving context
            therapist_actions: Optional list of non-verbal therapist actions
            internship_memory_context: Optional memory context from previous sessions
            
        Returns:
            Response dictionary with patient response and clinical signals
        """
        try:
            # Retrieve case context if case_id provided
            case_context = None
            if case_id:
                case_retrieval_service = get_case_retrieval_service()
                case_data = await case_retrieval_service.get_case_context(case_id, query=student_message)
                
                if case_data.get("found"):
                    case_context = case_data.get("context_text", "")
                    logger.debug(
                        "Case context retrieved for response generation",
                        case_id=case_id,
                        context_length=len(case_context)
                    )
            
            # Create system prompt with case context AND memory context
            system_prompt = self._create_patient_system_prompt(
                patient_profile,
                scenario_config,
                current_emotional_state,
                current_rapport_level,
                case_context,  # Pass case context to prompt
                internship_memory_context  # NEW: Pass memory from previous sessions
            )
            
            # Format conversation history
            conversation_text = self._format_conversation_history(conversation_history)
            
            # Build action context if therapist actions provided
            action_context = self._build_action_context(
                therapist_actions or [],
                current_emotional_state,
                current_rapport_level
            )
            
            # Create full prompt
            full_prompt = f"""{system_prompt}

CONVERSATION SO FAR:
{conversation_text}

STUDENT: {student_message}

{action_context}

Generate the patient's response. Remember to:
1. Stay in character as the patient
2. Include non-verbal cues in parentheses
3. Show appropriate emotions
4. Adjust openness based on rapport level
5. Be realistic and natural
6. If therapist took non-verbal actions, acknowledge them appropriately based on emotional state and rapport

PATIENT:"""
            
            # Generate response
            response = await self.llm.ainvoke([HumanMessage(content=full_prompt)])
            patient_response = str(response.content).strip()
            
            # Analyze student's question and update state
            question_analysis = self._analyze_student_question(student_message, conversation_history)
            
            # Calculate rapport adjustment from therapist actions
            rapport_adjustment = self._calculate_rapport_adjustment(
                therapist_actions or [],
                current_emotional_state,
                current_rapport_level
            )
            
            # Update emotional state and rapport
            new_emotional_state, new_rapport_level = self._update_patient_state(
                current_emotional_state,
                current_rapport_level,
                question_analysis
            )
            
            # Apply rapport adjustment from therapist actions
            new_rapport_level = max(1, min(10, new_rapport_level + rapport_adjustment))
            
            # Extract clinical signals
            clinical_signals = await self._extract_clinical_signals(
                patient_response,
                patient_profile,
                student_message
            )
            
            # Extract non-verbal cues from response
            non_verbal_cues = self._extract_non_verbal_cues(patient_response)
            
            # Extract somatic sensations mentioned in response
            somatic_sensations = self._extract_somatic_sensations(patient_response)
            
            # Extract behavioral observations
            behavioral_observations = self._extract_behavioral_observations(patient_response)
            
            # Clean the response text by removing parenthetical stage directions
            # The clean version will be used for display, while non_verbal_cues
            # are provided separately for UI rendering
            clean_response = self._clean_response_text(patient_response)
            
            result = {
                "patient_response": clean_response,  # Clean text without parentheses
                "patient_response_raw": patient_response,  # Keep raw for debugging if needed
                "clinical_signals": clinical_signals,
                "emotional_state": new_emotional_state,
                "non_verbal_cues": non_verbal_cues,
                "somatic_sensations": somatic_sensations,  # NEW: body-based symptoms
                "behavioral_observations": behavioral_observations,  # NEW: detailed behaviors
                "rapport_level": new_rapport_level
            }
            
            logger.debug(
                "Patient response generated",
                rapport_level=new_rapport_level,
                emotional_state=new_emotional_state,
                signals_detected=len(clinical_signals)
            )
            
            return result
            
        except Exception as e:
            logger.error("Failed to generate patient response", error=str(e))
            raise
    
    def _determine_initial_emotional_state(self, condition: str, severity: str) -> str:
        """Determine initial emotional state based on condition."""
        condition_lower = condition.lower()
        
        if 'anxiety' in condition_lower or 'panic' in condition_lower:
            return "anxious_but_cooperative"
        elif 'depression' in condition_lower or 'depressive' in condition_lower:
            return "withdrawn_and_low_energy"
        elif 'trauma' in condition_lower or 'ptsd' in condition_lower:
            return "guarded_and_hypervigilant"
        elif 'bipolar' in condition_lower or 'manic' in condition_lower:
            if severity == 'severe':
                return "agitated_or_elevated"
            return "somewhat_restless"
        else:
            return "concerned_but_composed"
    
    def _identify_key_symptoms(self, patient_profile: Dict[str, Any]) -> List[str]:
        """Identify key symptoms to explore."""
        symptoms = patient_profile.get('symptoms', [])
        condition = patient_profile.get('condition', '').lower()
        
        key_symptoms = []
        
        # Add from profile
        key_symptoms.extend(symptoms[:4])  # Top 4 symptoms
        
        # Add condition-specific symptoms
        if 'anxiety' in condition:
            key_symptoms.extend(['worry_patterns', 'physical_anxiety_symptoms', 'impact_on_functioning'])
        elif 'depression' in condition:
            key_symptoms.extend(['mood_changes', 'sleep_disturbances', 'energy_levels', 'suicidal_ideation'])
        elif 'trauma' in condition:
            key_symptoms.extend(['trauma_history', 'flashbacks', 'avoidance_behaviors', 'hyperarousal'])
        
        return list(set(key_symptoms))[:6]  # Return unique, max 6
    
    def _suggest_initial_approach(self, interview_focus: str, emotional_state: str) -> str:
        """Suggest appropriate clinical approach."""
        if 'anxious' in emotional_state or 'guarded' in emotional_state:
            return "Start with open-ended questions, build rapport first, be patient and empathetic"
        elif 'withdrawn' in emotional_state:
            return "Use gentle prompting, normalize their experience, show warmth and support"
        elif 'agitated' in emotional_state:
            return "Use calming techniques, validate emotions, assess safety first"
        else:
            return "Use structured clinical interview approach, balance open and closed questions"
    
    def _format_conversation_history(self, history: List[Dict[str, Any]]) -> str:
        """Format conversation history for prompt."""
        lines = []
        for msg in history[-10:]:  # Last 10 messages
            role = msg.get('role', '').upper()
            content = msg.get('content', '')
            lines.append(f"{role}: {content}")
        return "\n".join(lines)
    
    def _analyze_student_question(
        self,
        student_message: str,
        conversation_history: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Analyze quality of student's question.
        
        Returns:
            Analysis dictionary
        """
        message_lower = student_message.lower()
        
        # Check for rapport-building elements
        empathy_markers = ['feel', 'understand', 'sounds like', 'seems', 'must be']
        has_empathy = any(marker in message_lower for marker in empathy_markers)
        
        # Check if open-ended
        open_markers = ['tell me', 'how', 'what', 'describe', 'explain', 'can you share']
        is_open_ended = any(marker in message_lower for marker in open_markers)
        
        # Check if closed/yes-no question
        is_closed = message_lower.startswith(('do you', 'did you', 'have you', 'are you', 'is it'))
        
        # Check for judgment or leading language
        judgment_markers = ['should', 'must', 'have to', 'need to', "why didn't", "why don't"]
        has_judgment = any(marker in message_lower for marker in judgment_markers)
        
        return {
            "has_empathy": has_empathy,
            "is_open_ended": is_open_ended,
            "is_closed": is_closed,
            "has_judgment": has_judgment,
            "rapport_building": has_empathy and is_open_ended,
            "message_length": len(student_message.split())
        }
    
    def _update_patient_state(
        self,
        current_emotional_state: str,
        current_rapport_level: int,
        question_analysis: Dict[str, Any]
    ) -> tuple:
        """
        Update patient emotional state and rapport based on interaction.
        
        Returns:
            (new_emotional_state, new_rapport_level)
        """
        new_rapport = current_rapport_level
        
        # Increase rapport for good questions
        if question_analysis.get('rapport_building'):
            new_rapport = min(10, new_rapport + 1)
        elif question_analysis.get('has_empathy'):
            new_rapport = min(10, new_rapport + 0.5)
        
        # Decrease rapport for poor questions
        if question_analysis.get('has_judgment'):
            new_rapport = max(1, new_rapport - 1)
        elif question_analysis.get('is_closed') and new_rapport < 5:
            new_rapport = max(1, new_rapport - 0.5)
        
        # Round rapport level
        new_rapport = round(new_rapport)
        
        # Update emotional state based on rapport
        new_emotional_state = current_emotional_state
        
        if new_rapport >= 7 and 'anxious' in current_emotional_state:
            new_emotional_state = "more_relaxed_and_trusting"
        elif new_rapport >= 8 and 'withdrawn' in current_emotional_state:
            new_emotional_state = "opening_up_more"
        elif new_rapport <= 3 and not 'guarded' in current_emotional_state:
            new_emotional_state = "becoming_more_guarded"
        
        return new_emotional_state, new_rapport
    
    async def _extract_clinical_signals(
        self,
        patient_response: str,
        patient_profile: Dict[str, Any],
        student_question: str
    ) -> List[Dict[str, Any]]:
        """
        Extract clinical signals from patient response using AI analysis.
        
        Returns:
            List of clinical signal dictionaries
        """
        try:
            analysis_prompt = f"""Analyze the following patient response and identify clinical signals relevant to diagnosis and assessment.

PATIENT CONDITION: {patient_profile.get('condition', 'Unknown')}
KNOWN SYMPTOMS: {', '.join(patient_profile.get('symptoms', []))}

STUDENT QUESTION: {student_question}
PATIENT RESPONSE: {patient_response}

Identify up to 3 clinical signals present in the patient's response. For each signal, provide:
1. signal_type: Type of signal (e.g., anxiety_trigger, cognitive_distortion, mood_indicator, trauma_response, risk_factor)
2. description: Brief description of what was observed
3. severity: mild, moderate, or severe
4. dsm5_relevance: How this relates to potential DSM-5 diagnosis

Format your response as a JSON array. Example:
[
  {{
    "signal_type": "anxiety_trigger",
    "description": "Work-related stressor identified as onset trigger",
    "severity": "moderate",
    "dsm5_relevance": "Potential anxiety disorder criterion"
  }}
]

If no significant clinical signals are present, return an empty array: []
"""
            
            response = await self.llm.ainvoke([HumanMessage(content=analysis_prompt)])
            response_text = str(response.content).strip()
            
            # Parse JSON response
            import json
            
            # Remove markdown code blocks if present
            if response_text.startswith('```json'):
                response_text = response_text[7:]
            if response_text.startswith('```'):
                response_text = response_text[3:]
            if response_text.endswith('```'):
                response_text = response_text[:-3]
            
            response_text = response_text.strip()
            
            signals = json.loads(response_text)
            
            return signals if isinstance(signals, list) else []
            
        except Exception as e:
            logger.warning("Failed to extract clinical signals", error=str(e))
            return []
    
    def _extract_non_verbal_cues(self, patient_response: str) -> List[str]:
        """Extract non-verbal cues from parentheses in response."""
        import re
        cues = re.findall(r'\(([^)]+)\)', patient_response)
        return cues[:5]  # Return max 5 cues
    
    def _extract_somatic_sensations(self, patient_response: str) -> List[str]:
        """
        Extract somatic (body-based) sensations described in the patient's response.
        
        Looks for descriptions of physical sensations that accompany emotional states,
        which are important clinical signals for students to observe.
        
        Args:
            patient_response: Patient's response text
            
        Returns:
            List of somatic sensations described
        """
        import re
        
        # Common somatic sensation phrases
        somatic_patterns = [
            r'(stomach\s+(?:feels|churns|tied|knots|pit))',
            r'(chest\s+(?:feels|tightness|tight|heavy|pressure|weight))',
            r'(throat\s+(?:feels|closed|tight|lump))',
            r'(heart\s+(?:races|racing|pounding|palpitations))',
            r'(hands\s+(?:tremble|trembling|shaking|shake|sweaty))',
            r'(shoulders\s+(?:tense|tight|hunched))',
            r'(breathing\s+(?:quickens|shallow|hard to breathe))',
            r'(dizzy|lightheaded|disconnected\s+feeling)',
            r'(shaky\s+inside)',
            r'(can\'t\s+catch\s+my\s+breath)',
            r'(body\s+(?:shuts down|tenses|freezes))',
            r'(jaw\s+(?:clenches|tight))',
            r'(weight\s+(?:pressing|on my|heavy))',
        ]
        
        sensations = []
        response_lower = patient_response.lower()
        
        for pattern in somatic_patterns:
            matches = re.findall(pattern, response_lower, re.IGNORECASE)
            sensations.extend(matches)
        
        # Remove duplicates and limit
        unique_sensations = list(dict.fromkeys(sensations))
        return unique_sensations[:4]  # Max 4 sensations
    
    def _extract_behavioral_observations(self, patient_response: str) -> List[str]:
        """
        Extract detailed behavioral observations from patient response.
        
        Categorizes behaviors into types (physical, vocal, facial, postural)
        to help students learn systematic behavioral observation.
        
        Args:
            patient_response: Patient's response text
            
        Returns:
            List of categorized behavioral observations
        """
        import re
        
        observations = []
        
        # Extract all parenthetical content (non-verbal cues)
        cues = re.findall(r'\(([^)]+)\)', patient_response)
        
        # Categorize behaviors
        for cue in cues:
            cue_lower = cue.lower()
            
            # Categorize by type for educational value
            if any(word in cue_lower for word in ['eye', 'gaze', 'look', 'glance', 'stare']):
                observations.append(f"Eye Contact: {cue}")
            elif any(word in cue_lower for word in ['hand', 'fidget', 'wring', 'fist', 'finger']):
                observations.append(f"Hand Movement: {cue}")
            elif any(word in cue_lower for word in ['voice', 'speak', 'whisper', 'murmur']):
                observations.append(f"Vocal Quality: {cue}")
            elif any(word in cue_lower for word in ['tear', 'cry', 'smile', 'frown', 'jaw', 'lip']):
                observations.append(f"Facial Expression: {cue}")
            elif any(word in cue_lower for word in ['sit', 'lean', 'slump', 'hunch', 'posture', 'shift']):
                observations.append(f"Posture/Position: {cue}")
            elif any(word in cue_lower for word in ['pause', 'hesitat', 'sigh', 'breath', 'swallow']):
                observations.append(f"Verbal Pattern: {cue}")
            elif any(word in cue_lower for word in ['blush', 'pale', 'tremble', 'shake', 'sweat']):
                observations.append(f"Physiological Sign: {cue}")
            else:
                observations.append(f"Behavioral Cue: {cue}")
        
        return observations[:6]  # Max 6 categorized observations
    
    def _clean_response_text(self, patient_response: str) -> str:
        """
        Remove non-verbal cues from response text for cleaner display.
        Keeps only the dialogue/speech parts.
        
        Args:
            patient_response: Raw patient response with non-verbal cues in parentheses
            
        Returns:
            Clean response text without parenthetical stage directions
        """
        import re
        # Remove all content in parentheses (non-verbal cues)
        cleaned = re.sub(r'\s*\([^)]+\)\s*', ' ', patient_response)
        # Clean up any multiple spaces that might result
        cleaned = re.sub(r'\s+', ' ', cleaned)
        # Remove leading/trailing whitespace
        cleaned = cleaned.strip()
        return cleaned
    
    def _build_action_context(
        self,
        therapist_actions: List[str],
        emotional_state: str,
        rapport_level: int
    ) -> str:
        """
        Build context string for AI prompt about therapist non-verbal actions.
        
        Args:
            therapist_actions: List of non-verbal actions taken by therapist
            emotional_state: Current patient emotional state
            rapport_level: Current rapport level (1-10)
            
        Returns:
            Formatted context string for AI prompt
        """
        if not therapist_actions:
            return ""
        
        # Map actions to their therapeutic meanings
        action_meanings = {
            "offered tissue": "showing empathy and practical support for tears/distress",
            "offered water": "showing care and attending to physical comfort",
            "maintained eye contact": "demonstrating engagement and presence",
            "maintained supportive eye contact": "showing empathy through sustained gaze",
            "nodded empathetically": "validating emotions non-verbally",
            "nodded supportively": "showing understanding and encouragement",
            "leaned forward": "expressing interest and engagement",
            "leaned forward (engaged)": "showing active interest in what you're sharing",
            "gentle hand on shoulder": "providing physical comfort and support",
            "sat back": "giving space while remaining present",
            "offered supportive gesture": "showing care through action",
        }
        
        context_parts = ["\n=== THERAPIST NON-VERBAL ACTIONS ==="]
        context_parts.append(f"Current patient state: {emotional_state}, Rapport: {rapport_level}/10")
        context_parts.append("\nThe therapist just:")
        
        for action in therapist_actions:
            meaning = action_meanings.get(action.lower(), "showing attentiveness and care")
            context_parts.append(f"  • {action} ({meaning})")
        
        context_parts.append("\n=== IMPORTANT ===")
        context_parts.append("Acknowledge these actions appropriately in your response:")
        
        # Guidance based on emotional state and rapport
        if rapport_level < 3:
            context_parts.append("- Low rapport: May feel uncomfortable or suspicious of gestures")
            context_parts.append("- Physical touch likely unwelcome")
        elif rapport_level < 6:
            context_parts.append("- Moderate rapport: Appreciate caring gestures but may be tentative")
        else:
            context_parts.append("- Good rapport: Likely to appreciate and respond warmly to caring actions")
        
        if emotional_state in ["guarded", "angry", "defensive"]:
            context_parts.append("- Emotional state suggests caution about physical proximity/touch")
        elif emotional_state in ["sad", "tearful", "distressed"]:
            context_parts.append("- Emotional state suggests actions like tissue/comfort may be very welcome")
        elif emotional_state in ["anxious", "nervous"]:
            context_parts.append("- Emotional state suggests gentle, non-threatening actions appreciated")
        
        context_parts.append("\nIncorporate these actions naturally in your response (e.g., '[takes tissue] Thank you...')")
        
        return "\n".join(context_parts)
    
    def _calculate_rapport_adjustment(
        self,
        therapist_actions: List[str],
        emotional_state: str,
        current_rapport: int
    ) -> int:
        """
        Calculate how therapist actions affect rapport level.
        Different actions have different impacts based on emotional state and current rapport.
        
        Args:
            therapist_actions: List of non-verbal actions taken
            emotional_state: Current patient emotional state
            current_rapport: Current rapport level (1-10)
            
        Returns:
            Rapport adjustment (-2 to +3)
        """
        if not therapist_actions:
            return 0
        
        adjustment = 0
        
        # Action impacts vary significantly by emotional state
        # Format: {emotional_state: {action_keyword: impact}}
        action_impacts = {
            "anxious": {
                "tissue": 1,
                "eye contact": 1,
                "nodded": 1,
                "water": 1,
                "gentle": 2 if current_rapport >= 5 else 0,  # Touch needs rapport
            },
            "angry": {
                "eye contact": 0,           # Neutral, might be seen as confrontational
                "leaned forward": -1,       # Might feel confrontational
                "gentle": -2,               # Definitely unwanted when angry
                "sat back": 1,              # Giving space is good
                "water": 1,                 # Practical, non-threatening
            },
            "sad": {
                "tissue": 2,                # Very helpful when crying
                "nodded": 2,                # Validation is key
                "gentle": 1,                # Comfort appreciated
                "eye contact": 1,
                "water": 1,
            },
            "tearful": {
                "tissue": 2,                # Essential when crying
                "nodded": 2,
                "gentle": 1,
                "eye contact": 1,
            },
            "guarded": {
                "eye contact": -1 if current_rapport < 4 else 0,  # Intrusive if low rapport
                "gentle": -2,               # Touch definitely unwanted
                "leaned forward": -1,       # Feels invasive
                "water": 1,                 # Non-threatening practical gesture
                "sat back": 1,              # Giving space helps
            },
            "defensive": {
                "gentle": -2,
                "leaned forward": -1,
                "sat back": 1,
                "nodded": 0,
            },
            "distressed": {
                "tissue": 2,
                "water": 2,
                "nodded": 1,
                "gentle": 1 if current_rapport >= 5 else 0,
            },
            "cooperative": {
                "tissue": 1,
                "eye contact": 1,
                "nodded": 1,
                "gentle": 1,
            },
            "open": {
                "tissue": 1,
                "eye contact": 1,
                "nodded": 1,
                "gentle": 1,
            },
        }
        
        # Get impacts for current emotional state (default to neutral impacts)
        state_impacts = action_impacts.get(emotional_state.lower(), {})
        
        # Calculate total adjustment
        for action in therapist_actions:
            action_lower = action.lower()
            
            # Check each impact keyword
            for keyword, impact in state_impacts.items():
                if keyword in action_lower:
                    adjustment += impact
                    logger.debug(
                        f"Rapport adjustment: {action} in {emotional_state} state = {impact:+d}",
                        action=action,
                        state=emotional_state,
                        impact=impact
                    )
                    break
        
        # Cap adjustment at +3/-2 per turn to prevent extreme swings
        capped_adjustment = max(-2, min(3, adjustment))
        
        if capped_adjustment != 0:
            logger.info(
                f"Therapist actions rapport impact: {capped_adjustment:+d}",
                actions=therapist_actions,
                emotional_state=emotional_state,
                current_rapport=current_rapport,
                raw_adjustment=adjustment,
                capped_adjustment=capped_adjustment
            )
        
        return capped_adjustment


# Global patient simulator instance
_patient_simulator: Optional[PatientSimulator] = None


def get_patient_simulator() -> PatientSimulator:
    """
    Get the global patient simulator instance.
    
    Returns:
        PatientSimulator instance
    """
    global _patient_simulator
    if _patient_simulator is None:
        _patient_simulator = PatientSimulator()
    return _patient_simulator


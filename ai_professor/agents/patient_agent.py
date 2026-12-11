"""
AI Patient Agent for simulating medical patient conversations.
"""

import structlog
from typing import Dict, List, Optional, Any
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, AIMessage
import os
from pathlib import Path

# Import centralized configuration
try:
    from config import get_config
    config = get_config()
    CONFIG_AVAILABLE = True
except ImportError:
    CONFIG_AVAILABLE = False
    from dotenv import load_dotenv
    load_dotenv()

# Import knowledge validator and Pinecone utils
try:
    from ai_professor.agents.knowledge_validator import KnowledgeValidator
    from ai_professor.embeddings.pinecone_utils import get_pinecone_store

    KNOWLEDGE_VALIDATION_AVAILABLE = True
except Exception as e:
    KNOWLEDGE_VALIDATION_AVAILABLE = False
    logger = structlog.get_logger(__name__)
    logger.warning("Knowledge validation not available", error=str(e))

# Import patient personas catalog
try:
    from ai_professor.data.patient_personas import find_best_persona, get_persona_by_name
    PERSONAS_AVAILABLE = True
except Exception as e:
    PERSONAS_AVAILABLE = False
    logger = structlog.get_logger(__name__)
    logger.warning("Patient personas not available", error=str(e))

logger = structlog.get_logger(__name__)


class PatientAgent:
    """AI agent that simulates a medical patient."""

    def __init__(self, module_title: str, module_description: str, scenario: str):
        """
        Initialize the patient agent.

        Args:
            module_title: Title of the medical module
            module_description: Description of the medical case
            scenario: Detailed scenario for the patient simulation
        """
        self.module_title = module_title
        self.module_description = module_description
        self.scenario = scenario
        
        # CRITICAL FIX: Disable automatic persona matching to respect custom scenarios
        # The persona system was overriding custom patient names (e.g., Élodie → Nina)
        # Only use personas if explicitly requested, not automatically
        self.matched_persona = None
        # DISABLED: Automatic persona matching causes patient mixing
        # if PERSONAS_AVAILABLE:
        #     try:
        #         self.matched_persona = find_best_persona(module_title, module_description)
        #         if self.matched_persona:
        #             logger.info(
        #                 "Matched default patient persona",
        #                 persona_name=self.matched_persona.name,
        #                 module_title=module_title[:50]
        #             )
        #     except Exception as e:
        #         logger.warning("Could not match patient persona", error=str(e))

        # Initialize knowledge validator for dynamic validation
        self.knowledge_validator = None
        if KNOWLEDGE_VALIDATION_AVAILABLE:
            try:
                vector_store = get_pinecone_store()
                self.knowledge_validator = KnowledgeValidator(vector_store)
            except Exception as e:
                logger.warning("Could not initialize knowledge validator", error=str(e))

        if CONFIG_AVAILABLE:
            # Use centralized configuration (PREFERRED)
            openai_api_key = config.openai_api_key
            default_chat_model = config.default_chat_model
            logger.info("Using centralized configuration")
        else:
            # Fallback to direct environment variable reading
            openai_api_key = os.getenv("OPENAI_API_KEY", '')
            default_chat_model = os.getenv("DEFAULT_CHAT_MODEL", "gpt-4o")
            logger.warning("Centralized config not available, using direct environment variables")

        # Set OpenAI API key as environment variable for LangChain
        if openai_api_key and not openai_api_key.startswith("sk-not-needed"):
            os.environ["OPENAI_API_KEY"] = openai_api_key

        # Initialize LLM
        self.llm = ChatOpenAI(model=default_chat_model, temperature=0.7)
        
        # Initialize high-temperature LLM for creative scenario generation
        self.creative_llm = ChatOpenAI(model=default_chat_model, temperature=0.9)

        # Store conversation history
        self.conversation_history = []

        # Load prompt template from file (will be used in respond method)
        # No need for LangChain ChatPromptTemplate since we use direct template substitution

        logger.info(
            "Patient agent initialized",
            module_title=module_title,
            has_knowledge_validator=self.knowledge_validator is not None,
        )

    async def validate_scenario_knowledge(self) -> Dict[str, Any]:
        """
        Validate if the scenario is covered in our knowledge base.
        For patient scenarios, we use more lenient validation since they represent
        common medical conditions that should be simulatable.

        Returns:
            Validation result with knowledge availability status
        """
        # Check if patient scenario validation is disabled
        if CONFIG_AVAILABLE:
            skip_validation = config.skip_patient_scenario_validation
        else:
            skip_validation = os.getenv("SKIP_PATIENT_SCENARIO_VALIDATION", "false").lower() == "true"
            
        if skip_validation:
            logger.info("Patient scenario validation skipped via configuration")
            return {"has_knowledge": True, "message": "Patient scenario validation disabled"}

        if not self.knowledge_validator:
            # Use enhanced fallback validation for medical scenarios
            return await self._enhanced_medical_validation()

        # Create query from scenario components
        scenario_query = (
            f"{self.module_title} {self.module_description} {self.scenario}"
        )

        try:
            # Use lower similarity threshold for patient scenarios (they represent general medical conditions)
            validation = await self.knowledge_validator.validate_topic_knowledge(
                query=scenario_query, top_k=10
            )

            # For patient scenarios, be more lenient - if we find ANY medical content, allow it
            max_similarity = validation.get("max_similarity", 0.0)
            
            # Use configurable threshold but with fallback for patient scenarios
            patient_threshold = min(self.knowledge_validator.min_similarity_threshold, 0.3)
            
            contains_medical = self._contains_medical_terms(scenario_query)
            logger.info(
                "Patient scenario validation debug",
                max_similarity=max_similarity,
                threshold_used=patient_threshold,
                contains_medical_terms=contains_medical,
                scenario_query=scenario_query[:100]
            )
            
            if max_similarity >= patient_threshold or contains_medical:
                logger.info(
                    "Patient scenario accepted with lenient validation",
                    max_similarity=max_similarity,
                    threshold_used=patient_threshold,
                    contains_medical_terms=contains_medical
                )
                return {
                    "has_knowledge": True,
                    "message": "Patient scenario validated",
                    "max_similarity": max_similarity
                }

            logger.info(
                "Scenario validation completed",
                has_knowledge=validation["has_knowledge"],
                max_similarity=max_similarity,
            )
            
            # If no knowledge found in Pinecone but we have a matched persona, use it as fallback
            if not validation["has_knowledge"] and self.matched_persona:
                logger.info(
                    "No knowledge in Pinecone, but using matched persona as fallback",
                    persona_name=self.matched_persona.name
                )
                return {
                    "has_knowledge": True,
                    "message": f"Using default patient persona: {self.matched_persona.name}",
                    "using_persona": True,
                    "persona_name": self.matched_persona.name
                }

            return validation

        except Exception as e:
            logger.error("Scenario validation failed", error=str(e))
            
            # First try: use matched persona if available
            if self.matched_persona:
                logger.info(
                    "Validation error, but using matched persona as fallback",
                    persona_name=self.matched_persona.name
                )
                return {
                    "has_knowledge": True,
                    "message": f"Using default patient persona: {self.matched_persona.name}",
                    "using_persona": True,
                    "persona_name": self.matched_persona.name
                }
            
            # Second try: allow if contains medical terms
            if self._contains_medical_terms(f"{self.module_title} {self.module_description} {self.scenario}"):
                logger.info("Allowing medical scenario despite validation error")
                return {"has_knowledge": True, "message": "Medical scenario allowed with fallback validation"}
            
            return {
                "has_knowledge": False,
                "message": "Ce sujet ne fait pas partie de la base de connaissances actuelle. Je ne suis pas formé sur ce module.",
            }

    def _contains_medical_terms(self, text: str) -> bool:
        """Check if text contains medical/psychological/therapeutic terms."""
        text_lower = text.lower()
        
        # Common medical, psychological, and therapeutic terms (English & French)
        medical_terms = [
            # Symptoms (English)
            "pain", "ache", "fever", "cough", "headache", "nausea", "vomiting", "dizziness", 
            "fatigue", "weakness", "shortness of breath", "chest pain", "abdominal pain",
            "back pain", "joint pain", "muscle pain", "sore throat", "runny nose",
            
            # Body systems/parts
            "heart", "lung", "brain", "liver", "kidney", "stomach", "intestine", "spine",
            "cardiac", "pulmonary", "neurological", "gastrointestinal", "respiratory",
            "cardiovascular", "musculoskeletal", "dermatology", "orthopedic",
            
            # Medical conditions
            "diabetes", "hypertension", "asthma", "pneumonia", "bronchitis", "infection",
            "inflammation", "allergy", "migraine", "arthritis", "cancer", "tumor",
            "fracture", "sprain", "strain", "cold", "flu", "covid",
            
            # Medical procedures/terms
            "diagnosis", "treatment", "medication", "therapy", "surgery", "examination",
            "consultation", "patient", "doctor", "physician", "nurse", "hospital",
            "clinic", "medical", "health", "healthcare", "medicine", "clinical",
            
            # Psychology/Therapy terms (English)
            "depression", "anxiety", "trauma", "ptsd", "dissociation", "therapy", "therapist",
            "psychologist", "psychiatrist", "counseling", "mental health", "psychotherapy",
            "cognitive", "behavioral", "emdr", "attachment", "grief", "loss", "stress",
            "burnout", "suicide", "suicidal", "self-harm", "addiction", "substance abuse",
            "eating disorder", "anorexia", "bulimia", "bipolar", "schizophrenia",
            "personality disorder", "borderline", "narcissistic", "obsessive", "compulsive",
            
            # French psychology terms
            "dépression", "anxiété", "trauma", "traumatisme", "dissociation", "thérapie", "thérapeute",
            "psychologue", "psychiatre", "psychothérapie", "santé mentale", "thérapeutique",
            "cognitif", "comportement", "attachement", "deuil", "stress", "épuisement",
            "burnout", "suicide", "suicidaire", "addiction", "dépendance", "trouble alimentaire",
            "anorexie", "boulimie", "bipolaire", "schizophrénie", "personnalité", "narcissique",
            "obsessionnel", "compulsif", "psychopathologie", "pathologie", "mélancolie",
            
            # Therapy approaches (French)
            "rogers", "freud", "jung", "lacan", "emdr", "tcc", "psychanalyse", "humaniste",
            "systémique", "gestalt", "supervision", "alliance thérapeutique"
        ]
        
        return any(term in text_lower for term in medical_terms)

    async def _enhanced_medical_validation(self) -> Dict[str, Any]:
        """Enhanced fallback validation for medical scenarios."""
        combined_text = f"{self.module_title} {self.module_description} {self.scenario}"
        
        # Check for obvious non-medical content
        non_medical_terms = [
            "football", "soccer", "sports", "cooking", "programming", "business",
            "finance", "accounting", "marketing", "sales", "retail", "construction",
            "engineering", "manufacturing", "automotive", "real estate"
        ]

        text_lower = combined_text.lower()
        for term in non_medical_terms:
            if term in text_lower and not self._contains_medical_terms(combined_text):
                return {
                    "has_knowledge": False,
                    "message": "This topic is not part of the current knowledge base. I am not trained on this module.",
                }

        # If it contains medical terms, allow it
        if self._contains_medical_terms(combined_text):
            logger.info("Medical scenario accepted via enhanced validation", 
                       has_medical_terms=True)
            return {"has_knowledge": True, "message": "Medical scenario validated via enhanced fallback"}
        
        # Default to allowing scenarios that aren't obviously non-medical
        logger.info("Scenario allowed with neutral validation")
        return {"has_knowledge": True, "message": "Scenario validation passed with neutral assessment"}

    async def _basic_fallback_validation(self) -> Dict[str, Any]:
        """Basic fallback when knowledge validator unavailable."""
        # Redirect to enhanced validation
        return await self._enhanced_medical_validation()

    def _load_prompt_template(self) -> str:
        """Load the patient prompt template from file."""
        try:
            # Get the path to the prompts directory
            current_dir = Path(__file__).parent.parent
            prompt_file = current_dir / "prompts" / "patient_prompt.txt"
            
            with open(prompt_file, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            logger.error("Failed to load patient prompt template", error=str(e))
            # Fallback to basic prompt
            return """You are simulating a medical patient. Act like a real patient in this situation.
            
Student: {input}
Patient: """

    def _get_system_prompt(self, detected_language: str = "french") -> str:
        """Get the system prompt for patient simulation."""
        # If we have a matched persona, use its rich system prompt
        if self.matched_persona:
            logger.info(
                "Using persona system prompt",
                persona_name=self.matched_persona.name,
                language=detected_language
            )
            return self.matched_persona.to_system_prompt(language=detected_language)
        
        # Otherwise, use the generic prompt
        # This is now used for the LangChain ChatPromptTemplate system message
        return f"""You are simulating a medical patient. The case is: "{self.module_title}" and the description is: "{self.module_description}".

Here is your scenario:
{self.scenario}

IMPORTANT GUIDELINES:
- Act like a real patient in this situation
- Do NOT give medical diagnoses or use technical medical terms
- Respond with appropriate emotion, confusion, or discomfort when realistic
- Only reveal symptoms when specifically asked about them
- Be cooperative but not overly helpful - patients don't always know what's relevant
- Show natural human reactions like worry, fear, or confusion when appropriate
- Keep responses conversational and natural (2-3 sentences typically)
- If asked about something not in your scenario, respond as a real patient would ("I'm not sure" or "I don't think so")
- NEVER use emojis unless explicitly asked
- Show vulnerability gradually based on therapeutic alliance
- Include non-verbal cues in parentheses when appropriate: (avoids eye contact), (fidgets), (sighs)
- Be vague and guarded initially, open up only when you feel safe
- Express difficulty articulating emotions: "It's hard to explain", "I don't really know how to say this"
- CRITICAL: Respond ONLY in the language the student is using. If they speak French, respond in French. If English, respond in English. NEVER switch languages mid-conversation."""

    async def respond(self, student_message: str, detected_language: str = "french", external_history: Optional[List[Any]] = None) -> str:
        """
        Generate patient response to student message.

        Args:
            student_message: Message from the student
            detected_language: Detected language ("french" or "english")
            external_history: Optional external conversation history to use instead of internal

        Returns:
            Patient's response
        """
        try:
            # CRITICAL FIX: Use external history if provided, otherwise use internal
            history_to_use = external_history if external_history is not None else self.conversation_history
            
            # Use persona prompt if available, otherwise use template file
            if self.matched_persona:
                # Format conversation history
                chat_history = ""
                for i, msg in enumerate(history_to_use):
                    if isinstance(msg, HumanMessage):
                        chat_history += f"Étudiant thérapeute: {msg.content}\n"
                    elif isinstance(msg, AIMessage):
                        chat_history += f"{self.matched_persona.name}: {msg.content}\n"
                
                # Get the persona's system prompt
                system_prompt = self._get_system_prompt(detected_language)
                
                # Build the full prompt
                formatted_prompt = f"""{system_prompt}

## HISTORIQUE DE LA CONVERSATION
{chat_history if chat_history else "(Début de la conversation)"}

## MESSAGE ACTUEL DE L'ÉTUDIANT THÉRAPEUTE
{student_message}

## TA RÉPONSE (en tant que {self.matched_persona.name})
Réponds naturellement, comme le patient que tu incarnes. N'oublie pas les règles d'interaction."""
            
            else:
                # Load and format the standard prompt template
                template = self._load_prompt_template()
                
                # Format conversation history for the template
                chat_history = ""
                for i, msg in enumerate(history_to_use):
                    if isinstance(msg, HumanMessage):
                        chat_history += f"Student: {msg.content}\n"
                    elif isinstance(msg, AIMessage):
                        chat_history += f"Patient: {msg.content}\n"
                
                # Fill in the template variables
                formatted_prompt = template.format(
                    module_title=self.module_title,
                    module_description=self.module_description,
                    module_scenario=self.scenario,
                    chat_history=chat_history,
                    input=student_message
                )

            # Add language instruction to the prompt (reinforcement)
            if detected_language == "french":
                formatted_prompt = f"CRITIQUE: Répondez ENTIÈREMENT en français. Ne changez JAMAIS de langue.\n\n{formatted_prompt}"
            else:
                formatted_prompt = f"CRITICAL: Respond ENTIRELY in English. NEVER switch languages.\n\n{formatted_prompt}"

            # Generate response using the formatted prompt
            response = await self.llm.ainvoke([HumanMessage(content=formatted_prompt)])

            # Extract and clean the response
            ai_response = (
                str(response.content).strip()
                if hasattr(response, "content")
                else str(response).strip()
            )
            
            # Add both messages to history
            self.conversation_history.append(HumanMessage(content=student_message))
            self.conversation_history.append(AIMessage(content=ai_response))

            logger.debug("Patient response generated", response_length=len(ai_response), using_persona=self.matched_persona is not None)
            return ai_response

        except Exception as e:
            logger.error("Failed to generate patient response", error=str(e))
            return self._get_fallback_response(student_message)

    def _get_fallback_response(self, student_message: str) -> str:
        """Generate fallback response when AI is unavailable."""

        return "I'm not sure about that. What do you think I should do, doctor?"

    async def generate_initial_greeting(
        self, patient_context: Optional[Dict[str, Any]] = None, detected_language: str = "french"
    ) -> str:
        """Generate initial patient greeting."""
        # Validate scenario against knowledge base
        validation = await self.validate_scenario_knowledge()

        if not validation["has_knowledge"]:
            raise ValueError(validation["message"])

        context_info = ""
        if patient_context:
            context_info = f"Context: {patient_context.get('chief_complaint', 'general consultation')}"
        else:
            context_info = "I'm here for my appointment."

        # Use a simple greeting prompt since this is the initial interaction
        prompt = f"""You are simulating a medical patient. The case is: "{self.module_title}" and the description is: "{self.module_description}".

Here is your scenario:
{self.scenario}

The student just entered the room. Greet them naturally as the patient. {context_info}

Act like a real patient would - be natural, show appropriate emotions, and stay in character.

Patient: """

        # Add language instruction to the prompt
        if detected_language == "french":
            prompt = f"IMPORTANT: Répondez en français.\n\n{prompt}"
        else:
            prompt = f"IMPORTANT: Respond in English.\n\n{prompt}"

        try:
            response = await self.llm.ainvoke([HumanMessage(content=prompt)])
            response_content = (
                response.content if hasattr(response, "content") else str(response)
            )
            greeting = str(response_content).strip()
            
            # Add the greeting to conversation history
            self.conversation_history.append(AIMessage(content=greeting))
            
            return greeting
        except Exception as e:
            logger.error("Failed to generate greeting", error=str(e))
            fallback = "Hello doctor, I'm not feeling well today. I'm concerned about my symptoms."
            self.conversation_history.append(AIMessage(content=fallback))
            return fallback

    def get_conversation_history(self) -> List[Dict[str, str]]:
        """Get formatted conversation history."""
        formatted_history = []
        for message in self.conversation_history:
            if isinstance(message, HumanMessage):
                formatted_history.append(
                    {"role": "student", "content": message.content}
                )
            elif isinstance(message, AIMessage):
                formatted_history.append(
                    {"role": "patient", "content": message.content}
                )
        return formatted_history

    def reset_conversation(self):
        """Reset conversation history."""
        self.conversation_history = []

    def get_patient_info(self) -> Dict[str, Any]:
        """Get patient information summary."""
        return {
            "module_title": self.module_title,
            "module_description": self.module_description,
            "scenario": self.scenario,
            "conversation_length": len(self.conversation_history),
        }

    async def generate_scenario_for_module(self, module_title: str, module_description: str, detected_language: str = "french") -> str:
        """
        Generate a realistic patient scenario based on module title and description.
        
        Args:
            module_title: Title of the medical module
            module_description: Description of the medical case
            detected_language: Detected language ("french" or "english")
            
        Returns:
            A realistic patient scenario in 40-50 words
        """
        try:
            prompt = f"""Generate a realistic and diverse patient scenario for a medical simulation.

Module Title: {module_title}
Module Description: {module_description}

Create a SHORT patient scenario (40-50 words maximum) that is RANDOMIZED and DIVERSE:

REQUIREMENTS:
1. Randomize age (18-85), gender, occupation, lifestyle factors
2. Include varied symptoms, severity levels, and contexts
3. Add different emotional states (worried, confused, frustrated, etc.)
4. Include diverse social situations (family responsibilities, work stress, etc.)
5. Vary the presentation (recent onset vs chronic, mild vs severe)
6. Include different comorbidities or risk factors
7. Add realistic patient concerns and misconceptions
8. Make each scenario unique and memorable

CRITICAL: Keep the response to exactly 40-50 words. Be concise and direct.

Generate a completely unique scenario that doesn't follow a template pattern:"""

            # Add language instruction to the prompt
            if detected_language == "french":
                prompt = f"IMPORTANT: Générez le scénario en français.\n\n{prompt}"
            else:
                prompt = f"IMPORTANT: Generate the scenario in English.\n\n{prompt}"

            response = await self.creative_llm.ainvoke([HumanMessage(content=prompt)])
            scenario = str(response.content).strip() if hasattr(response, "content") else str(response).strip()
            
            # Clean up the response to ensure it's in the right format
            if scenario.startswith("Scenario:") or scenario.startswith("Patient:"):
                scenario = scenario.split(":", 1)[1].strip()
            
            # Post-process to ensure 40-50 words
            words = scenario.split()
            if len(words) > 40:
                # Truncate to 40 words and add ellipsis if needed
                scenario = " ".join(words[:40])
                if not scenario.endswith("."):
                    scenario += "..."
            elif len(words) < 40:
                # Add context if too short
                scenario += f" You are seeking medical advice for {module_title.lower()}."
            
            logger.info("Generated patient scenario", module_title=module_title, scenario_length=len(scenario), word_count=len(scenario.split()))
            return scenario
            
        except Exception as e:
            logger.error("Failed to generate patient scenario", error=str(e))
            # Fallback scenario with randomization
            import random
            ages = [28, 34, 42, 51, 63, 71, 79]
            occupations = ["teacher", "construction worker", "office manager", "retiree", "nurse", "salesperson", "chef"]
            emotions = ["worried", "frustrated", "confused", "anxious", "concerned", "overwhelmed"]
            presentation_styles = [
                "You've been experiencing symptoms that concern you",
                "Your family has noticed changes in your health",
                "You're struggling with daily activities due to your condition",
                "Recent test results have you worried about your health",
                "You can't maintain your usual lifestyle anymore"
            ]
            
            age = random.choice(ages)
            occupation = random.choice(occupations)
            emotion = random.choice(emotions)
            presentation = random.choice(presentation_styles)
            
            # Create a shorter fallback scenario (40-50 words)
            short_presentation = random.choice([
                "experiencing concerning symptoms",
                "worried about recent test results", 
                "struggling with daily activities",
                "family noticed health changes",
                "can't maintain usual lifestyle"
            ])
            
            return f"You are a {age}-year-old {occupation} who is {emotion} about {module_title.lower()} and {short_presentation}."

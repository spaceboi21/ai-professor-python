"""
AI Supervisor Agent for analyzing student-patient conversations and providing feedback.
"""

import json
import structlog
from typing import Dict, List, Any
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage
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

logger = structlog.get_logger(__name__)


class SupervisorAgent:
    """AI agent that analyzes conversations and provides feedback."""
    
    def __init__(self):
        """Initialize the supervisor agent."""
        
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
        
        # Initialize LLM with higher precision for analysis
        self.llm = ChatOpenAI(
            model=default_chat_model,
            temperature=0.3  # Lower temperature for more consistent analysis
        )
        
        logger.info("Supervisor agent initialized")
    
    def _load_prompt_template(self) -> str:
        """Load the supervisor prompt template from file."""
        try:
            # Get the path to the prompts directory
            current_dir = Path(__file__).parent.parent
            prompt_file = current_dir / "prompts" / "supervisor_prompt.txt"
            
            with open(prompt_file, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            logger.error("Failed to load supervisor prompt template", error=str(e))
            # Fallback to basic prompt
            return """You are an expert medical education supervisor. Analyze the conversation and provide JSON feedback.

CONVERSATION TRANSCRIPT:
{conversation_history}

Provide structured feedback in JSON format."""

    def _create_analysis_prompt(self, conversation_history: str) -> str:
        """Create the prompt for conversation analysis using template from file."""
        template = self._load_prompt_template()
        return template.format(conversation_history=conversation_history)
    
    async def analyze_conversation(self, conversation_history: List[Dict[str, str]], detected_language: str = "french") -> Dict[str, Any]:
        """
        Analyze a student-patient conversation and provide structured feedback.
        
        Args:
            conversation_history: List of conversation messages with role and content
            detected_language: Detected language ("french" or "english")
            
        Returns:
            Structured feedback dictionary
        """
        print(f"🔍 analyze_conversation called with {len(conversation_history)} messages")
        print(f"🚨 THIS IS A TEST PRINT - IF YOU SEE THIS, THE METHOD IS BEING CALLED")
        try:
            # Format conversation history for analysis
            formatted_conversation = self._format_conversation(conversation_history)
            
            # Create analysis prompt
            prompt = self._create_analysis_prompt(formatted_conversation)
            
            # Add language instruction to the prompt
            if detected_language == "french":
                prompt = f"CRITIQUE: Vous DEVEZ répondre ENTIÈREMENT en français. Tous les champs JSON doivent être en français.\n\n{prompt}"
            else:
                prompt = f"CRITICAL: You MUST respond ENTIRELY in English. All JSON fields must be in English.\n\n{prompt}"
            
            # Generate analysis
            response = await self.llm.ainvoke([HumanMessage(content=prompt)])

            # Parse JSON response
            response_content = response.content if hasattr(response, 'content') else str(response)
            response_text = str(response_content).strip()
            
            # Remove markdown code blocks if present
            if response_text.startswith('```json'):
                response_text = response_text[7:]  # Remove ```json
            if response_text.startswith('```'):
                response_text = response_text[3:]   # Remove ```
            if response_text.endswith('```'):
                response_text = response_text[:-3]  # Remove closing ```
            
            response_text = response_text.strip()
            
            feedback = json.loads(response_text)
            
            # Validate required fields
            required_fields = [
                "overall_score", "communication_score", "clinical_score", 
                "professionalism_score", "strengths", "areas_for_improvement",
                "missed_opportunities", "suggestions", "keywords_for_learning",
                "skill_gaps"
            ]
            
            for field in required_fields:
                if field not in feedback:
                    if field.endswith(('s', 'opportunities', 'gaps')):
                        feedback[field] = []
                    else:
                        feedback[field] = 5
            
            # SMART MODULE SELECTION: Override keywords with exact module names
            print(f"🔍 Starting smart module selection...")
            if conversation_history:
                print(f"🔍 Conversation history length: {len(conversation_history)}")
                try:
                    print(f"🔍 Calling _find_most_relevant_modules...")
                    smart_keywords = await self._find_most_relevant_modules(conversation_history)
                    print(f"🎯 Smart keywords returned: {smart_keywords}")
                    if smart_keywords:
                        print(f"✅ Overriding keywords with smart selection")
                        feedback["keywords_for_learning"] = smart_keywords
                    else:
                        print(f"⚠️ No smart keywords returned")
                except Exception as e:
                    print(f"❌ Error in smart module selection: {e}")
                    import traceback
                    traceback.print_exc()
            else:
                print(f"⚠️ No conversation history for smart selection")
            
            logger.info(
                "Conversation analysis completed",
                overall_score=feedback.get("overall_score"),
                conversation_length=len(conversation_history)
            )
            
            return feedback
            
        except json.JSONDecodeError as e:
            logger.error("Failed to parse supervisor response as JSON", 
                        error=str(e), 
                        response_text=response_text[:200] if 'response_text' in locals() else "No response")
            return self._get_fallback_feedback()
            
        except Exception as e:
            logger.error("Failed to analyze conversation", error=str(e))
            return self._get_fallback_feedback()
    
    def _format_conversation(self, conversation_history: List[Dict[str, str]]) -> str:
        """Format conversation history for analysis."""
        formatted_lines = []
        
        for message in conversation_history:
            role = message.get("role", "unknown").title()
            content = message.get("content", "")
            formatted_lines.append(f"{role}: {content}")
        
        return "\n\n".join(formatted_lines)
    
    def _get_fallback_feedback(self) -> Dict[str, Any]:
        """Provide fallback feedback in case of analysis failure."""
        return {
            "overall_score": 5,
            "communication_score": 5,
            "clinical_score": 5,
            "professionalism_score": 5,
            "strengths": ["Completed the conversation"],
            "areas_for_improvement": ["Analysis temporarily unavailable"],
            "missed_opportunities": [],
            "suggestions": ["Please retry the analysis"],
            "keywords_for_learning": ["communication", "patient_interview"],
            "skill_gaps": ["communication", "analysis", "feedback"]
        }
    
    async def generate_learning_keywords(self, feedback: Dict[str, Any], conversation_history: List[Dict[str, str]] = None) -> List[str]:
        """
        Extract learning keywords from feedback for resource search.
        This method is SMART and analyzes conversation content to find the most relevant modules.
        
        Args:
            feedback: Supervisor feedback dictionary
            conversation_history: Original conversation to analyze for module relevance
            
        Returns:
            List of exact module names from Pinecone
        """
        # SMART MODULE SELECTION: Analyze conversation content to find most relevant modules
        if conversation_history:
            smart_modules = await self._find_most_relevant_modules(conversation_history)
            if smart_modules:
                return smart_modules
        
        # Fallback: Try to get keywords from feedback and map them
        keywords = []
        if "keywords_for_learning" in feedback:
            keywords.extend(feedback["keywords_for_learning"])
        
        # Add keywords based on areas for improvement
        if "areas_for_improvement" in feedback:
            for area in feedback["areas_for_improvement"]:
                # Extract key terms from improvement areas
                words = area.lower().split()
                important_words = [w for w in words if len(w) > 4 and w not in [
                    "should", "could", "would", "needs", "requires", "consider"
                ]]
                keywords.extend(important_words)
        
        # Map generic keywords to academic terms that exist in Pinecone
        mapped_keywords = self._map_keywords_to_academic_terms(keywords)
        
        # Remove duplicates and return
        return list(set(mapped_keywords))
    
    async def _find_most_relevant_modules(self, conversation_history: List[Dict[str, str]]) -> List[str]:
        """
        Intelligently analyze conversation content to find the most relevant modules.
        This method is SCALABLE and works with any modules in Pinecone.
        
        Args:
            conversation_history: List of conversation messages
            
        Returns:
            List of exact module names that best match the conversation
        """
        try:
            # Get available modules
            available_modules = await self._get_available_modules()
            
            # Analyze conversation content for key topics
            conversation_text = " ".join([msg.get("content", "") for msg in conversation_history]).lower()
            
            # Define topic patterns that indicate module relevance
            topic_patterns = {
                "Psychology_Development": [
                    "psychologie", "psychology", "développement", "development", "anxiété", "anxiety",
                    "dépression", "depression", "stress", "émotions", "emotions", "comportement", "behavior",
                    "mental", "psychique", "psychic", "thérapie", "therapy", "psychothérapie", "psychotherapy",
                    "insomnie", "insomnia", "fatigue", "tired", "épuisé", "exhausted", "migraine", "headache"
                ],
                "Clinical_Medical": [
                    "clinique", "clinical", "diagnostic", "diagnosis", "symptômes", "symptoms", 
                    "maladie", "disease", "pathologie", "pathology", "médical", "medical", "traitement", "treatment"
                ],
                "Therapy_Treatment": [
                    "thérapie", "therapy", "traitement", "treatment", "EMDR", "psychothérapie", "psychotherapy",
                    "traumatisme", "trauma", "guérison", "healing", "récupération", "recovery"
                ],
                "Communication_Skills": [
                    "communication", "empathie", "empathy", "écoute", "listening", "relation", "relationship",
                    "interaction", "dialogue", "conversation", "entretien", "interview"
                ],
                "Assessment_Evaluation": [
                    "évaluation", "evaluation", "assessment", "test", "mesure", "measurement", 
                    "observation", "analyse", "analysis", "diagnostic", "diagnosis"
                ],
                "Education_Training": [
                    "formation", "training", "enseignement", "teaching", "apprentissage", "learning",
                    "éducation", "education", "compétence", "competence", "skill"
                ]
            }
            
            # Score each module category based on conversation relevance
            category_scores = {}
            
            for category, patterns in topic_patterns.items():
                score = 0
                for pattern in patterns:
                    if pattern in conversation_text:
                        score += 1
                if score > 0:
                    category_scores[category] = score
            
            # Sort categories by relevance score
            sorted_categories = sorted(category_scores.items(), key=lambda x: x[1], reverse=True)
            
            print(f"🔍 Conversation analysis: {conversation_text[:100]}...")
            print(f"📊 Category scores: {category_scores}")
            print(f"🏆 Top categories: {sorted_categories}")
            
            # Get modules from most relevant categories
            relevant_modules = []
            
            for category, score in sorted_categories:
                if available_modules.get(category):
                    # Add the primary module from this category
                    relevant_modules.append(available_modules[category][0])
                    if len(relevant_modules) >= 3:  # Limit to 3 modules
                        break
            
            # If no relevant modules found, use the first available module
            if not relevant_modules and available_modules:
                for category_modules in available_modules.values():
                    if category_modules:
                        relevant_modules.append(category_modules[0])
                        break
            
            print(f"🎯 Selected modules: {relevant_modules}")
            return relevant_modules
            
        except Exception as e:
            print(f"❌ Error in smart module selection: {e}")
            # Fallback to generic mapping if smart analysis fails
            return []
    
    async def _get_available_modules(self) -> Dict[str, List[str]]:
        """
        Dynamically discover available modules from the knowledge base.
        
        Returns:
            Dictionary with module categories and their modules
        """
        try:
            # Try to get available modules by testing common search terms
            # This will work for any number of modules uploaded to Pinecone
            test_keywords = ["module", "formation", "psychologie", "développement", "clinique", "thérapie"]
            
            available_modules = set()
            
            # Use the knowledge validator to find modules
            if hasattr(self, 'knowledge_validator') and self.knowledge_validator:
                for keyword in test_keywords:
                    try:
                        # Search for modules using the validator
                        results = await self.knowledge_validator.vector_store.similarity_search(
                            query=keyword,
                            top_k=20,
                            context={"module_category": "auto"}
                        )
                        
                        for result in results:
                            # Get module titles from different possible fields
                            title = (result.get("module_title") or 
                                   result.get("title") or 
                                   result.get("name"))
                            
                            if title and title != "Untitled Resource":
                                available_modules.add(title)
                                
                    except Exception:
                        continue
            
            # Fallback: Use dynamic search if no modules found
            if not available_modules:
                # Try broader search terms to find any modules
                broader_keywords = ["module", "formation", "cours", "enseignement", "apprentissage"]
                for keyword in broader_keywords:
                    try:
                        if hasattr(self, 'knowledge_validator') and self.knowledge_validator:
                            results = await self.knowledge_validator.vector_store.similarity_search(
                                query=keyword,
                                top_k=10,
                                context={"module_category": "auto"}
                            )
                            
                            for result in results:
                                title = (result.get("module_title") or 
                                       result.get("title") or 
                                       result.get("name"))
                                
                                if title and title != "Untitled Resource":
                                    available_modules.add(title)
                    except Exception:
                        continue
            
            # Categorize modules by topic patterns
            categories = {
                "Psychology_Development": [],
                "Clinical_Medical": [],
                "Therapy_Treatment": [],
                "Communication_Skills": [],
                "Assessment_Evaluation": [],
                "Education_Training": [],
                "Other": []
            }
            
            for module in available_modules:
                module_lower = module.lower()
                
                if any(word in module_lower for word in ['psychologie', 'psychology', 'développement', 'development']):
                    categories["Psychology_Development"].append(module)
                elif any(word in module_lower for word in ['clinique', 'clinical', 'médical', 'medical', 'diagnostic']):
                    categories["Clinical_Medical"].append(module)
                elif any(word in module_lower for word in ['thérapie', 'therapy', 'emdr', 'traitement', 'treatment']):
                    categories["Therapy_Treatment"].append(module)
                elif any(word in module_lower for word in ['communication', 'écoute', 'empathie', 'relation']):
                    categories["Communication_Skills"].append(module)
                elif any(word in module_lower for word in ['évaluation', 'evaluation', 'assessment', 'test']):
                    categories["Assessment_Evaluation"].append(module)
                elif any(word in module_lower for word in ['formation', 'enseignement', 'apprentissage', 'ue', 'unité']):
                    categories["Education_Training"].append(module)
                else:
                    categories["Other"].append(module)
            
            return categories
            
        except Exception as e:
            # Fallback to empty categories if dynamic discovery fails
            # This ensures no hardcoded module names
            return {
                "Psychology_Development": [],
                "Education_Training": [],
                "Clinical_Medical": [],
                "Therapy_Treatment": [],
                "Communication_Skills": [],
                "Assessment_Evaluation": [],
                "Other": []
            }
    
    def _map_keywords_to_academic_terms(self, keywords: List[str]) -> List[str]:
        """
        Map generic keywords to EXACT MODULE NAMES that exist in the Pinecone knowledge base.
        This method is SCALABLE and will work for any number of modules.
        
        Args:
            keywords: List of raw keywords
            
        Returns:
            List of exact module names from Pinecone
        """
        # Import asyncio for async call
        import asyncio
        
        # Get available modules dynamically
        try:
            # Try to get modules asynchronously
            loop = asyncio.get_event_loop()
            available_modules = loop.run_until_complete(self._get_available_modules())
        except:
            # Fallback to empty categories if async fails
            # This ensures no hardcoded module names
            available_modules = {
                "Psychology_Development": [],
                "Education_Training": [],
                "Clinical_Medical": [],
                "Therapy_Treatment": [],
                "Communication_Skills": [],
                "Assessment_Evaluation": [],
                "Other": []
            }
        
        # Create dynamic topic mapping based on available modules
        topic_to_category_mapping = {
            # Psychology & Development topics
            "développement de l'enfant": "Psychology_Development",
            "développement enfant": "Psychology_Development",
            "développement typique": "Psychology_Development", 
            "développement normal": "Psychology_Development",
            "développement psychologique": "Psychology_Development",
            "retard développement": "Psychology_Development",
            "retard de développement": "Psychology_Development",
            "psychology development": "Psychology_Development",
            "child development": "Psychology_Development",
            "developmental psychology": "Psychology_Development",
            "psychologie": "Psychology_Development",
            "psychology": "Psychology_Development",
            "processus psychiques": "Psychology_Development",
            "développement": "Psychology_Development",
            "development": "Psychology_Development",
            
            # Clinical & Medical topics
            "clinique": "Clinical_Medical",
            "clinical": "Clinical_Medical",
            "médical": "Medical",
            "medical": "Medical",
            "diagnostic": "Clinical_Medical",
            "diagnosis": "Clinical_Medical",
            "symptômes": "Clinical_Medical",
            "symptoms": "Clinical_Medical",
            "pathologie": "Clinical_Medical",
            "pathology": "Clinical_Medical",
            
            # Therapy & Treatment topics
            "thérapie": "Therapy_Treatment",
            "therapy": "Therapy_Treatment",
            "traitement": "Therapy_Treatment",
            "treatment": "Therapy_Treatment",
            "EMDR": "Therapy_Treatment",
            "psychothérapie": "Therapy_Treatment",
            "psychotherapy": "Therapy_Treatment",
            "traumatisme": "Therapy_Treatment",
            "trauma": "Therapy_Treatment",
            
            # Communication & Skills topics
            "communication": "Communication_Skills",
            "empathie": "Communication_Skills",
            "empathy": "Communication_Skills",
            "écoute active": "Communication_Skills",
            "écoute": "Communication_Skills",
            "listening": "Communication_Skills",
            "relation": "Communication_Skills",
            "relationship": "Communication_Skills",
            "interaction": "Communication_Skills",
            
            # Assessment & Evaluation topics
            "évaluation": "Assessment_Evaluation",
            "evaluation": "Assessment_Evaluation",
            "assessment": "Assessment_Evaluation",
            "test": "Assessment_Evaluation",
            "mesure": "Assessment_Evaluation",
            "measurement": "Assessment_Evaluation",
            "observation": "Assessment_Evaluation",
            
            # Education & Training topics
            "formation": "Education_Training",
            "training": "Education_Training",
            "enseignement": "Education_Training",
            "teaching": "Education_Training",
            "apprentissage": "Education_Training",
            "learning": "Education_Training",
            "éducation": "Education_Training",
            "education": "Education_Training"
        }
        
        mapped_modules = set()
        
        for keyword in keywords:
            keyword_lower = keyword.lower().strip()
            
            # Check if keyword is already an exact module name
            all_modules = []
            for category_modules in available_modules.values():
                all_modules.extend(category_modules)
            
            if keyword in all_modules:
                mapped_modules.add(keyword)
                continue
            
            # Map keyword to category, then get modules from that category
            found_category = None
            
            # Direct topic mapping
            if keyword_lower in topic_to_category_mapping:
                found_category = topic_to_category_mapping[keyword_lower]
            else:
                # Partial matching
                for topic, category in topic_to_category_mapping.items():
                    if (topic in keyword_lower or 
                        keyword_lower in topic or
                        any(word in topic for word in keyword_lower.split() if len(word) > 3)):
                        found_category = category
                        break
            
            # Add modules from found category
            if found_category and available_modules.get(found_category):
                # Add the first module from the category (primary module)
                mapped_modules.add(available_modules[found_category][0])
            elif not found_category:
                # Fallback: if no category found, use the first available module from any category
                for category_modules in available_modules.values():
                    if category_modules:
                        mapped_modules.add(category_modules[0])
                        break
        
        # If no modules mapped and we have keywords, use the first available module
        if not mapped_modules and keywords and available_modules:
            # Find the first non-empty category
            for category_modules in available_modules.values():
                if category_modules:
                    mapped_modules.add(category_modules[0])
                    break
        
        # Convert to list and limit to 3 modules max
        result = list(mapped_modules)[:3]
        
        return result
    
    def calculate_performance_metrics(self, feedback: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate additional performance metrics from feedback.
        
        Args:
            feedback: Supervisor feedback dictionary
            
        Returns:
            Performance metrics dictionary
        """
        scores = {
            "overall": feedback.get("overall_score", 5),
            "communication": feedback.get("communication_score", 5),
            "clinical": feedback.get("clinical_score", 5),
            "professionalism": feedback.get("professionalism_score", 5)
        }
        
        return {
            "scores": scores,
            "average_score": sum(scores.values()) / len(scores),
            "strengths_count": len(feedback.get("strengths", [])),
            "improvement_areas_count": len(feedback.get("areas_for_improvement", [])),
            "missed_opportunities_count": len(feedback.get("missed_opportunities", [])),
            "performance_level": self._get_performance_level(scores["overall"])
        }
    
    def _get_performance_level(self, score: float) -> str:
        """Get performance level description based on score."""
        if score >= 9:
            return "Excellent"
        elif score >= 7:
            return "Good"
        elif score >= 5:
            return "Satisfactory"
        elif score >= 3:
            return "Needs Improvement"
        else:
            return "Poor" 
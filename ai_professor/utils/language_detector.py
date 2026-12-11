"""
Language detection utility for French and English.
Optimized for French as primary language (90% of data).
"""

import re
import structlog
from typing import List

logger = structlog.get_logger(__name__)

# French indicators (common words, phrases, medical terms) - EXPANDED
french_indicators = [
    # Basic French words (expanded)
    "bonjour", "salut", "merci", "oui", "non", "je", "tu", "il", "elle", "nous", "vous", "ils", "elles",
    "être", "avoir", "faire", "aller", "venir", "voir", "savoir", "pouvoir", "vouloir", "devoir",
    "le", "la", "les", "un", "une", "des", "ce", "cette", "ces", "mon", "ma", "mes", "ton", "ta", "tes",
    "son", "sa", "ses", "notre", "votre", "leur", "leurs", "qui", "que", "quoi", "où", "quand", "comment",
    "pourquoi", "parce", "que", "si", "mais", "et", "ou", "donc", "car", "ni", "or",
    "avec", "sans", "pour", "contre", "devant", "derrière", "dessus", "dessous", "entre", "parmi",
    "chez", "vers", "depuis", "pendant", "avant", "après", "dans", "sur", "sous", "en", "à", "de",
    "du", "des", "au", "aux", "par", "pour", "avec", "sans", "sous", "sur", "dans", "en", "à", "de",
    "très", "trop", "peu", "beaucoup", "assez", "plus", "moins", "bien", "mal", "bon", "mauvais",
    "grand", "petit", "nouveau", "vieux", "jeune", "vieux", "beau", "laid", "chaud", "froid",
    
    # Medical French terms (expanded)
    "malade", "santé", "médecin", "docteur", "patient", "symptôme", "maladie", "traitement",
    "médicament", "pharmacie", "hôpital", "clinique", "consultation", "examen", "diagnostic",
    "thérapie", "réhabilitation", "prévention", "soins", "guérison", "récupération",
    "douleur", "fièvre", "toux", "rhume", "grippe", "infection", "inflammation", "blessure",
    "fracture", "entorse", "luxation", "contusion", "plaie", "cicatrice", "saignement",
    "hypertension", "diabète", "cancer", "maladie", "cardiaque", "pulmonaire", "digestive",
    "neurologique", "psychiatrique", "dermatologique", "ophtalmologique", "dentaire",
    "gynécologique", "urologique", "orthopédique", "traumatologique", "chirurgical",
    "médical", "paramédical", "infirmier", "kinésithérapeute", "psychologue", "psychiatre",
    "radiologue", "anesthésiste", "chirurgien", "spécialiste", "généraliste", "interne",
    "externe", "résident", "chef", "de", "clinique", "professeur", "assistant", "associé",
    "empathie", "communication", "écoute", "relation", "confiance", "accompagnement",
    "soutien", "éducation", "prévention", "hygiène", "bien-être", "qualité", "de", "vie",
    
    # Additional French medical terms
    "glycémie", "hbA1c", "complications", "niveau", "intermédiaire", "axé", "liées",
    "atteint", "difficultés", "contrôler", "taux", "fatigué", "habitude", "soif", "envie",
    "uriner", "récemment", "contrôle", "symptômes", "médicaments", "gestion",
    "questionnement", "clinique", "évaluer", "symptômes", "approche", "nécessaire",
    "établir", "confiance", "relation", "patient", "diabétique", "empathique",
    
    # French common words (expanded for better short word detection)
    "moi", "toi", "lui", "elle", "nous", "vous", "eux", "elles", "ceci", "cela", "ça",
    "ici", "là", "là-bas", "maintenant", "aujourd'hui", "hier", "demain", "toujours",
    "jamais", "parfois", "souvent", "rarement", "déjà", "encore", "trop", "assez",
    "peu", "beaucoup", "plus", "moins", "bien", "mal", "bon", "mauvais", "vrai", "faux",
    "nouveau", "ancien", "vieux", "jeune", "grand", "petit", "gros", "mince", "long",
    "court", "haut", "bas", "large", "étroit", "profond", "superficiel", "lourd", "léger",
    "rapide", "lent", "facile", "difficile", "simple", "compliqué", "clair", "obscur",
    "propre", "sale", "chaud", "froid", "sec", "humide", "doux", "dur", "souple", "rigide"
]

# English indicators (common words, phrases, medical terms) - EXPANDED
english_indicators = [
    # Basic English words (expanded)
    "hello", "hi", "goodbye", "bye", "yes", "no", "please", "thank", "you", "sorry", "excuse",
    "i", "you", "he", "she", "it", "we", "they", "me", "him", "her", "us", "them",
    "am", "is", "are", "was", "were", "be", "been", "being", "have", "has", "had", "do", "does", "did",
    "will", "would", "could", "should", "may", "might", "can", "must", "shall", "ought",
    "the", "a", "an", "this", "that", "these", "those", "my", "your", "his", "her", "its", "our", "their",
    "who", "what", "where", "when", "why", "how", "which", "whose", "whom",
    "and", "or", "but", "nor", "yet", "so", "because", "although", "while", "since", "until",
    "with", "without", "for", "against", "in", "out", "on", "off", "up", "down", "over", "under",
    "very", "too", "much", "many", "few", "little", "more", "less", "good", "bad", "well", "poor",
    "big", "small", "new", "old", "young", "beautiful", "ugly", "hot", "cold",
    
    # Medical English terms (expanded)
    "sick", "ill", "health", "doctor", "physician", "patient", "symptom", "disease", "treatment",
    "medicine", "medication", "drug", "pharmacy", "hospital", "clinic", "consultation", "examination",
    "diagnosis", "therapy", "rehabilitation", "prevention", "care", "healing", "recovery",
    "pain", "fever", "cough", "cold", "flu", "infection", "inflammation", "injury",
    "fracture", "sprain", "dislocation", "bruise", "wound", "scar", "bleeding",
    "hypertension", "diabetes", "cancer", "heart", "disease", "pulmonary", "digestive",
    "neurological", "psychiatric", "dermatological", "ophthalmological", "dental",
    "gynecological", "urological", "orthopedic", "traumatological", "surgical",
    "medical", "paramedical", "nurse", "physiotherapist", "psychologist", "psychiatrist",
    "radiologist", "anesthesiologist", "surgeon", "specialist", "generalist", "intern",
    "resident", "chief", "of", "clinic", "professor", "assistant", "associate",
    "empathy", "communication", "listening", "relationship", "trust", "support",
    "education", "prevention", "hygiene", "well-being", "quality", "of", "life",
    
    # Additional English medical terms
    "blood", "sugar", "control", "management", "level", "intermediate", "focusing",
    "struggling", "recent", "feeling", "tired", "usual", "increased", "thirst", "urination",
    "monitoring", "diet", "exercise", "weight", "pressure", "cholesterol", "retinopathy",
    "nephropathy", "neuropathy", "questioning", "clinical", "assess", "symptoms",
    "approach", "needed", "establish", "trust", "relationship", "diabetic", "empathetic"
]

# French patterns (regex) - EXPANDED
french_patterns = [
    # Verb conjugations
    r'\b(je|tu|il|elle|nous|vous|ils|elles)\s+(suis|es|est|sommes|êtes|sont)\b',
    r'\b(je|tu|il|elle|nous|vous|ils|elles)\s+(ai|as|a|avons|avez|ont)\b',
    r'\b(je|tu|il|elle|nous|vous|ils|elles)\s+(fais|fais|fait|faisons|faites|font)\b',
    r'\b(je|tu|il|elle|nous|vous|ils|elles)\s+(vais|vas|va|allons|allez|vont)\b',
    r'\b(je|tu|il|elle|nous|vous|ils|elles)\s+(viens|viens|vient|venons|venez|viennent)\b',
    r'\b(je|tu|il|elle|nous|vous|ils|elles)\s+(vois|vois|voit|voyons|voyez|voient)\b',
    r'\b(je|tu|il|elle|nous|vous|ils|elles)\s+(sais|sais|sait|savons|savez|savent)\b',
    r'\b(je|tu|il|elle|nous|vous|ils|elles)\s+(peux|peux|peut|pouvons|pouvez|peuvent)\b',
    r'\b(je|tu|il|elle|nous|vous|ils|elles)\s+(veux|veux|veut|voulons|voulez|veulent)\b',
    r'\b(je|tu|il|elle|nous|vous|ils|elles)\s+(dois|dois|doit|devons|devez|doivent)\b',
    
    # Articles and determiners
    r'\b(le|la|les)\s+\w+\b',
    r'\b(un|une|des)\s+\w+\b',
    r'\b(ce|cette|ces)\s+\w+\b',
    r'\b(mon|ma|mes|ton|ta|tes|son|sa|ses)\s+\w+\b',
    r'\b(notre|votre|leur|leurs)\s+\w+\b',
    
    # Question words
    r'\b(qui|que|quoi|où|quand|comment|pourquoi)\b',
    
    # Conjunctions and prepositions
    r'\b(parce\s+que|si|mais|et|ou|donc|car|ni|or)\b',
    r'\b(avec|sans|pour|contre|devant|derrière|dessus|dessous|entre|parmi)\b',
    r'\b(chez|vers|depuis|pendant|avant|après|dans|sur|sous|en|à|de)\b',
    r'\b(du|des|au|aux|par|pour|avec|sans|sous|sur|dans|en|à|de)\b',
    
    # Adverbs and adjectives
    r'\b(très|trop|peu|beaucoup|assez|plus|moins|bien|mal|bon|mauvais)\b',
    r'\b(grand|petit|nouveau|vieux|jeune|beau|laid|chaud|froid)\b',
    
    # Medical patterns
    r'\b(malade|santé|médecin|docteur|patient|symptôme|maladie|traitement)\b',
    r'\b(médicament|pharmacie|hôpital|clinique|consultation|examen|diagnostic)\b',
    r'\b(thérapie|réhabilitation|prévention|soins|guérison|récupération)\b',
    r'\b(douleur|fièvre|toux|rhume|grippe|infection|inflammation|blessure)\b',
    r'\b(fracture|entorse|luxation|contusion|plaie|cicatrice|saignement)\b',
    r'\b(hypertension|diabète|cancer|maladie|cardiaque|pulmonaire|digestive)\b',
    r'\b(neurologique|psychiatrique|dermatologique|ophtalmologique|dentaire)\b',
    r'\b(gynécologique|urologique|orthopédique|traumatologique|chirurgical)\b',
    r'\b(médical|paramédical|infirmier|kinésithérapeute|psychologue|psychiatre)\b',
    r'\b(radiologue|anesthésiste|chirurgien|spécialiste|généraliste|interne)\b',
    r'\b(externe|résident|chef|de|clinique|professeur|assistant|associé)\b',
    r'\b(empathie|communication|écoute|relation|confiance|accompagnement)\b',
    r'\b(soutien|éducation|prévention|hygiène|bien-être|qualité|de|vie)\b',
    
    # Additional French patterns
    r'\b(glycémie|hbA1c|complications|niveau|intermédiaire|axé|liées)\b',
    r'\b(atteint|difficultés|contrôler|taux|fatigué|habitude|soif|envie)\b',
    r'\b(uriner|récemment|contrôle|symptômes|médicaments|gestion)\b',
    r'\b(questionnement|clinique|évaluer|approche|nécessaire|établir)\b',
    r'\b(confiance|relation|patient|diabétique|empathique)\b'
]

# English patterns (regex) - EXPANDED
english_patterns = [
    # Verb conjugations
    r'\b(i|you|he|she|it|we|they)\s+(am|are|is|was|were)\b',
    r'\b(i|you|he|she|it|we|they)\s+(have|has|had)\b',
    r'\b(i|you|he|she|it|we|they)\s+(do|does|did)\b',
    r'\b(i|you|he|she|it|we|they)\s+(will|would|could|should|may|might|can|must|shall|ought)\b',
    
    # Articles and determiners
    r'\b(the|a|an)\s+\w+\b',
    r'\b(this|that|these|those)\s+\w+\b',
    r'\b(my|your|his|her|its|our|their)\s+\w+\b',
    
    # Question words
    r'\b(who|what|where|when|why|how|which|whose|whom)\b',
    
    # Conjunctions and prepositions
    r'\b(and|or|but|nor|yet|so|because|although|while|since|until)\b',
    r'\b(with|without|for|against|in|out|on|off|up|down|over|under)\b',
    
    # Adverbs and adjectives
    r'\b(very|too|much|many|few|little|more|less|good|bad|well|poor)\b',
    r'\b(big|small|new|old|young|beautiful|ugly|hot|cold)\b',
    
    # Medical patterns
    r'\b(sick|ill|health|doctor|physician|patient|symptom|disease|treatment)\b',
    r'\b(medicine|medication|drug|pharmacy|hospital|clinic|consultation|examination)\b',
    r'\b(diagnosis|therapy|rehabilitation|prevention|care|healing|recovery)\b',
    r'\b(pain|fever|cough|cold|flu|infection|inflammation|injury)\b',
    r'\b(fracture|sprain|dislocation|bruise|wound|scar|bleeding)\b',
    r'\b(hypertension|diabetes|cancer|heart|disease|pulmonary|digestive)\b',
    r'\b(neurological|psychiatric|dermatological|ophthalmological|dental)\b',
    r'\b(gynecological|urological|orthopedic|traumatological|surgical)\b',
    r'\b(medical|paramedical|nurse|physiotherapist|psychologist|psychiatrist)\b',
    r'\b(radiologist|anesthesiologist|surgeon|specialist|generalist|intern)\b',
    r'\b(resident|chief|of|clinic|professor|assistant|associate)\b',
    r'\b(empathy|communication|listening|relationship|trust|support)\b',
    r'\b(education|prevention|hygiene|well-being|quality|of|life)\b',
    
    # Additional English patterns
    r'\b(blood|sugar|control|management|level|intermediate|focusing)\b',
    r'\b(struggling|recent|feeling|tired|usual|increased|thirst|urination)\b',
    r'\b(monitoring|diet|exercise|weight|pressure|cholesterol|retinopathy)\b',
    r'\b(nephropathy|neuropathy|questioning|clinical|assess|symptoms)\b',
    r'\b(approach|needed|establish|trust|relationship|diabetic|empathetic)\b'
]


class LanguageDetector:
    """
    Language detector optimized for French as primary language (90% of data).
    Uses comprehensive French medical terminology and communication patterns.
    """
    
    def __init__(self):
        """Initialize the language detector."""
        self.french_indicators = set(french_indicators)
        self.english_indicators = set(english_indicators)
        self.french_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in french_patterns]
        self.english_patterns = [re.compile(pattern, re.IGNORECASE) for pattern in english_patterns]
    
    def detect_language(self, text: str) -> str:
        """
        Detect language of the given text.
        Optimized for French as primary language (90% of data).
        
        Args:
            text: Text to analyze
            
        Returns:
            "french" or "english"
        """
        if not text or not text.strip():
            return "french"  # Default to French as primary language
        
        text_lower = text.lower()
        french_score = 0
        english_score = 0
        
        # Count French indicators
        for indicator in self.french_indicators:
            if indicator in text_lower:
                french_score += 1
        
        # Count English indicators
        for indicator in self.english_indicators:
            if indicator in text_lower:
                english_score += 1
        
        # Apply French patterns (regex) - weighted more heavily
        for pattern in self.french_patterns:
            if pattern.search(text):
                french_score += 2  # Patterns are more reliable than simple word matches
        
        # Apply English patterns (regex) - weighted more heavily
        for pattern in self.english_patterns:
            if pattern.search(text):
                english_score += 2  # Patterns are more reliable than simple word matches
        
        # Special handling for medical French terms - they're very strong indicators
        medical_french_terms = [
            "gestion", "diabète", "glycémie", "complications", "niveau", "intermédiaire",
            "axé", "liées", "patient", "atteint", "type", "difficultés", "contrôler",
            "taux", "hbA1c", "fatigué", "habitude", "soif", "envie", "uriner",
            "récemment", "contrôle", "symptômes", "traitement", "médicaments",
            "empathie", "communication", "écoute", "relation", "confiance",
            "accompagnement", "soutien", "éducation", "prévention", "hygiène",
            "questionnement", "clinique", "évaluer", "approche", "nécessaire",
            "établir", "diabétique", "empathique"
        ]
        
        # Special handling for medical English terms
        medical_english_terms = [
            "diabetes", "management", "blood", "sugar", "control", "complications", "level", "intermediate",
            "focusing", "patient", "type", "struggling", "recent", "feeling", "tired", "usual",
            "increased", "thirst", "urination", "treatment", "medication", "monitoring", "diet",
            "exercise", "weight", "pressure", "cholesterol", "retinopathy", "nephropathy", "neuropathy",
            "empathy", "communication", "listening", "relationship", "trust", "support", "education",
            "prevention", "hygiene", "questioning", "clinical", "assess", "symptoms", "approach",
            "needed", "establish", "diabetic", "empathetic"
        ]
        
        # Count medical terms with higher weight
        french_medical_count = 0
        english_medical_count = 0
        
        for term in medical_french_terms:
            if term in text_lower:
                french_score += 4  # Medical terms are very strong indicators
                french_medical_count += 1
                
        for term in medical_english_terms:
            if term in text_lower:
                english_score += 4  # Medical terms are also strong indicators
                english_medical_count += 1
        
        # Enhanced detection for common English phrases - CHECK THIS FIRST
        english_phrases = [
            "thank you for", "i need help", "communication skills", "clinical skills",
            "patient interaction", "medical consultation", "health care", "treatment plan",
            "diagnosis", "symptoms", "management", "assessment", "evaluation",
            "professional development", "learning objectives", "feedback", "improvement",
            "anxiety disorders", "cognitive-behavioral therapy", "patient-centered communication",
            "patient-centered", "obsessive compulsive disorder", "mental health", "psychiatric evaluation",
            "behavioral therapy", "cognitive therapy", "psychotherapy", "counseling",
            "therapeutic approach", "clinical assessment", "patient care", "medical treatment",
            "healthcare provider", "medical professional", "clinical practice", "patient management"
        ]
        
        french_phrases = [
            "merci pour", "j'ai besoin", "compétences de communication", "compétences cliniques",
            "interaction avec le patient", "consultation médicale", "soins de santé", "plan de traitement",
            "diagnostic", "symptômes", "gestion", "évaluation", "appréciation",
            "développement professionnel", "objectifs d'apprentissage", "retour", "amélioration",
            "troubles anxieux", "thérapie cognitivo-comportementale", "communication centrée sur le patient",
            "trouble obsessionnel compulsif", "santé mentale", "évaluation psychiatrique",
            "thérapie comportementale", "thérapie cognitive", "psychothérapie", "counseling",
            "approche thérapeutique", "évaluation clinique", "soins aux patients", "traitement médical",
            "fournisseur de soins", "professionnel médical", "pratique clinique", "gestion des patients"
        ]
        
        # Check for English phrases first - BEFORE medical terms logic
        has_english_phrases = any(phrase in text_lower for phrase in english_phrases)
        has_french_phrases = any(phrase in text_lower for phrase in french_phrases)
        
        if has_english_phrases and not has_french_phrases:
            logger.debug("Detected English phrases, returning English")
            return "english"
        elif has_french_phrases:
            logger.debug("Detected French phrases, returning French")
            return "french"
        
        # Check for exact English medical terms that might be confused
        english_medical_exact = [
            "patient-centered", "cognitive-behavioral", "obsessive-compulsive",
            "mental health", "psychiatric", "behavioral", "cognitive", "psychotherapy",
            "therapeutic", "clinical", "healthcare", "medical"
        ]
        
        french_medical_exact = [
            "centré sur le patient", "cognitivo-comportementale", "obsessionnel-compulsif",
            "santé mentale", "psychiatrique", "comportementale", "cognitive", "psychothérapie",
            "thérapeutique", "clinique", "soins de santé", "médical"
        ]
        
        # Check for exact English medical terms
        has_english_medical = any(term in text_lower for term in english_medical_exact)
        has_french_medical = any(term in text_lower for term in french_medical_exact)
        
        if has_english_medical and not has_french_medical:
            logger.debug("Detected English medical terms, returning English")
            return "english"
        elif has_french_medical:
            logger.debug("Detected French medical terms, returning French")
            return "french"
        
        # Special handling for mixed content with medical terms
        # If we have both French and English medical terms, use a more sophisticated approach
        if french_medical_count > 0 and english_medical_count > 0:
            # For mixed medical content, check for French-specific medical patterns
            french_medical_patterns = [
                r'\b(patient|diabétique)\b',
                r'\b(gestion|du|diabète)\b',
                r'\b(communication|empathique)\b',
                r'\b(questionnement|clinique)\b',
                r'\b(glycémie|hbA1c)\b'
            ]
            
            english_medical_patterns = [
                r'\b(patient|diabetic)\b',
                r'\b(diabetes|management)\b',
                r'\b(empathetic|communication)\b',
                r'\b(clinical|questioning)\b',
                r'\b(blood|sugar)\b'
            ]
            
            french_pattern_matches = 0
            english_pattern_matches = 0
            
            for pattern in french_medical_patterns:
                if re.search(pattern, text_lower):
                    french_pattern_matches += 1
            
            for pattern in english_medical_patterns:
                if re.search(pattern, text_lower):
                    english_pattern_matches += 1
            
            # If French patterns are more specific, favor French
            if french_pattern_matches > english_pattern_matches:
                logger.debug("Mixed content detected, favoring French due to specific patterns", 
                           french_patterns=french_pattern_matches, english_patterns=english_pattern_matches)
                return "french"
            elif english_pattern_matches > french_pattern_matches:
                logger.debug("Mixed content detected, favoring English due to specific patterns",
                           french_patterns=french_pattern_matches, english_patterns=english_pattern_matches)
                return "english"
            else:
                # If patterns are equal, use French bias
                logger.debug("Mixed content with equal patterns, using French bias")
                return "french"
        

        
        # Enhanced French bias: Since French is primary (90%), use a more aggressive bias
        # For mixed content or close scores, favor French
        if french_score >= english_score:  # Much more aggressive French bias
            logger.debug("Language detected as French", french_score=french_score, english_score=english_score)
            return "french"
        else:
            logger.debug("Language detected as English", french_score=french_score, english_score=english_score)
            return "english"
    
    def add_language_instruction(self, prompt: str, language: str) -> str:
        """
        Add language instruction to a prompt.
        
        Args:
            prompt: Original prompt
            language: "french" or "english"
            
        Returns:
            Prompt with language instruction added
        """
        if language == "french":
            return f"IMPORTANT: Répondez en français.\n\n{prompt}"
        else:
            return f"IMPORTANT: Respond in English.\n\n{prompt}"
    
    def generate_language_aware_response(self, prompt: str, user_message: str = None) -> str:
        """
        Generate a language-aware response by detecting language from user message.
        
        Args:
            prompt: Original prompt
            user_message: User message to detect language from (optional)
            
        Returns:
            Prompt with language instruction added
        """
        if user_message:
            detected_language = self.detect_language(user_message)
        else:
            detected_language = "french"  # Default to French as primary language
        
        return self.add_language_instruction(prompt, detected_language)


def create_language_detector() -> LanguageDetector:
    """
    Factory function to create a language detector instance.
    
    Returns:
        LanguageDetector instance
    """
    return LanguageDetector() 
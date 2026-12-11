"""
Intelligent index selection for multi-index Pinecone setup.
"""

import re
import structlog
from typing import List, Dict, Any, Optional
from enum import Enum

logger = structlog.get_logger(__name__)


class IndexType(Enum):
    """Enum for different index types."""
    CLINICAL = "clinical"
    LITERARY = "literary"
    HEP = "hep"  # HEP-specific content
    AUTO = "auto"


class IndexSelector:
    """Intelligent index selector based on query content and context."""
    
    def __init__(self):
        """Initialize the index selector with keyword patterns."""
        self._setup_keyword_patterns()
    
    def _setup_keyword_patterns(self):
        """Setup keyword patterns for index classification."""
        
        # Clinical/Scientific keywords and patterns
        self.clinical_patterns = [
            # Medical terms
            r'\b(?:diagnosis|symptom|treatment|medication|prescription|dosage|side effect|contraindication)\b',
            r'\b(?:patient|doctor|nurse|physician|clinician|healthcare|medical|clinical)\b',
            r'\b(?:disease|condition|syndrome|pathology|etiology|prognosis|epidemiology)\b',
            r'\b(?:anatomy|physiology|biochemistry|pharmacology|immunology|microbiology)\b',
            r'\b(?:cardiology|neurology|oncology|pediatrics|psychiatry|surgery|radiology)\b',
            r'\b(?:blood pressure|heart rate|temperature|pulse|respiratory rate|oxygen saturation)\b',
            r'\b(?:lab test|imaging|x-ray|mri|ct scan|ultrasound|biopsy)\b',
            r'\b(?:clinical trial|research study|evidence-based|guidelines|protocol)\b',
            r'\b(?:medical history|family history|social history|physical exam)\b',
            r'\b(?:vital signs|assessment|evaluation|differential diagnosis)\b',
            # Scientific terms
            r'\b(?:molecule|protein|gene|dna|rna|enzyme|receptor|pathway)\b',
            r'\b(?:cell|tissue|organ|system|homeostasis|metabolism)\b',
            r'\b(?:bacteria|virus|fungus|parasite|infection|inflammation)\b',
            r'\b(?:hormone|neurotransmitter|cytokine|antibody|antigen)\b',
            r'\b(?:mutation|genetic|inherited|congenital|acquired)\b',
            # Medical procedures
            r'\b(?:surgery|procedure|operation|intervention|catheter|stent)\b',
            r'\b(?:vaccination|immunization|screening|prevention)\b',
            r'\b(?:rehabilitation|therapy|counseling|support group)\b',
            # Medical specialties
            r'\b(?:internal medicine|family medicine|emergency medicine|intensive care)\b',
            r'\b(?:obstetrics|gynecology|dermatology|ophthalmology|orthopedics)\b',
            r'\b(?:anesthesiology|pathology|nuclear medicine|preventive medicine)\b',
        ]
        
        # Literary/Philosophical keywords and patterns
        self.literary_patterns = [
            # Philosophical terms
            r'\b(?:ethics|morality|values|principles|virtue|justice|rights|duties)\b',
            r'\b(?:philosophy|epistemology|ontology|metaphysics|logic|reasoning)\b',
            r'\b(?:existentialism|stoicism|utilitarianism|deontology|virtue ethics)\b',
            r'\b(?:consciousness|mind|soul|spirit|meaning|purpose|existence)\b',
            r'\b(?:freedom|autonomy|dignity|respect|compassion|empathy)\b',
            r'\b(?:truth|knowledge|belief|opinion|perspective|interpretation)\b',
            # Literary terms
            r'\b(?:narrative|story|plot|character|theme|symbol|metaphor|allegory)\b',
            r'\b(?:poetry|prose|drama|tragedy|comedy|satire|romance)\b',
            r'\b(?:author|writer|poet|novelist|playwright|critic)\b',
            r'\b(?:literature|fiction|non-fiction|memoir|biography|autobiography)\b',
            r'\b(?:classic|contemporary|modern|postmodern|romantic|realist)\b',
            # Humanities concepts
            r'\b(?:culture|civilization|society|community|tradition|custom)\b',
            r'\b(?:history|heritage|legacy|memory|identity|belonging)\b',
            r'\b(?:art|aesthetics|beauty|creativity|imagination|inspiration)\b',
            r'\b(?:language|communication|expression|rhetoric|discourse)\b',
            r'\b(?:religion|spirituality|faith|belief|worship|meditation)\b',
            # Medical humanities
            r'\b(?:medical humanities|narrative medicine|patient stories)\b',
            r'\b(?:healing|wellness|holistic|mind-body|spiritual health)\b',
            r'\b(?:end-of-life|palliative care|quality of life|suffering)\b',
            r'\b(?:medical ethics|bioethics|informed consent|patient autonomy)\b',
            r'\b(?:cultural competence|diversity|inclusion|health equity)\b',
            # Emotional and psychological
            r'\b(?:emotion|feeling|mood|psychology|mental health|wellbeing)\b',
            r'\b(?:hope|fear|anxiety|depression|joy|sadness|anger)\b',
            r'\b(?:resilience|coping|adaptation|growth|transformation)\b',
        ]
        
        # HEP-specific keywords and patterns
        self.hep_patterns = [
            # HEP institution
            r'\b(?:hep|haute ecole|psychothérapie|psychotherapy school)\b',
            r'\b(?:elearning|e-learning|online learning|digital learning)\b',
            r'\b(?:module|course|curriculum|syllabus|learning unit)\b',
            # Psychology and development
            r'\b(?:psychologie du développement|psychology development|developmental psychology)\b',
            r'\b(?:développement normal|normal development|child development)\b',
            r'\b(?:psychologie|psychology|psychotherapy|counseling)\b',
            r'\b(?:développement|development|growth|maturation)\b',
            # Educational terms
            r'\b(?:enseignement|education|teaching|learning|pedagogy)\b',
            r'\b(?:formation|training|instruction|academic|scholarly)\b',
            r'\b(?:université|university|college|institution|school)\b',
        ]
        
        # Compile patterns for efficiency
        self.clinical_regex = re.compile('|'.join(self.clinical_patterns), re.IGNORECASE)
        self.literary_regex = re.compile('|'.join(self.literary_patterns), re.IGNORECASE)
        self.hep_regex = re.compile('|'.join(self.hep_patterns), re.IGNORECASE)
    
    def classify_query(self, query: str, context: Optional[Dict[str, Any]] = None) -> IndexType:
        """
        Classify a query to determine which index to use.
        
        Args:
            query: The search query text
            context: Optional context information (module type, etc.)
            
        Returns:
            IndexType indicating which index to use
        """
        try:
            # Check context first if available
            if context:
                index_type = self._classify_by_context(context)
                if index_type != IndexType.AUTO:
                    logger.info("Index selected by context", index_type=index_type.value, context=context)
                    return index_type
            
            # Analyze query content
            clinical_score = self._calculate_clinical_score(query)
            literary_score = self._calculate_literary_score(query)
            hep_score = self._calculate_hep_score(query)
            
            # Determine index based on scores
            # HEP has highest priority if detected
            if hep_score > 0.1:  # Threshold for HEP detection
                logger.info("Index selected by content analysis", 
                          selected="hep", hep_score=hep_score, clinical_score=clinical_score, literary_score=literary_score)
                return IndexType.HEP
            elif clinical_score > literary_score and clinical_score > 0:
                logger.info("Index selected by content analysis", 
                          selected="clinical", clinical_score=clinical_score, literary_score=literary_score, hep_score=hep_score)
                return IndexType.CLINICAL
            elif literary_score > clinical_score and literary_score > 0:
                logger.info("Index selected by content analysis", 
                          selected="literary", clinical_score=clinical_score, literary_score=literary_score, hep_score=hep_score)
                return IndexType.LITERARY
            else:
                # Default to clinical for medical education platform
                logger.info("Index selected by default", selected="clinical", clinical_score=clinical_score, literary_score=literary_score, hep_score=hep_score)
                return IndexType.CLINICAL
                
        except Exception as e:
            logger.error("Error classifying query", error=str(e), query=query)
            return IndexType.CLINICAL  # Safe default
    
    def _classify_by_context(self, context: Dict[str, Any]) -> IndexType:
        """Classify based on context information."""
        
        # Check module type or category
        module_title = context.get('module_title', '').lower()
        module_description = context.get('module_description', '').lower()
        module_category = context.get('module_category', '').lower()
        
        # Literary/Philosophical indicators
        literary_indicators = [
            'ethics', 'philosophy', 'humanities', 'literature', 'narrative',
            'cultural', 'spiritual', 'emotional', 'psychology', 'wellbeing',
            'end-of-life', 'palliative', 'quality of life', 'patient stories'
        ]
        
        # Check if any literary indicators are present
        for indicator in literary_indicators:
            if (indicator in module_title or 
                indicator in module_description or 
                indicator in module_category):
                return IndexType.LITERARY
        
        # Check for HEP-specific modules
        hep_indicators = [
            'hep', 'haute ecole', 'psychothérapie', 'psychotherapy school',
            'elearning', 'e-learning', 'psychologie du développement',
            'développement normal', 'psychology development'
        ]
        
        for indicator in hep_indicators:
            if (indicator in module_title or 
                indicator in module_description or 
                indicator in module_category):
                return IndexType.HEP
        
        # Check for specific medical humanities modules
        humanities_modules = [
            'medical humanities', 'narrative medicine', 'medical ethics',
            'cultural competence', 'patient communication', 'bedside manner'
        ]
        
        for module in humanities_modules:
            if module in module_title or module in module_description:
                return IndexType.LITERARY
        
        # Default to clinical for medical education
        return IndexType.CLINICAL
    
    def _calculate_clinical_score(self, query: str) -> float:
        """Calculate how clinical/scientific the query is."""
        matches = self.clinical_regex.findall(query)
        return len(matches) / max(len(query.split()), 1)  # Normalize by word count
    
    def _calculate_literary_score(self, query: str) -> float:
        """Calculate how literary/philosophical the query is."""
        matches = self.literary_regex.findall(query)
        return len(matches) / max(len(query.split()), 1)  # Normalize by word count
    
    def _calculate_hep_score(self, query: str) -> float:
        """Calculate how HEP-specific the query is."""
        matches = self.hep_regex.findall(query)
        return len(matches) / max(len(query.split()), 1)  # Normalize by word count
    
    def get_index_name(self, index_type: IndexType, config) -> str:
        """
        Get the appropriate index name based on type and configuration.
        
        Args:
            index_type: The type of index to use
            config: Configuration object
            
        Returns:
            Index name string
        """
        if not config.enable_multi_index:
            return config.pinecone_index_name
        
        if index_type == IndexType.HEP:
            return "hep-learning-modules"  # Direct mapping to HEP index
        elif index_type == IndexType.CLINICAL:
            return config.clinical_index_name
        elif index_type == IndexType.LITERARY:
            return config.literary_index_name
        else:
            # Auto mode - use default
            if config.default_index == "literary":
                return config.literary_index_name
            else:
                return config.clinical_index_name


# Global index selector instance
_index_selector = None


def get_index_selector() -> IndexSelector:
    """Get or create the global index selector instance."""
    global _index_selector
    if _index_selector is None:
        _index_selector = IndexSelector()
    return _index_selector 
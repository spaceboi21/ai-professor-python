# Multi-Index API Documentation for AI Professor Platform

## Overview

This document provides detailed information about how the multi-index functionality is implemented across different APIs in the AI Professor platform. The system intelligently routes queries between two Pinecone indexes based on content type and context.

## Index Configuration

### Available Indexes

1. **`clinical-scientific-corpus`**
   - **Content Type**: Medical and scientific content
   - **Use Cases**: Diagnosis, treatment, procedures, clinical guidelines
   - **Keywords**: Medical terminology, clinical procedures, scientific research

2. **`literary-philosophical-corpus`**
   - **Content Type**: Humanities and philosophical content
   - **Use Cases**: Medical ethics, narrative medicine, cultural competence
   - **Keywords**: Ethics, philosophy, humanities, patient stories

### Environment Variables

```bash
# Enable multi-index functionality
ENABLE_MULTI_INDEX=true

# Index names
CLINICAL_INDEX_NAME=clinical-scientific-corpus
LITERARY_INDEX_NAME=literary-philosophical-corpus

# Default index for ambiguous queries
DEFAULT_INDEX=clinical
```

## API Endpoints and Index Usage

### 1. Patient Agent APIs

#### `/api/v1/chat/patient/start`
- **Index Used**: `clinical-scientific-corpus`
- **Why**: Patient scenarios are medical in nature
- **Context**: Module title and description determine medical specialty
- **Flow**: 
  1. Receives module title/description
  2. Creates context for index selection
  3. Validates scenario against clinical knowledge base
  4. Returns patient scenario

#### `/api/v1/chat/patient/chat`
- **Index Used**: `clinical-scientific-corpus`
- **Why**: Patient conversations are medical scenarios
- **Context**: Patient context and conversation history
- **Flow**:
  1. Processes student questions
  2. Validates against clinical knowledge
  3. Generates patient responses
  4. Maintains medical accuracy

#### `/api/v1/chat/patient/generate-scenario`
- **Index Used**: `clinical-scientific-corpus`
- **Why**: Scenario generation is based on medical modules
- **Context**: Module title and description
- **Flow**:
  1. Analyzes module content
  2. Searches clinical knowledge base
  3. Generates realistic medical scenarios

### 2. Supervisor Agent APIs

#### `/api/v1/chat/supervisor/analyze`
- **Index Used**: **BOTH** (context-dependent)
- **Why**: Analysis depends on conversation content
- **Context**: Conversation history and feedback content
- **Flow**:
  1. Analyzes conversation for clinical vs. humanities content
  2. Routes to appropriate index based on:
     - Clinical terms → `clinical-scientific-corpus`
     - Ethics/humanities terms → `literary-philosophical-corpus`
  3. Generates feedback using relevant knowledge base

**Index Selection Logic for Supervisor**:
```python
# Clinical conversation indicators
clinical_terms = ["diagnosis", "symptoms", "treatment", "medication", "vital signs"]

# Literary conversation indicators  
literary_terms = ["ethics", "empathy", "communication", "cultural", "patient rights"]

# Route based on conversation content
if clinical_score > literary_score:
    index = "clinical-scientific-corpus"
else:
    index = "literary-philosophical-corpus"
```

### 3. Professor Agent APIs

#### `/api/v1/chat/professor/resources`
- **Index Used**: **BOTH** (context-dependent)
- **Why**: Learning resources depend on feedback content and module type
- **Context**: Supervisor feedback, keywords, module context
- **Flow**:
  1. Analyzes feedback for clinical vs. humanities content
  2. Examines module context for index hints
  3. Searches appropriate index for learning resources
  4. Returns personalized recommendations

**Index Selection Examples**:
```python
# Clinical feedback → Clinical index
feedback = "Missed diagnosis of diabetes symptoms"
keywords = ["diabetes", "diagnosis", "treatment"]
# Result: Uses clinical-scientific-corpus

# Humanities feedback → Literary index  
feedback = "Lacked empathy in end-of-life discussion"
keywords = ["empathy", "ethics", "communication"]
# Result: Uses literary-philosophical-corpus
```

#### `/api/v1/chat/professor/keywords`
- **Index Used**: **BOTH** (content-dependent)
- **Why**: Keywords depend on text content being analyzed
- **Context**: Text content for keyword extraction
- **Flow**:
  1. Analyzes text for medical vs. humanities content
  2. Routes to appropriate index for keyword extraction
  3. Returns relevant keywords

### 4. Knowledge Base Q&A APIs

#### `/api/v1/chat/qa/ask`
- **Index Used**: **BOTH** (query-dependent)
- **Why**: Questions can be clinical or humanities-based
- **Context**: Question content and module context
- **Flow**:
  1. Analyzes question content
  2. Examines module context for hints
  3. Routes to appropriate index
  4. Returns answer from relevant knowledge base

**Query Examples**:
```python
# Clinical questions → Clinical index
question = "What are the symptoms of myocardial infarction?"
# Result: Uses clinical-scientific-corpus

# Humanities questions → Literary index
question = "What are the ethical considerations in end-of-life care?"
# Result: Uses literary-philosophical-corpus
```

#### `/api/v1/chat/qa/validate-quiz`
- **Index Used**: **BOTH** (quiz content-dependent)
- **Why**: Quiz questions can be clinical or humanities-based
- **Context**: Quiz questions and module context
- **Flow**:
  1. Analyzes each quiz question
  2. Routes questions to appropriate indexes
  3. Validates answers against relevant knowledge base
  4. Returns comprehensive feedback

### 5. Workflow APIs

#### `/api/v1/chat/workflow/complete-session`
- **Index Used**: **BOTH** (session content-dependent)
- **Why**: Complete sessions involve multiple content types
- **Context**: Full conversation history and analysis
- **Flow**:
  1. Analyzes entire session for content distribution
  2. Routes different parts to appropriate indexes
  3. Combines results for comprehensive session completion
  4. Returns integrated analysis and recommendations

## Index Selection Algorithm

### 1. Context-Based Selection

```python
def select_index_by_context(context: Dict[str, Any]) -> str:
    module_title = context.get('module_title', '').lower()
    module_description = context.get('module_description', '').lower()
    
    # Literary indicators
    literary_indicators = [
        'ethics', 'philosophy', 'humanities', 'narrative',
        'cultural', 'spiritual', 'emotional', 'communication'
    ]
    
    # Check for literary content
    for indicator in literary_indicators:
        if indicator in module_title or indicator in module_description:
            return "literary-philosophical-corpus"
    
    # Default to clinical for medical education
    return "clinical-scientific-corpus"
```

### 2. Content-Based Selection

```python
def select_index_by_content(query: str) -> str:
    clinical_score = calculate_clinical_score(query)
    literary_score = calculate_literary_score(query)
    
    if clinical_score > literary_score and clinical_score > 0:
        return "clinical-scientific-corpus"
    elif literary_score > clinical_score and literary_score > 0:
        return "literary-philosophical-corpus"
    else:
        return "clinical-scientific-corpus"  # Default
```

### 3. Keyword Pattern Matching

**Clinical Keywords**:
- Medical terms: diagnosis, symptoms, treatment, medication
- Clinical procedures: surgery, lab tests, imaging
- Medical specialties: cardiology, neurology, oncology
- Scientific concepts: anatomy, physiology, biochemistry

**Literary Keywords**:
- Ethical concepts: ethics, morality, values, principles
- Philosophical terms: philosophy, epistemology, ontology
- Humanities topics: culture, society, tradition, history
- Medical humanities: narrative medicine, patient stories

## API Request/Response Examples

### Clinical Query Example

**Request**:
```bash
POST /api/v1/chat/qa/ask
```

```json
{
  "question": "What are the symptoms of diabetes mellitus?",
  "module_context": "Endocrinology"
}
```

**Index Selection**: `clinical-scientific-corpus`
**Reason**: Contains medical terms ("symptoms", "diabetes") and clinical context

**Response**:
```json
{
  "question": "What are the symptoms of diabetes mellitus?",
  "answer": "Common symptoms include increased thirst, frequent urination...",
  "sources_used": [...],
  "knowledge_available": true,
  "index_used": "clinical-scientific-corpus"
}
```

### Literary Query Example

**Request**:
```bash
POST /api/v1/chat/qa/ask
```

```json
{
  "question": "What are the ethical considerations in end-of-life care?",
  "module_context": "Medical Ethics"
}
```

**Index Selection**: `literary-philosophical-corpus`
**Reason**: Contains ethical terms and humanities context

**Response**:
```json
{
  "question": "What are the ethical considerations in end-of-life care?",
  "answer": "Key ethical considerations include patient autonomy...",
  "sources_used": [...],
  "knowledge_available": true,
  "index_used": "literary-philosophical-corpus"
}
```

## Logging and Monitoring

### Index Selection Logs

The system logs all index selections for monitoring:

```python
logger.info("Index selected for query", 
           selected_index=index_name, 
           index_type=index_type.value,
           query_length=len(query))
```

### Example Log Output

```
2024-01-15 10:30:00 [INFO] Index selected by context
    context={'module_title': 'Cardiology'} index_type=clinical

2024-01-15 10:30:01 [INFO] Index selected by content analysis
    clinical_score=0.75 literary_score=0.0 selected=clinical

2024-01-15 10:30:02 [INFO] Index selected for query
    selected_index=clinical-scientific-corpus index_type=clinical query_length=45
```

## Performance Considerations

### 1. Index Caching
- Connections to indexes are cached for performance
- Multiple queries to the same index reuse connections
- Reduces connection overhead

### 2. Parallel Processing
- Different indexes can be queried simultaneously
- No blocking between clinical and literary queries
- Improved response times for mixed-content requests

### 3. Fallback Strategy
- If an index is unavailable, system falls back to default
- Graceful degradation ensures service continuity
- Logs warnings for missing indexes

## Error Handling

### 1. Index Not Found
```python
if index_name not in available_indexes:
    logger.error("Pinecone index not found", 
                index_name=index_name, 
                available_indexes=available_indexes)
    # Fall back to default index
    return default_index
```

### 2. Query Routing Errors
```python
try:
    index_type = index_selector.classify_query(query, context)
    selected_index = index_selector.get_index_name(index_type, config)
except Exception as e:
    logger.error("Index selection failed", error=str(e))
    # Use default index
    return config.clinical_index_name
```

## Testing Multi-Index Functionality

### Run Test Script
```bash
python test_multi_index.py
```

### Test Different Query Types
```python
# Test clinical queries
clinical_queries = [
    "diabetes symptoms and treatment",
    "cardiology assessment procedures",
    "blood pressure management"
]

# Test literary queries
literary_queries = [
    "medical ethics and patient autonomy",
    "narrative medicine in patient care",
    "cultural competence in healthcare"
]
```

## Best Practices

### 1. Provide Context
Always include module context when possible:
```json
{
  "question": "How to diagnose diabetes?",
  "module_context": "Endocrinology"
}
```

### 2. Use Descriptive Module Names
- Clinical: "Cardiology", "Endocrinology", "Internal Medicine"
- Literary: "Medical Ethics", "Medical Humanities", "Cultural Medicine"

### 3. Monitor Logs
Check logs to verify index selection:
```bash
grep "Index selected" logs/app.log
```

### 4. Test Index Selection
Use the test script to verify routing:
```bash
python test_multi_index.py
```

## Migration Guide

### From Single Index to Multi-Index

1. **Set Environment Variables**:
   ```bash
   ENABLE_MULTI_INDEX=true
   CLINICAL_INDEX_NAME=clinical-scientific-corpus
   LITERARY_INDEX_NAME=literary-philosophical-corpus
   ```

2. **Update API Calls**:
   - Add context information where possible
   - Monitor index selection logs
   - Test with different query types

3. **Verify Functionality**:
   - Run test script
   - Check logs for index selection
   - Validate results from both indexes

## Troubleshooting

### Common Issues

1. **Wrong Index Selected**
   - Check query content for keywords
   - Verify context information
   - Review index selection logs

2. **Index Not Found**
   - Verify index names in environment variables
   - Check Pinecone account for available indexes
   - Ensure API keys are correct

3. **Performance Issues**
   - Monitor index connection caching
   - Check for parallel query execution
   - Review fallback behavior

### Debug Commands

```bash
# Check available indexes
python -c "from ai_professor.embeddings.pinecone_utils import get_pinecone_store; print(get_pinecone_store().get_available_indexes())"

# Test index selection
python test_multi_index.py

# Check configuration
python -c "from config import get_config; config = get_config(); print(f'Multi-index: {config.enable_multi_index}')"
```

This documentation provides a comprehensive guide to understanding and using the multi-index functionality across all APIs in the AI Professor platform. 
# Multi-Index Guide for AI Professor Platform

## Overview

The AI Professor platform now supports intelligent routing between two Pinecone indexes based on query content and context:

- **`clinical-scientific-corpus`**: Medical and scientific content
- **`literary-philosophical-corpus`**: Humanities and philosophical content

## Index Selection Logic

### Automatic Index Selection

The system automatically selects the appropriate index based on:

1. **Query Content Analysis**: Keywords and phrases in the search query
2. **Context Information**: Module title, description, and category
3. **Fallback Strategy**: Defaults to clinical index for medical education

### Clinical Index (`clinical-scientific-corpus`)

**Use for queries containing:**
- Medical terminology (diagnosis, symptoms, treatment, medication)
- Clinical procedures (surgery, lab tests, imaging)
- Medical specialties (cardiology, neurology, oncology)
- Scientific concepts (anatomy, physiology, biochemistry)
- Patient care (vital signs, assessment, evaluation)

**Examples:**
- "What are the symptoms of myocardial infarction?"
- "How to diagnose diabetes mellitus?"
- "Treatment protocol for hypertension"
- "Blood pressure management guidelines"
- "Cardiology assessment procedures"

### Literary Index (`literary-philosophical-corpus`)

**Use for queries containing:**
- Ethical concepts (ethics, morality, values, principles)
- Philosophical terms (philosophy, epistemology, ontology)
- Literary concepts (narrative, story, character, theme)
- Humanities topics (culture, society, tradition, history)
- Medical humanities (narrative medicine, patient stories)
- Emotional/psychological concepts (empathy, compassion, wellbeing)

**Examples:**
- "What are the ethical considerations in end-of-life care?"
- "How does narrative medicine improve patient care?"
- "Cultural competence in healthcare delivery"
- "Patient autonomy and informed consent"
- "Medical humanities and patient communication"

## Configuration

### Environment Variables

Set these environment variables to configure the multi-index functionality:

```bash
# Enable multi-index functionality
ENABLE_MULTI_INDEX=true

# Index names
CLINICAL_INDEX_NAME=clinical-scientific-corpus
LITERARY_INDEX_NAME=literary-philosophical-corpus

# Default index for ambiguous queries
DEFAULT_INDEX=clinical  # Options: clinical, literary, auto

# Fallback single index (for backward compatibility)
PINECONE_INDEX_NAME=ai-professor-vectors
```

### Configuration Options

| Variable | Default | Description |
|----------|---------|-------------|
| `ENABLE_MULTI_INDEX` | `true` | Enable/disable multi-index functionality |
| `CLINICAL_INDEX_NAME` | `clinical-scientific-corpus` | Name of clinical index |
| `LITERARY_INDEX_NAME` | `literary-philosophical-corpus` | Name of literary index |
| `DEFAULT_INDEX` | `clinical` | Default index for ambiguous queries |

## API Usage

### Context-Aware Queries

When making API calls, you can provide context information to help with index selection:

```python
# Example: Clinical query with context
context = {
    "module_title": "Cardiology",
    "module_description": "Heart disease management",
    "module_category": "medical_education"
}

# The system will automatically select the clinical index
response = await vector_store.similarity_search(
    query="diabetes symptoms and treatment",
    context=context
)
```

```python
# Example: Literary query with context
context = {
    "module_title": "Medical Ethics",
    "module_description": "End-of-life decision making",
    "module_category": "medical_education"
}

# The system will automatically select the literary index
response = await vector_store.similarity_search(
    query="ethical considerations in palliative care",
    context=context
)
```

### API Endpoints

The following endpoints now support context-aware index selection:

#### Professor Resources
```bash
POST /api/v1/chat/professor/resources
```

**Request Body:**
```json
{
  "feedback": {...},
  "keywords": ["diabetes", "treatment"],
  "module_context": "Endocrinology"
}
```

#### Knowledge Base Q&A
```bash
POST /api/v1/chat/qa/ask
```

**Request Body:**
```json
{
  "question": "What are the ethical considerations in end-of-life care?",
  "module_context": "Medical Ethics"
}
```

## Implementation Details

### Index Selector

The `IndexSelector` class in `ai_professor/embeddings/index_selector.py` handles:

1. **Keyword Pattern Matching**: Uses regex patterns to identify clinical vs literary content
2. **Context Analysis**: Examines module information for index hints
3. **Score Calculation**: Computes clinical and literary scores for queries
4. **Index Selection**: Chooses the most appropriate index based on scores

### Vector Store Updates

The `PineconeVectorStore` class in `ai_professor/embeddings/pinecone_utils.py` now:

1. **Supports Multiple Indexes**: Connects to different indexes as needed
2. **Index Caching**: Caches connections for performance
3. **Context-Aware Search**: Passes context information to index selector
4. **Result Enhancement**: Adds index information to search results

### Knowledge Validator

The `KnowledgeValidator` class now supports:

1. **Context-Aware Validation**: Uses context for index selection during validation
2. **Multi-Index Search**: Searches appropriate index based on query content
3. **Enhanced Logging**: Logs which index was used for each query

## Testing

### Run the Test Script

```bash
python test_multi_index.py
```

This will test:
- Index selection logic
- Pattern recognition
- Vector store functionality
- Configuration validation

### Expected Output

```
2024-01-15 10:30:00 [INFO] Testing clinical pattern recognition...
2024-01-15 10:30:00 [INFO] Query: patient diagnosis symptoms treatment
    clinical_score=0.25, literary_score=0.0, selected_index=clinical
2024-01-15 10:30:00 [INFO] Testing literary pattern recognition...
2024-01-15 10:30:00 [INFO] Query: ethics morality values principles virtue
    clinical_score=0.0, literary_score=0.33, selected_index=literary
```

## Best Practices

### 1. Provide Context

Always provide context information when possible:

```python
context = {
    "module_title": "Your Module Title",
    "module_description": "Module description",
    "module_category": "medical_education"
}
```

### 2. Use Descriptive Module Names

Module names that clearly indicate content type help with index selection:

- Clinical: "Cardiology", "Endocrinology", "Internal Medicine"
- Literary: "Medical Ethics", "Medical Humanities", "Cultural Medicine"

### 3. Monitor Logs

Check logs to see which index is being selected:

```bash
# Look for log entries like:
# "Index selected for query" selected_index=clinical-scientific-corpus
# "Index selected for query" selected_index=literary-philosophical-corpus
```

### 4. Test Index Selection

Use the test script to verify your queries are being routed correctly:

```bash
python test_multi_index.py
```

## Troubleshooting

### Common Issues

1. **Index Not Found**: Ensure both indexes exist in your Pinecone account
2. **Configuration Errors**: Check environment variables are set correctly
3. **Fallback Behavior**: Verify `DEFAULT_INDEX` is set appropriately

### Debug Mode

Enable debug logging to see detailed index selection:

```python
import structlog
structlog.configure(level="DEBUG")
```

### Manual Index Selection

If automatic selection isn't working, you can manually specify the index:

```python
# Force clinical index
context = {"force_index": "clinical"}

# Force literary index  
context = {"force_index": "literary"}
```

## Migration from Single Index

If you're migrating from a single index setup:

1. **Set Environment Variables**: Configure the new index names
2. **Enable Multi-Index**: Set `ENABLE_MULTI_INDEX=true`
3. **Test Gradually**: Start with a subset of queries
4. **Monitor Performance**: Check that queries are being routed correctly
5. **Fallback Support**: The system will fall back to single index mode if multi-index is disabled

## Performance Considerations

- **Index Caching**: Connections are cached for performance
- **Parallel Queries**: Multiple indexes can be queried simultaneously
- **Fallback Strategy**: System gracefully handles missing indexes
- **Logging Overhead**: Minimal logging impact on performance

## Security Notes

- **Index Access**: Ensure proper API keys for both indexes
- **Data Isolation**: Clinical and literary data remain separate
- **Audit Trail**: All index selections are logged for transparency 
# AI Professor Platform

A conversational AI platform for medical education using existing Pinecone knowledge base.

## Features

- **Patient Simulation**: AI agents simulate realistic medical patients
- **Supervisor Analysis**: Automated conversation analysis and feedback
- **Professor Resources**: Personalized learning resources and keyword extraction
- **Knowledge Base Q&A**: Question answering using existing medical knowledge
- **Scenario Generation**: Dynamic patient scenario creation based on module content
- **Multi-Index Support**: Intelligent routing between clinical and literary knowledge bases

## Multi-Index Functionality

The platform now supports intelligent routing between two Pinecone indexes:

- **`clinical-scientific-corpus`**: Medical and scientific content (diagnosis, treatment, procedures)
- **`literary-philosophical-corpus`**: Humanities and philosophical content (ethics, narrative medicine, cultural competence)

The system automatically selects the appropriate index based on query content and context. See [MULTI_INDEX_GUIDE.md](MULTI_INDEX_GUIDE.md) for detailed usage instructions.

### Environment Variables for Multi-Index

```bash
ENABLE_MULTI_INDEX=true
CLINICAL_INDEX_NAME=clinical-scientific-corpus
LITERARY_INDEX_NAME=literary-philosophical-corpus
DEFAULT_INDEX=clinical
```

## API Endpoints

### Patient Agent

#### Generate Patient Scenario
Generate realistic patient scenarios based on module title and description:

```bash
POST /api/v1/chat/patient/generate-scenario
```

**Request Body:**
```json
{
  "module_title": "Diabetes Management",
  "module_description": "Managing blood sugar control and lifestyle modifications for Type 2 diabetes"
}
```

**Response:**
```json
{
  "scenario": "You are a 55-year-old patient with Type 2 diabetes. You have been struggling with blood sugar control lately and your recent HbA1c was 9.2%. You are feeling more tired than usual and have increased thirst and urination.",
  "module_title": "Diabetes Management",
  "module_description": "Managing blood sugar control and lifestyle modifications for Type 2 diabetes"
}
```

#### Start Patient Conversation
Start a new conversation with a patient agent:

```bash
POST /api/v1/chat/patient/start
```

**Request Body:**
```json
{
  "module_title": "Hypertension Management",
  "module_description": "Managing high blood pressure through lifestyle and medication",
  "scenario": "You have been experiencing frequent headaches, especially in the morning, and occasional dizziness. You are unsure about how to manage your salt intake and often eat processed foods due to a busy work schedule.",
  "patient_context": {
    "age": 45,
    "chief_complaint": "headaches and dizziness"
  }
}
```

#### Chat with Patient
Send messages to the patient agent:

```bash
POST /api/v1/chat/patient/chat
```

### Supervisor Agent

#### Analyze Conversation
Analyze a student-patient conversation:

```bash
POST /api/v1/chat/supervisor/analyze
```

### Professor Agent

#### Get Learning Resources
Get personalized learning resources:

```bash
POST /api/v1/chat/professor/resources
```

#### Extract Keywords
Extract learning keywords from text:

```bash
POST /api/v1/chat/professor/keywords
```

### Knowledge Base Q&A

#### Ask Questions
Ask questions using the knowledge base:

```bash
POST /api/v1/chat/qa/ask
```

### Complete Learning Session

#### End-to-End Workflow
Complete a full learning session with analysis and resources:

```bash
POST /api/v1/chat/workflow/complete-session
```

## Installation

1. Clone the repository
2. Install dependencies: `pip install -r requirements.txt`
3. Set up environment variables (see `config.py`)
4. Run the server: `python server.py`

## Configuration

See `config.py` for configuration options and environment variables.

## Documentation

- API Documentation: `/docs` (Swagger UI)
- Alternative Docs: `/redoc` (ReDoc)
- Health Check: `/health` 
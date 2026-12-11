# 🚀 AI Professor Platform - Production Deployment Guide

Quick deployment guide for the AI Professor medical education platform with read-only Pinecone knowledge base integration.

## Prerequisites

- **Python 3.8+**
- **Existing Pinecone Database** with medical content
- **OpenAI API Key** (for AI responses)
- **4GB+ RAM** recommended

---

## 1. Installation

```bash
# Clone repository
git clone <repository>
cd ai-professor-python

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your actual configuration values
```

### 2. Required Configuration

**Configure your `.env` file using the template:**
```bash
# Validate your configuration
python validate_config.py

# The validation script will check all required variables:
# - PINECONE_API_KEY (required)
# - PINECONE_INDEX_NAME (required)  
# - OPENAI_API_KEY (required for production)
# - SECRET_KEY (must be secure for production)
```

**For complete environment variable documentation, see `.env.example`**

### 3. Upload Medical Content
```bash
# Upload PDFs to your knowledge base
python -m ai_professor.ingestion.main
```

### 4. Deploy
```bash
# Validate configuration
python production_config.py

# Start production server
python start_production_server.py
```

🌐 **Server**: http://0.0.0.0:8000  
📚 **API Docs**: http://0.0.0.0:8000/docs

---

## 🔒 Knowledge Base Security

### Dynamic Validation System
- **Real-time validation**: Every query validated against your Pinecone database
- **No external knowledge**: AI restricted to ONLY your uploaded documents
- **Bulletproof protection**: Cannot be bypassed with clever prompts
- **Universal coverage**: Works for ANY topic you can imagine

### How It Works
1. Student asks question about "cardiology" → System searches Pinecone
2. If similarity score ≥ 0.7 → Uses your medical documents
3. If similarity score < 0.7 → Returns "Topic not in knowledge base"
4. Zero external AI knowledge used

---

## 📊 Architecture Overview

```
Student Question
       ↓
Knowledge Validator (Real-time Pinecone Search)
       ↓
Similarity Score ≥ 0.7? → YES → Use Your Documents → AI Response
       ↓
       NO → "Topic not in knowledge base"
```

---

## 🛠️ Production Configuration

### Server Settings
```bash
# Production optimized
ENVIRONMENT=production
API_HOST=0.0.0.0
API_PORT=8000
MAX_CONCURRENT_REQUESTS=10
REQUEST_TIMEOUT=30
```

### Security Settings  
```bash
SECRET_KEY=change-me-to-secure-random-string
ALGORITHM=HS256
```

### Performance Settings
```bash
VECTOR_SEARCH_TOP_K=20
KNOWLEDGE_BASE_MIN_SIMILARITY=0.7
KNOWLEDGE_BASE_MIN_DOCS=1
```

---

## 🧪 Testing Knowledge Restriction

```bash
# Test with medical topic (should work)
curl -X POST 'http://localhost:8000/api/v1/chat/qa/ask' \
  -H 'Content-Type: application/json' \
  -d '{"question": "What are symptoms of pneumonia?"}'

# Test with non-medical topic (should reject)
curl -X POST 'http://localhost:8000/api/v1/chat/qa/ask' \
  -H 'Content-Type: application/json' \
  -d '{"question": "How to cook pasta?"}'
```

**Expected Response for Non-Medical:**
```json
{
  "answer": "This topic is not part of the current knowledge base. I am not trained on this module.",
  "knowledge_available": false
}
```

---

## 📋 Production Checklist

- [ ] ✅ Pinecone API key configured
- [ ] ✅ Secret key changed from default  
- [ ] ✅ Medical documents uploaded
- [ ] ✅ Knowledge restriction tested
- [ ] ✅ Server accessible on network
- [ ] ✅ API documentation working
- [ ] ✅ Log files configured
- [ ] ✅ Backup strategy in place

---

## 🚨 Troubleshooting

### "Knowledge base not sufficient"
```bash
# Check Pinecone index
python -c "
from ai_professor.embeddings.pinecone_utils import get_pinecone_store
store = get_pinecone_store()
print(f'Documents in index: {store.index.describe_index_stats()}')
"

# Lower similarity threshold temporarily
KNOWLEDGE_BASE_MIN_SIMILARITY=0.3
```

### Server won't start
```bash
# Validate configuration
python production_config.py

# Check ports
sudo netstat -tulpn | grep :8000
```

### Import errors
```bash
# Install missing dependencies
pip install -r requirements-production.txt

# Check Python path
export PYTHONPATH=$PYTHONPATH:$(pwd)
```

---

## 🔧 Scaling for Production

### Multi-Worker Setup
```
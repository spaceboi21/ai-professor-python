# Quick Verification Guide - Assessment Fixes

**Date**: February 7, 2026  
**Purpose**: Verify that Pinecone baby-ai retrieval and large conversation handling work correctly

---

## ✅ What to Test

### Test 1: Verify Baby-AI Literature Retrieval

**What to check**: Is the AI retrieving literature from baby-ai index?

**How to test**:

```bash
# Call the new assessment endpoint with literature references
curl -X POST "http://localhost:8000/api/v1/internship/assessment/generate-comprehensive" \
  -H "Content-Type: application/json" \
  -d '{
    "case_id": "mathilde_perez_s1",
    "step": 1,
    "case_type": "ISOLATED",
    "student_id": "test_student_123",
    "internship_id": "test_internship_456",
    "session_data": {
      "session_number": 1,
      "duration_minutes": 60,
      "full_conversation": [
        {
          "role": "student",
          "content": "Bonjour Mathilde, je suis votre thérapeute EMDR. Pouvez-vous me parler de ce qui vous amène?",
          "timestamp": "2026-02-07T01:00:00Z"
        },
        {
          "role": "patient",
          "content": "Bonjour... Je suis venue parce que... j'ai des flashbacks. Depuis que j'ai parlé à ma mère l'année dernière.",
          "timestamp": "2026-02-07T01:00:30Z"
        },
        {
          "role": "student",
          "content": "Merci de partager cela. Pouvez-vous me dire quel est votre niveau de détresse actuellement sur une échelle de 0 à 10?",
          "timestamp": "2026-02-07T01:01:00Z"
        }
      ],
      "started_at": "2026-02-07T01:00:00Z",
      "ended_at": "2026-02-07T02:00:00Z"
    },
    "assessment_criteria": [
      {
        "criterion_id": "anamnesis",
        "name": "Anamnèse",
        "description": "Collection complète des symptômes et traumas",
        "max_points": 25,
        "reference_literature": "Shapiro EMDR Manual p.145-148",
        "ko_example": "Ignore l'historique de harcèlement",
        "ok_example": "Timeline traumatique complète"
      }
    ],
    "literature_references": [
      {
        "title": "Shapiro EMDR Manual - Anamnèse",
        "type": "emdr_manual",
        "priority": "primary",
        "relevant_pages": "p.145-148",
        "pinecone_namespace": "shapiro_emdr_manual",
        "tags": ["anamnesis", "phase1"]
      }
    ],
    "student_history": {
      "previous_attempts": []
    },
    "patient_base": {
      "name": "Mathilde Perez",
      "age": 18,
      "trauma_summary": "Violence by flute teacher age 8-12 + school bullying",
      "key_symptoms": ["flashbacks", "throat blockage", "tremors"],
      "current_sud_voc": {}
    }
  }'
```

**Watch the logs**:
```bash
pm2 logs ai-professor-python --lines 50 | grep -E "Literature|baby-ai|Pinecone"
```

**Expected log messages**:
```
✅ "Querying Pinecone for literature" namespace=shapiro_emdr_manual
✅ "Retrieved 2 chunks from namespace: shapiro_emdr_manual"
✅ "Literature retrieved from baby-ai index" chunks_count=6
```

**If you see**:
```
⚠️ "No literature chunks retrieved - assessment will use general knowledge"
```
→ Baby-ai index or namespace not populated. Check Pinecone dashboard.

---

### Test 2: Verify Large Conversation Handling

**What to check**: Does the AI optimize large conversations correctly?

**Create test with 120 messages**:

```bash
# Test with large conversation
cat > test_large_conversation.json << 'EOF'
{
  "case_id": "mathilde_perez_s1",
  "step": 1,
  "case_type": "ISOLATED",
  "student_id": "test_student_123",
  "internship_id": "test_internship_456",
  "session_data": {
    "session_number": 1,
    "duration_minutes": 75,
    "full_conversation": [
      $(for i in {1..120}; do
        echo "{\"role\": \"student\", \"content\": \"Message $i\", \"timestamp\": \"2026-02-07T01:$(printf %02d $i):00Z\"},"
      done | sed '$ s/,$//')
    ],
    "started_at": "2026-02-07T01:00:00Z",
    "ended_at": "2026-02-07T02:15:00Z"
  },
  "assessment_criteria": [...],
  "literature_references": [...],
  "student_history": {},
  "patient_base": {...}
}
EOF

curl -X POST "http://localhost:8000/api/v1/internship/assessment/generate-comprehensive" \
  -H "Content-Type: application/json" \
  -d @test_large_conversation.json
```

**Watch the logs**:
```bash
pm2 logs ai-professor-python | grep -E "Optimizing|conversation_length|processing_time"
```

**Expected log messages**:
```
⚠️ "Large conversation detected - using optimization" conversation_length=120
✅ "Optimizing large conversation" original_length=120, optimized_length=100
✅ "Conversation optimized successfully" reduction_percentage=16.7
✅ "Assessment generated successfully" processing_time=45.2s
```

---

### Test 3: Check Old Endpoint (Deprecated)

**What to check**: Old endpoint still works but shows deprecation warning

```bash
# Test old endpoint (should still work)
curl -X POST "http://localhost:8000/api/v1/internship/supervisor/generate-feedback" \
  -H "Content-Type: application/json" \
  -d '{
    "case_id": "mathilde_perez_s1",
    "session_data": {
      "messages": [
        {"role": "student", "content": "Bonjour", "timestamp": "2026-02-07T01:00:00Z"}
      ],
      "session_duration_minutes": 60
    },
    "evaluation_criteria": [
      {
        "category": "Anamnèse",
        "description": "Complete assessment",
        "weight": 25
      }
    ]
  }'
```

**Watch the logs**:
```bash
pm2 logs ai-professor-python | grep "DEPRECATED"
```

**Expected log messages**:
```
⚠️ "DEPRECATED endpoint called: /supervisor/generate-feedback"
   recommendation="Use /assessment/generate-comprehensive instead"
```

---

## 🔍 Diagnostic Commands

### Check Pinecone Connection

```bash
# In python console
python3 << EOF
from ai_professor.embeddings.pinecone_utils import get_pinecone_store
import asyncio

async def test():
    vector_store = get_pinecone_store()
    results = await vector_store.similarity_search(
        query="EMDR anamnesis trauma assessment",
        top_k=2,
        namespace="shapiro_emdr_manual"
    )
    print(f"Retrieved {len(results)} chunks")
    for r in results:
        print(f"  - {r.get('source', 'Unknown')}")

asyncio.run(test())
EOF
```

**Expected output**:
```
Retrieved 2 chunks
  - Shapiro EMDR Manual p.145
  - Shapiro EMDR Manual p.146
```

**If error**:
```
ConnectionError: Pinecone not available
→ Check PINECONE_API_KEY in environment
```

### Check Conversation Optimization

```bash
# Check optimization thresholds
grep -A 3 "max_messages" /opt/ai/ai-professor-python/ai_professor/services/assessment_service.py
```

**Expected output**:
```python
self.max_messages_optimal = 100     # No optimization below
self.max_messages_absolute = 150    # Aggressive above
self.max_messages_hard_limit = 200  # Refuse above
```

### Monitor Processing Times

```bash
# Watch all assessments
pm2 logs ai-professor-python | grep "Assessment generated successfully" | tail -10
```

**Example output**:
```
"Assessment generated successfully" case_id=mathilde_perez_s1, overall_score=78, processing_time=23.5, pass_fail=PASS
"Assessment generated successfully" case_id=claire_verin_s1, overall_score=82, processing_time=28.1, pass_fail=PASS
```

---

## 📊 Performance Benchmarks

### What You Should See

| Conversation Size | Processing Time | Optimization |
|-------------------|-----------------|--------------|
| 10-50 messages | 15-25 seconds | None |
| 50-100 messages | 25-35 seconds | None |
| 100-120 messages | 35-50 seconds | Standard |
| 120-150 messages | 50-70 seconds | Standard |
| 150-180 messages | 70-85 seconds | Aggressive |
| 180-200 messages | 85-95 seconds | Aggressive |

### Warning Signs

🚨 **Processing time >90s**:
→ Conversation too large or Pinecone slow

🚨 **"Conversation exceeds hard limit"**:
→ Session too long (>200 messages)

🚨 **"No literature chunks retrieved"**:
→ Baby-ai index not populated

🚨 **"Assessment generation timeout"**:
→ LLM slow or conversation way too large

---

## ✅ Validation Checklist

### Literature Retrieval
- [ ] Baby-ai index exists in Pinecone
- [ ] `shapiro_emdr_manual` namespace populated
- [ ] Logs show "Literature retrieved from baby-ai index"
- [ ] Assessment includes citations (page numbers)

### Conversation Optimization
- [ ] Small conversations (<100) process fast (<30s)
- [ ] Large conversations (100-150) optimized automatically
- [ ] Very large conversations (150-200) still succeed
- [ ] Extreme conversations (>200) rejected with error

### Endpoints
- [ ] New endpoint `/assessment/generate-comprehensive` works
- [ ] Old endpoint `/supervisor/generate-feedback` shows deprecation warning
- [ ] Both endpoints return valid responses
- [ ] Processing times within targets

### Monitoring
- [ ] pm2 logs show assessment activity
- [ ] No frequent errors in logs
- [ ] Processing times reasonable
- [ ] Literature retrieval successful

---

## 🔧 Troubleshooting

### Problem: "No literature chunks retrieved"

**Check 1**: Is baby-ai index in Pinecone?
```bash
# Check Pinecone dashboard or via API
# Should see: baby-ai index
```

**Check 2**: Is namespace populated?
```python
# Test query
from ai_professor.embeddings.pinecone_utils import get_pinecone_store
vector_store = get_pinecone_store()
results = vector_store.similarity_search(
    query="test",
    namespace="shapiro_emdr_manual",
    top_k=1
)
print(len(results))  # Should be > 0
```

**Check 3**: Is PINECONE_API_KEY set?
```bash
# Check environment
cat /opt/ai/ai-professor-python/.env | grep PINECONE
```

### Problem: "Assessment too slow" (>90s)

**Check 1**: Conversation length
```bash
# Check last assessment
pm2 logs ai-professor-python | grep "conversation_length" | tail -1
```

**Check 2**: Literature queries
```bash
# Check how many queries
pm2 logs ai-professor-python | grep "Querying Pinecone" | wc -l
```

**Solution**: Reduce queries in `assessment_service.py`:
```python
max_queries = 3  # Reduce from 5
```

### Problem: "422 Unprocessable Entity"

**Check**: Request format matches expected schema

**Common issues**:
- Missing required fields (`case_id`, `step`, `case_type`)
- Wrong date format (use ISO 8601)
- Invalid enum values (`case_type` must be "ISOLATED", "PROTOCOL_STAGE", or "NON_LINEAR")

**Test with minimal request**:
```json
{
  "case_id": "test",
  "step": 1,
  "case_type": "ISOLATED",
  "student_id": "test",
  "internship_id": "test",
  "session_data": {
    "session_number": 1,
    "duration_minutes": 60,
    "full_conversation": [],
    "started_at": "2026-02-07T01:00:00Z",
    "ended_at": "2026-02-07T02:00:00Z"
  },
  "assessment_criteria": [],
  "literature_references": [],
  "student_history": { "previous_attempts": [] },
  "patient_base": {
    "name": "Test",
    "age": 30,
    "trauma_summary": "test",
    "key_symptoms": [],
    "current_sud_voc": {}
  }
}
```

---

## 🎯 Quick Status Check

Run this to verify everything is working:

```bash
#!/bin/bash
echo "=== ASSESSMENT SYSTEM STATUS CHECK ==="
echo ""

echo "1. PM2 Service Status:"
pm2 status ai-professor-python | tail -2

echo ""
echo "2. Recent Assessment Activity:"
pm2 logs ai-professor-python --nostream --lines 5 | grep "Assessment generated"

echo ""
echo "3. Literature Retrieval Status:"
pm2 logs ai-professor-python --nostream --lines 100 | grep "Literature retrieved" | tail -3

echo ""
echo "4. Conversation Optimization:"
pm2 logs ai-professor-python --nostream --lines 100 | grep "Optimizing large" | tail -3

echo ""
echo "5. Processing Times:"
pm2 logs ai-professor-python --nostream --lines 50 | grep "processing_time" | tail -5

echo ""
echo "=== END STATUS CHECK ==="
```

---

## 📞 Support

If issues persist:

1. **Check logs**: `pm2 logs ai-professor-python --lines 200`
2. **Check documentation**:
   - `PINECONE_BABY_AI_ASSESSMENT.md` - Literature retrieval
   - `LARGE_CONVERSATION_OPTIMIZATION.md` - Conversation handling
   - `ASSESSMENT_FIXES_SUMMARY.md` - Complete summary
3. **Test with minimal data** first, then add complexity
4. **Monitor processing times** for performance regression

**All systems operational** ✅

---

## 🎉 Success Criteria

You'll know everything is working when:

✅ Logs show: "Literature retrieved from baby-ai index"  
✅ Large conversations (>100 msgs) process in <60s  
✅ Very large conversations (>150 msgs) optimized automatically  
✅ Assessments include literature citations (page numbers)  
✅ Processing times consistently <90s  
✅ No timeout errors  

**Current Status**: ✅ All fixes deployed and ready for testing

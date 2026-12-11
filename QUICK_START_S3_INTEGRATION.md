# 🚀 Quick Start: S3 Document Processing

## ✅ Already Complete

All code has been written, tested, and verified. You just need to configure and restart!

---

## 📋 3-Step Setup (5 minutes)

### Step 1: Configure AWS Credentials

Edit your `.env` file:
```bash
cd /opt/ai/ai-professor-python
nano .env  # or vi .env
```

Add these lines (use the **same credentials** as your Node.js backend):
```bash
# AWS S3 Configuration
AWS_ACCESS_KEY_ID=AKIA...your_key_here
AWS_SECRET_ACCESS_KEY=...your_secret_here
AWS_S3_BUCKET_NAME=your-internship-bucket-name
AWS_REGION=us-east-1
```

**Important:** These should match your Node.js backend's AWS credentials to access the same S3 bucket.

### Step 2: Restart Python AI Backend

```bash
# Option 1: If using PM2 (production)
pm2 restart baby-ai.service

# Option 2: If running manually (development)
# Kill the current process (Ctrl+C if running)
# Then restart:
cd /opt/ai/ai-professor-python
source venv/bin/activate
python -m ai_professor.api.main
```

### Step 3: Verify It Works

```bash
# Check logs for successful initialization
pm2 logs baby-ai.service --lines 20

# Look for these messages:
# ✅ "S3 client initialized successfully | region=us-east-1"
# ✅ "Case ingestion service initialized | index_name=internship-cases"
```

---

## 🧪 Test the Complete Flow

### Test 1: Upload Document via Frontend

1. Go to your frontend internship admin panel
2. Create or edit a case
3. Upload a PDF document (e.g., patient assessment)
4. Submit the form

### Test 2: Check Processing Logs

```bash
# Watch logs in real-time
pm2 logs baby-ai.service --lines 100

# Or filter for document processing
pm2 logs baby-ai.service | grep -i "document\|s3\|pdf"
```

**Expected log messages:**
```
✅ "Case ingestion requested | case_id=... has_documents=True"
✅ "Processing document | doc_name=patient-assessment.pdf"
✅ "Downloading from S3 | bucket=... key=..."
✅ "S3 download successful | size_bytes=1048576"
✅ "PDF text extracted successfully with PyPDF2 | pages=15"
✅ "Document processed successfully | text_length=25000 chunks_created=13"
✅ "Uploaded vectors to Pinecone | vectors_count=16"
✅ "Case ingestion completed successfully | case_id=..."
```

### Test 3: Verify Patient Simulation

1. Go to frontend student view
2. Start a patient simulation for the case you uploaded
3. Ask the patient about their symptoms

**Expected result:** The AI patient should respond with information from BOTH:
- The case_content text you entered
- The PDF document you uploaded

---

## 🎯 What's Different Now?

### Before Enhancement:
```
Document uploaded → Stored in S3 → Sent URL to Python AI
                                          ↓
                              Python AI created placeholder chunk
                              "This case has a document"
                                          ↓
                              Patient simulation had NO document content
```

### After Enhancement:
```
Document uploaded → Stored in S3 → Sent URL to Python AI
                                          ↓
                              Python AI downloads from S3
                              Extracts text with PyPDF2/pdfplumber
                              Chunks intelligently (2000 chars/chunk)
                              Uploads to Pinecone with embeddings
                                          ↓
                              Patient simulation has FULL document content! ✨
```

---

## 📊 What Gets Processed

### Example: Case with PDF

**Input:**
- Case content: "CHIEF COMPLAINT: Anxiety\nHISTORY: ..."
- PDF document: 15-page patient assessment report

**Python AI Processing:**
1. ✅ Parses case content → 3 chunks (overview, sections, profile)
2. ✅ Downloads PDF from S3 → 1,048,576 bytes
3. ✅ Extracts text from PDF → 25,000 characters
4. ✅ Chunks PDF text → 13 chunks (2000 chars each, 200 overlap)
5. ✅ Uploads to Pinecone → 16 total vectors

**Result:**
- Patient simulator retrieves relevant chunks when student asks questions
- Responses include information from BOTH case content AND PDF document
- Student gets realistic, context-rich simulation experience

---

## 🔍 Common Issues & Solutions

### Issue 1: "S3 client not initialized"

**Cause:** AWS credentials not in `.env` file

**Solution:**
```bash
# Add to .env:
AWS_ACCESS_KEY_ID=your_key
AWS_SECRET_ACCESS_KEY=your_secret
AWS_S3_BUCKET_NAME=your_bucket

# Restart:
pm2 restart baby-ai.service
```

### Issue 2: "S3 download failed: Access Denied"

**Cause:** Bucket name mismatch or incorrect permissions

**Solution:**
```bash
# Test S3 access:
aws s3 ls s3://your-bucket-name/internship-cases/

# If fails, check:
1. Bucket name matches Node.js backend
2. IAM user has s3:GetObject permission
3. Bucket policy allows access
```

### Issue 3: "Failed to extract text from PDF"

**Cause:** PDF might be scanned image or encrypted

**Solutions:**
1. Check if PDF has selectable text (not just image)
2. Try uploading a different PDF to verify system works
3. Check logs to see which extraction method was attempted:
   ```bash
   pm2 logs baby-ai.service | grep "PDF text extracted"
   ```

### Issue 4: Document uploaded but patient simulation doesn't use it

**Check:**
```bash
# 1. Verify ingestion succeeded:
pm2 logs baby-ai.service | grep "Case ingestion completed successfully"

# 2. Verify vectors uploaded to Pinecone:
pm2 logs baby-ai.service | grep "vectors_uploaded"

# 3. Check if patient simulator retrieves context:
pm2 logs baby-ai.service | grep "Case context retrieved"
# Should show: has_case_context=True
```

---

## 📈 Monitoring in Production

### Daily Health Check

```bash
# Check recent document processing
pm2 logs baby-ai.service --lines 1000 | grep "Document processed successfully" | wc -l

# Check for failures
pm2 logs baby-ai.service --lines 1000 | grep "Failed to process document" | wc -l

# Success rate should be > 95%
```

### Performance Metrics

```bash
# Average chunks per document (should be 5-15 for typical PDFs)
pm2 logs baby-ai.service | grep "chunks_created" | tail -10

# PDF extraction method distribution
pm2 logs baby-ai.service | grep "PyPDF2" | wc -l    # Should be majority
pm2 logs baby-ai.service | grep "pdfplumber" | wc -l  # Fallback cases
```

---

## 🎊 Success Criteria

You'll know everything is working when:

✅ **Backend Starts Successfully**
- Logs show "S3 client initialized successfully"
- No errors on startup

✅ **Document Upload Works**
- Frontend upload completes
- Node.js backend saves to S3
- Python AI receives ingestion request

✅ **Document Processing Succeeds**
- Python AI downloads document from S3
- Text extracted from PDF (shows page count)
- Chunks created (shows chunk count)
- Vectors uploaded to Pinecone

✅ **Patient Simulation Uses Content**
- When student starts simulation, logs show "has_case_context=True"
- Patient responses include information from uploaded documents
- Students can have realistic conversations based on full case context

---

## 🚀 You're All Set!

Once you complete the 3 steps above:

1. ✅ Configure AWS credentials in `.env`
2. ✅ Restart Python AI backend
3. ✅ Test document upload and simulation

**Your platform will have enterprise-grade document processing!**

The system will:
- Automatically download documents from S3
- Extract text from PDFs
- Chunk intelligently for AI retrieval
- Power realistic patient simulations with full context

**No manual intervention needed for each document upload!**

---

## 📞 Need Help?

**Check Implementation Details:**
- `/opt/ai/ai-professor-python/S3_DOCUMENT_PROCESSING_COMPLETE.md` - Full technical documentation
- `/opt/ai/ai-professor-python/IMPLEMENTATION_COMPLETE_SUMMARY.md` - Overview and flow diagrams

**Run Tests:**
```bash
cd /opt/ai/ai-professor-python
source venv/bin/activate
python test_s3_document_processing.py
```

**Check Logs:**
```bash
pm2 logs baby-ai.service --lines 100
```

---

**Ready to go live!** 🎉


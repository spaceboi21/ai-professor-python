# 🚀 Deployment Instructions - Patient Mixing Bug Fix

## ⚠️ IMPORTANT: Production Deployment Required

The patient mixing bug has been **FIXED and TESTED** on your **local development server** (`http://127.0.0.1:8000`), but you're experiencing the bug on your **production server** (`https://api.psysphereai.com`).

**The fix MUST be deployed to production for your users to see the fix!**

---

## 🎯 What Was Fixed

| Issue | Status |
|-------|--------|
| ❌ Patients mixing identities (Élodie→Lucie→Nina) | ✅ FIXED |
| ❌ No conversation memory between messages | ✅ FIXED  |
| ❌ Automatic persona override of custom scenarios | ✅ FIXED |
| ❌ Server memory leak and restarts | ✅ FIXED |

---

## 📁 Files Modified

**Code Changes:**
1. `ai_professor/services/supervisor_service.py` - Memory leak fix
2. `ai_professor/services/case_retrieval_service.py` - Pinecone index fix
3. `ai_professor/services/case_ingestion_service.py` - Pinecone index fix
4. `ai_professor/agents/patient_agent.py` - Patient mixing fix
5. `ai_professor/api/routes/chat.py` - Conversation history fix

**Test Files:**
1. `test_fixes.py` - Test suite for memory leak fixes
2. `test_patient_agent_direct.py` - Patient mixing test
3. `test_patient_mixing.sh` - Integration test

**Documentation:**
1. `PATIENT_MIXING_REAL_FIX.md` - Detailed explanation
2. `COMPLETE_FIX_SUMMARY.md` - All fixes summary
3. `BACKEND_UPDATES_REQUIRED.md` - Backend configuration
4. `QUICK_BACKEND_ACTIONS.md` - Quick setup guide

---

## 🚀 Deployment Steps

### Step 1: Commit Your Changes (Recommended)

```bash
cd /opt/ai/ai-professor-python

# Review changes
git status
git diff

# Add all modified files
git add ai_professor/services/supervisor_service.py
git add ai_professor/services/case_retrieval_service.py  
git add ai_professor/services/case_ingestion_service.py
git add ai_professor/agents/patient_agent.py
git add ai_professor/api/routes/chat.py

# Add documentation
git add *.md
git add test_*.py test_*.sh

# Commit with descriptive message
git commit -m "Fix critical bugs: patient mixing and memory leak

- Fixed patient mixing by disabling automatic persona matching
- Added external conversation history support to patient agent
- Fixed memory leak in supervisor service with session cleanup
- Fixed Pinecone index configuration (internship-cases → baby-ai)
- Added comprehensive test suite

Resolves patient identity inconsistency (Élodie→Lucie→Nina mixing)
Resolves server restart loop from memory exhaustion"

# Push to your repository
git push origin main
```

### Step 2: Deploy to Production Server

**Option A: If Production is on Same Machine**

```bash
# Restart the server to load new code
cd /opt/ai/ai-professor-python
pkill -f "python.*server.py"
sleep 3
nohup venv/bin/python server.py > server.log 2>&1 &

# Verify server started
sleep 5
curl http://127.0.0.1:8000/health
```

**Option B: If Production is on Different Server**

```bash
# SSH into production server
ssh your-production-server

# Pull latest code
cd /opt/ai/ai-professor-python
git pull origin main

# Restart the server
sudo systemctl restart ai-professor
# OR
pkill -f "python.*server.py" && nohup venv/bin/python server.py > server.log 2>&1 &

# Verify deployment
curl http://localhost:8000/health
```

**Option C: If Using Docker**

```bash
# Rebuild the Docker image
docker build -t ai-professor:latest .

# Stop and remove old container
docker stop ai-professor
docker rm ai-professor

# Start new container
docker run -d --name ai-professor \
  -p 8000:8000 \
  --env-file .env \
  ai-professor:latest

# Verify
docker logs ai-professor
curl http://localhost:8000/health
```

---

## ✅ Verification After Deployment

### 1. Health Check

```bash
curl https://api.psysphereai.com/health

# Expected:
# {"status":"healthy","version":"1.0.0","environment":"production"}
```

### 2. Test Patient Consistency

```bash
# Test 1: Start conversation with Élodie
curl -X POST https://api.psysphereai.com/api/ai-chat/messages \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Bonjour",
    "patient_context": {
      "module_title": "Test",
      "module_description": "Patient consultation",
      "scenario": "Vous êtes Élodie, 32 ans, comptable."
    },
    "conversation_history": []
  }'

# Should respond as Élodie ✅

# Test 2: Continue conversation
curl -X POST https://api.psysphereai.com/api/ai-chat/messages \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Comment vous appelez-vous?",
    "patient_context": {
      "module_title": "Test",
      "module_description": "Patient consultation",
      "scenario": "Vous êtes Élodie, 32 ans, comptable."
    },
    "conversation_history": [
      {"role": "assistant", "content": "Bonjour, je suis Élodie"},
      {"role": "user", "content": "Bonjour"}
    ]
  }'

# Should STILL respond as Élodie ✅
# NOT as Lucie, Nina, or Maria ❌
```

### 3. Monitor Server Stability

```bash
# Check memory usage doesn't grow continuously
watch -n 60 'free -h && ps aux | grep python.*server'

# Should see stable memory usage over 24 hours ✅
```

---

## 🔍 Troubleshooting

### Issue: "Still seeing patient mixing after deployment"

**Cause:** Frontend caching or old code still running

**Solutions:**
1. **Clear browser cache** or test in incognito mode
2. **Verify server restarted:**
   ```bash
   ps aux | grep python.*server
   # Check the start time is recent
   ```
3. **Check server logs:**
   ```bash
   tail -100 /opt/ai/ai-professor-python/server.log
   # Should NOT see "Matched default patient persona"
   ```

### Issue: "Server won't start after deployment"

**Cause:** Syntax error or missing dependency

**Solutions:**
1. **Check syntax:**
   ```bash
   cd /opt/ai/ai-professor-python
   source venv/bin/activate
   python -m py_compile ai_professor/agents/patient_agent.py
   python -m py_compile ai_professor/api/routes/chat.py
   ```

2. **Check logs:**
   ```bash
   tail -50 server.log
   ```

3. **Test locally first:**
   ```bash
   venv/bin/python server.py
   # Check for errors
   ```

### Issue: "nginx 502 Bad Gateway"

**Cause:** Server not running or nginx config issue

**Solutions:**
1. **Check server is running:**
   ```bash
   ps aux | grep python.*server
   curl http://localhost:8000/health
   ```

2. **Restart nginx:**
   ```bash
   sudo systemctl restart nginx
   ```

---

## 📊 Before vs After

### Before Deployment (Production - BUGGY):
- ❌ Patient says "je suis Élodie" then "I'm Lucie"
- ❌ Server restarts every few hours
- ❌ Memory grows continuously
- ❌ Users confused by patient mixing

### After Deployment (Production - FIXED):
- ✅ Patient consistently identifies as Élodie
- ✅ Server runs stably for days/weeks
- ✅ Memory controlled (24hr cleanup)
- ✅ Smooth user experience

---

## 🎯 Post-Deployment Checklist

- [ ] Code committed to git
- [ ] Production server updated with latest code
- [ ] Server restarted successfully
- [ ] Health check passes
- [ ] Patient consistency test passes
- [ ] No "Matched default patient persona" in logs
- [ ] Memory usage stable after 1 hour
- [ ] Frontend team notified (if separate)
- [ ] Users informed bug is fixed

---

## 📞 Need Help?

If deployment fails or issues persist:

1. **Check server logs:**
   ```bash
   tail -100 /opt/ai/ai-professor-python/server.log
   ```

2. **Run test suite:**
   ```bash
   cd /opt/ai/ai-professor-python
   source venv/bin/activate
   python test_patient_agent_direct.py
   python test_fixes.py
   ```

3. **Review documentation:**
   - `PATIENT_MIXING_REAL_FIX.md` - Technical details
   - `COMPLETE_FIX_SUMMARY.md` - Overview
   - `BACKEND_UPDATES_REQUIRED.md` - Configuration

---

## ✅ Summary

**Current Status:**
- ✅ Bug fixed on local development server (127.0.0.1:8000)
- ⏳ **NEEDS:** Deployment to production (api.psysphereai.com)

**Action Required:**
1. Commit changes to git
2. Deploy to production server  
3. Restart production server
4. Test patient consistency
5. Monitor for 24 hours

Once deployed, all users will experience consistent patient identities! 🎉

---

**Last Updated:** February 4, 2026  
**Status:** Ready for Production Deployment  
**Impact:** Critical - Fixes major UX bug

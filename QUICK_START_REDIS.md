# 🚀 Quick Start: Redis Session Storage

## ⚡ One-Command Setup

```bash
cd /opt/ai/ai-professor-python
./setup_redis_sessions.sh
```

That's it! The script will:
1. ✅ Install Redis (if needed)
2. ✅ Configure Redis for production
3. ✅ Install Python Redis client
4. ✅ Update .env configuration
5. ✅ Restart Python AI service

**Time:** 2-3 minutes

---

## 🧪 Test It Works

### Test 1: Check Redis is Running
```bash
redis-cli ping
```
**Expected:** `PONG`

### Test 2: Create a Session
```bash
curl -X POST http://localhost:8000/api/v1/internship/patient/initialize \
  -H "Content-Type: application/json" \
  -d '{
    "case_id": "test123",
    "patient_profile": {
      "name": "Test Patient",
      "age": 30,
      "gender": "Female",
      "condition": "Test"
    }
  }'
```

**Save the `session_id` from response!**

### Test 3: Check Session in Redis
```bash
redis-cli KEYS "session:*"
```
**Expected:** Shows your session key

### Test 4: Restart Service & Test Persistence
```bash
# Restart the service
pm2 restart ai-professor-python

# Wait 2 seconds
sleep 2

# Try to use the session (use session_id from Test 2)
curl -X POST http://localhost:8000/api/v1/internship/patient/message \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "YOUR_SESSION_ID_HERE",
    "student_message": "Hello"
  }'
```

**Expected:** ✅ Works! Session survived restart!

---

## 📊 Before vs After

| Issue | Before | After |
|-------|--------|-------|
| Session lost after | 9 seconds | Never (24 hours) |
| Service restarts | 20 in 40 min | 0 (stable) |
| "Session not found" | ❌ Constant | ✅ Never |
| Production ready | ❌ No | ✅ Yes |

---

## 🔍 Monitoring

```bash
# Watch sessions being created
watch -n 1 'redis-cli KEYS "session:*" | wc -l'

# View service logs
pm2 logs ai-professor-python

# Check Redis status
sudo systemctl status redis
```

---

## 📚 Full Documentation

- **Complete Guide:** `/opt/ai/ai-professor-python/REDIS_SESSION_FIX_COMPLETE.md`
- **Troubleshooting:** See "Troubleshooting" section in complete guide
- **Advanced Config:** See "Production Security" section

---

## ✅ Success Criteria

You'll know it works when:

✅ `redis-cli ping` returns `PONG`
✅ Logs show: "Redis session manager initialized successfully"
✅ Sessions visible: `redis-cli KEYS "session:*"`
✅ Sessions survive service restart
✅ No more "Session not found" errors

---

## 🆘 Quick Troubleshooting

**Redis not starting?**
```bash
sudo systemctl start redis
sudo systemctl status redis
```

**Python can't connect to Redis?**
```bash
# Check Redis is listening
sudo netstat -tlnp | grep 6379

# Check .env has correct config
cat .env | grep REDIS
```

**Sessions still being lost?**
```bash
# Verify Redis is being used
pm2 logs ai-professor-python | grep "Redis session manager initialized"

# Check for errors
pm2 logs ai-professor-python | grep -i error
```

---

**Need help?** Check the full documentation or run:
```bash
redis-cli INFO server
pm2 logs ai-professor-python --lines 50
```

**Ready to go!** 🎉


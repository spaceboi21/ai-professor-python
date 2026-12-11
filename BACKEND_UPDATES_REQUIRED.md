# Backend Server Updates Required

## Critical Backend Configurations Needed

---

## 1. 🔧 Environment Variables (.env file)

### Add These New Variables:

```bash
# Memory Optimization (Optional but recommended if memory is tight)
SUPERVISOR_EMBEDDINGS_ENABLED=true  # Set to 'false' if memory issues persist

# Session Management (Already configured, but verify these exist)
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=
SESSION_TTL_HOURS=24

# Pinecone Configuration (Verify the correct index is set)
# The internship cases should use 'baby-ai' index
INTERNSHIP_CASES_INDEX=baby-ai
```

### Update Your .env File:

```bash
cd /opt/ai/ai-professor-python
nano .env
```

Add the `SUPERVISOR_EMBEDDINGS_ENABLED` line if you want control over memory usage.

---

## 2. 🗄️ Redis Configuration

### Verify Redis is Running:

```bash
# Check Redis status
sudo systemctl status redis

# If not running, start it
sudo systemctl start redis

# Enable auto-start on boot
sudo systemctl enable redis
```

### Test Redis Connection:

```bash
redis-cli ping
# Should return: PONG
```

### Redis Memory Configuration (Important!):

Redis should be configured with proper memory limits. Edit Redis config:

```bash
sudo nano /etc/redis/redis.conf
```

Add or update these lines:

```conf
# Set maximum memory (adjust based on your server capacity)
maxmemory 1gb

# When memory limit is reached, remove old keys
maxmemory-policy allkeys-lru

# Enable persistence (recommended for session data)
save 900 1
save 300 10
save 60 10000
```

Restart Redis:

```bash
sudo systemctl restart redis
```

---

## 3. 🔍 Pinecone Index Verification

### Verify the Correct Index Exists:

Run this verification script:

```bash
cd /opt/ai/ai-professor-python
source venv/bin/activate
python3 << 'EOF'
from pinecone import Pinecone
import os
from dotenv import load_dotenv

load_dotenv()
pc = Pinecone(api_key=os.getenv('PINECONE_API_KEY'))

indexes = [idx.name for idx in pc.list_indexes()]
print("\n=== Pinecone Indexes ===")
for idx in indexes:
    print(f"  - {idx}")

# Check if baby-ai exists
if 'baby-ai' in indexes:
    print("\n✅ 'baby-ai' index exists (GOOD - internship cases will work)")
else:
    print("\n❌ 'baby-ai' index NOT found - CRITICAL ISSUE!")
    print("   Internship patient cases will NOT work!")

# Check for old incorrect index
if 'internship-cases' in indexes:
    print("\n⚠️  'internship-cases' index exists but is NOT being used")
else:
    print("\n✓ No orphaned 'internship-cases' index")

print("\n" + "="*40)
EOF
```

### If 'baby-ai' Index is Missing:

**Option 1:** Create it in Pinecone Dashboard
- Log into Pinecone console
- Create new index named "baby-ai"
- Use dimension: 1536 (for OpenAI embeddings)
- Metric: cosine

**Option 2:** Use existing index
If you have another index for cases, update the services:

```bash
nano ai_professor/services/case_retrieval_service.py
# Change line 27: self.index_name = "your-index-name"

nano ai_professor/services/case_ingestion_service.py  
# Change line 67: self.index_name = "your-index-name"
```

---

## 4. 📊 System Monitoring Setup

### Install Monitoring Tools:

```bash
# Install system monitoring
sudo apt-get update
sudo apt-get install -y htop iotop nethogs

# For memory monitoring
sudo apt-get install -y sysstat
```

### Create Memory Monitor Script:

```bash
cat > /opt/ai/ai-professor-python/monitor_memory.sh << 'EOF'
#!/bin/bash
# Memory monitoring script for AI Professor platform

LOG_FILE="/var/log/ai-professor-memory.log"
ALERT_THRESHOLD=80  # Alert if memory usage > 80%

while true; do
    TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')
    MEMORY_USAGE=$(free | grep Mem | awk '{printf "%.0f", $3/$2 * 100}')
    PYTHON_MEM=$(ps aux | grep "python.*server.py" | grep -v grep | awk '{print $6}')
    
    echo "$TIMESTAMP - Memory: ${MEMORY_USAGE}% - Python: ${PYTHON_MEM}KB" >> "$LOG_FILE"
    
    if [ "$MEMORY_USAGE" -gt "$ALERT_THRESHOLD" ]; then
        echo "$TIMESTAMP - WARNING: Memory usage at ${MEMORY_USAGE}%" >> "$LOG_FILE"
    fi
    
    sleep 300  # Check every 5 minutes
done
EOF

chmod +x /opt/ai/ai-professor-python/monitor_memory.sh
```

### Run Memory Monitor (Optional):

```bash
# Run in background
nohup /opt/ai/ai-professor-python/monitor_memory.sh &
```

---

## 5. 🔄 Automatic Cleanup Scheduler (Recommended)

### Create Cleanup Cron Job:

This will restart the server weekly to clear any accumulated state:

```bash
# Edit crontab
crontab -e

# Add this line (restarts server every Sunday at 3 AM)
0 3 * * 0 /opt/ai/ai-professor-python/scripts/restart_server.sh
```

### Create Restart Script:

```bash
mkdir -p /opt/ai/ai-professor-python/scripts

cat > /opt/ai/ai-professor-python/scripts/restart_server.sh << 'EOF'
#!/bin/bash
# Graceful server restart script

LOG_FILE="/var/log/ai-professor-restart.log"
echo "$(date) - Starting graceful server restart" >> "$LOG_FILE"

# Kill old server
PID=$(ps aux | grep "python.*server.py" | grep -v grep | awk '{print $2}')
if [ ! -z "$PID" ]; then
    echo "$(date) - Stopping server (PID: $PID)" >> "$LOG_FILE"
    kill -15 $PID
    sleep 5
fi

# Start new server
cd /opt/ai/ai-professor-python
nohup venv/bin/python server.py > server.log 2>&1 &
NEW_PID=$!

echo "$(date) - Server restarted (PID: $NEW_PID)" >> "$LOG_FILE"
EOF

chmod +x /opt/ai/ai-professor-python/scripts/restart_server.sh
```

---

## 6. 📝 Logging Configuration

### Enable Detailed Logging:

Update `.env` to enable debug logging (temporarily):

```bash
LOG_LEVEL=INFO  # Keep at INFO for production
DEBUG=false     # Set to 'true' only when debugging
```

### Configure Log Rotation:

```bash
sudo nano /etc/logrotate.d/ai-professor
```

Add:

```conf
/opt/ai/ai-professor-python/server.log {
    daily
    rotate 7
    compress
    delaycompress
    notifempty
    missingok
    create 0644 ubuntu ubuntu
    postrotate
        # Optional: restart server after log rotation
        # kill -HUP $(pgrep -f "python.*server.py")
    endscript
}
```

Test log rotation:

```bash
sudo logrotate -f /etc/logrotate.d/ai-professor
```

---

## 7. 🚨 Health Check Endpoint Monitoring

### Create Health Check Script:

```bash
cat > /opt/ai/ai-professor-python/scripts/health_check.sh << 'EOF'
#!/bin/bash
# Health check script - add to cron for automatic monitoring

HEALTH_URL="http://127.0.0.1:8000/health"
LOG_FILE="/var/log/ai-professor-health.log"

RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" "$HEALTH_URL")

if [ "$RESPONSE" = "200" ]; then
    echo "$(date) - Health check PASSED (200 OK)" >> "$LOG_FILE"
else
    echo "$(date) - Health check FAILED (HTTP $RESPONSE)" >> "$LOG_FILE"
    
    # Optional: Restart server if unhealthy
    # /opt/ai/ai-professor-python/scripts/restart_server.sh
fi
EOF

chmod +x /opt/ai/ai-professor-python/scripts/health_check.sh
```

### Add to Crontab (Every 5 Minutes):

```bash
crontab -e

# Add:
*/5 * * * * /opt/ai/ai-professor-python/scripts/health_check.sh
```

---

## 8. 🔐 Security Updates

### Update System Packages:

```bash
sudo apt-get update
sudo apt-get upgrade -y
```

### Secure Redis (If Exposed):

```bash
sudo nano /etc/redis/redis.conf

# Add/update:
bind 127.0.0.1  # Only allow local connections
requirepass your_strong_password_here

# Restart Redis
sudo systemctl restart redis
```

Update `.env` with Redis password:

```bash
REDIS_PASSWORD=your_strong_password_here
```

---

## 9. 📦 System Requirements Verification

### Verify Python Packages:

```bash
cd /opt/ai/ai-professor-python
source venv/bin/activate
pip list | grep -E "redis|pinecone|sentence-transformers"
```

Should see:
- redis >= 4.0.0
- pinecone-client >= 2.0.0
- sentence-transformers >= 2.0.0 (if embeddings enabled)

### Update Packages if Needed:

```bash
pip install --upgrade redis pinecone-client sentence-transformers
```

---

## 10. 🎯 Performance Tuning

### Optimize Uvicorn Workers (Advanced):

In `config.py`, adjust workers based on CPU cores:

```python
# For production with 4 CPU cores
"workers": 1,  # Keep at 1 - Redis handles concurrency
```

**Note:** We keep workers at 1 because Redis handles session sharing. Multiple workers would complicate session management.

### System Limits:

Check and adjust if needed:

```bash
# Check current limits
ulimit -n

# Should be at least 4096 for production
# If lower, update /etc/security/limits.conf:
sudo nano /etc/security/limits.conf

# Add:
* soft nofile 4096
* hard nofile 65536
```

---

## 11. 🧪 Validation After Updates

### Run This Validation Script:

```bash
cd /opt/ai/ai-professor-python
source venv/bin/activate
python test_fixes.py
```

Should show: **6/6 tests passed**

### Check Server Status:

```bash
# Server running?
ps aux | grep "python.*server.py" | grep -v grep

# Memory stable?
free -h

# Health OK?
curl http://127.0.0.1:8000/health

# Redis OK?
redis-cli ping
```

---

## 12. 📋 Quick Checklist

Copy and run these commands to verify everything:

```bash
#!/bin/bash
echo "=== Backend Configuration Checklist ==="
echo ""

# 1. Check .env file
echo "1. Checking .env configuration..."
grep -q "SUPERVISOR_EMBEDDINGS_ENABLED" /opt/ai/ai-professor-python/.env && echo "  ✅ Memory optimization configured" || echo "  ⚠️  Add SUPERVISOR_EMBEDDINGS_ENABLED to .env"

# 2. Check Redis
echo "2. Checking Redis..."
systemctl is-active --quiet redis && echo "  ✅ Redis is running" || echo "  ❌ Redis is NOT running"
redis-cli ping > /dev/null 2>&1 && echo "  ✅ Redis is responding" || echo "  ❌ Redis not responding"

# 3. Check server
echo "3. Checking server..."
pgrep -f "python.*server.py" > /dev/null && echo "  ✅ Server is running" || echo "  ❌ Server is NOT running"

# 4. Check health endpoint
echo "4. Checking health endpoint..."
curl -s http://127.0.0.1:8000/health > /dev/null && echo "  ✅ Health endpoint responding" || echo "  ❌ Health endpoint not responding"

# 5. Check memory
echo "5. Checking memory usage..."
MEM=$(free | grep Mem | awk '{printf "%.0f", $3/$2 * 100}')
echo "  Memory usage: ${MEM}%"
[ "$MEM" -lt 80 ] && echo "  ✅ Memory usage normal" || echo "  ⚠️  High memory usage"

# 6. Check logs
echo "6. Checking logs for errors..."
tail -100 /opt/ai/ai-professor-python/server.log | grep -i "error\|critical" > /dev/null && echo "  ⚠️  Errors found in logs" || echo "  ✅ No recent errors"

echo ""
echo "=== Checklist Complete ==="
```

---

## 🚀 Deployment Procedure

### When Ready to Deploy Updates:

1. **Backup current code:**
   ```bash
   cd /opt/ai/ai-professor-python
   git status
   git add .
   git commit -m "Fix: Critical memory leak and Pinecone index configuration"
   ```

2. **Update .env file** with new variables

3. **Restart server:**
   ```bash
   ./scripts/restart_server.sh
   ```

4. **Monitor for 24 hours:**
   ```bash
   watch -n 60 'ps aux | grep python | grep server'
   ```

5. **Verify stability:**
   ```bash
   python test_fixes.py
   ```

---

## 📞 Troubleshooting

### If Server Still Restarts:

1. Check memory monitor logs:
   ```bash
   tail -100 /var/log/ai-professor-memory.log
   ```

2. Disable embeddings to reduce memory:
   ```bash
   echo "SUPERVISOR_EMBEDDINGS_ENABLED=false" >> .env
   ```

3. Restart server

### If Patient Mixing Persists:

1. Verify Pinecone index:
   ```bash
   python3 -c "from ai_professor.services.case_retrieval_service import get_case_retrieval_service; print(get_case_retrieval_service().index_name)"
   ```
   Should output: `baby-ai`

2. Check cases exist in index:
   ```bash
   # Check via Pinecone console or API
   ```

---

## ✅ Summary of Required Actions

### Immediate Actions:
- [ ] Update .env with SUPERVISOR_EMBEDDINGS_ENABLED
- [ ] Verify Redis is running and configured
- [ ] Verify Pinecone 'baby-ai' index exists
- [ ] Run validation: `python test_fixes.py`
- [ ] Commit code changes to git

### Recommended Actions:
- [ ] Set up memory monitoring
- [ ] Configure log rotation
- [ ] Add health check cron job
- [ ] Set up weekly restart cron job
- [ ] Secure Redis with password

### Optional Actions:
- [ ] Set up alerting/notifications
- [ ] Configure backup strategy
- [ ] Document infrastructure

---

**All backend updates and configurations are detailed above. Follow the checklist to ensure everything is properly configured!**

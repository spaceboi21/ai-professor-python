# Quick Backend Actions Required

## ✅ Current Status (Good News!)

Your backend is mostly configured correctly! Here's what I found:

- ✅ **Redis**: Running and responding correctly
- ✅ **Server**: Running with fixes applied (PID: 3523487)
- ✅ **Pinecone Index**: Correctly using "baby-ai" index
- ✅ **Memory**: 44% usage (healthy - 1.7GB/3.7GB)

---

## 🔧 Recommended Updates to Add

### 1. **Add Memory Control Variable (RECOMMENDED)**

Add this to your `.env` file:

```bash
# Optional: Disable embeddings if memory gets tight (reduces memory by ~200-300MB)
SUPERVISOR_EMBEDDINGS_ENABLED=true
```

To add it:
```bash
echo "SUPERVISOR_EMBEDDINGS_ENABLED=true" >> /opt/ai/ai-professor-python/.env
```

**When to disable**: If memory usage goes above 80%, set to `false` and restart server.

---

### 2. **Set Up Monitoring (HIGHLY RECOMMENDED)**

#### A. Memory Monitoring Script

Create a simple monitor:

```bash
cat > /opt/ai/ai-professor-python/check_health.sh << 'EOF'
#!/bin/bash
# Quick health check script

echo "=== AI Professor Health Check ==="
echo "Time: $(date)"
echo ""

# Check server
if ps aux | grep -q "[p]ython.*server.py"; then
    PID=$(ps aux | grep "[p]ython.*server.py" | awk '{print $2}')
    MEM=$(ps aux | grep "[p]ython.*server.py" | awk '{print $6/1024}')
    echo "✅ Server running (PID: $PID, Memory: ${MEM}MB)"
else
    echo "❌ Server NOT running!"
fi

# Check memory
MEM_PERCENT=$(free | grep Mem | awk '{printf "%.0f", $3/$2 * 100}')
echo "📊 System Memory: ${MEM_PERCENT}%"

if [ "$MEM_PERCENT" -gt 80 ]; then
    echo "⚠️  WARNING: High memory usage!"
fi

# Check Redis
if redis-cli ping > /dev/null 2>&1; then
    echo "✅ Redis responding"
else
    echo "❌ Redis not responding"
fi

# Check health endpoint
if curl -s http://127.0.0.1:8000/health > /dev/null 2>&1; then
    echo "✅ Health endpoint OK"
else
    echo "❌ Health endpoint failed"
fi

echo ""
EOF

chmod +x /opt/ai/ai-professor-python/check_health.sh
```

Run it anytime:
```bash
/opt/ai/ai-professor-python/check_health.sh
```

#### B. Auto-Check via Cron (Optional)

Add to crontab to check every hour:
```bash
crontab -e

# Add this line:
0 * * * * /opt/ai/ai-professor-python/check_health.sh >> /var/log/ai-professor-health.log 2>&1
```

---

### 3. **Log Rotation (RECOMMENDED)**

Prevent log files from growing too large:

```bash
sudo tee /etc/logrotate.d/ai-professor << 'EOF'
/opt/ai/ai-professor-python/server.log {
    daily
    rotate 7
    compress
    delaycompress
    notifempty
    missingok
    create 0644 ubuntu ubuntu
}
EOF

# Test it
sudo logrotate -f /etc/logrotate.d/ai-professor
```

---

### 4. **Backup Strategy (RECOMMENDED)**

Create a simple backup script:

```bash
cat > /opt/ai/ai-professor-python/backup.sh << 'EOF'
#!/bin/bash
# Simple backup script

BACKUP_DIR="/opt/ai/ai-professor-python/backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

mkdir -p "$BACKUP_DIR"

# Backup code and config
tar -czf "$BACKUP_DIR/backup_${TIMESTAMP}.tar.gz" \
    --exclude='venv' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='*.log' \
    /opt/ai/ai-professor-python/

# Keep only last 7 backups
cd "$BACKUP_DIR"
ls -t backup_*.tar.gz | tail -n +8 | xargs -r rm

echo "Backup created: backup_${TIMESTAMP}.tar.gz"
EOF

chmod +x /opt/ai/ai-professor-python/backup.sh
```

Run weekly via cron:
```bash
crontab -e

# Add:
0 2 * * 0 /opt/ai/ai-professor-python/backup.sh
```

---

### 5. **Graceful Restart Script (RECOMMENDED)**

Create a proper restart script:

```bash
mkdir -p /opt/ai/ai-professor-python/scripts

cat > /opt/ai/ai-professor-python/scripts/restart.sh << 'EOF'
#!/bin/bash
# Graceful server restart

echo "$(date): Restarting AI Professor server..."

# Get current PID
PID=$(ps aux | grep "[p]ython.*server.py" | awk '{print $2}')

if [ ! -z "$PID" ]; then
    echo "Stopping server (PID: $PID)..."
    kill -15 $PID  # Graceful shutdown
    
    # Wait up to 30 seconds for graceful shutdown
    for i in {1..30}; do
        if ! ps -p $PID > /dev/null 2>&1; then
            echo "Server stopped gracefully"
            break
        fi
        sleep 1
    done
    
    # Force kill if still running
    if ps -p $PID > /dev/null 2>&1; then
        echo "Force stopping server..."
        kill -9 $PID
        sleep 2
    fi
fi

# Start new server
echo "Starting new server..."
cd /opt/ai/ai-professor-python
nohup venv/bin/python server.py > server.log 2>&1 &
NEW_PID=$!

sleep 3

# Verify it started
if ps -p $NEW_PID > /dev/null 2>&1; then
    echo "✅ Server restarted successfully (PID: $NEW_PID)"
    echo "Check health: curl http://127.0.0.1:8000/health"
else
    echo "❌ Server failed to start! Check server.log"
    exit 1
fi
EOF

chmod +x /opt/ai/ai-professor-python/scripts/restart.sh
```

Use it whenever you need to restart:
```bash
/opt/ai/ai-professor-python/scripts/restart.sh
```

---

## 📋 Quick Setup Checklist

Run these commands to set everything up:

```bash
# 1. Add memory control variable
echo "SUPERVISOR_EMBEDDINGS_ENABLED=true" >> /opt/ai/ai-professor-python/.env

# 2. Create health check script
cat > /opt/ai/ai-professor-python/check_health.sh << 'EOF'
#!/bin/bash
echo "=== Health Check ==="
ps aux | grep -q "[p]ython.*server.py" && echo "✅ Server running" || echo "❌ Server down"
MEM=$(free | grep Mem | awk '{printf "%.0f", $3/$2 * 100}')
echo "📊 Memory: ${MEM}%"
redis-cli ping > /dev/null 2>&1 && echo "✅ Redis OK" || echo "❌ Redis down"
curl -s http://127.0.0.1:8000/health > /dev/null && echo "✅ API OK" || echo "❌ API down"
EOF
chmod +x /opt/ai/ai-professor-python/check_health.sh

# 3. Create restart script
mkdir -p /opt/ai/ai-professor-python/scripts
cat > /opt/ai/ai-professor-python/scripts/restart.sh << 'EOF'
#!/bin/bash
PID=$(ps aux | grep "[p]ython.*server.py" | awk '{print $2}')
[ ! -z "$PID" ] && kill -15 $PID && sleep 3
cd /opt/ai/ai-professor-python
nohup venv/bin/python server.py > server.log 2>&1 &
echo "Restarted (New PID: $!)"
EOF
chmod +x /opt/ai/ai-professor-python/scripts/restart.sh

# 4. Set up log rotation
sudo tee /etc/logrotate.d/ai-professor << 'EOF'
/opt/ai/ai-professor-python/server.log {
    daily
    rotate 7
    compress
    delaycompress
    notifempty
    missingok
}
EOF

echo "✅ Backend configuration complete!"
echo ""
echo "Test health check: /opt/ai/ai-professor-python/check_health.sh"
echo "Restart server: /opt/ai/ai-professor-python/scripts/restart.sh"
```

---

## 🎯 Priority Actions

### **HIGH PRIORITY (Do Now):**
1. ✅ Add `SUPERVISOR_EMBEDDINGS_ENABLED=true` to .env
2. ✅ Create health check script
3. ✅ Create restart script
4. ✅ Set up log rotation

### **MEDIUM PRIORITY (Do This Week):**
1. Set up monitoring cron job
2. Create backup strategy
3. Document server restart procedure

### **LOW PRIORITY (Nice to Have):**
1. Set up alerting/notifications
2. Configure advanced monitoring
3. Set up automated backups

---

## 🧪 Test Everything

After making changes:

```bash
# 1. Test health check
/opt/ai/ai-professor-python/check_health.sh

# 2. Run test suite
cd /opt/ai/ai-professor-python
source venv/bin/activate
python test_fixes.py

# 3. Check server health
curl http://127.0.0.1:8000/health

# 4. Monitor memory for 10 minutes
watch -n 60 'free -h | grep Mem'
```

---

## 📞 Support Commands

```bash
# Check current status
/opt/ai/ai-professor-python/check_health.sh

# View server logs
tail -100 /opt/ai/ai-professor-python/server.log

# Restart server
/opt/ai/ai-professor-python/scripts/restart.sh

# Check memory usage
free -h

# See which process is using memory
ps aux --sort=-%mem | head -10

# Check Redis
redis-cli ping
redis-cli info memory
```

---

## ✅ Summary

**Your server is currently running well with all fixes applied!**

The main things you should add:
1. Environment variable for memory control
2. Health check script
3. Restart script  
4. Log rotation

Everything else is optional but recommended for production stability.

**Total setup time: ~10 minutes**

Run the "Quick Setup Checklist" above to configure everything automatically!

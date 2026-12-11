#!/bin/bash
# Redis Session Storage Setup Script
# Fixes session loss issue with production-grade Redis storage

set -e  # Exit on error

echo "=================================================="
echo "🚀 Redis Session Storage Setup"
echo "=================================================="
echo ""

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Step 1: Check if Redis is installed
echo "Step 1/5: Checking Redis installation..."
if command -v redis-server &> /dev/null; then
    echo -e "${GREEN}✓${NC} Redis is already installed"
    REDIS_VERSION=$(redis-server --version | head -n1)
    echo "  Version: $REDIS_VERSION"
else
    echo -e "${YELLOW}⚠${NC} Redis not found. Installing..."
    sudo apt-get update -qq
    sudo apt-get install redis-server -y
    echo -e "${GREEN}✓${NC} Redis installed successfully"
fi

# Step 2: Start and enable Redis
echo ""
echo "Step 2/5: Starting Redis service..."
sudo systemctl start redis 2>/dev/null || sudo systemctl start redis-server 2>/dev/null || true
sudo systemctl enable redis 2>/dev/null || sudo systemctl enable redis-server 2>/dev/null || true

# Test Redis
if redis-cli ping &> /dev/null; then
    echo -e "${GREEN}✓${NC} Redis is running"
else
    echo -e "${RED}✗${NC} Redis failed to start"
    echo "  Try: sudo systemctl status redis"
    exit 1
fi

# Step 3: Configure Redis for production
echo ""
echo "Step 3/5: Configuring Redis..."

# Check if Redis config exists
REDIS_CONF="/etc/redis/redis.conf"
if [ ! -f "$REDIS_CONF" ]; then
    REDIS_CONF="/etc/redis.conf"
fi

if [ -f "$REDIS_CONF" ]; then
    # Backup original config
    sudo cp "$REDIS_CONF" "${REDIS_CONF}.backup.$(date +%Y%m%d)" 2>/dev/null || true
    
    # Set maxmemory if not set
    if ! grep -q "^maxmemory " "$REDIS_CONF"; then
        echo "maxmemory 256mb" | sudo tee -a "$REDIS_CONF" > /dev/null
        echo "maxmemory-policy allkeys-lru" | sudo tee -a "$REDIS_CONF" > /dev/null
        echo -e "${GREEN}✓${NC} Set Redis memory limit to 256MB"
    fi
    
    # Enable persistence
    if ! grep -q "^appendonly yes" "$REDIS_CONF"; then
        echo "appendonly yes" | sudo tee -a "$REDIS_CONF" > /dev/null
        echo -e "${GREEN}✓${NC} Enabled Redis persistence (AOF)"
    fi
    
    # Restart Redis to apply changes
    sudo systemctl restart redis 2>/dev/null || sudo systemctl restart redis-server 2>/dev/null
    sleep 2
    echo -e "${GREEN}✓${NC} Redis configured for production"
else
    echo -e "${YELLOW}⚠${NC} Redis config not found, using defaults"
fi

# Step 4: Update Python environment
echo ""
echo "Step 4/5: Installing Python Redis client..."
cd /opt/ai/ai-professor-python

# Activate virtualenv if it exists
if [ -d "venv" ]; then
    source venv/bin/activate
    echo -e "${GREEN}✓${NC} Virtual environment activated"
fi

# Install Redis Python client
pip install redis hiredis --quiet
echo -e "${GREEN}✓${NC} Python Redis client installed"

# Step 5: Configure environment variables
echo ""
echo "Step 5/5: Configuring environment variables..."

ENV_FILE="/opt/ai/ai-professor-python/.env"

# Check if .env exists
if [ ! -f "$ENV_FILE" ]; then
    echo -e "${YELLOW}⚠${NC} .env file not found, creating..."
    touch "$ENV_FILE"
fi

# Add Redis configuration if not present
if ! grep -q "REDIS_HOST" "$ENV_FILE"; then
    cat >> "$ENV_FILE" << 'EOF'

# Redis Configuration (Production-Grade Session Storage)
REDIS_HOST=localhost
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=
SESSION_TTL_HOURS=24
EOF
    echo -e "${GREEN}✓${NC} Redis configuration added to .env"
else
    echo -e "${GREEN}✓${NC} Redis configuration already in .env"
fi

# Step 6: Restart Python AI service
echo ""
echo "=================================================="
echo "🔄 Restarting Python AI service..."
echo "=================================================="

if command -v pm2 &> /dev/null; then
    pm2 restart ai-professor-python 2>/dev/null || pm2 restart baby-ai.service 2>/dev/null || true
    sleep 3
    echo -e "${GREEN}✓${NC} Service restarted"
    echo ""
    echo "Checking logs..."
    pm2 logs ai-professor-python --lines 20 --nostream 2>/dev/null || pm2 logs baby-ai.service --lines 20 --nostream 2>/dev/null || true
else
    echo -e "${YELLOW}⚠${NC} PM2 not found, please restart service manually"
fi

# Verification
echo ""
echo "=================================================="
echo "✅ Verification"
echo "=================================================="

# Check Redis
echo -n "Redis Status: "
if redis-cli ping &> /dev/null; then
    echo -e "${GREEN}✓ Running${NC}"
else
    echo -e "${RED}✗ Not responding${NC}"
fi

# Check Redis sessions
echo -n "Active Sessions: "
SESSION_COUNT=$(redis-cli KEYS "session:*" 2>/dev/null | wc -l)
echo "$SESSION_COUNT"

# Check Python service
echo -n "Python AI Service: "
if pm2 list 2>/dev/null | grep -q "ai-professor-python\|baby-ai"; then
    echo -e "${GREEN}✓ Running${NC}"
else
    echo -e "${YELLOW}⚠ Status unknown${NC}"
fi

echo ""
echo "=================================================="
echo "🎉 Setup Complete!"
echo "=================================================="
echo ""
echo "Next steps:"
echo "1. Test session creation via API"
echo "2. Check Redis: redis-cli KEYS \"session:*\""
echo "3. Monitor logs: pm2 logs ai-professor-python"
echo ""
echo "Session storage is now production-ready! ✨"
echo ""
echo "Documentation: /opt/ai/ai-professor-python/REDIS_SESSION_FIX_COMPLETE.md"
echo ""


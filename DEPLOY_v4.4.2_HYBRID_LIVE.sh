#!/bin/bash

# Deploy v4.4.2-hybrid-live to Port 8080 (Production)
# Run this script on GCP VM: /opt/voiceagent

set -e

echo "========================================"
echo "  v4.4.2-hybrid-live Deployment"
echo "  Port: 8080 (Production)"
echo "========================================"
echo ""

# Navigate to project directory
cd /opt/voiceagent

echo "1️⃣  Pulling latest code from v4.4.2-hybrid-live..."
git fetch origin
git checkout v4.4.2-hybrid-live
git pull origin v4.4.2-hybrid-live

echo ""
echo "   ✅ Latest commit:"
git log --oneline -1

echo ""
echo "2️⃣  Stopping existing service on port 8080..."
fuser -k 8080/tcp 2>/dev/null || pkill -9 -f "PYTHON_PORT=8080" || pkill -9 -f "8080" || true

# Wait for process to stop
sleep 3

# Verify port is free
if ss -tulpn | grep :8080 > /dev/null; then
    echo "   ⚠️  Port 8080 still in use, trying harder..."
    pkill -9 -f "python3.*main.py" || true
    sleep 2
fi

if ss -tulpn | grep :8080 > /dev/null; then
    echo "   ❌ Port 8080 still in use! Check manually:"
    echo "   ss -tulpn | grep :8080"
    exit 1
else
    echo "   ✅ Port 8080 is free"
fi

echo ""
echo "3️⃣  Activating virtual environment..."
source venv/bin/activate

echo ""
echo "4️⃣  Verifying greeting file exists..."
if [ ! -f "data/cached_audio/greeting_english.pcm" ]; then
    echo "   ⚠️  Greeting file missing! Generating..."
    python3 scripts/generate_greeting.py || echo "   ⚠️  Could not generate greeting (may need manual setup)"
else
    echo "   ✅ Greeting file found: $(ls -lh data/cached_audio/greeting_english.pcm | awk '{print $5}')"
fi

echo ""
echo "5️⃣  Starting service on port 8080..."
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8080.log 2>&1 &

PID=$!
echo "   Started with PID: $PID"

# Wait for startup
sleep 5

echo ""
echo "6️⃣  Verifying service started..."
if ps -p $PID > /dev/null; then
    echo "   ✅ Process is running (PID: $PID)"
else
    echo "   ❌ Process failed to start!"
    echo "   Check logs: tail -50 logs/python-telephony-8080.log"
    exit 1
fi

echo ""
echo "7️⃣  Checking port binding..."
if ss -tulpn | grep :8080 | grep python3 > /dev/null; then
    echo "   ✅ Port 8080 is bound"
else
    echo "   ⚠️  Port 8080 not bound yet, checking logs..."
    tail -20 logs/python-telephony-8080.log
    exit 1
fi

echo ""
echo "8️⃣  Checking startup logs..."
echo "   Recent logs:"
tail -15 logs/python-telephony-8080.log | grep -E "(WebSocket|server|listening|ready|error|Error)" || tail -5 logs/python-telephony-8080.log

echo ""
echo "========================================"
echo "  ✅ Deployment Complete!"
echo "========================================"
echo ""
echo "📊 Monitor logs:"
echo "   tail -f logs/python-telephony-8080.log"
echo ""
echo "🔍 Check process:"
echo "   ps aux | grep 'PYTHON_PORT=8080' | grep -v grep"
echo ""
echo "🌐 Check port:"
echo "   ss -tulpn | grep :8080"
echo ""
echo "🛑 Stop service:"
echo "   fuser -k 8080/tcp || pkill -9 -f 'PYTHON_PORT=8080'"
echo ""
echo "📝 PID: $PID"
echo ""


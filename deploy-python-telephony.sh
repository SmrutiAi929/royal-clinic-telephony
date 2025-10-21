#!/bin/bash

# Deploy Python Telephony Service on GCP VM
# This script should be run on the GCP VM

set -e

echo "========================================"
echo "  Python Telephony Deployment Script"
echo "========================================"

# Navigate to project directory
cd /opt/voiceagent

echo ""
echo "1️⃣  Pulling latest code..."
git fetch origin
git checkout v4.3.5-python-librosa
git pull origin v4.3.5-python-librosa

echo ""
echo "2️⃣  Activating virtual environment..."
source venv/bin/activate

echo ""
echo "3️⃣  Installing/updating Python dependencies..."
pip install -r src/server/telephony-python/requirements.txt

echo ""
echo "4️⃣  Stopping existing Python service..."
pkill -f "python3 src/server/telephony-python/main.py" || echo "   No existing process found"
sudo fuser -k 8080/tcp || echo "   Port 8080 already free"

echo ""
echo "5️⃣  Creating logs directory..."
mkdir -p logs

echo ""
echo "6️⃣  Starting Python service with unbuffered output..."
# CRITICAL: PYTHONUNBUFFERED=1 ensures logs appear in real-time
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 nohup python3 src/server/telephony-python/main.py > logs/python-telephony.log 2>&1 &
PID=$!

echo "   Started with PID: $PID"
sleep 2

echo ""
echo "7️⃣  Verifying service is running..."
if ps -p $PID > /dev/null; then
    echo "   ✅ Process is running (PID: $PID)"
else
    echo "   ❌ Process failed to start!"
    echo "   Check logs: tail -20 logs/python-telephony.log"
    exit 1
fi

echo ""
echo "8️⃣  Checking port binding..."
sleep 1
if sudo netstat -tlnp | grep 8080 | grep python3 > /dev/null; then
    echo "   ✅ Port 8080 is bound"
else
    echo "   ❌ Port 8080 is not bound!"
    echo "   Check logs: tail -20 logs/python-telephony.log"
    exit 1
fi

echo ""
echo "✅ Deployment successful!"
echo ""
echo "📊 Monitor logs with:"
echo "   tail -f logs/python-telephony.log"
echo ""
echo "🔍 Check process:"
echo "   ps aux | grep python3 | grep telephony"
echo ""
echo "🛑 Stop service:"
echo "   pkill -f 'python3 src/server/telephony-python/main.py'"
echo ""
echo "========================================"


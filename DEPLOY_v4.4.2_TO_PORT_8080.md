# Deployment Guide: v4.4.2 Hybrid-Live to Port 8080

**Date**: November 11, 2025  
**Version**: v4.4.2-hybrid-live  
**Target Port**: 8080 (Production)  
**Status**: ✅ Ready for Live Deployment

---

## 🎯 Deployment Overview

This guide covers deploying the **v4.4.2 Hybrid-Live** release to **port 8080** (production port).

### **What Changes:**
- ✅ Instant cached greeting (<1 second)
- ✅ Fast response times (0.3-0.5 second)
- ✅ Multilingual support with immediate detection
- ✅ Complete data collection (Name + Car Model + Email)
- ✅ Transfer message always plays before transfer
- ✅ Clean logs without warning spam

### **What Stays the Same:**
- ✅ Port 8080 (production port)
- ✅ WebSocket endpoint: `/ws`
- ✅ Same API endpoints and integrations

---

## 🚀 Pre-Deployment Checklist

### **1. Verify Current State**
```bash
# SSH to GCP VM
ssh info@voiceagentindia2.pragyaa.in

# Check current process on port 8080
ps aux | grep "PYTHON_PORT=8080" | grep -v grep
ss -tulpn | grep :8080

# Check current branch
cd /opt/voiceagent
git branch
# Should show current branch (likely v4.4.1-customer-number or similar)
```

### **2. Verify Greeting File Exists**
```bash
cd /opt/voiceagent

# Check if greeting file exists
ls -lh data/cached_audio/greeting_english.pcm

# Expected: 48KB-240KB file
# If missing, generate it first (see below)
```

### **3. Generate Greeting File (If Missing)**
```bash
cd /opt/voiceagent

# Activate virtual environment
source venv/bin/activate

# Generate greeting file
python3 scripts/generate_greeting.py

# Verify it was created
ls -lh data/cached_audio/greeting_english.pcm
# Should show: 48KB-240KB file
```

---

## 📋 Deployment Steps

### **STEP 1: Pull Latest Code**
```bash
cd /opt/voiceagent

# Fetch latest changes
git fetch origin

# Switch to hybrid-live branch
git checkout v4.4.2-hybrid-greeting
git pull origin v4.4.2-hybrid-greeting

# Verify we're on the right branch
git branch
# Should show: * v4.4.2-hybrid-greeting

# Verify latest commit
git log --oneline -1
# Should show: 9f5c139 or later
```

### **STEP 2: Stop Current Service**
```bash
# Stop current process on port 8080
fuser -k 8080/tcp 2>/dev/null || pkill -9 -f "PYTHON_PORT=8080" || pkill -9 -f "8080" || true

# Wait for process to stop
sleep 3

# Verify port 8080 is free
ss -tulpn | grep :8080 || echo "✅ Port 8080 is free"

# Double-check no Python telephony processes running
ps aux | grep "telephony-python/main.py" | grep -v grep || echo "✅ No telephony processes running"
```

### **STEP 3: Start Hybrid-Live Service**
```bash
cd /opt/voiceagent

# Activate virtual environment
source venv/bin/activate

# Start service on port 8080 (production)
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8080.log 2>&1 &

# Save the PID
echo "PID: $!"
# Note this PID for monitoring

# Wait for startup
sleep 5
```

### **STEP 4: Verify Service Started**
```bash
# Check if process is running
ps aux | grep "PYTHON_PORT=8080" | grep -v grep

# Check if port 8080 is listening
ss -tulpn | grep :8080

# Check startup logs
tail -50 logs/python-telephony-8080.log
```

### **Expected Startup Logs:**
```
🐍 Python Telephony Service Configuration - v4.4.2
════════════════════════════════════════════════════════════
🌐 Server: ws://0.0.0.0:8080/ws
🤖 Voice API: Gemini Live API
📦 Model: gemini-2.5-flash-preview-native-audio-09-2025
✅ Cached greeting found: greeting_english.pcm
🚀 WebSocket server starting on ws://0.0.0.0:8080/ws
```

---

## ✅ Post-Deployment Verification

### **1. Test Call Flow**
1. **Make a test call** to the voice agent
2. **Verify greeting** plays instantly (<1 second)
3. **Test language detection** (speak in Hindi/English)
4. **Test data collection** (Name + Car Model + Email)
5. **Verify transfer** (after all 3 data points or customer request)

### **2. Monitor Logs**
```bash
# Watch logs in real-time
tail -f logs/python-telephony-8080.log

# Look for:
# ✅ Greeting played from cache
# ✅ Language detection working
# ✅ Data collection working
# ✅ Transfer message played before transfer
# ✅ No warning spam
```

### **3. Check Performance**
- **Response time**: Should be 0.3-0.5 second after user finishes
- **Greeting delay**: Should be <1 second
- **Transfer timing**: Message should play before transfer

---

## 🔄 Rollback Plan

If issues occur, rollback to previous stable release:

```bash
# Stop hybrid agent
fuser -k 8080/tcp 2>/dev/null || pkill -9 -f "PYTHON_PORT=8080" || true
sleep 2

# Switch to stable branch
cd /opt/voiceagent
git checkout v4.4.1-customer-number
git pull origin v4.4.1-customer-number

# Restart stable agent
source venv/bin/activate
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8080.log 2>&1 &

echo "PID: $!"
```

---

## 📊 Monitoring Checklist

After deployment, monitor for:

- [ ] **Greeting plays instantly** (<1 second)
- [ ] **Response times are fast** (0.3-0.5 second)
- [ ] **Language detection works** correctly
- [ ] **Data collection works** (all 3 points)
- [ ] **Transfer message plays** before transfer
- [ ] **No warning spam** in logs
- [ ] **No errors** in logs
- [ ] **Call completion rate** is good

---

## 🆘 Troubleshooting

### **Issue: Service won't start**
```bash
# Check if port is already in use
ss -tulpn | grep :8080

# Check logs for errors
tail -100 logs/python-telephony-8080.log

# Check Python environment
source venv/bin/activate
python3 --version
which python3
```

### **Issue: Greeting not playing**
```bash
# Check if greeting file exists
ls -lh data/cached_audio/greeting_english.pcm

# Check file size (should be 48KB-240KB)
# If missing or corrupted, regenerate:
python3 scripts/generate_greeting.py
```

### **Issue: High response delay**
```bash
# Check logs for VAD issues
tail -f logs/python-telephony-8080.log | grep -i "vad\|delay\|response"

# Check network latency
ping google.com
```

---

## 📝 Notes

- **Port 8080** is the production port - all live calls will use this
- **WebSocket endpoint**: `ws://0.0.0.0:8080/ws`
- **Greeting file**: Must exist at `data/cached_audio/greeting_english.pcm`
- **Logs**: Located at `logs/python-telephony-8080.log`
- **PID**: Save the PID from startup for easy process management

---

**Status**: ✅ Ready for Production Deployment  
**Last Updated**: November 11, 2025


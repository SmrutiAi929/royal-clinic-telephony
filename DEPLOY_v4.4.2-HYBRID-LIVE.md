# Deployment Guide: v4.4.2-hybrid-live to Port 8080

**Date**: November 11, 2025  
**Version**: v4.4.2-hybrid-live  
**Target Port**: 8080 (Production)  
**Branch**: `v4.4.2-hybrid-live`  
**Status**: ✅ Ready for Production Deployment

---

## 🎯 Pre-Deployment Checklist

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
```

### **2. Verify Greeting File Exists**
```bash
cd /opt/voiceagent

# Check if greeting file exists
ls -lh data/cached_audio/greeting_english.pcm

# Expected: 48KB-240KB file
# If missing, generate it (see Step 3)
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

## 🚀 Deployment Steps

### **STEP 1: Pull Latest Code**
```bash
cd /opt/voiceagent

# Fetch latest changes
git fetch origin

# Switch to production branch
git checkout v4.4.2-hybrid-live
git pull origin v4.4.2-hybrid-live

# Verify we're on the right branch
git branch
# Should show: * v4.4.2-hybrid-live

# Verify latest commit
git log --oneline -1
# Should show latest commit from v4.4.2-hybrid-live branch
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

### **STEP 3: Start v4.4.2-hybrid-live Service**
```bash
cd /opt/voiceagent

# Activate virtual environment
source venv/bin/activate

# Start service on port 8080 (default for v4.4.2-hybrid-live branch)
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8080.log 2>&1 &

# Save the PID
echo "PID: $!"
# Note this PID for monitoring

# Wait for startup
sleep 5
```

**Note**: Even though `v4.4.2-hybrid-live` defaults to port 8080, it's good practice to explicitly set `PYTHON_PORT=8080` for clarity.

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
✅ Server listening on ws://0.0.0.0:8080/ws
📞 Ready to accept calls!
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
# ✅ Response times are fast (0.3-0.5 second)
```

### **3. Check Performance**
- **Response time**: Should be 0.3-0.5 second after user finishes
- **Greeting delay**: Should be <1 second
- **Transfer timing**: Message should play before transfer

---

## 🔄 Rollback Plan

If issues occur, rollback to previous stable release:

```bash
# Stop hybrid-live agent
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

### **Issue: Wrong branch**
```bash
# Verify current branch
git branch
# Should show: * v4.4.2-hybrid-live

# If wrong, switch to correct branch
git checkout v4.4.2-hybrid-live
git pull origin v4.4.2-hybrid-live
```

### **Issue: Greeting not playing**
```bash
# Check if greeting file exists
ls -lh data/cached_audio/greeting_english.pcm

# Check file size (should be 48KB-240KB)
# If missing or corrupted, regenerate:
source venv/bin/activate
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

## 📝 Quick Reference Commands

### **Full Deployment (Copy-Paste Ready):**
```bash
# 1. Pull latest code
cd /opt/voiceagent
git fetch origin
git checkout v4.4.2-hybrid-live
git pull origin v4.4.2-hybrid-live

# 2. Stop old process
fuser -k 8080/tcp 2>/dev/null || pkill -9 -f "PYTHON_PORT=8080" || true
sleep 3

# 3. Verify greeting file exists
ls -lh data/cached_audio/greeting_english.pcm || echo "⚠️  Greeting file missing - generate it first!"

# 4. Start service
source venv/bin/activate
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8080.log 2>&1 &

echo "PID: $!"

# 5. Wait and check logs
sleep 5
tail -50 logs/python-telephony-8080.log
```

### **Check Status:**
```bash
# Check if running
ps aux | grep "PYTHON_PORT=8080" | grep -v grep

# Check port
ss -tulpn | grep :8080

# Watch logs
tail -f logs/python-telephony-8080.log
```

### **Stop Service:**
```bash
# Stop gracefully
fuser -k 8080/tcp 2>/dev/null || pkill -9 -f "PYTHON_PORT=8080" || true
```

---

## 🎯 Key Points

- **Branch**: `v4.4.2-hybrid-live` (production branch)
- **Port**: `8080` (default, can be overridden with `PYTHON_PORT`)
- **WebSocket**: `ws://0.0.0.0:8080/ws`
- **Log File**: `logs/python-telephony-8080.log`
- **Greeting File**: `data/cached_audio/greeting_english.pcm` (must exist)

---

**Status**: ✅ Ready for Production Deployment  
**Last Updated**: November 11, 2025


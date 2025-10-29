# Hybrid Agent Deployment Guide (Port 8081)

**Branch:** `v4.4.2-hybrid-greeting`  
**Port:** 8081 (parallel to stable 8080)  
**Endpoint:** `ws://0.0.0.0:8081/wsNew1`

---

## 🎯 What This Release Does

**AUTO-CAPTURE GREETING SYSTEM:**
- **First call**: Gemini generates greeting naturally → captured automatically
- **Subsequent calls**: Cached greeting plays instantly (<1 second!)
- **Zero setup**: No manual audio generation needed
- **Perfect voice**: Same API = consistent voice

---

## 🚀 Quick Deployment (GCP VM)

### Step 1: Stop Old 8081 (If Running)
```bash
# Kill any old process on port 8081
pkill -f "PYTHON_PORT=8081"
sleep 2

# Verify it's gone
ps aux | grep "PYTHON_PORT=8081" | grep -v grep
# Should show nothing
```

### Step 2: Pull Latest Code
```bash
cd /opt/voiceagent

# Fetch and checkout hybrid branch
git fetch origin
git checkout v4.4.2-hybrid-greeting
git pull origin v4.4.2-hybrid-greeting

# Verify we're on the right branch
git branch
# Should show: * v4.4.2-hybrid-greeting
```

### Step 3: Start Hybrid Agent on Port 8081
```bash
# Start service on port 8081
PYTHONUNBUFFERED=1 PYTHON_PORT=8081 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-hybrid.log 2>&1 &

# Get the PID
echo "Hybrid agent PID: $!"

# Wait for startup
sleep 3

# Watch logs
tail -50 logs/python-telephony-hybrid.log
```

---

## ✅ Expected Startup Logs

**BOOTSTRAP MODE (First Deployment):**
```
🐍 Python Telephony Service Configuration - v4.4.0
════════════════════════════════════════════════════════════
🌐 Server: ws://0.0.0.0:8081/wsNew1  ← NEW ENDPOINT!
🤖 Voice API: Gemini Live API

ℹ️  No cached greeting yet - will auto-capture from first call
   First call will bootstrap the cache automatically

🐍 Starting Python Telephony Service with librosa...
🚀 WebSocket server starting on ws://0.0.0.0:8081/wsNew1

✅ Server listening on ws://0.0.0.0:8081/wsNew1
📞 Ready to accept calls!
```

---

## 📞 Testing Steps

### Test 1: First Call (Bootstrap Mode)

**Configure Waybeo:**
```
Webhook: ws://voiceagentindia2.pragyaa.in:8081/wsNew1
```

**Make call and watch logs:**
```bash
tail -f logs/python-telephony-hybrid.log
```

**Expected logs:**
```
[ucid-xxx] 🔄 BOOTSTRAP MODE: No cached greeting yet
[ucid-xxx]    Gemini will generate greeting naturally
[ucid-xxx]    Audio will be auto-captured for future calls

[ucid-xxx] 🤖 Connecting to Gemini Live API
[ucid-xxx] ✅ Gemini session connected and ready

(You hear greeting after 2-3 seconds - normal Gemini speed)

[ucid-xxx] 📦 Greeting captured during bootstrap!
[ucid-xxx]    Transcript: "Hello! Welcome to Dee Emm Mahindra..."
[ucid-xxx]    Audio size: 45234 bytes

✅ Greeting cached for future calls: data/cached_audio/greeting_english.pcm
   Size: 45234 bytes (44.2 KB)
   Future calls will use this cached greeting (instant!)
```

**What you should hear:**
- Greeting after 2-3 seconds (normal)
- Clear Gemini voice
- Natural conversation flow

---

### Test 2: Second Call (Fast Mode!)

**Make another call (same Waybeo webhook)**

**Expected logs:**
```
✅ Cached greeting found: data/cached_audio/greeting_english.pcm

[ucid-yyy] 🎤 Playing cached greeting (English)
[ucid-yyy]    Input: 45234 bytes (44.2 KB)
[ucid-yyy]    Output: 9600 samples @ 8kHz = 1.20s
[ucid-yyy] ✅ Greeting (English, cached) playback complete
```

**What you should hear:**
- **Instant greeting!** (<1 second after call connects)
- **Same voice** as first call (perfect consistency)
- Natural conversation flow

---

## 🔍 Verification Checklist

After deployment:

- [ ] Port 8080 still running (stable)
- [ ] Port 8081 started successfully (hybrid)
- [ ] Logs show `/wsNew1` endpoint
- [ ] Logs show "will auto-capture" message
- [ ] First call captures greeting
- [ ] Cached greeting file created
- [ ] Second call plays cached greeting instantly

---

## 📊 Architecture

```
GCP VM:
├─ Port 8080 (Stable - v4.4.1-customer-number)
│  ├─ Endpoint: ws://0.0.0.0:8080/ws
│  ├─ Status: Production, customer number capture
│  └─ Log: logs/python-telephony.log
│
└─ Port 8081 (Hybrid - v4.4.2-hybrid-greeting)
   ├─ Endpoint: ws://0.0.0.0:8081/wsNew1
   ├─ Status: Testing, auto-capture greeting
   ├─ Log: logs/python-telephony-hybrid.log
   └─ Cache: data/cached_audio/greeting_english.pcm
```

---

## 🐛 Troubleshooting

### Issue: Port already in use
```bash
pkill -f "PYTHON_PORT=8081"
sleep 2
# Try starting again
```

### Issue: No cached greeting created
```bash
# Check if directory exists
ls -la data/cached_audio/

# Check logs for capture
grep "captured" logs/python-telephony-hybrid.log

# Check if file was created
ls -lh data/cached_audio/greeting_english.pcm
```

### Issue: Cached greeting not playing
```bash
# Check file exists and has content
ls -lh data/cached_audio/greeting_english.pcm

# Check logs for playback
grep "Playing cached greeting" logs/python-telephony-hybrid.log
```

---

## 🔄 Rollback (If Needed)

If hybrid has issues, stable on 8080 is unaffected:

```bash
# Just stop the 8081 service
pkill -f "PYTHON_PORT=8081"

# Production on 8080 keeps running
ps aux | grep "PYTHON_PORT=8080"
```

---

## 📝 Next Steps After Testing

1. **Verify both calls work** (bootstrap + fast)
2. **Compare with stable** (8080 vs 8081)
3. **Check greeting quality** (voice consistency)
4. **Validate full conversation flow**
5. **Decide**: Keep hybrid or rollback to stable

---

**Ready to deploy hybrid to port 8081!** 🚀


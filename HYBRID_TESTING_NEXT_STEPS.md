# Hybrid Agent Testing - Next Steps

**Current Status**: ✅ Fixes Completed - Ready for Testing  
**Branch**: `v4.4.2-hybrid-greeting`  
**Port**: 8081 (parallel to stable 8080)

---

## 🎯 Testing Goal

**Primary Objective**: Verify that cached greeting eliminates the 1-2 second delay and provides instant greeting response.

**Expected Results**:
- ✅ First call: Auto-captures greeting (2-3 sec delay - normal)
- ✅ Second call: Instant greeting (<1 sec) from cache
- ✅ No corrupted greeting ("is this" issue)
- ✅ Complete conversation flow works

---

## 📋 Step-by-Step Testing Plan

### **STEP 1: Verify Current Status** ✅

**Check if hybrid agent is running:**
```bash
# SSH to GCP VM
ssh info@voiceagentindia2.pragyaa.in

# Check if port 8081 is running
ps aux | grep "PYTHON_PORT=8081" | grep -v grep

# Check if port 8080 is still running (stable)
ps aux | grep "PYTHON_PORT=8080" | grep -v grep
```

**Check cached greeting file:**
```bash
cd /opt/voiceagent

# Check if greeting file exists
ls -lh data/cached_audio/greeting_english.pcm

# Expected output:
# - If file exists: Should show 48KB-240KB file
# - If file missing: "No such file or directory" (will trigger bootstrap)
```

**Expected file size**: 48KB - 240KB (1-5 seconds of audio)

---

### **STEP 2: Clean Up Corrupted Greeting (If Needed)** 🧹

**If greeting file exists but is corrupted (too small/large):**

```bash
cd /opt/voiceagent

# Check file size
ls -lh data/cached_audio/greeting_english.pcm

# If file is < 24KB or > 480KB, delete it to trigger bootstrap:
rm data/cached_audio/greeting_english.pcm

# Also remove backup if exists
rm -f data/cached_audio/greeting_english.pcm.backup

# Verify deleted
ls -lh data/cached_audio/greeting_english.pcm
# Should show: "No such file or directory"
```

**Why delete?** The validation code will reject corrupted files, but it's cleaner to delete and let auto-capture create a fresh one.

---

### **STEP 3: Deploy Latest Code** 🚀

**Pull latest fixes:**
```bash
cd /opt/voiceagent

# Make sure we're on hybrid branch
git fetch origin
git checkout v4.4.2-hybrid-greeting
git pull origin v4.4.2-hybrid-greeting

# Verify branch
git branch
# Should show: * v4.4.2-hybrid-greeting

# Verify latest commit has fixes
git log --oneline -5
# Should see recent commits with greeting validation fixes
```

---

### **STEP 4: Restart Hybrid Agent** 🔄

**Stop old process (if running):**
```bash
# Kill any process on port 8081
pkill -f "PYTHON_PORT=8081"

# Wait a moment
sleep 2

# Verify it's stopped
ps aux | grep "PYTHON_PORT=8081" | grep -v grep
# Should show nothing
```

**Start hybrid agent:**
```bash
cd /opt/voiceagent

# Activate venv (if needed)
source venv/bin/activate

# Start hybrid agent on port 8081
PYTHONUNBUFFERED=1 PYTHON_PORT=8081 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8081.log 2>&1 &

# Get PID
echo "Hybrid agent PID: $!"

# Wait for startup
sleep 3

# Check logs
tail -50 logs/python-telephony-8081.log
```

**Expected startup logs:**

**If NO cached greeting (bootstrap mode):**
```
ℹ️  No cached greeting yet - will auto-capture from first call
   First call will bootstrap the cache automatically

🐍 Starting Python Telephony Service with librosa...
🚀 WebSocket server starting on ws://0.0.0.0:8081/wsNew1
✅ Server listening on ws://0.0.0.0:8081/wsNew1
📞 Ready to accept calls!
```

**If cached greeting EXISTS:**
```
✅ Cached greeting found: data/cached_audio/greeting_english.pcm
✅ Loaded greeting: 45234 bytes (44.2 KB)
    Duration: ~1.9s

🐍 Starting Python Telephony Service with librosa...
🚀 WebSocket server starting on ws://0.0.0.0:8081/wsNew1
✅ Server listening on ws://0.0.0.0:8081/wsNew1
📞 Ready to accept calls!
```

---

### **STEP 5: Configure Telephony Provider** 📞

**Update Waybeo webhook to point to port 8081:**

**Option A: Test Number (Recommended)**
- Create a new test number in Waybeo
- Set webhook: `ws://voiceagentindia2.pragyaa.in:8081/wsNew1`
- Keep production number on port 8080

**Option B: Temporary Switch (For Testing)**
- Update existing number temporarily
- Webhook: `ws://voiceagentindia2.pragyaa.in:8081/wsNew1`
- Switch back to 8080 after testing

---

### **STEP 6: Test Call #1 (Bootstrap Mode)** 🧪

**If no cached greeting exists, this call will auto-capture it.**

**Make a test call and watch logs:**
```bash
# On GCP VM, watch logs in real-time
tail -f logs/python-telephony-8081.log
```

**Expected logs during call:**
```
[ucid-xxx] 📞 New session created
[ucid-xxx] 📞 Customer number: +91XXXXXXXXXX
[ucid-xxx] 🎬 Call started

[ucid-xxx] 🔄 BOOTSTRAP MODE: No cached greeting yet
[ucid-xxx]    Gemini will generate greeting naturally
[ucid-xxx]    Audio will be auto-captured for future calls

[ucid-xxx] 🤖 Connecting to Gemini Live API
[ucid-xxx] ✅ Gemini session connected and ready

(Greeting plays after 2-3 seconds - normal Gemini speed)

[ucid-xxx] 📦 Greeting captured during bootstrap!
[ucid-xxx]    Transcript: "Namaskar... Welcome to Dee Emm Mahindra dealer... How may I help you today?"
[ucid-xxx]    Audio size: 45234 bytes

✅ Greeting cached for future calls: data/cached_audio/greeting_english.pcm
   Size: 45234 bytes (44.2 KB)
   Duration: ~1.9s
   Future calls will use this cached greeting (instant!)
```

**What you should hear:**
- ✅ Greeting after 2-3 seconds (normal - Gemini generating)
- ✅ Clear, natural voice
- ✅ Complete greeting: "Namaskar... Welcome to Dee Emm Mahindra dealer... How may I help you today?"

**After call ends, verify file was created:**
```bash
ls -lh data/cached_audio/greeting_english.pcm
# Should show: ~44-48 KB file
```

---

### **STEP 7: Test Call #2 (Fast Mode!)** ⚡

**This call should play cached greeting instantly.**

**Make another test call and watch logs:**
```bash
tail -f logs/python-telephony-8081.log
```

**Expected logs:**
```
[ucid-yyy] 📞 New session created
[ucid-yyy] 🎬 Call started

✅ Loaded greeting: 45234 bytes (44.2 KB)
    Duration: ~1.9s

[ucid-yyy] 🎤 Playing cached greeting (English)
[ucid-yyy]    Input: 45234 bytes (44.2 KB)
[ucid-yyy]    Output: 9600 samples @ 8kHz = 1.20s
[ucid-yyy] ✅ Greeting (English, cached) playback complete

(Greeting plays IMMEDIATELY - <1 second!)
```

**What you should hear:**
- ✅ **INSTANT greeting!** (<1 second after call connects)
- ✅ Same voice as first call (perfect consistency)
- ✅ No delay waiting for Gemini API
- ✅ Natural conversation flow continues

---

### **STEP 8: Verify Complete Flow** ✅

**Test full conversation:**
1. ✅ Greeting plays (instant or normal depending on cache)
2. ✅ Language detection works (switches to customer's language)
3. ✅ Data collection works (Name, Car Model, Email)
4. ✅ Confirmation works (agent confirms each detail)
5. ✅ Transfer works (after all 3 data points collected)
6. ✅ No duplicate greetings
7. ✅ No "is this" corrupted audio

**Monitor logs for any errors:**
```bash
tail -f logs/python-telephony-8081.log | grep -i "error\|warning\|⚠️\|❌"
```

---

## 🔍 Troubleshooting

### **Issue: Greeting file validation fails**

**Symptoms**: Logs show "Greeting file too small" or "too large"

**Fix:**
```bash
# Delete corrupted file
rm data/cached_audio/greeting_english.pcm

# Restart agent to trigger bootstrap
pkill -f "PYTHON_PORT=8081"
# Then restart (see STEP 4)
```

---

### **Issue: Auto-capture doesn't work**

**Symptoms**: First call doesn't capture greeting

**Check:**
```bash
# Check logs for capture messages
grep -i "capture\|bootstrap" logs/python-telephony-8081.log

# Check if file was created
ls -lh data/cached_audio/greeting_english.pcm
```

**Fix**: Ensure `session.capturing_greeting = True` is set (should happen automatically if no cached greeting exists)

---

### **Issue: Still hearing "is this" or corrupted greeting**

**Symptoms**: Cached greeting plays but sounds wrong

**Fix:**
```bash
# Delete corrupted file
rm data/cached_audio/greeting_english.pcm

# Restart agent
pkill -f "PYTHON_PORT=8081"
# Then restart

# Make new call to regenerate
```

**The validation should now prevent this**, but if it happens, delete and regenerate.

---

### **Issue: Second call still has delay**

**Symptoms**: Cached greeting exists but still takes 2-3 seconds

**Check:**
```bash
# Verify file exists and is valid
ls -lh data/cached_audio/greeting_english.pcm

# Check logs for "Playing cached greeting"
grep "Playing cached greeting" logs/python-telephony-8081.log
```

**Possible causes**:
- File not being loaded (check logs)
- File validation failing (check file size)
- Code not on latest version (pull latest)

---

## ✅ Success Criteria

**Test is successful if:**
- ✅ First call auto-captures greeting correctly
- ✅ Second call plays cached greeting instantly (<1 sec)
- ✅ No corrupted audio ("is this" issue)
- ✅ Complete conversation flow works
- ✅ Data collection works (Name, Car Model, Email)
- ✅ Transfer works correctly
- ✅ No duplicate greetings

---

## 📊 Performance Comparison

**Expected results:**

| Metric | Stable (8080) | Hybrid (8081) |
|--------|---------------|---------------|
| **Greeting Delay** | 1-2 seconds | <1 second (cached) |
| **Voice Consistency** | Dynamic | Consistent (cached) |
| **API Calls** | Every call | First call only |
| **Response Quality** | High | High |

---

## 🎯 Next Actions After Testing

**If testing successful:**
1. ✅ Run 10-20 test calls to verify stability
2. ✅ Compare performance metrics (8080 vs 8081)
3. ✅ Verify no regressions
4. ✅ Consider promoting hybrid to production (8080)

**If issues found:**
1. ✅ Document issues
2. ✅ Fix and test again
3. ✅ Keep stable (8080) running in production

---

**Ready to test!** 🚀

**Current Status**: Code fixes complete, ready for deployment and testing.















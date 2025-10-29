# Hybrid Agent - Parallel Deployment Guide

**Version**: v4.4.2-hybrid-greeting  
**Status**: 🧪 TESTING (Parallel to Production)  
**Ports**: 8080 (stable) + 8081 (hybrid testing)

---

## 🎯 **What This Does**

### **Hybrid Agent Benefits:**
- ⚡ **Instant greeting** (<1 second vs 2-3 seconds)
- 🎤 **Pre-recorded audio** (consistent quality)
- 🧠 **Gemini for dynamic content** (smart responses)
- 📉 **Reduced API load** (greeting doesn't hit API)

### **Parallel Deployment Strategy:**
```
Port 8080: v4.4.0-stable      ← Production (keep running)
Port 8081: v4.4.2-hybrid       ← Testing (new deployment)
```

**Benefits:**
- ✅ Zero risk to production
- ✅ Side-by-side comparison
- ✅ Easy rollback (just stop 8081)
- ✅ Test without affecting live calls

---

## 📋 **Implementation Steps**

### **PHASE 1: Generate Greeting Audio** 🎤

**On your local machine:**

```bash
cd /Users/gulshan/Cursor/singleinterfaceVoiceAgent2.0

# Switch to hybrid branch
git checkout v4.4.2-hybrid-greeting
git pull origin v4.4.2-hybrid-greeting

# Generate greeting audio
python3 scripts/generate_greeting.py
```

**Expected output:**
```
🎤 Greeting Audio Generator for Hybrid Agent
✅ API Key: AIza...xyz
✅ Model: gemini-2.0-flash-exp
📝 Generating greeting:
   "Hello! Welcome to Dee Emm Mahindra dealer. How may I help you today?"
🔊 Vocal style: Warm Indian English, professional tone
✅ Audio generated
✅ Saved successfully

📋 NEXT STEPS:
1. TEST AUDIO LOCALLY...
2. DEPLOY TO GCP VM...
```

**Verify greeting sounds correct:**
```bash
# Play locally (if you have ffplay)
ffplay -f s16le -ar 24000 -ac 1 data/cached_audio/greeting_english.pcm

# OR convert to WAV
ffmpeg -f s16le -ar 24000 -ac 1 -i data/cached_audio/greeting_english.pcm greeting_test.wav
aplay greeting_test.wav
```

✅ **Verify it says:** "Hello! Welcome to Dee Emm Mahindra dealer. How may I help you today?"  
❌ **Should NOT sound like:** "is this" or anything garbled

---

### **PHASE 2: Deploy to GCP VM** 🚀

**Copy files to GCP VM:**

```bash
# From your local machine

# 1. Copy greeting audio
scp data/cached_audio/greeting_english.pcm \\
    info@your-gcp-vm:/opt/voiceagent/data/cached_audio/

# 2. SSH to VM
ssh info@your-gcp-vm
```

**On GCP VM:**

```bash
cd /opt/voiceagent

# Pull hybrid branch
git fetch origin
git checkout v4.4.2-hybrid-greeting
git pull origin v4.4.2-hybrid-greeting

# Verify greeting file exists
ls -lh data/cached_audio/greeting_english.pcm

# Should show: ~40-60 KB file

# Start hybrid agent on port 8081
PYTHONUNBUFFERED=1 PYTHON_PORT=8081 nohup python3 \\
  src/server/telephony-python/main.py > logs/python-telephony-hybrid.log 2>&1 &

# Get PID
echo $!

# Watch logs
tail -f logs/python-telephony-hybrid.log
```

**Expected startup logs:**
```
✅ Cached audio directory: data/cached_audio
🎤 Audio Configuration:
   Input: 8kHz (telephony) → 16kHz (Gemini)
   Output: 24kHz (Gemini) → 8kHz (telephony)

🐍 Starting Python Telephony Service with librosa...
🚀 WebSocket server starting on ws://0.0.0.0:8081/ws

✅ Server listening on ws://0.0.0.0:8081/ws
📞 Ready to accept calls!
```

---

### **PHASE 3: Configure Telephony to Use Port 8081** 📞

**You need to update your telephony provider (Waybeo) to route test calls to port 8081.**

**Option A: Create a New Test Number** (RECOMMENDED)
- Configure a separate phone number
- Point it to `your-vm:8081`
- Keep production on `your-vm:8080`

**Option B: Temporarily Switch Production** (NOT RECOMMENDED)
- Update existing number to port 8081
- Test hybrid agent
- Switch back to 8080 after testing

---

### **PHASE 4: Test Hybrid Agent** 🧪

**Make a test call to the number configured for port 8081**

**Watch logs:**
```bash
tail -f logs/python-telephony-hybrid.log
```

**Expected logs:**
```
[ucid-xxx] 📞 New session created
[ucid-xxx] 🎬 Call started
✅ Loaded greeting: 45234 bytes (44.2 KB)
[ucid-xxx] 🎤 Playing cached greeting (English)
[ucid-xxx]    Input: 45234 bytes (44.2 KB)
[ucid-xxx]    Output: 9600 samples @ 8kHz = 1.20s
[ucid-xxx] 📤 Chunk 1/6 sent
[ucid-xxx] 📤 Chunk 6/6 sent
[ucid-xxx] ✅ Greeting (English, cached) playback complete

[ucid-xxx] 🤖 Connecting to Gemini Live API
[ucid-xxx] ✅ Gemini session connected and ready
[ucid-xxx] 🎤 User:  Hello
[ucid-xxx] 🤖 Assistant: Sure, I'll be happy to help! May I know your name please?
```

---

## 🔍 **What to Verify**

### **✅ Success Indicators:**

1. **Instant Greeting:**
   - Call connects
   - Hear greeting within **1 second** (not 2-3 seconds!)
   - Greeting is clear and complete
   - "Hello! Welcome to Dee Emm Mahindra dealer..."

2. **No Duplicate Greeting:**
   - Gemini does **NOT** repeat greeting
   - When you say "Hello", Gemini asks for your name
   - Conversation flows naturally

3. **Normal Call Flow:**
   - Name → Car → Email → Transfer
   - All data collected correctly
   - No stuck turns or hangs

---

### **❌ Issues to Watch For:**

| Issue | Symptom | Solution |
|-------|---------|----------|
| **Greeting sounds wrong** | "is this" or garbled | Regenerate greeting audio |
| **No greeting heard** | Silence, then Gemini greets | Check file exists + permissions |
| **Duplicate greeting** | Hear greeting twice | Check Gemini instructions |
| **Call stuck after greeting** | Greeting plays, then hangs | Check Gemini connection logs |

---

## 📊 **Compare Performance**

### **Side-by-Side Test:**

**Call Port 8080 (Stable):**
```
[Connect] → [2-3 sec delay] → [Gemini greeting] → "Hello! Welcome..."
```

**Call Port 8081 (Hybrid):**
```
[Connect] → [<1 sec] → [Cached greeting] → "Hello! Welcome..."
```

**Expected improvement:** **1-2 seconds faster greeting!**

---

## 🔧 **Troubleshooting**

### **Issue: "Cached audio directory not found"**

```bash
# Create directory
mkdir -p /opt/voiceagent/data/cached_audio

# Copy greeting again
scp data/cached_audio/greeting_english.pcm \\
    info@your-gcp-vm:/opt/voiceagent/data/cached_audio/

# Verify
ls -lh /opt/voiceagent/data/cached_audio/greeting_english.pcm
```

---

### **Issue: "No cached greeting available - Gemini will greet"**

**Check file exists:**
```bash
ls -lh data/cached_audio/greeting_english.pcm
```

**If missing:**
- Generate locally: `python3 scripts/generate_greeting.py`
- Copy to VM: `scp ... vm:/opt/voiceagent/data/cached_audio/`

---

### **Issue: Greeting sounds corrupted**

**Regenerate with different model:**
```bash
# Edit scripts/generate_greeting.py
# Change: GEMINI_MODEL = 'gemini-2.0-flash-exp'
# To: GEMINI_MODEL = 'gemini-1.5-flash'

# Regenerate
python3 scripts/generate_greeting.py

# Copy to VM
scp data/cached_audio/greeting_english.pcm vm:/opt/voiceagent/data/cached_audio/
```

---

### **Issue: Call hangs after greeting**

**Check Gemini connection:**
```bash
# Watch logs for Gemini connection errors
tail -100 logs/python-telephony-hybrid.log | grep -i "gemini\|error"

# Common issue: API key not set
echo $GEMINI_API_KEY  # Should show your key
```

---

## 🎯 **Next Steps After Testing**

### **If Hybrid Works Well:**

1. ✅ Test with 10-20 calls
2. ✅ Verify no issues
3. ✅ Compare performance with stable
4. ✅ Decide: Promote hybrid to production?

**To promote hybrid to production:**
```bash
# Stop stable on 8080
pkill -f "PYTHON_PORT=8080"

# Start hybrid on 8080 (production port)
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 nohup python3 \\
  src/server/telephony-python/main.py > logs/python-telephony.log 2>&1 &
```

---

### **If Issues Found:**

1. ✅ Keep stable running on 8080
2. ✅ Debug hybrid on 8081
3. ✅ Iterate until fixed
4. ✅ Test again

**To stop hybrid (no impact on production):**
```bash
# Find hybrid process
ps aux | grep "PYTHON_PORT=8081"

# Kill it
pkill -f "PYTHON_PORT=8081"

# Production on 8080 keeps running!
```

---

## 🔄 **Full Rollback (If Needed)**

**Return to stable on 8080:**
```bash
# Stop hybrid
pkill -f "PYTHON_PORT=8081"

# Verify stable is still running on 8080
ps aux | grep "PYTHON_PORT=8080"

# If stable stopped, restart it
git checkout v4.4.0-stable
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 nohup python3 \\
  src/server/telephony-python/main.py > logs/python-telephony.log 2>&1 &
```

---

## 📝 **Current Status**

| Port | Version | Status | Purpose |
|------|---------|--------|---------|
| **8080** | v4.4.0-stable | 🟢 Running | Production |
| **8081** | v4.4.2-hybrid | 🧪 Testing | Hybrid agent test |

---

## 🎉 **Success Criteria**

✅ **Must Have:**
- [ ] Greeting plays within 1 second
- [ ] Greeting sounds clear and correct
- [ ] No duplicate greeting from Gemini
- [ ] Normal conversation flow works
- [ ] All data collected (name, car, email)
- [ ] Call transfer works

✅ **Performance Target:**
- [ ] 1-2 seconds faster than stable
- [ ] No increase in errors
- [ ] Better user experience

---

**Ready to test? Follow the steps above!** 🚀


# Hybrid Agent - Immediate Deployment Steps

**Current Status on GCP VM:**
- ✅ Cached greeting file exists: `greeting_english.pcm` (45KB)
- ⚠️  File size: 45KB (below 48KB minimum threshold)
- 🔄 Validation will auto-reject and trigger bootstrap mode

---

## 🎯 **Recommended Action**

Since the file is below the 48KB threshold, it will be automatically rejected by validation. We have two options:

### **Option A: Let Validation Handle It (Recommended)** ✅
- Validation will detect the file is too small
- Will automatically trigger bootstrap mode
- First call will regenerate a fresh greeting
- No manual intervention needed

### **Option B: Delete File Proactively** (Cleaner)
- Delete the file before starting
- Ensures clean bootstrap mode
- More predictable first call behavior

---

## 🚀 **Quick Deployment Commands**

**On GCP VM, run these commands:**

```bash
cd /opt/voiceagent

# 1. OPTIONAL: Delete existing greeting (to ensure clean bootstrap)
rm data/cached_audio/greeting_english.pcm
echo "✅ Deleted old greeting (will auto-regenerate)"

# 2. Pull latest code with fixes
git fetch origin
git checkout v4.4.2-hybrid-greeting
git pull origin v4.4.2-hybrid-greeting

# Verify branch
git branch
# Should show: * v4.4.2-hybrid-greeting

# 3. Stop old hybrid agent (if running)
pkill -f "PYTHON_PORT=8081"
sleep 2

# Verify stopped
ps aux | grep "PYTHON_PORT=8081" | grep -v grep
# Should show nothing

# 4. Start hybrid agent on port 8081
PYTHONUNBUFFERED=1 PYTHON_PORT=8081 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8081.log 2>&1 &

# Get PID
echo "Hybrid agent PID: $!"

# 5. Wait for startup and check logs
sleep 3
tail -50 logs/python-telephony-8081.log
```

---

## ✅ **Expected Startup Logs**

### **If greeting file was deleted (clean bootstrap):**
```
ℹ️  No cached greeting yet - will auto-capture from first call
   First call will bootstrap the cache automatically

🐍 Starting Python Telephony Service with librosa...
🚀 WebSocket server starting on ws://0.0.0.0:8081/wsNew1
✅ Server listening on ws://0.0.0.0:8081/wsNew1
📞 Ready to accept calls!
```

### **If greeting file exists but is rejected (45KB < 48KB):**
```
⚠️  Greeting file size suspicious (46080 bytes) - might be corrupted
    Expected: 48000-240000 bytes
ℹ️  No cached greeting yet - will auto-capture from first call
   First call will bootstrap the cache automatically

🐍 Starting Python Telephony Service with librosa...
🚀 WebSocket server starting on ws://0.0.0.0:8081/wsNew1
✅ Server listening on ws://0.0.0.0:8081/wsNew1
📞 Ready to accept calls!
```

---

## 📞 **Testing Steps**

### **Step 1: First Call (Bootstrap Mode)**

**Make a test call and watch logs:**
```bash
tail -f logs/python-telephony-8081.log
```

**Expected behavior:**
- ✅ Greeting plays after 2-3 seconds (normal Gemini speed)
- ✅ Logs show: `🔄 BOOTSTRAP MODE: No cached greeting yet`
- ✅ After greeting completes, logs show: `📦 Greeting captured during bootstrap!`
- ✅ New greeting file created (~48KB-60KB)

**Verify file was created:**
```bash
ls -lh data/cached_audio/greeting_english.pcm
# Should show: ~48-60 KB file (larger than 45KB)
```

---

### **Step 2: Second Call (Fast Mode!)**

**Make another test call:**

**Expected behavior:**
- ✅ **INSTANT greeting!** (<1 second after call connects)
- ✅ Logs show: `✅ Loaded greeting: XX bytes`
- ✅ Logs show: `🎤 Playing cached greeting (English)`
- ✅ Same voice as first call (perfect consistency)

**What you should hear:**
- ✅ Greeting plays immediately (<1 sec)
- ✅ No delay waiting for Gemini API
- ✅ Natural conversation flow continues

---

## 🔍 **Monitoring Commands**

**Watch logs in real-time:**
```bash
tail -f logs/python-telephony-8081.log
```

**Filter for greeting-related logs:**
```bash
tail -f logs/python-telephony-8081.log | grep -i "greeting\|bootstrap\|cache"
```

**Check for errors:**
```bash
tail -f logs/python-telephony-8081.log | grep -i "error\|warning\|⚠️\|❌"
```

**Verify process is running:**
```bash
ps aux | grep "PYTHON_PORT=8081" | grep -v grep
```

---

## ✅ **Success Criteria**

**Test is successful if:**
- ✅ First call auto-captures greeting (2-3 sec delay - normal)
- ✅ Second call plays cached greeting instantly (<1 sec)
- ✅ New greeting file is 48KB+ (properly validated)
- ✅ No corrupted audio ("is this" issue)
- ✅ Complete conversation flow works
- ✅ No duplicate greetings

---

## 🐛 **If Issues Occur**

### **Issue: File still too small after capture**
```bash
# Check file size
ls -lh data/cached_audio/greeting_english.pcm

# If still < 48KB, delete and try again
rm data/cached_audio/greeting_english.pcm
# Make another call to regenerate
```

### **Issue: Validation rejects file**
This is expected behavior - validation is working correctly. Just make another call to regenerate.

### **Issue: Cached greeting not playing**
```bash
# Check logs for validation messages
grep -i "suspicious\|too small\|too large" logs/python-telephony-8081.log

# Check file size
ls -lh data/cached_audio/greeting_english.pcm
```

---

**Ready to deploy!** 🚀

Run the deployment commands above, then make a test call to verify everything works.















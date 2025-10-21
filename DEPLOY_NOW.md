# 🚀 Quick Deploy - Python Telephony Service

## What Was Fixed

### ✅ Issue 1: Logs Not Appearing in Real-Time
**Problem:** Logs only appeared after pressing Ctrl+C  
**Cause:** Python output buffering  
**Fix:** Use `PYTHONUNBUFFERED=1` environment variable

### ✅ Issue 2: False Error Messages
**Problem:** Hundreds of `❌ Error processing client message: sent 1000 (OK)` messages  
**Cause:** Normal WebSocket close (code 1000) being logged as errors  
**Fix:** Suppress code 1000 (normal close), show as `🔌 Connection closed normally`

### ✅ Issue 3: Duplicate Transcript Saves
**Problem:** Transcript saved twice (once during transfer, once at cleanup)  
**Cause:** No flag to track if transcript was already saved  
**Fix:** Added `transcript_saved` flag to prevent duplicate saves

---

## 🎯 Deploy on GCP VM

### Option 1: One-Command Deploy (Recommended)

```bash
cd /opt/voiceagent
git pull origin v4.3.5-python-librosa
chmod +x deploy-python-telephony.sh
./deploy-python-telephony.sh
```

**This script will:**
- Pull latest code
- Install/update dependencies
- Stop old service
- Start with real-time logging
- Verify service is running

### Option 2: Manual Deploy

```bash
cd /opt/voiceagent

# Pull latest code
git pull origin v4.3.5-python-librosa

# Activate venv
source venv/bin/activate

# Install dependencies (if needed)
pip install -r src/server/telephony-python/requirements.txt

# Stop old service
pkill -f "python3 src/server/telephony-python/main.py"
sudo fuser -k 8080/tcp

# Start with PYTHONUNBUFFERED for real-time logs
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 nohup python3 src/server/telephony-python/main.py > logs/python-telephony.log 2>&1 &

# Get PID
echo "PID: $!"

# Watch logs (should show immediately now!)
tail -f logs/python-telephony.log
```

---

## ✅ Verify Deployment

### Check Process
```bash
ps aux | grep python3 | grep telephony
```

### Check Port
```bash
sudo netstat -tlnp | grep 8080
```

### Watch Logs
```bash
tail -f logs/python-telephony.log
```

**You should see startup messages immediately:**
```
🐍 Python Telephony Service Configuration
============================================================
🌐 Server: ws://0.0.0.0:8080/ws
...
✅ Server listening on ws://0.0.0.0:8080/ws
📞 Ready to accept calls!
```

---

## 🧪 Test Call

1. **Call your Waybeo number**
2. **Watch logs in real-time** - they should appear as you speak
3. **Expected logs:**

```
[abc123...] 📞 New session created
[abc123...] 🎬 Call started
[abc123...] 🤖 Connected to VoiceAgent Realtime API
[abc123...] 📤 Session configuration sent
[abc123...] 📝 User said: Hello
[abc123...] 📝 User said: I want to buy a car
...
```

4. **Complete data collection** (name, car model, email)
5. **Agent should transfer** and you'll see:

```
[abc123...] 🔄 Transfer call requested: data_collected
[abc123...] 📞 Initiating Waybeo transfer (reason: data_collected)
[abc123...] 📄 Transcript saved: call_abc123_..._transcript.json
[abc123...] 📋 Processing queue entry created: call_abc123_..._queue.json
[abc123...] 💾 Transcript saved before transfer
[abc123...] ✅ Waybeo transfer successful
[abc123...] 🤖 Closed OpenAI connection after transfer
[abc123...] 🔌 Connection closed normally
[abc123...] ⏱️  Total call duration: 71345ms
[abc123...] ℹ️  Transcript already saved during transfer  ← No duplicate!
[abc123...] ✅ Session cleaned up
```

**Notice:**
- ✅ Logs appear in **real-time**
- ✅ **No false error messages** (just "Connection closed normally")
- ✅ **No duplicate transcript saves** ("Transcript already saved during transfer")

---

## 📋 Check Transcript Format

```bash
# Find the latest transcript
ls -lht data/calls/call_*_transcript.json | head -1

# View it (replace with actual filename)
cat data/calls/call_abc123_..._transcript.json | jq '.'
```

**Expected format:**
```json
{
  "call_id": "abc123...",
  "timestamp": "2025-10-21T...",
  "call_start_time": 1761042071706,
  "call_end_time": 1761042078255,
  "call_duration": 6549,
  "conversation": [
    {
      "timestamp": "2025-10-21T...",
      "speaker": "user",
      "text": "Hello",
      "event_type": "transcription_completed"
    },
    {
      "timestamp": "2025-10-21T...",
      "speaker": "assistant",
      "text": "Hi! How can I help you today?",
      "event_type": "response_audio_transcript_done"
    }
  ],
  "simple_transcripts": [...],
  "current_sales_data": {...},
  "analytics": {...}
}
```

This format matches TypeScript exactly, so **queue processor and webhooks should work perfectly!**

---

## 🛑 Stop Service

```bash
pkill -f "python3 src/server/telephony-python/main.py"
```

---

## 📚 More Info

- **Deployment Details:** See `deploy-python-telephony.sh`
- **Logging Details:** See `PYTHON_NOHUP_GUIDE.md`
- **Full Documentation:** See `PYTHON_TELEPHONY_DEPLOYMENT.md`

---

## ❓ Questions About nohup & Ctrl+C?

**Q: Does Ctrl+C stop the service?**  
**A:** NO! When you run with `nohup ... &`, pressing Ctrl+C only stops the foreground command (like `tail -f`). The Python service keeps running in the background.

**Q: How do I actually stop it?**  
**A:** Use `pkill -f "python3 src/server/telephony-python/main.py"`

**Q: Why do logs only show after Ctrl+C?**  
**A:** Python buffers output by default. Using `PYTHONUNBUFFERED=1` fixes this!

---

## ✅ All Fixed!

The Python telephony service now:
- ✅ Shows logs in **real-time**
- ✅ No **false error** messages
- ✅ No **duplicate** transcript saves
- ✅ **Perfect** transcript format for queue processor
- ✅ Handles **transfers** correctly
- ✅ Handles **hangups** correctly

**Ready to deploy and test!** 🚀


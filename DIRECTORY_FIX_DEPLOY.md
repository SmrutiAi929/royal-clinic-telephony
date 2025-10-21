# 🔧 Directory Structure Fix - Deployment Guide

## ✅ What Was Fixed

**CRITICAL:** Python telephony was saving files to the wrong directories, preventing the queue processor from finding and processing transcripts.

### Before (Wrong):
```
data/calls/call_abc123_..._transcript.json  ❌ Queue processor doesn't look here
data/calls/call_abc123_..._queue.json       ❌ Queue processor doesn't look here
```

### After (Correct):
```
data/transcripts/call_abc123_..._transcript.json  ✅ Queue processor finds this
data/processing/call_abc123_..._queue.json        ✅ Queue processor finds this
```

---

## 🚀 Deploy on GCP VM

```bash
# 1. Stop Python telephony
cd /opt/voiceagent
pkill -f "python3 src/server/telephony-python/main.py"

# 2. Pull latest code
git pull origin v4.3.5-python-librosa

# 3. Verify directories exist (will be auto-created, but check)
ls -la data/

# 4. Start Python telephony
source venv/bin/activate
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 nohup python3 src/server/telephony-python/main.py > logs/python-telephony.log 2>&1 &

# 5. Watch logs to confirm new directories
tail -f logs/python-telephony.log
```

---

## 📋 Expected Startup Logs

Look for these lines showing the correct directories:

```
🐍 Python Telephony Service Configuration
============================================================
🌐 Server: ws://0.0.0.0:8080/ws
🤖 Model: gpt-realtime
🎵 Audio: 8000Hz ↔ 24000Hz (librosa)
📞 Call Transfer: ✅ Enabled
📁 Transcripts: data/transcripts  ← NEW!
📁 Queue: data/processing          ← NEW!
============================================================
```

---

## ✅ Verify Fix After Test Call

After making a test call, verify files are in correct locations:

```bash
# Check transcript file location
ls -lh data/transcripts/call_*_transcript.json | tail -1

# Check queue file location
ls -lh data/processing/call_*_queue.json | tail -1

# Old directory should be empty (or have old files)
ls -lh data/calls/ | tail -5
```

---

## 📊 Expected Call Flow

```
1. Call comes in → Python telephony handles it
2. Transfer happens
3. Files saved:
   ✅ data/transcripts/call_abc123_..._transcript.json
   ✅ data/processing/call_abc123_..._queue.json
4. Queue processor picks up from data/processing/
5. Reads transcript from data/transcripts/
6. Processes and sends webhooks:
   ✅ Waybeo webhook (transfer status)
   ✅ MySpotlight webhook (complete data)
7. Saves result to data/results/
```

---

## 🔍 Verify Queue Processor Picks It Up

Watch queue processor logs after a test call:

```bash
# Watch queue processor
pm2 logs voiceagent-queue-processor --lines 0

# You should see:
[abc123] 🚀 Processing webhooks...
[abc123] 🎯 MySpotlight webhook delivered successfully: 200
[abc123] 📞 Waybeo webhook delivered successfully: 200
```

---

## ✅ Confirmation Checklist

After deployment and test call:

- [ ] Python telephony restarted with latest code
- [ ] Startup logs show `📁 Transcripts: data/transcripts`
- [ ] Startup logs show `📁 Queue: data/processing`
- [ ] Test call made successfully
- [ ] Transcript file exists in `data/transcripts/`
- [ ] Queue file exists in `data/processing/`
- [ ] Queue processor picked up the file
- [ ] Both webhooks delivered successfully
- [ ] No files in old `data/calls/` directory (new calls)

---

## 🎯 What This Fixes

### Before Fix:
- ❌ Python saves to `data/calls/`
- ❌ Queue processor looks in `data/transcripts/` and `data/processing/`
- ❌ Queue processor never finds Python transcripts
- ❌ Webhooks never sent
- ❌ Data lost

### After Fix:
- ✅ Python saves to `data/transcripts/` and `data/processing/`
- ✅ Queue processor finds files immediately
- ✅ Webhooks sent successfully
- ✅ Full end-to-end flow working
- ✅ Python = TypeScript (complete parity)

---

## 🔄 Old Files

If you have old transcript files in `data/calls/`, you can manually move them:

```bash
# Move old transcript files (if needed)
mv data/calls/call_*_transcript.json data/transcripts/ 2>/dev/null || echo "No old transcript files"

# Move old queue files (if needed)
mv data/calls/call_*_queue.json data/processing/ 2>/dev/null || echo "No old queue files"

# Then queue processor will pick them up
```

---

## 🎉 Success!

When working correctly, you'll see:

**Python Telephony:**
```
[abc123] 📄 Transcript saved: call_abc123_..._transcript.json
[abc123] 📋 Processing queue entry created: call_abc123_..._queue.json
```

**Queue Processor:**
```
[abc123] 📂 Processing: call_abc123_..._queue.json
[abc123] 🎯 MySpotlight webhook delivered successfully: 200
[abc123] 📞 Waybeo webhook delivered successfully: 200
```

**File System:**
```
data/
├── transcripts/
│   └── call_abc123_..._transcript.json  ✅
├── processing/
│   └── call_abc123_..._queue.json       ✅
└── results/
    └── call_abc123_..._result.json      ✅
```

---

## 📞 Ready to Deploy!

The fix is critical for queue processor integration. Deploy as soon as possible to enable webhook delivery! 🚀


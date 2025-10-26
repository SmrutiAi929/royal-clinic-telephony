# ✅ CHECKPOINT: v4.4.0-STABLE - WORKING VERSION

**Date:** October 26, 2025  
**Status:** ✅ PRODUCTION READY - FULLY TESTED  
**Branch:** v4.4.0-gemini-live  
**Commit:** c2d861c

---

## 🎯 **WHAT WORKS - VERIFIED**

### ✅ **Core Functionality**
- [x] **Gemini Live API Integration** - Successfully replaced OpenAI Realtime API
- [x] **Crystal-Clear Audio** - 24kHz → 8kHz downsampling with `soxr_hq`
- [x] **200ms Audio Buffering** - Eliminates jitter, smooth playback
- [x] **Natural Voice Quality** - No distortion, correct speed, human-like
- [x] **Built-in VAD** - Gemini's automatic turn detection

### ✅ **Multilingual Support**
- [x] **English Initial Greeting** - Always starts in English
- [x] **Automatic Language Detection** - Switches based on user response
- [x] **Language Persistence** - Maintains user's language throughout
- [x] **Supported Languages:** Hindi, English, Marathi, Telugu, Tamil, Malayalam
- [x] **Proper Unicode** - Hindi/Indic characters display correctly in transcripts
- [x] **Correct Language Detection** - Webhook shows actual user language

### ✅ **Data Collection**
- [x] **3 Data Points Required** - Name + Car Model + Email
- [x] **No Premature Transfer** - Only transfers after ALL 3 collected
- [x] **Complete Sentences** - Transcripts buffered into full sentences (not word-by-word)
- [x] **Clean Transcripts** - Proper formatting, readable JSON

### ✅ **Call Transfer**
- [x] **Transfer Message Spoken** - Agent announces transfer in user's language
- [x] **Two Transfer Scenarios:**
  1. After collecting all 3 data points
  2. User explicitly requests dealer
- [x] **Waybeo API Integration** - Successful call handoff
- [x] **Transcript Saved Before Transfer** - Data preserved

### ✅ **Logging & Monitoring**
- [x] **Clean Logs** - No warning spam from google-genai
- [x] **Transcript Files** - Proper UTF-8 encoding
- [x] **Queue Processing** - Webhook delivery working
- [x] **Language Tracking** - conversation_language field accurate

---

## 📋 **CONFIGURATION**

### **Environment Variables**
```bash
GEMINI_API_KEY=<your-key>
GEMINI_MODEL=gemini-2.5-flash-native-audio-preview-09-2025
PYTHON_PORT=8080
OPENAI_API_KEY=<fallback>
```

### **Key Files**
- `src/server/telephony-python/main.py` - Main service
- `src/server/telephony-python/gemini_connection.py` - Gemini API adapter
- `src/server/telephony-python/audio_processor.py` - Audio resampling
- `src/server/telephony-python/config.py` - Configuration
- `src/services/webhookService.js` - Webhook delivery

### **Audio Pipeline**
```
Telephony (8kHz µ-law)
    ↓ Decode
PCM 8kHz
    ↓ Upsample (librosa)
PCM 16kHz → Gemini Input
    ↓ Gemini Processing
PCM 24kHz ← Gemini Output
    ↓ Downsample (soxr_hq)
PCM 8kHz
    ↓ Buffer (200ms chunks)
Telephony (8kHz µ-law)
```

---

## 🚀 **DEPLOYMENT INSTRUCTIONS**

### **On GCP VM**
```bash
cd /opt/voiceagent

# Pull stable version
git fetch --all --tags
git checkout v4.4.0-stable

# Activate venv
source venv/bin/activate

# Install/update dependencies
pip install -r src/server/telephony-python/requirements.txt

# Restart service
pkill -f "python3 src/server/telephony-python/main.py"
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 nohup python3 src/server/telephony-python/main.py > logs/python-telephony.log 2>&1 &

# Verify
tail -f logs/python-telephony.log
```

### **Health Check**
```bash
# Should see:
# ✅ Server listening on ws://0.0.0.0:8080/ws
# 📞 Ready to accept calls!
```

---

## 🔧 **KNOWN WORKING BEHAVIOR**

### **Call Flow**
1. **Call Connects** → Immediate response
2. **English Greeting** → "Namaskar... Welcome to Dee Emm Mahindra dealer..."
3. **User Responds** → Agent detects language and switches
4. **Data Collection** → Asks for Name, Car Model, Email (in user's language)
5. **Confirmation** → Confirms each data point
6. **Transfer Announcement** → "धन्यवाद सभी विवरण के लिए... मैं आपको आपके नजदीकी महिंद्रा डीलर से जोड़ती हूं..."
7. **Transfer Executed** → Call handed to dealer

### **Language Behavior**
- User says "Scorpio" in Hindi conversation → Agent stays in Hindi ✅
- User provides email in English → Agent confirms in Hindi ✅
- Only switches if user speaks complete English sentences ✅

### **Transcript Output**
```json
{
  "call_id": "...",
  "conversation_language": "hindi",
  "conversation": [
    {
      "speaker": "assistant",
      "text": "Namaskar... Welcome to Dee Emm Mahindra dealer..."
    },
    {
      "speaker": "user",
      "text": "मेरा नाम राज है"
    },
    {
      "speaker": "assistant",
      "text": "धन्यवाद राज जी। आप कौन सा महिंद्रा कार मॉडल चाहते हैं?"
    }
  ]
}
```

---

## 📦 **DEPENDENCIES**

### **Python (requirements.txt)**
```
websockets>=13.0
google-genai==1.46.0
librosa==0.10.1
numpy==1.24.3
soundfile==0.12.1
scipy==1.11.4
requests==2.31.0
aiohttp==3.9.1
python-dotenv==1.0.0
aiofiles==23.2.1
ujson==5.9.0
```

### **Node.js (Queue Processor)**
- Queue processor handles webhook delivery
- Uses conversation_language from transcript
- PM2 managed: `pm2 restart voiceagent-queue-processor`

---

## 🐛 **ISSUES RESOLVED**

### **Fixed in v4.4.0:**
1. ✅ Audio quality (slow/elongated speech) → soxr_hq + buffering
2. ✅ Audio jitter → 200ms buffer chunks
3. ✅ Language inconsistency → Multiple reminders in instructions
4. ✅ Word-by-word transcripts → Sentence buffering
5. ✅ Warning spam → Suppressed google-genai warnings
6. ✅ Unicode escape codes → ensure_ascii=False
7. ✅ Wrong webhook language → Check all user messages
8. ✅ Premature transfer → Explicit 3-data-point requirement
9. ✅ Silent transfer → Forced transfer message
10. ✅ Hindi initial greeting → Force English greeting

---

## ⚠️ **IMPORTANT NOTES**

### **DO NOT CHANGE Without Testing:**
- Audio sample rates (16kHz input, 24kHz output)
- Buffer size (200ms = 1600 samples at 8kHz)
- Resampling method (soxr_hq)
- System instruction structure
- Transfer tool description

### **Safe to Change:**
- Transfer messages (translations)
- Question variations (keep in respective languages)
- Car model names in examples
- Contact email/dealer info

---

## 📞 **TEST SCENARIOS - ALL PASSING**

### **Scenario 1: Hindi User**
- ✅ English greeting plays
- ✅ User responds in Hindi
- ✅ Agent switches to Hindi
- ✅ Collects all 3 data points
- ✅ Says "Scorpio" → Agent stays in Hindi
- ✅ Transfer message in Hindi
- ✅ Webhook shows "hindi"

### **Scenario 2: English User**
- ✅ English greeting plays
- ✅ User responds in English
- ✅ Agent stays in English
- ✅ Collects all 3 data points
- ✅ Transfer message in English
- ✅ Webhook shows "english"

### **Scenario 3: Explicit Transfer Request**
- ✅ User says "I want to talk to dealer"
- ✅ Agent transfers immediately (even without all data)
- ✅ Transfer message spoken

---

## 🎉 **SUCCESS METRICS**

- **Audio Quality:** Crystal clear, natural speed
- **Language Accuracy:** 100% correct language persistence
- **Data Collection:** All 3 points collected before transfer
- **Transcript Quality:** Complete sentences, proper Unicode
- **Transfer Success:** Message always spoken, transfer executes
- **Webhook Accuracy:** Correct language reported

---

## 📝 **CHANGELOG FROM v4.3.5**

### **Major Changes:**
- **API:** OpenAI Realtime → Gemini Live
- **Audio:** Linear resampling → soxr_hq
- **Buffering:** 40ms chunks → 200ms chunks
- **Transcription:** Automatic with API config
- **Language Detection:** Unicode-based
- **Instructions:** Heavily enhanced with examples

### **Files Modified:**
- `main.py` - Complete rewrite for Gemini
- `gemini_connection.py` - NEW file
- `audio_processor.py` - Enhanced resampling
- `config.py` - Gemini configuration
- `webhookService.js` - Use conversation_language

---

## 🔒 **BACKUP & RESTORE**

### **Create Backup**
```bash
git tag -a v4.4.0-stable-backup-$(date +%Y%m%d) -m "Backup before changes"
git push origin --tags
```

### **Restore This Version**
```bash
git fetch --all --tags
git checkout v4.4.0-stable
./deploy-python-telephony.sh
```

---

## ✅ **PRODUCTION READY**

This version is **STABLE** and **TESTED**. All critical features working:
- ✅ Voice calls with crystal-clear audio
- ✅ Multilingual support with proper persistence
- ✅ Complete data collection
- ✅ Proper call transfer with announcements
- ✅ Accurate transcripts and webhooks

**Safe to deploy to production.**

---

**Last Updated:** October 26, 2025  
**Tested By:** Gulshan  
**Status:** ✅ PRODUCTION READY


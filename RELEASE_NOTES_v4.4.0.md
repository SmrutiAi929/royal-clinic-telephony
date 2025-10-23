# Release Notes - v4.4.0-gemini-live

**Release Date**: October 23, 2025  
**Branch**: v4.4.0-gemini-live  
**Status**: Testing Release

## 🚀 Major Change: Gemini Live API Integration

This release replaces OpenAI Realtime API with **Google Gemini Live API** (`gemini-2.5-flash-native-audio-preview-09-2025`) for improved voice naturalness and quality.

### Why Gemini Live API?

Based on customer feedback that the voice sounded "too robotic", we're testing Gemini Live API which offers:

✅ **Native Audio Architecture** - More natural, human-like voice  
✅ **Affective Dialogue** - Emotion-aware responses  
✅ **Better Multilingual Support** - Improved Hindi/regional language handling  
✅ **Advanced Function Calling** - Enhanced reliability (Gemini 2.5 Flash improvement)  
✅ **Built-in VAD** - Voice Activity Detection included  
✅ **"Thinking" Capability** - Model can pause naturally to think  

---

## 📋 What Changed

### 1. Voice API Provider
- **Old**: OpenAI Realtime API (`gpt-realtime` or `gpt-4o-mini-realtime`)
- **New**: Google Gemini Live API (`gemini-2.5-flash-native-audio-preview-09-2025`)

### 2. Audio Processing
- **Input**: 8kHz (telephony) → **16kHz** (Gemini) - Changed from 24kHz
- **Output**: 24kHz (Gemini) → 8kHz (telephony) - Same as before
- Still using `librosa` for high-quality resampling

### 3. WebSocket Connection
- New `gemini_connection.py` adapter module
- Handles Gemini-specific message formats
- Maintains same interface for easy rollback

### 4. Function Calling
- Converted to Gemini function declaration format
- Same `transfer_call` tool functionality
- Compatible with existing webhook system

---

## 📁 Files Modified

| File | Changes | Purpose |
|------|---------|---------|
| `package.json` | Version 4.3.5 → 4.4.0 | Version bump |
| `requirements.txt` | Added `google-genai==0.3.0` | Gemini SDK |
| `config.py` | Added Gemini config | API keys & model |
| `audio_processor.py` | Added 16kHz support | Gemini input format |
| `gemini_connection.py` | **NEW FILE** | Gemini adapter |
| `main.py` | Replace OpenAI → Gemini | Core integration |

---

## 🔄 What Stayed the Same

✅ **Port 8080** - Same endpoint  
✅ **WebSocket protocol** - Compatible with telephony provider  
✅ **Transcript format** - Queue processor works unchanged  
✅ **Webhook integration** - Waybeo transfer API unchanged  
✅ **Agent instructions** - Same personality and behavior  
✅ **Data directories** - Same structure  
✅ **Call flow logic** - Start/stop/transfer unchanged  
✅ **Function calling** - `transfer_call` works the same  

---

## 🛠️ Technical Details

### Audio Pipeline

**Before (OpenAI)**:
```
Telephony (8kHz) → Librosa → 24kHz → OpenAI
OpenAI → 24kHz → Librosa → 8kHz → Telephony
```

**After (Gemini)**:
```
Telephony (8kHz) → Librosa → 16kHz → Gemini
Gemini → 24kHz → Librosa → 8kHz → Telephony
```

### WebSocket Messages

**OpenAI Format**:
```python
# Send
{"type": "input_audio_buffer.append", "audio": base64}

# Receive
{"type": "response.audio.delta", "delta": base64}
```

**Gemini Format**:
```python
# Send
session.sendRealtimeInput(audio={"data": base64, "mimeType": "audio/pcm;rate=16000"})

# Receive
async for response in session.receive():
    if response.data: # Audio data
```

### Environment Variables

**New Required**:
- `GEMINI_API_KEY` - Your Gemini API key

**New Optional**:
- `GEMINI_MODEL` - Defaults to `gemini-2.5-flash-native-audio-preview-09-2025`

**Removed**:
- `OPENAI_API_KEY` - Not used in v4.4.0
- `VOICEAGENT_MODEL` - Not used in v4.4.0

---

## 🚀 Deployment Guide

### Prerequisites
1. Gemini API Key from https://ai.google.dev/

### Step 1: Update Environment
```bash
cd /opt/voiceagent
nano .env
```

Add:
```bash
GEMINI_API_KEY=AIzaSyC5poE7hiehjCvNo7T9ekpOeGpqlgT2LgI
GEMINI_MODEL=gemini-2.5-flash-native-audio-preview-09-2025
```

### Step 2: Deploy
```bash
git fetch origin
git checkout v4.4.0-gemini-live
git pull origin v4.4.0-gemini-live
./deploy-python-telephony.sh
```

### Step 3: Verify
```bash
tail -f logs/python-telephony.log
```

Should see:
```
🐍 Python Telephony Service Configuration - v4.4.0
🤖 Voice API: Gemini Live API
📦 Model: gemini-2.5-flash-native-audio-preview-09-2025
🎵 Audio: 8000Hz → 16000Hz (input)
🎵        24000Hz → 8000Hz (output)
```

### Step 4: Test
Make a test call and verify:
- Voice sounds more natural
- Transcripts are captured correctly
- Transfer function works
- Webhooks are called

---

## 🔙 Easy Rollback

If Gemini doesn't work as expected:

```bash
cd /opt/voiceagent
git checkout v4.3.5-python-librosa
./deploy-python-telephony.sh
```

Make sure `.env` has `OPENAI_API_KEY` set.

**Rollback time**: ~30 seconds

---

## 📊 Expected Improvements

### Voice Quality
- **More natural** - Native audio vs TTS
- **Better intonation** - Emotion-aware responses
- **Smoother delivery** - Less robotic cadence

### Multilingual
- **Better Hindi** - Improved native language handling
- **Regional languages** - Enhanced Tamil/Telugu/Marathi support

### Reliability
- **Function calling** - Gemini 2.5 has improved tool use
- **Built-in VAD** - Better silence detection

---

## ⚠️ Known Limitations

1. **Different voice character** - Won't sound exactly like OpenAI
2. **New API** - Less mature than OpenAI Realtime API
3. **Transcription format** - May differ slightly from OpenAI

---

## 🧪 Testing Checklist

After deployment, test:

- [ ] Call connects successfully
- [ ] Voice sounds natural (less robotic)
- [ ] User speech is transcribed correctly
- [ ] Agent responds appropriately
- [ ] Hindi/multilingual works
- [ ] Name collection works
- [ ] Car model collection works
- [ ] Email collection works
- [ ] Confirmations are clear
- [ ] Transfer function is called
- [ ] Waybeo webhook receives transfer
- [ ] Call ends cleanly
- [ ] Transcripts are saved
- [ ] Queue processor can read transcripts

---

## 📈 Performance Metrics to Monitor

Compare with v4.3.5:

| Metric | v4.3.5 (OpenAI) | v4.4.0 (Gemini) | Goal |
|--------|-----------------|-----------------|------|
| Voice naturalness | Baseline | ? | Better |
| Latency (first response) | ~1-2s | ? | Similar |
| Transcription accuracy | Baseline | ? | Similar or better |
| Function call reliability | ~95% | ? | Similar or better |
| Multilingual quality | Baseline | ? | Better |
| Cost per minute | $X | $Y | Lower? |

---

## 🐛 Troubleshooting

### "GEMINI_API_KEY environment variable is required"
```bash
# Add to .env file
echo "GEMINI_API_KEY=your_key_here" >> .env
./deploy-python-telephony.sh
```

### "Failed to connect to Gemini"
- Check API key is valid
- Check network connectivity
- Check Gemini API status: https://status.cloud.google.com/

### Voice still sounds robotic
- This is a testing release
- Voice character is different from OpenAI
- May need prompt adjustments

### Transcripts not captured
- Check logs for Gemini events
- May need to adjust event parsing in `gemini_connection.py`

---

## 🔗 Related Documentation

- [Gemini Live API Docs](https://ai.google.dev/gemini-api/docs/live)
- [v4.3.5 Release Notes](RELEASE_NOTES_v4.3.5.md)
- [Environment Setup Guide](GEMINI_ENV_SETUP.md)

---

## 📝 Version History

- **v4.4.0** - Gemini Live API integration (current)
- **v4.3.5** - Human-like voice enhancements (OpenAI)
- **v4.3.4** - Production stable (OpenAI)

---

## 👥 Feedback

This is a **testing release**. Please provide feedback on:

1. **Voice quality** - More natural? Less robotic?
2. **Reliability** - Any connection issues?
3. **Accuracy** - Transcriptions correct?
4. **Performance** - Latency acceptable?
5. **Overall** - Better than v4.3.5?

Based on testing results, we'll either:
- ✅ Promote to production if successful
- 🔄 Iterate and improve
- 🔙 Rollback to v4.3.5 if issues

---

**Questions?** Contact the development team or review logs at `/opt/voiceagent/logs/python-telephony.log`


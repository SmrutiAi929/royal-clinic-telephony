# Greeting and Warning Fixes

**Date**: October 30, 2025  
**Issues Fixed**:
1. Greeting not in English (getting Hindi instead)
2. Warning logs cluttering telephony output

---

## 🔧 **Issue 1: Greeting Language Fix**

### **Problem**
Gemini was saying Hindi greeting like "जी मैं कैसे मदद कर सकती हूं" instead of the required English greeting "Namaskar... Welcome to Dee Emm Mahindra dealer... How may I help you today?"

### **Solution**
**Strengthened greeting instructions** at the very top of `AGENT_INSTRUCTIONS`:

1. **Added prominent section at the top** before any other instructions
2. **Multiple explicit examples** of wrong behavior (Hindi greetings)
3. **Repeated emphasis** throughout the instructions
4. **Clear directive**: Greeting happens BEFORE language detection - it's ALWAYS English

### **Changes Made**
- **File**: `src/server/telephony-python/main.py`
- **Lines**: 497-522 (new section at top)
- **Lines**: 706-728 (reinforced section)

**Key additions**:
- "🚨🚨🚨 CRITICAL: FIRST GREETING MUST BE IN ENGLISH 🚨🚨🚨"
- Explicit examples: ❌ "जी मैं कैसे मदद कर सकती हूं" ← WRONG!
- ✅ Correct example: "Namaskar... Welcome to Dee Emm Mahindra dealer... How may I help you today?"

---

## 🔧 **Issue 2: Warning Suppression**

### **Problem**
Warning logs appearing in telephony output:
```
Warning: there are non-text parts in the response: ['inline_data'], returning concatenated text result from text parts, check out the non text parts for full response from model.
```

### **Solution**
**Multi-layer warning suppression**:

1. **Enhanced warnings.filterwarnings** in `main.py`
2. **Added stderr suppression** in `gemini_connection.py`
3. **Context manager** to suppress warnings during response property access

### **Changes Made**

#### **File 1**: `src/server/telephony-python/main.py`
- **Lines**: 24-58
- Added more specific warning filters
- Added `SuppressGenaiWarnings` context manager (prepared but not fully implemented yet)
- Set environment variable before import

#### **File 2**: `src/server/telephony-python/gemini_connection.py`
- **Lines**: 14-36
- Suppress warnings before importing google-genai
- Added `SuppressStderr` context manager
- Import google-genai with stderr suppression
- Wrap response property access in stderr suppression

---

## 📋 **Testing Checklist**

### **Greeting Fix**
- [ ] Make a call
- [ ] Verify greeting is in English: "Namaskar... Welcome to Dee Emm Mahindra dealer... How may I help you today?"
- [ ] Verify NO Hindi greeting like "जी मैं कैसे मदद कर सकती हूं"
- [ ] Verify language switches to customer's language AFTER greeting

### **Warning Suppression**
- [ ] Check logs for calls
- [ ] Verify NO "Warning: there are non-text parts" messages
- [ ] Verify NO "Warning: there are non-data parts" messages
- [ ] Normal logs should still appear (call started, transcripts, etc.)

---

## 🚀 **Deployment**

**Files Modified**:
1. `src/server/telephony-python/main.py`
2. `src/server/telephony-python/gemini_connection.py`

**Deploy Steps**:
```bash
cd /opt/voiceagent
git pull origin v4.4.2-hybrid-greeting

# Restart hybrid agent
pkill -f "PYTHON_PORT=8081"
PYTHONUNBUFFERED=1 PYTHON_PORT=8081 nohup python3 \
  src/server/telephony-python/main.py \
  > logs/python-telephony-8081.log 2>&1 &

# Watch logs
tail -f logs/python-telephony-8081.log
```

---

## ✅ **Expected Results**

### **After Fix:**
1. ✅ Greeting always in English: "Namaskar... Welcome to Dee Emm Mahindra dealer... How may I help you today?"
2. ✅ No warning messages in logs
3. ✅ Clean telephony logs (only call events, transcripts, errors)
4. ✅ Language detection works AFTER greeting

---

## 🔍 **Debugging**

### **If greeting still in Hindi:**
- Check logs for first assistant transcript
- Verify instructions are being passed correctly
- Check if cached greeting is playing (should be English)

### **If warnings still appear:**
- Check that `SuppressStderr` is being used
- Verify warnings.filterwarnings is active
- Check Python version compatibility

---

**Status**: ✅ Fixes Applied - Ready for Testing















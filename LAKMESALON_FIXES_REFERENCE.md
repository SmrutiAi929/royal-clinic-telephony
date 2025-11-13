# LakmeSalon Update - Fixes Reference Guide

**Version**: v4.4.2-hybrid-live  
**Date**: November 2025  
**Purpose**: Reference document for applying LakmeSalon-specific fixes to other releases

---

## 📋 Overview

This document catalogs all fixes and improvements applied during the LakmeSalon update. These fixes can be applied to other releases/branches as needed.

---

## 🔧 Fix #1: Customer Name Configuration (LakmeSalon)

### **Issue**
Webhook payload was sending the actual captured customer name in `customer_name` field, but requirement was to always send "LakmeSalon" while preserving the actual name in `response_data`.

### **Solution**
Modified `webhookService.js` to always set `customer_name` to "LakmeSalon" while keeping the actual captured name in `response_data["What's your name"].key_response`.

### **Files Changed**
- `src/services/webhookService.js`

### **Code Changes**

**File**: `src/services/webhookService.js`  
**Method**: `transformToSingleInterfaceFormat()`

**Before**:
```javascript
// Extract customer name (or use "Customer" as default)
const customerName = resultData?.extracted_data?.full_name || "Customer";

return {
  customer_name: customerName,  // Use extracted customer name
  ...
}
```

**After**:
```javascript
// Always use "LakmeSalon" as customer_name (per v4.4.2-hybrid-live requirement)
// Note: The actual captured customer name is preserved in response_data["What's your name"]
const customerName = "LakmeSalon";

return {
  customer_name: customerName,  // Always "LakmeSalon" for v4.4.2-hybrid-live
  ...
}
```

### **Verification**
- Check webhook payload logs - `customer_name` should always be "LakmeSalon"
- Verify `response_data[0].key_response` contains the actual captured name

### **Commit**
- `b38189f` - feat: Set customer_name to LakmeSalon in Single Interface API payload

---

## 🔧 Fix #2: Connection Closure Error Handling

### **Issue**
After calls ended, Gemini API was closing connections with error code `1011` (internal error), causing noisy traceback logs in the output.

### **Solution**
Improved error handling to gracefully handle connection closures, especially code `1011` which is expected behavior after call ends.

### **Files Changed**
- `src/server/telephony-python/gemini_connection.py`

### **Code Changes**

**File**: `src/server/telephony-python/gemini_connection.py`  
**Method**: `receive_messages()`

**Before**:
```python
except Exception as e:
    print(f"[{self.ucid}] ⚠️  Error receiving from Gemini: {e}")
    import traceback
    traceback.print_exc()
    self.connected = False
```

**After**:
```python
except websockets.exceptions.ConnectionClosed as e:
    # Handle connection closure gracefully
    # Code 1000 = normal closure, 1011 = internal error (often happens when call ends)
    if e.code == 1000:
        # Normal closure - no error
        print(f"[{self.ucid}] 🔌 Gemini connection closed normally")
    elif e.code == 1011:
        # Internal error from Gemini (often happens after call ends) - suppress noisy logging
        print(f"[{self.ucid}] 🔌 Gemini connection closed (internal error - likely after call end)")
    else:
        # Other closure codes - log with details
        print(f"[{self.ucid}] 🔌 Gemini connection closed - Code: {e.code}, Reason: {e.reason}")
    self.connected = False
except Exception as e:
    # Only log non-connection errors with full traceback
    if "ConnectionClosed" not in str(type(e).__name__):
        print(f"[{self.ucid}] ⚠️  Error receiving from Gemini: {e}")
        import traceback
        traceback.print_exc()
    else:
        print(f"[{self.ucid}] 🔌 Gemini connection closed")
    self.connected = False
```

**Also Updated**: `send_audio()` method with similar handling

### **Verification**
- Check logs after call ends - should see clean closure message instead of traceback
- No more `1011` error spam in logs

### **Commits**
- `5e43f00` - fix: Gracefully handle Gemini connection closure errors after call ends
- `d8dbfaf` - fix: Also handle connection closure gracefully in send_audio method

---

## 🔧 Fix #3: Response Delay Reduction

### **Issue**
Noticeable delay between user input and voice agent response (0.3-0.5 seconds), making conversation feel sluggish.

### **Solution**
Reduced response timing from 0.3-0.5 seconds to 0.2-0.3 seconds throughout agent instructions.

### **Files Changed**
- `src/server/telephony-python/main.py`

### **Code Changes**

**File**: `src/server/telephony-python/main.py`  
**Section**: `AGENT_INSTRUCTIONS`

**Multiple locations updated**:
- Changed `0.3-0.5 second` → `0.2-0.3 second` in response timing instructions
- Updated VAD pause detection from `0.3-0.5 second` → `0.2-0.3 second`
- Emphasized "minimize ALL delay" and "be extremely responsive"

**Key Changes**:
```python
# Before
- Wait for natural pauses (0.3-0.5 second) that indicate the customer is done
- Response Timing: Once the customer has CLEARLY finished speaking, respond IMMEDIATELY (as fast as possible, within 0.3-0.5 second)

# After
- Wait for natural pauses (0.2-0.3 second) that indicate the customer is done speaking - respond IMMEDIATELY after this pause
- Response Timing: Once the customer has CLEARLY finished speaking (after 0.2-0.3 second pause), respond IMMEDIATELY (within 0.2-0.3 second) - minimize ALL delay, be extremely responsive
```

### **Verification**
- Test calls - response should feel faster and more natural
- Check logs for response timing

### **Commit**
- `50d22a0` - fix: Reduce response delay, improve transfer message detection, and add recovery mechanisms

---

## 🔧 Fix #4: Transfer Message Verification

### **Issue**
Transfer was happening without the transfer message being played, causing poor customer experience.

### **Solution**
1. Strengthened agent instructions with explicit checklist and verification steps
2. Added code-level tracking to detect if transfer message was spoken before function call
3. Added warning logs when transfer function is called without detected message

### **Files Changed**
- `src/server/telephony-python/main.py`

### **Code Changes**

**Part 1: Enhanced Instructions**

**File**: `src/server/telephony-python/main.py`  
**Section**: `AGENT_INSTRUCTIONS` - Transfer Protocol

Added explicit checklist:
```python
🚨 **SEQUENCE CHECKLIST** (Before calling transfer_call):
- ✅ Have I spoken the complete transfer message? (Check: Yes/No)
- ✅ Have I finished saying every word of the message? (Check: Yes/No)
- ✅ Is the message complete and clear? (Check: Yes/No)
- ✅ ONLY if ALL are YES → Then call transfer_call function
```

**Part 2: Message Tracking**

**File**: `src/server/telephony-python/main.py`  
**Class**: `Session`

Added tracking:
```python
# Track recent assistant messages to verify transfer message was spoken
self.recent_assistant_messages = []  # Store last 3 assistant messages
self.last_assistant_message_time = None  # Timestamp of last assistant message
```

**Part 3: Transfer Verification**

**File**: `src/server/telephony-python/main.py`  
**Method**: `handle_transfer_call()`

Added detection:
```python
# Check if transfer message was spoken recently (within last 3 seconds)
transfer_message_keywords = [
    "transfer", "dealer", "डीलर", "जोड़ती", "connect", "कनेक्ट",
    "hold", "wait", "प्रतीक्षा", "वेच", "hold on", "please wait"
]

recent_message_found = False
if session.last_assistant_message_time and (time.time() - session.last_assistant_message_time) < 3:
    # Check recent messages for transfer keywords
    for msg in session.recent_assistant_messages:
        msg_lower = msg["text"].lower()
        if any(keyword.lower() in msg_lower for keyword in transfer_message_keywords):
            recent_message_found = True
            print(f"[{ucid}] ✅ Transfer message detected in recent assistant message")
            break

if not recent_message_found:
    print(f"[{ucid}] ⚠️  WARNING: Transfer function called but no transfer message detected!")
    # Log recent messages for debugging
```

### **Verification**
- Check logs for transfer message detection
- Verify warning appears if message wasn't spoken
- Test calls - transfer message should always play before transfer

### **Commits**
- `50d22a0` - fix: Reduce response delay, improve transfer message detection, and add recovery mechanisms
- `404a118` - fix: Add tracking of recent assistant messages for transfer verification

---

## 🔧 Fix #5: Webhook Timeout Implementation

### **Issue**
`node-fetch` v3 doesn't support the `timeout` option. Code was passing `timeout: this.timeout` which was silently ignored, causing webhook requests to hang indefinitely.

### **Solution**
Replaced unsupported `timeout` option with `AbortController` + `signal`, which is the correct way to implement timeouts in `node-fetch` v3.

### **Files Changed**
- `src/services/webhookService.js`

### **Code Changes**

**File**: `src/services/webhookService.js`  
**Methods**: `makeWaybeoWebhookRequest()`, `makeMySpotlightWebhookRequest()`, `makeWebhookRequest()`

**Before**:
```javascript
const response = await fetch(url, {
  method: 'POST',
  headers: { ... },
  body: JSON.stringify(payload),
  timeout: this.timeout  // ❌ Not supported in node-fetch v3
});
```

**After**:
```javascript
// Create AbortController for timeout (node-fetch v3 requires this)
const controller = new AbortController();
const timeoutId = setTimeout(() => controller.abort(), this.timeout);

try {
  const response = await fetch(url, {
    method: 'POST',
    headers: { ... },
    body: JSON.stringify(payload),
    signal: controller.signal  // ✅ Correct way for node-fetch v3
  });

  clearTimeout(timeoutId);

  if (!response.ok) {
    throw new Error(`HTTP ${response.status}: ${response.statusText}`);
  }

  return response;
} catch (fetchError) {
  clearTimeout(timeoutId);
  if (fetchError.name === 'AbortError') {
    throw new Error(`Request timeout after ${this.timeout}ms`);
  }
  throw fetchError;
}
```

### **Verification**
- Webhook requests should timeout after 10 seconds instead of hanging
- Check logs for timeout error messages
- Verify proper cleanup of timeout timers

### **Commit**
- `6edd79c` - fix: Use AbortController for timeouts in node-fetch v3

---

## 🔧 Fix #6: Agent Stuck Issue Prevention

### **Issue**
Agent was getting stuck after user input (e.g., user says "Bolero" but no response until user says "Hello" again).

### **Solution**
Improved response timing instructions and added faster recovery mechanisms through tighter VAD timing.

### **Files Changed**
- `src/server/telephony-python/main.py`

### **Code Changes**

**File**: `src/server/telephony-python/main.py`  
**Section**: `AGENT_INSTRUCTIONS`

**Key Changes**:
- Reduced pause detection from 0.3-0.5s to 0.2-0.3s
- Emphasized immediate response after user finishes
- Added instructions for faster recovery

**Impact**:
- Faster response times prevent agent from appearing "stuck"
- Tighter VAD timing ensures agent responds quickly after user input

### **Verification**
- Test calls - agent should respond quickly after user input
- No more "stuck" behavior where agent doesn't respond

### **Commit**
- `50d22a0` - fix: Reduce response delay, improve transfer message detection, and add recovery mechanisms

---

## 📦 Summary of All Commits

| Commit | Description | Files Changed |
|--------|-------------|---------------|
| `b38189f` | Set customer_name to LakmeSalon | `src/services/webhookService.js` |
| `5e43f00` | Connection closure error handling | `src/server/telephony-python/gemini_connection.py` |
| `d8dbfaf` | Connection closure in send_audio | `src/server/telephony-python/gemini_connection.py` |
| `50d22a0` | Response delay reduction + transfer verification | `src/server/telephony-python/main.py` |
| `404a118` | Transfer message tracking | `src/server/telephony-python/main.py` |
| `6edd79c` | Webhook timeout fixes | `src/services/webhookService.js` |
| `a04aef7` | Customer number extraction logic fix | `src/services/webhookService.js` |
| `c95485c` | Critical data capture rules (email, car model, max attempts) | `src/server/telephony-python/main.py` |

---

## 🚀 How to Apply These Fixes to Another Release

### **Step 1: Cherry-pick Commits**

```bash
# Switch to target branch
git checkout <target-branch>

# Cherry-pick each commit
git cherry-pick b38189f  # LakmeSalon customer_name
git cherry-pick 5e43f00  # Connection closure (receive)
git cherry-pick d8dbfaf  # Connection closure (send)
git cherry-pick 50d22a0  # Response delay + transfer verification
git cherry-pick 404a118  # Transfer message tracking
git cherry-pick 6edd79c  # Webhook timeout
git cherry-pick a04aef7  # Customer number extraction logic fix
git cherry-pick c95485c  # Critical data capture rules (email, car model, max attempts)
```

### **Step 2: Manual Application (if cherry-pick fails)**

If cherry-pick has conflicts, manually apply changes using the code snippets in each fix section above.

### **Step 3: Testing Checklist**

After applying fixes, verify:

- [ ] Webhook payload has `customer_name: "LakmeSalon"` (or appropriate value)
- [ ] No connection closure errors (1011) in logs after calls end
- [ ] Response times are fast (0.2-0.3s)
- [ ] Transfer message is always spoken before transfer
- [ ] Webhook requests timeout properly after 10 seconds
- [ ] Agent doesn't get stuck after user input

### **Step 4: Configuration Updates**

**For LakmeSalon customer_name fix**:
- Update `customerName` constant in `webhookService.js` if different customer name needed
- Or make it configurable via environment variable

**For response timing**:
- Adjust timing values in `AGENT_INSTRUCTIONS` if different timing needed
- Current: 0.2-0.3 seconds

---

## 📝 Notes

- **LakmeSalon Fix**: This is specific to LakmeSalon use case. For other customers, you may want to make this configurable or use a different value.
- **Connection Closure**: These are general improvements that should be applied to all releases.
- **Response Timing**: Adjust based on performance requirements and user feedback.
- **Transfer Message**: Critical for user experience - always ensure message is spoken before transfer.
- **Webhook Timeout**: Essential for preventing hanging requests - should be applied to all releases.

---

## 🔗 Related Documents

- `USE_CASE_SUMMARY.md` - Overall system use case
- `STABLE_RELEASE_CALL_FLOW_OVERVIEW.md` - Call flow documentation
- `DEPLOY_v4.4.2_TO_PORT_8080.md` - Deployment guide

---

## 🔧 Fix #7: Customer Number Extraction Logic Fix

### **Issue**
The `extractCustomerNumber` function had a logic error: when `parseInt(cleaned)` returns `NaN` or `0`, the `|| 9999999999` fallback would incorrectly trigger. If `cleaned` is "0" or any falsy number string, it incorrectly returns the default instead of the actual value.

### **Solution**
Check for empty string explicitly and handle NaN/0 cases properly instead of relying on falsy checks.

### **Files Changed**
- `src/services/webhookService.js`

### **Code Changes**

**File**: `src/services/webhookService.js`  
**Method**: `extractCustomerNumber()`

**Before**:
```javascript
extractCustomerNumber(transcriptData) {
  // Try to extract from multiple possible locations
  const customerNumber = 
    transcriptData?.customer_number ||
    transcriptData?.Customer_number ||
    transcriptData?.caller_id ||
    transcriptData?.did ||
    transcriptData?.phone_number ||
    transcriptData?.metadata?.customer_number ||
    transcriptData?.metadata?.did ||
    9999999999; // Default/placeholder if not provided
  
  // Ensure it's a number (remove any non-digit characters)
  const cleaned = String(customerNumber).replace(/\D/g, '');
  return parseInt(cleaned) || 9999999999;  // ❌ Bug: 0 or NaN triggers fallback incorrectly
}
```

**After**:
```javascript
extractCustomerNumber(transcriptData) {
  // Try to extract from multiple possible locations
  const customerNumber = 
    transcriptData?.customer_number ||
    transcriptData?.Customer_number ||
    transcriptData?.caller_id ||
    transcriptData?.did ||
    transcriptData?.phone_number ||
    transcriptData?.metadata?.customer_number ||
    transcriptData?.metadata?.did ||
    null; // Use null instead of default to detect if value was found
  
  // If no customer number found, return default
  if (!customerNumber) {
    return 9999999999;
  }
  
  // Ensure it's a number (remove any non-digit characters)
  const cleaned = String(customerNumber).replace(/\D/g, '');
  
  // Check for empty string explicitly (not just falsy)
  if (cleaned === '') {
    return 9999999999;
  }
  
  // Parse integer and check for NaN explicitly
  const parsed = parseInt(cleaned, 10);
  return isNaN(parsed) ? 9999999999 : parsed;  // ✅ Properly handles 0, NaN, and valid numbers
}
```

### **Key Improvements**
1. **Explicit null check**: Use `null` instead of default value to detect if customer number was found
2. **Empty string check**: Explicitly check for empty string instead of relying on falsy check
3. **NaN handling**: Use `isNaN()` to properly detect invalid numbers
4. **Preserve valid 0**: Valid customer number "0" (unlikely but possible) is now preserved instead of being replaced with default

### **Verification**
- Test with valid customer numbers (should preserve them)
- Test with empty/invalid values (should return default)
- Test with edge cases like "0" (should preserve if valid)
- Check webhook payloads - `customer_number` should be correct

### **Commit**
- `a04aef7` - fix: Fix customer number extraction logic to handle edge cases properly

---

## 🔧 Fix #8: Critical Data Capture Rules (Email, Car Model, Max Attempts)

### **Issues**
1. **Email Capture**: Agent was reverting customer emails to default values like "noida@mahindra.com" instead of capturing what customer said
2. **Car Model Validation**: Agent was accepting non-Mahindra car models without validation
3. **Infinite Loops**: Agent was getting stuck asking the same question repeatedly without moving forward
4. **Email Format**: Not properly handling cases where customer doesn't have email

### **Solution**
Added comprehensive data capture rules with explicit protocols for email capture, car model validation, maximum attempts, and email format handling.

### **Files Changed**
- `src/server/telephony-python/main.py`

### **Code Changes**

**File**: `src/server/telephony-python/main.py`  
**Section**: `AGENT_INSTRUCTIONS` - Added new section "# 🚨 CRITICAL DATA CAPTURE RULES"

**Key Additions**:

1. **Email Address Capture Rules**:
   - ❌ NEVER replace customer's email with default values like "noida@mahindra.com"
   - ✅ ALWAYS capture exactly what customer says (e.g., "notknown@testmail.com" → capture exactly)
   - ✅ If customer says "I don't have email" → Capture as "Not available"
   - ✅ Email format must contain "@" symbol followed by domain
   - ❌ NEVER create or invent email addresses

2. **Car Model Validation**:
   - ✅ Only accept Mahindra models: Scorpio, XUV700, Thar, Bolero, etc.
   - ❌ Reject non-Mahindra models: Hyundai, Maruti, Tata, Toyota, etc.
   - ✅ Politely redirect: "I understand you mentioned [model]... However, we are a Mahindra dealership... Could you please tell me which Mahindra model you are interested in?"

3. **Maximum Attempts Protocol**:
   - ✅ Maximum 2 attempts per question (Name, Car Model, Email)
   - ✅ After 2 failed attempts → Say expert callback message
   - ✅ Expert callback message in all languages (Hindi, English, Marathi, Telugu, Tamil, Malayalam)
   - ✅ IMMEDIATELY move to next question after expert callback message
   - ❌ NEVER ask same question more than 2 times
   - ❌ NEVER get stuck in loops

4. **Email Format Handling**:
   - ✅ Valid format: Must contain "@" followed by domain (e.g., "user@domain.com")
   - ✅ If customer doesn't have email → Capture as "Not available" and move forward
   - ✅ If partial email → Ask for complete email with "@" and domain

### **Key Improvements**
1. **Email Accuracy**: Prevents default email substitution, captures exactly what customer says
2. **Car Model Filtering**: Ensures only Mahindra models are accepted
3. **Loop Prevention**: Maximum 2 attempts prevents infinite loops
4. **Email Handling**: Proper handling of "no email" cases with "Not available"

### **Verification**
- Test with email "notknown@testmail.com" → Should capture exactly, not revert to default
- Test with non-Mahindra model → Should politely reject and ask for Mahindra model
- Test with unclear responses → Should ask max 2 times, then expert callback message
- Test with "no email" → Should capture as "Not available" and move forward

### **Commit**
- `c95485c` - feat: Add critical data capture rules for email, car model validation, and max attempts

---

*Last Updated: November 2025*  
*Version: v4.4.2-hybrid-live*


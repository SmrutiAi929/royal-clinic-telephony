# MySpotlight Webhook Integration

## Overview

The queue processor now sends call data to MySpotlight's API endpoint using their specific format.

**Endpoint:** `https://testing.myspotlight.co/api/voicebot-lead-save`  
**Method:** `POST`  
**Authentication:** Bearer Token

---

## 🔧 Configuration

### Environment Variables

Add these to your `.env` file:

```bash
# MySpotlight Webhook Configuration
MYSPOTLIGHT_WEBHOOK_URL=https://testing.myspotlight.co/api/voicebot-lead-save
MYSPOTLIGHT_AUTH_TOKEN=ZVFPa2dYSFhpNzczdzQzZVdFdnd2WHVJVXMzSjhmc29HeGIwUWxvbnYxaz0=

# Webhook Settings
WEBHOOKS_ENABLED=true
WEBHOOK_RETRY_ATTEMPTS=3
WEBHOOK_TIMEOUT_MS=10000
```

### Default Values

If environment variables are not set, the system will use:
- **URL**: `https://testing.myspotlight.co/api/voicebot-lead-save`
- **Token**: `ZVFPa2dYSFhpNzczdzQzZVdFdnd2WHVJVXMzSjhmc29HeGIwUWxvbnYxaz0=`

---

## 📋 Payload Format

### Complete Example

```json
{
  "customer_name": "Vipin Kumar",
  "call_ref_id": "abc123-456-def",
  "call_vendor": "Waybeo",
  "recording_url": "",
  "start_time": "2025-10-22 10:00:00",
  "end_time": "2025-10-22 10:15:00",
  "duration": 900,
  "store_code": 10001,
  "customer_number": 9898989898,
  "language": {
    "welcome": "english",
    "conversational": "Hindi"
  },
  "dealer_routing": {
    "status": true,
    "reason": "complete_data_collected",
    "time": "2025-10-22 10:15:00"
  },
  "dropoff": {
    "time": "2025-10-22 10:15:00",
    "action": "transfer_complete"
  },
  "response_data": [
    {
      "key_label": "What's your name",
      "key_value": "name",
      "key_response": "Vipin Kumar",
      "attempts": 1,
      "attempts_details": [
        {
          "start_time": "2025-10-22 10:00:15",
          "end_time": "2025-10-22 10:00:30",
          "sequence": 1
        }
      ]
    },
    {
      "key_label": "Which model you are looking for",
      "key_value": "model",
      "key_response": "Scorpio N",
      "attempts": 1,
      "remarks": ""
    },
    {
      "key_label": "What is your email id",
      "key_value": "email",
      "key_response": "vipin@example.com",
      "attempts": 1,
      "remarks": ""
    }
  ]
}
```

---

## 📊 Field Descriptions

### Root Level Fields

| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `customer_name` | string | Customer's full name | "Vipin Kumar" |
| `call_ref_id` | string | Unique call identifier (UCID) | "abc123-456-def" |
| `call_vendor` | string | Telephony vendor | "Waybeo" |
| `recording_url` | string | Call recording URL (empty if not available) | "" |
| `start_time` | string | Call start time (YYYY-MM-DD HH:mm:ss) | "2025-10-22 10:00:00" |
| `end_time` | string | Call end time (YYYY-MM-DD HH:mm:ss) | "2025-10-22 10:15:00" |
| `duration` | number | Call duration in seconds | 900 |
| `store_code` | number | Store identifier | 10001 |
| `customer_number` | number | Customer phone number | 9898989898 |

### Language Object

| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `welcome` | string | Initial greeting language | "english" |
| `conversational` | string | Detected conversation language | "Hindi" |

### Dealer Routing Object

| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `status` | boolean | Whether call was transferred | true |
| `reason` | string | Transfer reason | "complete_data_collected" |
| `time` | string | Transfer time (YYYY-MM-DD HH:mm:ss) | "2025-10-22 10:15:00" |

**Transfer Reasons:**
- `complete_data_collected` - All 3 data points collected
- `customer_request` - Customer asked to speak with human
- `technical_issue` - System issue requiring transfer
- `call_completed` - Call ended without transfer
- `customer_disconnected` - Customer hung up

### Dropoff Object

| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `time` | string | Dropoff/end time (YYYY-MM-DD HH:mm:ss) | "2025-10-22 10:15:00" |
| `action` | string | Last action before dropoff | "transfer_complete" |

**Dropoff Actions:**
- `transfer_complete` - Successfully transferred
- `name` - Dropped off during name collection
- `model` - Dropped off during car model collection
- `email` - Dropped off during email collection
- `ivr` - Dropped off in IVR
- `customer_disconnect` - Customer hung up

### Response Data Array

Each element in `response_data` array:

| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `key_label` | string | Question asked to customer | "What's your name" |
| `key_value` | string | Data field name | "name" |
| `key_response` | string | Customer's answer | "Vipin Kumar" |
| `attempts` | number | Number of attempts to collect | 1 |
| `remarks` | string | Additional notes | "" |
| `attempts_details` | array | Details of each attempt | See below |

**Attempts Details:**

| Field | Type | Description | Example |
|-------|------|-------------|---------|
| `start_time` | string | Attempt start time | "2025-10-22 10:00:15" |
| `end_time` | string | Attempt end time | "2025-10-22 10:00:30" |
| `sequence` | number | Attempt sequence number | 1 |

---

## 🔄 Data Flow

```
┌─────────────────────┐
│  Telephony Call     │
│  (Python/TypeScript)│
└──────────┬──────────┘
           │
           │ Save Transcript
           │
           ▼
┌─────────────────────┐
│  data/calls/        │
│  transcript.json    │
│  queue.json         │
└──────────┬──────────┘
           │
           │ Queue Processor
           │
           ▼
┌─────────────────────┐
│  Agent Analysis     │
│  Extract Data       │
└──────────┬──────────┘
           │
           │ Transform Data
           │
           ├─────────────────┬──────────────────┐
           │                 │                  │
           ▼                 ▼                  ▼
   ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
   │   Waybeo     │  │ MySpotlight  │  │   Results    │
   │   Webhook    │  │   Webhook    │  │   Storage    │
   └──────────────┘  └──────────────┘  └──────────────┘
```

---

## 🧪 Testing

### Manual Test with curl

```bash
curl --location 'https://testing.myspotlight.co/api/voicebot-lead-save' \
--header 'Content-Type: application/json' \
--header 'Authorization: Bearer ZVFPa2dYSFhpNzczdzQzZVdFdnd2WHVJVXMzSjhmc29HeGIwUWxvbnYxaz0=' \
--data '{
    "customer_name":"Test Customer",
    "call_ref_id":"test_call_123",
    "call_vendor":"Waybeo",
    "recording_url":"",
    "start_time":"2025-10-22 10:00:00",
    "end_time":"2025-10-22 10:15:00",
    "duration":900,
    "store_code":10001,
    "customer_number":9898989898,
    "language":{
        "welcome":"english",
        "conversational":"Hindi"
    },
    "dealer_routing":{
        "status":true,
        "reason":"complete_data_collected",
        "time":"2025-10-22 10:15:00"
    },
    "dropoff":{
        "time":"2025-10-22 10:15:00",
        "action":"transfer_complete"
    },
    "response_data":[
        {
            "key_label":"What'\''s your name",
            "key_value":"name",
            "key_response":"Test Customer",
            "attempts":1,
            "attempts_details":[]
        }
    ]
}'
```

### Expected Response

```json
{
  "success": true,
  "message": "Lead saved successfully"
}
```

---

## 📝 Logs

### Successful Delivery

```
[abc123] 🚀 Processing webhooks...
[abc123] ═══════════════════════════════════════════════════
[abc123] 🔍 MYSPOTLIGHT WEBHOOK PAYLOAD (Complete):
[abc123] ═══════════════════════════════════════════════════
{
  "customer_name": "Vipin Kumar",
  "call_ref_id": "abc123",
  ...
}
[abc123] ═══════════════════════════════════════════════════
[abc123] 🎯 MySpotlight webhook delivered successfully: 200
[abc123] 📊 Delivered: 3 data points, duration: 900s
```

### Failed Delivery (with Retry)

```
[abc123] ❌ MySpotlight webhook failed: HTTP 500: Internal Server Error
🔄 MySpotlight webhook retry 1/3
[abc123] 🎯 MySpotlight webhook delivered successfully: 200
```

---

## 🔍 Troubleshooting

### Issue: Webhook not being sent

**Check:**
```bash
# Verify webhook is enabled
grep WEBHOOKS_ENABLED .env

# Check queue processor logs
pm2 logs voiceagent-queue-processor
```

**Solution:**
```bash
# Enable webhooks
echo "WEBHOOKS_ENABLED=true" >> .env

# Restart queue processor
pm2 restart voiceagent-queue-processor
```

### Issue: Authentication Error (401/403)

**Symptom:**
```
[abc123] ❌ MySpotlight webhook failed: HTTP 401: Unauthorized
```

**Solution:**
```bash
# Verify auth token
grep MYSPOTLIGHT_AUTH_TOKEN .env

# Update token if needed
MYSPOTLIGHT_AUTH_TOKEN=ZVFPa2dYSFhpNzczdzQzZVdFdnd2WHVJVXMzSjhmc29HeGIwUWxvbnYxaz0=
```

### Issue: Timeout Errors

**Symptom:**
```
[abc123] ❌ MySpotlight webhook failed: Request timeout
```

**Solution:**
```bash
# Increase timeout
echo "WEBHOOK_TIMEOUT_MS=20000" >> .env  # 20 seconds

# Restart queue processor
pm2 restart voiceagent-queue-processor
```

### Issue: Missing Data Fields

**Symptom:**
```
[abc123] 📊 Delivered: 0 data points, duration: 0s
```

**Solution:**
1. Check if transcript file has conversation data
2. Verify agent is extracting data correctly
3. Check `response_data` transformation logic

```bash
# View transcript file
cat data/calls/call_abc123_*_transcript.json | jq '.conversation'

# Check result file
cat data/results/call_abc123_*_result.json | jq '.extracted_data'
```

---

## 🎯 Data Transformation Examples

### Example 1: Complete Call

**Input (Transcript):**
```json
{
  "call_id": "abc123",
  "conversation": [
    {"speaker": "assistant", "text": "What's your name?"},
    {"speaker": "user", "text": "Vipin Kumar"},
    {"speaker": "assistant", "text": "Which car model?"},
    {"speaker": "user", "text": "Scorpio N"},
    {"speaker": "assistant", "text": "Your email?"},
    {"speaker": "user", "text": "vipin@example.com"}
  ]
}
```

**Output (MySpotlight):**
```json
{
  "customer_name": "Vipin Kumar",
  "dealer_routing": {"status": true, "reason": "complete_data_collected"},
  "response_data": [
    {"key_label": "What's your name", "key_value": "name", "key_response": "Vipin Kumar", "attempts": 1},
    {"key_label": "Which car model", "key_value": "model", "key_response": "Scorpio N", "attempts": 1},
    {"key_label": "Your email", "key_value": "email", "key_response": "vipin@example.com", "attempts": 1}
  ]
}
```

### Example 2: Partial Call (Dropoff)

**Input:**
```json
{
  "call_id": "abc456",
  "conversation": [
    {"speaker": "assistant", "text": "What's your name?"},
    {"speaker": "user", "text": "Ravi"},
    {"speaker": "assistant", "text": "Which car model?"}
  ]
}
```

**Output:**
```json
{
  "customer_name": "Ravi",
  "dealer_routing": {"status": false, "reason": "customer_disconnected"},
  "dropoff": {"action": "model"},
  "response_data": [
    {"key_label": "What's your name", "key_value": "name", "key_response": "Ravi", "attempts": 1},
    {"key_label": "Which car model", "key_value": "model", "key_response": "", "attempts": 0, "remarks": "Call disconnected by user"}
  ]
}
```

---

## ✅ Production Deployment Checklist

- [ ] **Environment Variables Set**
  - [ ] `MYSPOTLIGHT_WEBHOOK_URL` configured
  - [ ] `MYSPOTLIGHT_AUTH_TOKEN` configured
  - [ ] `WEBHOOKS_ENABLED=true`
  
- [ ] **Services Running**
  - [ ] Queue processor started
  - [ ] Telephony service running (Python or TypeScript)
  
- [ ] **Test Call Made**
  - [ ] Complete call test (all 3 data points)
  - [ ] Partial call test (dropoff)
  - [ ] Transfer test
  
- [ ] **Logs Verified**
  - [ ] MySpotlight webhook delivery successful
  - [ ] Correct payload format
  - [ ] All fields populated correctly
  
- [ ] **MySpotlight Confirms**
  - [ ] Data received on their end
  - [ ] Format matches expectations
  - [ ] No validation errors

---

## 📞 Support

If you encounter issues:

1. **Check Logs:**
   ```bash
   pm2 logs voiceagent-queue-processor --lines 100
   ```

2. **View Raw Payload:**
   Look for `🔍 MYSPOTLIGHT WEBHOOK PAYLOAD (Complete)` in logs

3. **Test Manually:**
   Use curl command to test endpoint directly

4. **Contact MySpotlight:**
   Share payload format and error messages

---

## 🔄 Migration from Old Format

If you were using the old webhook format:

### Old Format (v1)
- Endpoint: `${baseUrl}/api/webhooks/singleinterface`
- Internal webhook only
- Different field names (`Duration`, `Store_code`)

### New Format (MySpotlight v2)
- Endpoint: `https://testing.myspotlight.co/api/voicebot-lead-save`
- External API
- Lowercase field names (`duration`, `store_code`)
- Bearer token authentication

**Migration is automatic** - just update environment variables and restart queue processor!

---

## 📚 Related Documentation

- `PYTHON_TS_COMPARISON.md` - Python vs TypeScript implementation
- `WAYBEO_TELEPHONY_WEBHOOK.md` - Waybeo webhook format
- `DEPLOY_NOW.md` - Deployment instructions


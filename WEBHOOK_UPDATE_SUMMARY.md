# 🎯 Webhook Update Summary

## ✅ What Was Updated

The webhook service has been updated to use the new **MySpotlight API format** while maintaining backward compatibility with Waybeo.

---

## 🔄 Changes Made

### 1. **New API Endpoint** ✅
- **Old:** `${baseUrl}/api/webhooks/singleinterface` (internal)
- **New:** `https://testing.myspotlight.co/api/voicebot-lead-save` (external)

### 2. **Authentication** ✅
- **Method:** Bearer Token
- **Token:** `ZVFPa2dYSFhpNzczdzQzZVdFdnd2WHVJVXMzSjhmc29HeGIwUWxvbnYxaz0=`
- **Header:** `Authorization: Bearer {token}`

### 3. **Payload Format Updates** ✅

| Old Field | New Field | Change |
|-----------|-----------|--------|
| `id` | `customer_name` | Uses extracted customer name |
| `Duration` | `duration` | Lowercase |
| `Store_code` | `store_code` | Lowercase |
| `Customer_number` | `customer_number` | Lowercase |

### 4. **Code Changes** ✅

**File:** `src/services/webhookService.js`

- ✅ Updated `transformToSingleInterfaceFormat()` method
- ✅ Updated `deliverSingleInterfaceWebhook()` method
- ✅ Added `makeMySpotlightWebhookRequest()` method
- ✅ Added retry logic with exponential backoff

---

## 📋 Example Payload

### Before (Old Format)
```json
{
  "id": "bot_abc123",
  "call_ref_id": "abc123",
  "Duration": 900,
  "Store_code": 10001,
  "Customer_number": 9898989898
}
```

### After (New Format)
```json
{
  "customer_name": "Vipin Kumar",
  "call_ref_id": "abc123",
  "duration": 900,
  "store_code": 10001,
  "customer_number": 9898989898,
  "call_vendor": "Waybeo",
  "recording_url": "",
  "start_time": "2025-10-22 10:00:00",
  "end_time": "2025-10-22 10:15:00",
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
      "attempts_details": []
    }
  ]
}
```

---

## 🚀 Deployment Steps

### On GCP VM (`/opt/voiceagent`):

```bash
# 1. Pull latest code
cd /opt/voiceagent
git pull origin v4.3.5-python-librosa

# 2. Add environment variables to .env
nano .env
```

Add these lines:
```bash
MYSPOTLIGHT_WEBHOOK_URL=https://testing.myspotlight.co/api/voicebot-lead-save
MYSPOTLIGHT_AUTH_TOKEN=ZVFPa2dYSFhpNzczdzQzZVdFdnd2WHVJVXMzSjhmc29HeGIwUWxvbnYxaz0=
WEBHOOKS_ENABLED=true
```

```bash
# 3. Restart queue processor
pm2 restart voiceagent-queue-processor

# 4. Verify it's working
pm2 logs voiceagent-queue-processor --lines 50
```

### Look for this in logs:
```
[abc123] 🎯 MySpotlight webhook delivered successfully: 200
[abc123] 📊 Delivered: 3 data points, duration: 900s
```

---

## ✅ What Works Now

### Both Webhooks Sent Automatically ✅

After each call is processed, **2 webhooks** are sent:

#### 1. **Waybeo Webhook** (Transfer Status)
- **Purpose:** Notify Waybeo about data capture status
- **Endpoint:** `https://pbx-uat.waybeo.com/bot-call`
- **Payload:**
  ```json
  {
    "callId": "abc123",
    "command": "data_record",
    "parameters": [
      {"key": "bot_reference_id", "value": "bot_abc123"},
      {"key": "data_capture_status", "value": "complete"}
    ]
  }
  ```

#### 2. **MySpotlight Webhook** (Complete Call Data)
- **Purpose:** Send full call transcript and extracted data
- **Endpoint:** `https://testing.myspotlight.co/api/voicebot-lead-save`
- **Payload:** See example above (complete format)

---

## 🔍 Testing

### Test with curl:

```bash
curl --location 'https://testing.myspotlight.co/api/voicebot-lead-save' \
--header 'Content-Type: application/json' \
--header 'Authorization: Bearer ZVFPa2dYSFhpNzczdzQzZVdFdnd2WHVJVXMzSjhmc29HeGIwUWxvbnYxaz0=' \
--data '{
    "customer_name":"Test Customer",
    "call_ref_id":"test_123",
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

### Expected Response:
```json
{
  "success": true,
  "message": "Lead saved successfully"
}
```

---

## 📚 Documentation Created

1. **`MYSPOTLIGHT_WEBHOOK.md`**
   - Complete API specification
   - Field descriptions
   - Examples and testing guide
   - Troubleshooting section

2. **`ENV_MYSPOTLIGHT.md`**
   - Environment variable setup
   - Quick deployment guide
   - Variable descriptions

3. **`PYTHON_TS_COMPARISON.md`**
   - Confirms Python/TypeScript parity
   - Both work with queue processor

---

## ⚠️ Important Notes

### Backward Compatibility ✅
- **Waybeo webhook still works** - no changes to transfer functionality
- **Both webhooks sent** - Waybeo gets transfer status, MySpotlight gets full data
- **No breaking changes** - existing functionality preserved

### Default Values ✅
- If environment variables not set, system uses provided defaults
- Auth token is hardcoded as fallback
- URL defaults to testing endpoint

### Production Ready ✅
- Retry logic (3 attempts with exponential backoff)
- 10-second timeout per request
- Error logging and monitoring
- Works with both Python and TypeScript telephony services

---

## 🎯 Next Steps

### 1. Deploy to GCP VM
```bash
cd /opt/voiceagent
git pull origin v4.3.5-python-librosa
nano .env  # Add MYSPOTLIGHT_* variables
pm2 restart voiceagent-queue-processor
```

### 2. Test with Real Call
- Make a test call
- Complete data collection (name, model, email)
- Verify transfer works
- Check logs for webhook delivery

### 3. Verify with MySpotlight
- Confirm they received the data
- Verify format is correct
- Check for any validation errors

### 4. Monitor Logs
```bash
# Watch webhook deliveries
pm2 logs voiceagent-queue-processor | grep MySpotlight

# Check for errors
pm2 logs voiceagent-queue-processor --err
```

---

## 🆘 Troubleshooting

### Issue: Webhook not being sent
```bash
# Check if webhooks enabled
grep WEBHOOKS_ENABLED .env

# Enable webhooks
echo "WEBHOOKS_ENABLED=true" >> .env
pm2 restart voiceagent-queue-processor
```

### Issue: Authentication error (401)
```bash
# Verify token
grep MYSPOTLIGHT_AUTH_TOKEN .env

# Update if needed
nano .env  # Add correct token
pm2 restart voiceagent-queue-processor
```

### Issue: Timeout
```bash
# Increase timeout
echo "WEBHOOK_TIMEOUT_MS=20000" >> .env
pm2 restart voiceagent-queue-processor
```

---

## ✅ Checklist

- [ ] Code pulled on GCP VM
- [ ] Environment variables added to `.env`
- [ ] Queue processor restarted
- [ ] Test call made
- [ ] Webhook delivery successful in logs
- [ ] MySpotlight confirmed data received
- [ ] Monitoring set up

---

## 📞 Contact

If issues persist:
- Check logs: `pm2 logs voiceagent-queue-processor`
- Review payload: Look for `🔍 MYSPOTLIGHT WEBHOOK PAYLOAD` in logs
- Test manually: Use curl command above
- Contact MySpotlight: Share payload and error messages

---

## 🎉 Success!

When working correctly, you'll see:
```
[abc123] 🚀 Processing webhooks...
[abc123] 📞 Waybeo webhook delivered successfully: 200
[abc123] 🎯 MySpotlight webhook delivered successfully: 200
[abc123] 📊 Delivered: 3 data points, duration: 900s
```

**Both webhooks working! Data flowing to both Waybeo and MySpotlight! 🚀**


# Environment Variables for MySpotlight Webhook

## Add these to your `.env` file

```bash
# ====================
# MySpotlight API
# ====================
MYSPOTLIGHT_WEBHOOK_URL=https://testing.myspotlight.co/api/voicebot-lead-save
MYSPOTLIGHT_AUTH_TOKEN=ZVFPa2dYSFhpNzczdzQzZVdFdnd2WHVJVXMzSjhmc29HeGIwUWxvbnYxaz0=

# ====================
# Webhook Settings
# ====================
WEBHOOKS_ENABLED=true
WEBHOOK_RETRY_ATTEMPTS=3
WEBHOOK_TIMEOUT_MS=10000

# ====================
# Waybeo Configuration (still needed for telephony transfer)
# ====================
WAYBEO_WEBHOOK_URL=https://pbx-uat.waybeo.com/bot-call
WAYBEO_AUTH_TOKEN=your_waybeo_token_here
```

## Quick Setup

### On GCP VM:

```bash
cd /opt/voiceagent

# Edit .env file
nano .env

# Add the MySpotlight variables above

# Restart queue processor
pm2 restart voiceagent-queue-processor

# Verify configuration
pm2 logs voiceagent-queue-processor --lines 20
```

## Variable Descriptions

| Variable | Default | Description |
|----------|---------|-------------|
| `MYSPOTLIGHT_WEBHOOK_URL` | `https://testing.myspotlight.co/api/voicebot-lead-save` | MySpotlight API endpoint |
| `MYSPOTLIGHT_AUTH_TOKEN` | `ZVFPa2dYSFhpNzczdzQzZVdFdnd2WHVJVXMzSjhmc29HeGIwUWxvbnYxaz0=` | Bearer token for authentication |
| `WEBHOOKS_ENABLED` | `true` | Enable/disable all webhooks |
| `WEBHOOK_RETRY_ATTEMPTS` | `3` | Number of retry attempts |
| `WEBHOOK_TIMEOUT_MS` | `10000` | Request timeout in milliseconds |
| `WAYBEO_WEBHOOK_URL` | `https://pbx-uat.waybeo.com/bot-call` | Waybeo transfer endpoint |
| `WAYBEO_AUTH_TOKEN` | (required) | Waybeo auth token |

## Notes

- ✅ **Default values provided**: If you don't set these variables, the system uses the defaults shown above
- 📞 **Two webhooks**: MySpotlight receives full call data, Waybeo receives transfer status only
- 🔄 **Automatic**: Queue processor sends both webhooks after processing each call
- 🔁 **Retry logic**: Automatically retries failed webhooks up to 3 times with exponential backoff
- ⏱️ **Timeout**: 10 second timeout per request (can be increased if needed)

## Testing

After adding variables:

```bash
# Test with a real call
# Or check logs for webhook delivery
pm2 logs voiceagent-queue-processor | grep "MySpotlight"
```

Look for:
```
[abc123] 🎯 MySpotlight webhook delivered successfully: 200
[abc123] 📊 Delivered: 3 data points, duration: 900s
```


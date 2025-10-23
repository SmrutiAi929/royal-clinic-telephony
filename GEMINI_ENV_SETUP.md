# Gemini Live API Environment Setup - v4.4.0

## Required Environment Variables

Add these to your `.env` file in the project root:

```bash
# Gemini API Key (REQUIRED)
# Get your key from: https://ai.google.dev/
GEMINI_API_KEY=AIzaSyC5poE7hiehjCvNo7T9ekpOeGpqlgT2LgI

# Gemini Model (Optional - defaults to native audio model)
GEMINI_MODEL=gemini-2.5-flash-native-audio-preview-09-2025

# Waybeo Telephony Configuration (same as before)
WAYBEO_AUTH_TOKEN=your_waybeo_auth_token_here
WAYBEO_WEBHOOK_URL=https://pbx-uat.waybeo.com/bot-call

# Server Configuration
HOST=0.0.0.0
PYTHON_PORT=8081

# Call Transfer (Optional - defaults to true)
ENABLE_CALL_TRANSFER=true
```

## Setup Instructions

### 1. Update .env file on GCP VM

```bash
cd /opt/voiceagent
nano .env
```

Add or update these lines:
```bash
GEMINI_API_KEY=AIzaSyC5poE7hiehjCvNo7T9ekpOeGpqlgT2LgI
GEMINI_MODEL=gemini-2.5-flash-native-audio-preview-09-2025
```

Save and exit (Ctrl+X, Y, Enter)

### 2. Verify Configuration

```bash
cat .env | grep GEMINI
```

Should show:
```
GEMINI_API_KEY=AIzaSyC5poE7hiehjCvNo7T9ekpOeGpqlgT2LgI
GEMINI_MODEL=gemini-2.5-flash-native-audio-preview-09-2025
```

### 3. Deploy

```bash
git fetch origin
git checkout v4.4.0-gemini-live
git pull origin v4.4.0-gemini-live
./deploy-python-telephony.sh
```

### 4. Verify Deployment

Check logs for Gemini connection:
```bash
tail -f logs/python-telephony.log
```

You should see:
```
🐍 Python Telephony Service Configuration - v4.4.0
🤖 Voice API: Gemini Live API
📦 Model: gemini-2.5-flash-native-audio-preview-09-2025
```

## Rollback to OpenAI (if needed)

```bash
git checkout v4.3.5-python-librosa
./deploy-python-telephony.sh
```

Make sure your .env has `OPENAI_API_KEY` set.


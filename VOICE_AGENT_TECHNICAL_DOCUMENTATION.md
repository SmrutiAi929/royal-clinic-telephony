# Voice Agent Technical Documentation
## End-to-End Voice-to-Voice System Architecture

**Version:** 4.4.0  
**Type:** Voice-to-Voice Conversational AI System  
**Use Case:** Automotive Dealership Lead Capture

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Architecture Components](#2-architecture-components)
3. [Call Flow & Session Management](#3-call-flow--session-management)
4. [Audio Processing Pipeline](#4-audio-processing-pipeline)
5. [Voice AI Engine](#5-voice-ai-engine)
6. [Conversation State Management](#6-conversation-state-management)
7. [Data Extraction & Processing](#7-data-extraction--processing)
8. [Webhook Integration](#8-webhook-integration)
9. [Call Transfer Protocol](#9-call-transfer-protocol)
10. [Security & Scalability](#10-security--scalability)

---

## 1. System Overview

### 1.1 Purpose

The Voice Agent is an end-to-end voice-to-voice conversational AI system designed to handle inbound phone calls for automotive dealerships. It:

- **Greets customers** in natural, human-like voice
- **Collects essential information**: Name, Car Model Interest, Email
- **Supports multilingual conversations**: 9 Indian languages + English
- **Transfers to dealers** after data collection or on customer request
- **Delivers structured data** to CRM systems via webhooks

### 1.2 Key Features

- ✅ **Native Audio Processing**: Voice-to-voice (no text intermediaries)
- ✅ **Real-time Streaming**: Bidirectional audio streaming (<200ms latency)
- ✅ **Automatic Turn Detection**: Built-in voice activity detection
- ✅ **Multilingual Support**: 10 languages with automatic detection
- ✅ **Professional Audio Quality**: Crystal-clear voice with librosa processing
- ✅ **Async Data Processing**: Queue-based extraction and webhook delivery
- ✅ **Call Transfer Integration**: Seamless handoff to human agents

### 1.3 Technology Stack

| Layer | Technology |
|-------|-----------|
| **Language** | Python 3.9+ |
| **Telephony Protocol** | WebSocket (8kHz PCM16) |
| **Voice AI Engine** | Cloud-based generative AI API |
| **Audio Processing** | librosa (professional-grade resampling) |
| **Data Extraction** | NLP-based conversation analysis |
| **Webhooks** | REST API integration (Waybeo, MySpotlight) |
| **Queue System** | File-based async processing |

---

## 2. Architecture Components

### 2.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         INBOUND PHONE CALL                          │
└─────────────────────────┬───────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    TELEPHONY PROVIDER (Waybeo)                      │
│  • Converts phone call to WebSocket                                 │
│  • Streams 8kHz PCM16 audio                                         │
│  • Sends call metadata (DID, store code)                            │
└─────────────────────────┬───────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    WEBSOCKET SERVER (Port 8080)                     │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │              SESSION MANAGER                                   │ │
│  │  • Creates unique session per call (UCID)                     │ │
│  │  • Manages call state & lifecycle                             │ │
│  │  • Buffers audio & transcripts                                │ │
│  └───────────────────────────────────────────────────────────────┘ │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │              AUDIO PROCESSOR                                   │ │
│  │  • Upsamples: 8kHz → 16kHz (input)                           │ │
│  │  • Downsamples: 24kHz → 8kHz (output)                        │ │
│  │  • Professional-grade resampling (librosa)                    │ │
│  │  • Buffering for jitter elimination                           │ │
│  └───────────────────────────────────────────────────────────────┘ │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │              VOICE AI CONNECTOR                                │ │
│  │  • Manages voice AI API connection                            │ │
│  │  • Bidirectional audio streaming                              │ │
│  │  • Receives real-time transcriptions                          │ │
│  │  • Handles function calls (transfer)                          │ │
│  └───────────────────────────────────────────────────────────────┘ │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │              TRANSCRIPT MANAGER                                │ │
│  │  • Accumulates conversation history                           │ │
│  │  • Buffers incomplete sentences                               │ │
│  │  • Saves to JSON files for processing                         │ │
│  └───────────────────────────────────────────────────────────────┘ │
└─────────────────────────┬───────────────────────────────────────────┘
                          │
        ┌─────────────────┴─────────────────┐
        │                                   │
        ▼                                   ▼
┌───────────────────┐            ┌──────────────────────┐
│  VOICE AI ENGINE  │            │  TRANSFER SERVICE    │
│  (Cloud API)      │            │  (Waybeo API)        │
│  • Voice gen      │            │  • Call handoff      │
│  • NLU            │            │  • Dealer routing    │
│  • Turn detection │            │                      │
└─────────┬─────────┘            └──────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    ASYNC PROCESSING QUEUE                           │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │              TRANSCRIPT AGENT (LLM-based)                      │ │
│  │  • Analyzes conversation                                       │ │
│  │  • Extracts: Name, Car Model, Email                           │ │
│  │  • Validates & structures data                                │ │
│  │  • Generates analytics                                         │ │
│  └───────────────────────────────────────────────────────────────┘ │
│                                                                     │
│  ┌───────────────────────────────────────────────────────────────┐ │
│  │              WEBHOOK SERVICE                                   │ │
│  │  • Transforms data to partner formats                         │ │
│  │  • Delivers to telephony provider (Waybeo)                    │ │
│  │  • Delivers to CRM system (MySpotlight)                       │ │
│  │  • Retry logic & error handling                               │ │
│  └───────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.2 Component Responsibilities

#### **WebSocket Server**
- **Port**: 8080 (production), 8081 (testing)
- **Protocol**: WebSocket with JSON message format
- **Endpoint**: `/ws` (production), `/wsNew1` (testing)
- **Concurrency**: Handles multiple simultaneous calls
- **Lifecycle**: From `start` event to `stop`/`close` event

#### **Session Manager**
- **UCID Generation**: UUID v4 for unique call identification
- **State Tracking**: Connection status, audio buffers, transcripts
- **Customer Data**: DID (phone number), store code from telephony provider
- **Buffer Management**: Audio (200ms chunks), Transcripts (sentence accumulation)

#### **Audio Processor**
- **Input Pipeline**: 8kHz PCM16 → 16kHz PCM16 (2x upsample)
- **Output Pipeline**: 24kHz PCM16 → 8kHz PCM16 (3x downsample)
- **Algorithm**: librosa with soxr_hq (highest quality)
- **Anti-aliasing**: Prevents artifacts during downsampling
- **Buffering**: 200ms chunks for stable playback

#### **Voice AI Connector**
- **API Type**: Cloud-based voice AI with native audio support
- **Input**: 16kHz PCM16 audio stream
- **Output**: 24kHz PCM16 audio + real-time transcriptions
- **Features**: Built-in VAD, turn detection, function calling
- **Configuration**: System instructions, tool definitions, audio settings

#### **Transcript Manager**
- **Buffering**: Word-by-word accumulation into complete sentences
- **Sentence Detection**: Ends with punctuation (. ! ?)
- **Role Tracking**: User vs. Assistant messages
- **Timestamps**: Millisecond precision for analytics
- **Persistence**: JSON files in `data/transcripts/`

#### **Queue Processor**
- **Trigger**: New files in `data/processing/`
- **Analysis**: LLM-based conversation understanding
- **Extraction**: Name, car model, email with validation
- **Output**: Structured result JSON in `data/results/`

#### **Webhook Service**
- **Format Transformation**: Internal → Partner-specific formats
- **Destinations**: Telephony provider + CRM system
- **Authentication**: Bearer token
- **Retry Logic**: Exponential backoff (3 attempts)
- **Async Delivery**: Non-blocking webhook calls

---

## 3. Call Flow & Session Management

### 3.1 Call Lifecycle

```
┌─────────────────────────────────────────────────────────────────────┐
│                          CALL LIFECYCLE                             │
└─────────────────────────────────────────────────────────────────────┘

1. CALL INITIATED
   ├─ Telephony provider receives inbound call
   ├─ Establishes WebSocket connection to voice agent
   └─ Sends "start" event with metadata (UCID, DID, store_code)

2. SESSION CREATION
   ├─ Voice agent creates Session object (UCID)
   ├─ Initializes audio/transcript buffers
   ├─ Captures customer phone number (DID)
   └─ Starts voice AI connection in parallel

3. GREETING PHASE
   ├─ Voice AI generates greeting audio (English)
   ├─ Audio streams to customer in real-time
   └─ Customer hears: "Namaskar... Welcome to Dee Emm Mahindra..."

4. CONVERSATION PHASE
   ├─ Customer speaks (8kHz audio → upsampled to 16kHz → voice AI)
   ├─ Voice AI detects turn completion (built-in VAD)
   ├─ Voice AI generates response (24kHz audio + transcript)
   ├─ Audio downsampled to 8kHz → streamed to customer
   ├─ Transcripts buffered and saved
   └─ Loop continues until data collected or transfer requested

5. DATA COLLECTION
   ├─ Voice AI asks for: Name, Car Model, Email
   ├─ Voice AI confirms each response
   ├─ Transcripts capture all Q&A pairs
   └─ Customer data stored in session

6. TRANSFER PHASE (Optional)
   ├─ Voice AI speaks transfer message
   ├─ Waits 5 seconds for message completion
   ├─ Calls Waybeo transfer API
   └─ Waybeo routes call to dealer

7. CALL END
   ├─ Telephony provider sends "stop"/"close" event
   ├─ Or customer hangs up
   └─ Session cleanup initiated

8. POST-CALL PROCESSING
   ├─ Transcript saved to data/transcripts/
   ├─ Queue entry created in data/processing/
   ├─ Async agent analyzes conversation
   ├─ Extracts structured data
   └─ Delivers webhooks to partners

9. SESSION CLEANUP
   ├─ Close voice AI connection
   ├─ Flush audio/transcript buffers
   ├─ Remove from active sessions
   └─ Release resources
```

### 3.2 Session State Management

Each call session maintains the following state:

```python
class Session:
    # Identifiers
    ucid: str                    # Unique call ID
    customer_number: str         # Customer phone (DID)
    
    # Connections
    client_ws: WebSocket         # Telephony provider connection
    voice_ai_connection: object  # Voice AI API connection
    
    # Audio Management
    audio_buffer: list           # Accumulate audio chunks (200ms target)
    target_chunk_size: int       # 1600 samples = 200ms @ 8kHz
    
    # Transcript Management
    transcripts: list            # Complete sentences
    rich_transcript: list        # With timestamps & roles
    transcript_buffer_user: str  # Accumulate user words
    transcript_buffer_assistant: str  # Accumulate assistant words
    
    # Timing
    start_time: float            # Call start timestamp
    last_transcript_time: float  # For timeout detection
    
    # Flags
    connected: bool              # Connection active
    transcript_saved: bool       # Already saved (during transfer)
```

### 3.3 Connection Management

#### **Telephony Connection (WebSocket)**
- **Direction**: Bidirectional
- **Messages**:
  - **Inbound**: `start`, `media`, `stop`, `close`
  - **Outbound**: `media` (audio samples)
- **Audio Format**: 8kHz, 16-bit PCM, mono, little-endian
- **Message Format**: JSON with `event`, `ucid`, `data` fields

#### **Voice AI Connection (API SDK)**
- **Direction**: Bidirectional streaming
- **Protocol**: WebSocket (managed by SDK)
- **Input**: 16kHz PCM16 audio chunks
- **Output**: 24kHz PCM16 audio + transcriptions + function calls
- **Authentication**: API key
- **Configuration**: System instructions, tools, audio settings

---

## 4. Audio Processing Pipeline

### 4.1 Input Audio Pipeline (User → Voice AI)

```
┌─────────────────────────────────────────────────────────────────────┐
│                    INPUT AUDIO PIPELINE                             │
└─────────────────────────────────────────────────────────────────────┘

STEP 1: Receive from Telephony
├─ Format: 8kHz, 16-bit PCM, mono
├─ Chunk size: Variable (40ms typical = 640 bytes = 320 samples)
└─ Encoding: Little-endian signed integer

STEP 2: Convert to NumPy Array
├─ JSON samples array → numpy.ndarray
└─ Type: int16

STEP 3: Upsample to 16kHz (Voice AI Input Rate)
├─ Algorithm: librosa.resample()
├─ Method: linear interpolation
├─ Ratio: 2.0x (8kHz → 16kHz)
├─ Process:
│  ├─ Convert int16 → float32 (normalize to [-1.0, 1.0])
│  ├─ Apply linear resampling (smoothest, no ringing)
│  └─ Convert float32 → int16 (with clipping)
└─ Output: 640 samples @ 16kHz (40ms)

STEP 4: Encode to Base64
├─ Convert numpy array → bytes (tobytes())
└─ Base64 encode for transmission

STEP 5: Send to Voice AI API
├─ Format: {"data": base64_audio, "mime_type": "audio/pcm"}
└─ Transmission: Real-time streaming via WebSocket
```

### 4.2 Output Audio Pipeline (Voice AI → User)

```
┌─────────────────────────────────────────────────────────────────────┐
│                    OUTPUT AUDIO PIPELINE                            │
└─────────────────────────────────────────────────────────────────────┘

STEP 1: Receive from Voice AI API
├─ Format: 24kHz, 16-bit PCM, mono
├─ Chunk size: Variable (streaming)
└─ Encoding: Base64

STEP 2: Decode from Base64
├─ Base64 string → bytes
└─ bytes → numpy.ndarray (int16)

STEP 3: Downsample to 8kHz (Telephony Output Rate)
├─ Algorithm: librosa.resample()
├─ Method: soxr_hq (highest quality)
├─ Ratio: 0.333x (24kHz → 8kHz)
├─ Anti-aliasing: Automatic low-pass filter
├─ Process:
│  ├─ Convert int16 → float32
│  ├─ Apply soxr_hq resampling (best for 3:1 ratio)
│  │  └─ Includes optimal anti-aliasing filter
│  └─ Convert float32 → int16 (with 90% gain to prevent clipping)
└─ Output: ~267 samples @ 8kHz (from 800 @ 24kHz)

STEP 4: Buffer for Consistent Chunks
├─ Accumulate samples in session audio buffer
├─ Target: 1600 samples = 200ms @ 8kHz
├─ Reason: Eliminates jitter from small chunks
└─ Flush: When buffer >= target size

STEP 5: Send to Telephony Provider
├─ Format: JSON with samples array
├─ Message structure:
│  {
│    "event": "media",
│    "ucid": "call-uuid",
│    "data": {
│      "samples": [int16, int16, ...],
│      "bitsPerSample": 16,
│      "sampleRate": 8000,
│      "channelCount": 1,
│      "numberOfFrames": 1600,
│      "type": "data"
│    }
│  }
└─ Timing: Real-time streaming (no artificial delays)
```

### 4.3 Audio Quality Optimizations

#### **Why librosa?**
- **Professional-grade resampling**: Better than naive decimation
- **Anti-aliasing**: Prevents high-frequency artifacts
- **soxr_hq algorithm**: Optimal for large downsampling ratios (3:1)
- **Result**: Crystal-clear voice, no white noise, no distortion

#### **Why 200ms Buffering?**
- **Problem**: Small chunks (40ms) cause jitter in telephony playback
- **Solution**: Accumulate into 200ms chunks before sending
- **Benefit**: Smooth, natural playback without stuttering
- **Trade-off**: Minimal latency increase (~160ms) for stability

#### **Why 90% Gain Reduction?**
- **Problem**: Loud audio can clip (distort) during int16 conversion
- **Solution**: Apply 0.90 multiplier to float32 before conversion
- **Benefit**: Prevents clipping while maintaining loudness
- **Result**: Professional sound quality

---

## 5. Voice AI Engine

### 5.1 Architecture

The voice AI engine is a cloud-based generative AI service that provides:

1. **Native Audio Understanding**: Processes audio directly (no text bottleneck)
2. **Natural Voice Generation**: Produces human-like speech in real-time
3. **Conversational Intelligence**: Understands context, intent, and turn-taking
4. **Built-in VAD**: Automatically detects when user finishes speaking
5. **Function Calling**: Can trigger actions (like call transfer)
6. **Multilingual Support**: Handles 10 languages seamlessly

### 5.2 Configuration

```python
voice_ai_config = {
    # System Instructions (Agent Personality & Behavior)
    "system_instruction": AGENT_INSTRUCTIONS,
    
    # Response Modality (Audio-only, no text responses)
    "response_modalities": ["AUDIO"],
    
    # Tools (Function Definitions)
    "tools": [transfer_call_tool],
    
    # Transcription (Enable real-time transcriptions)
    "output_audio_transcription": {},  # Assistant speech → text
    "input_audio_transcription": {},   # User speech → text
}
```

### 5.3 Agent Instructions (System Prompt)

The agent behavior is defined through comprehensive system instructions that specify:

#### **Role & Personality**
- Friendly Mahindra dealership assistant
- Warm, conversational, human-like tone
- Avoids robotic or monotonous delivery
- Uses natural pauses and inflection

#### **Data Collection Requirements**
1. **Full Name**: Customer's complete name
2. **Car Model**: Specific Mahindra model interested in
3. **Email ID**: Valid email address

#### **Multilingual Protocol**
1. **Start in English**: Always greet in English first
2. **Detect User Language**: Listen to customer's response
3. **Auto-Switch**: Switch to customer's language
4. **Language Persistence**: Stay in detected language throughout call
5. **Supported Languages**: Hindi, English, Marathi, Telugu, Tamil, Malayalam, Gujarati, Punjabi, Kannada, Bengali

#### **Conversation Flow**
1. Greet → "Namaskar... Welcome to Dee Emm Mahindra dealer..."
2. Ask for Name → Confirm
3. Ask for Car Model → Confirm
4. Ask for Email → Confirm (spell out for accuracy)
5. Transfer → Speak transfer message, then call function

#### **Function Calling Protocol**
- **Condition 1**: Have ALL 3 data points (Name + Model + Email)
  - Action: Speak transfer message, then call `transfer_call(reason="data_collected")`
- **Condition 2**: Customer explicitly requests dealer
  - Action: Speak transfer message, then call `transfer_call(reason="customer_request")`

### 5.4 Real-time Transcription

The voice AI provides real-time transcriptions of both sides of the conversation:

```python
# User speech transcription
{
  "type": "transcript",
  "role": "user",
  "text": "Mera naam Rajesh Kumar hai"
}

# Assistant speech transcription
{
  "type": "transcript",
  "role": "assistant",
  "text": "धन्यवाद राजेश जी। आप कौन सा महिंद्रा मॉडल चाहते हैं?"
}
```

These transcriptions are:
- **Streaming**: Arrive word-by-word in real-time
- **Accurate**: Match the spoken audio precisely
- **Buffered**: Accumulated into complete sentences for storage
- **Timestamped**: For analytics and debugging

### 5.5 Audio Response Generation

The voice AI generates audio responses with:

- **Latency**: ~200-300ms from user finish to response start
- **Quality**: Natural, human-like voice
- **Streaming**: Audio arrives in real-time chunks (not batch)
- **Format**: 24kHz, 16-bit PCM, mono
- **Language**: Matches customer's detected language

### 5.6 Turn Detection (VAD)

Built-in Voice Activity Detection:
- **Automatic**: No manual VAD required
- **Accurate**: Detects end of speech reliably
- **Context-aware**: Understands natural pauses vs. turn completion
- **Indicator**: `turn_complete` event signals response should begin

---

## 6. Conversation State Management

### 6.1 Transcript Buffering

To handle streaming word-by-word transcriptions, the system uses **sentence buffering**:

```python
# Streaming transcriptions arrive word-by-word
"Mera" → "naam" → "Rajesh" → "hai."

# Buffer accumulates words
transcript_buffer = ""
transcript_buffer += "Mera "    # "Mera "
transcript_buffer += "naam "    # "Mera naam "
transcript_buffer += "Rajesh "  # "Mera naam Rajesh "
transcript_buffer += "hai."     # "Mera naam Rajesh hai."

# Sentence complete (ends with '.')
# → Save to transcript history
# → Clear buffer
```

**Benefits:**
- Avoids saving every word as separate entry
- Natural sentence boundaries
- Reduces storage size
- Easier to analyze

### 6.2 Conversation History Structure

Each session maintains a rich conversation history:

```python
rich_transcript = [
  {
    "timestamp": "2025-01-29T10:15:23.456Z",
    "timestamp_unix": 1738152923.456,
    "role": "assistant",
    "content": "Namaskar! Welcome to Dee Emm Mahindra dealer. How may I help you today?"
  },
  {
    "timestamp": "2025-01-29T10:15:28.123Z",
    "timestamp_unix": 1738152928.123,
    "role": "user",
    "content": "Mera naam Rajesh Kumar hai aur main Scorpio chahta hoon."
  },
  {
    "timestamp": "2025-01-29T10:15:32.789Z",
    "timestamp_unix": 1738152932.789,
    "role": "assistant",
    "content": "धन्यवाद राजेश जी। Scorpio बहुत अच्छी choice है। कृपया अपना email ID बताएं?"
  }
]
```

### 6.3 Language Detection

Language is detected from user messages using multiple methods:

#### **Method 1: Unicode Range Detection**
```python
# Devanagari (Hindi/Marathi): U+0900 to U+097F
# Telugu: U+0C00 to U+0C7F
# Tamil: U+0B80 to U+0BFF
# Malayalam: U+0D00 to U+0D7F
```

#### **Method 2: Common Word Patterns**
```python
# Hindi: haan, nahin, ji, acha, theek, mera, main
# Telugu: ledu, nenu, namaskaram, kavali
# Tamil: illa, naan, vanakkam
```

#### **Detection Logic**
1. Combine all user messages
2. Check for language-specific Unicode characters
3. Check for language-specific common words
4. Calculate percentage of messages in each language
5. If ≥75% in one language → that language, else English

### 6.4 Timeout & Health Monitoring

The system monitors conversation health:

```python
# Health check every 2 seconds
if time_since_last_response > 22 seconds:
    print("⚠️  Warning: No response for 22s")
    print("⏳ Will auto-transfer in 8s if no response")

if time_since_last_response > 30 seconds:
    print("🚨 CRITICAL: No response for 30s")
    print("🔄 AUTO-TRANSFER: Playing fallback message")
    # Play: "I apologize for the delay. Let me transfer you to a dealer."
    # Execute transfer
```

---

## 7. Data Extraction & Processing

### 7.1 Async Processing Architecture

After a call ends, data extraction happens **asynchronously** to avoid blocking:

```
Call Ends
    ↓
Save Transcript
(data/transcripts/call_{ucid}_{timestamp}_transcript.json)
    ↓
Create Queue Entry
(data/processing/call_{ucid}_{timestamp}_queue.json)
    ↓
Queue Processor Detects New File
    ↓
Transcript Agent (LLM-based) Analyzes Conversation
    ↓
Extracts Structured Data
    ↓
Saves Results
(data/results/call_{ucid}_{timestamp}_result.json)
    ↓
Webhook Service Delivers to Partners
```

### 7.2 Transcript File Format

```json
{
  "call_id": "e9f00a56-7c78-4593-bcef-c24a7f649430",
  "timestamp": "2025-01-29T10:20:45Z",
  "call_start_time": 1738152923000,
  "call_end_time": 1738153045000,
  "call_duration": 122000,
  "conversation_language": "hindi",
  "customer_number": "9876543210",
  "did": "9876543210",
  "conversation": [
    {
      "timestamp": "2025-01-29T10:15:23.456Z",
      "speaker": "assistant",
      "text": "Namaskar! Welcome to Dee Emm Mahindra dealer...",
      "event_type": "response_audio_transcript_done"
    },
    {
      "timestamp": "2025-01-29T10:15:28.123Z",
      "speaker": "user",
      "text": "Mera naam Rajesh Kumar hai aur main Scorpio chahta hoon",
      "event_type": "transcription_completed"
    }
  ],
  "current_sales_data": {
    "full_name": null,
    "car_model": null,
    "email_id": null,
    "verified_fields": [],
    "processing_status": "pending"
  },
  "analytics": {
    "total_exchanges": 8,
    "user_messages": 4,
    "assistant_messages": 4,
    "question_answer_pairs": 0,
    "parameters_attempted": [],
    "parameters_captured": []
  }
}
```

### 7.3 Queue Entry Format

```json
{
  "call_id": "e9f00a56-7c78-4593-bcef-c24a7f649430",
  "transcript_file": "call_e9f00a56_1738153045000_transcript.json",
  "created_at": "2025-01-29T10:20:45Z",
  "status": "pending",
  "priority": "normal"
}
```

### 7.4 Transcript Agent (LLM-based Extraction)

The async transcript agent uses an LLM to analyze the conversation:

**Input:**
- Full conversation transcript
- Metadata (language, duration, etc.)

**Analysis Tasks:**
1. **Extract Name**: Find customer's full name
2. **Extract Car Model**: Identify Mahindra model interested in
3. **Extract Email**: Parse email address with validation
4. **Validate Data**: Check completeness and accuracy
5. **Generate Analytics**: Q&A pairs, attempts per field, dropoff points

**Output (Result JSON):**
```json
{
  "call_id": "e9f00a56-7c78-4593-bcef-c24a7f649430",
  "processing_status": "complete",
  "extracted_data": {
    "overall_status": "complete",
    "data_points": {
      "full_name": {
        "value": "Rajesh Kumar",
        "confidence": 0.95,
        "status": "confirmed",
        "attempts": 1
      },
      "car_model": {
        "value": "Scorpio",
        "confidence": 1.0,
        "status": "confirmed",
        "attempts": 1
      },
      "email_id": {
        "value": "rajesh.kumar@gmail.com",
        "confidence": 0.92,
        "status": "confirmed",
        "attempts": 2
      }
    }
  },
  "call_analytics": {
    "question_answer_pairs": [
      {
        "question": "May I know your name please?",
        "answer": "Mera naam Rajesh Kumar hai",
        "data_type": "full_name",
        "timestamp": "2025-01-29T10:15:28Z"
      }
    ],
    "parameters_attempted": ["full_name", "car_model", "email_id"],
    "parameters_captured": ["full_name", "car_model", "email_id"],
    "drop_off_point": null
  }
}
```

---

## 8. Webhook Integration

### 8.1 Webhook Destinations

After data extraction, the system delivers webhooks to two partners:

1. **Telephony Provider (Waybeo)**: Call status notification
2. **CRM System (MySpotlight/SingleInterface)**: Complete lead data

### 8.2 Waybeo Webhook Format

**Purpose**: Notify telephony provider of data capture status

**Endpoint**: `https://pbx-uat.waybeo.com/bot-call`

**Authentication**: Bearer token

**Payload**:
```json
{
  "callId": "e9f00a56-7c78-4593-bcef-c24a7f649430",
  "command": "data_record",
  "parameters": [
    {
      "key": "bot_reference_id",
      "value": "bot_e9f00a56-7c78-4593-bcef-c24a7f649430"
    },
    {
      "key": "data_capture_status",
      "value": "complete"
    }
  ]
}
```

**Status Values**:
- `complete`: All 3 data points captured
- `partial`: Some data captured but incomplete
- `none`: No data captured

### 8.3 MySpotlight Webhook Format

**Purpose**: Deliver complete lead data to CRM

**Endpoint**: `https://testing.myspotlight.co/api/voicebot-lead-save`

**Authentication**: Bearer token

**Payload**:
```json
{
  "customer_name": "Rajesh Kumar",
  "call_ref_id": "e9f00a56-7c78-4593-bcef-c24a7f649430",
  "call_vendor": "Waybeo",
  "recording_url": "",
  "start_time": "2025-01-29 10:15:23",
  "end_time": "2025-01-29 10:20:45",
  "duration": 322,
  "store_code": 10001,
  "customer_number": 9876543210,
  "language": {
    "welcome": "english",
    "conversational": "hindi"
  },
  "dealer_routing": {
    "status": true,
    "reason": "call completed",
    "time": "2025-01-29 10:20:40"
  },
  "dropoff": {
    "time": "",
    "action": ""
  },
  "response_data": [
    {
      "key_label": "What's your name",
      "key_value": "name",
      "key_response": "Rajesh Kumar",
      "attempts": 1,
      "attempts_details": [
        {
          "start_time": "2025-01-29 10:15:25",
          "end_time": "2025-01-29 10:15:28",
          "sequence": 1
        }
      ],
      "remarks": "confirmed"
    },
    {
      "key_label": "Which model you are looking for",
      "key_value": "model",
      "key_response": "Scorpio",
      "attempts": 1,
      "attempts_details": [],
      "remarks": "confirmed"
    },
    {
      "key_label": "What is your email id",
      "key_value": "email",
      "key_response": "rajesh.kumar@gmail.com",
      "attempts": 2,
      "attempts_details": [
        {
          "start_time": "2025-01-29 10:16:10",
          "end_time": "2025-01-29 10:16:15",
          "sequence": 1
        },
        {
          "start_time": "2025-01-29 10:16:20",
          "end_time": "2025-01-29 10:16:28",
          "sequence": 2
        }
      ],
      "remarks": "confirmed"
    }
  ]
}
```

### 8.4 Webhook Retry Logic

```python
async def deliver_webhook(url, payload, auth_token, attempt=1):
    try:
        response = await http_post(url, payload, auth_token, timeout=10s)
        if response.ok:
            return success
        else:
            raise Error(response.status)
    except Exception as error:
        if attempt < 3:  # Max 3 attempts
            await sleep(1000 * attempt)  # Exponential backoff
            return deliver_webhook(url, payload, auth_token, attempt + 1)
        else:
            raise error  # Give up after 3 attempts
```

---

## 9. Call Transfer Protocol

### 9.1 Transfer Flow

```
1. TRIGGER
   ├─ All 3 data points collected (Name + Model + Email)
   └─ OR customer explicitly requests dealer

2. VOICE AI SPEAKS TRANSFER MESSAGE
   ├─ Language: Customer's detected language
   ├─ Message: "Thank you for all the details. Let me transfer you..."
   └─ Duration: ~3-4 seconds

3. VOICE AI CALLS TRANSFER FUNCTION
   ├─ Function: transfer_call
   ├─ Arguments: {"reason": "data_collected"}
   └─ Detected by: Function call handler

4. VOICE AGENT WAITS FOR SPEECH COMPLETION
   ├─ Delay: 5 seconds
   ├─ Reason: Ensure transfer message is fully heard
   └─ Critical: Function call happens during speech generation

5. VOICE AGENT CALLS WAYBEO TRANSFER API
   ├─ Endpoint: https://pbx-uat.waybeo.com/bot-call
   ├─ Method: POST
   ├─ Auth: Bearer token
   ├─ Payload:
   │  {
   │    "command": "transfer",
   │    "callId": "e9f00a56-7c78-4593-bcef-c24a7f649430"
   │  }
   └─ Response: HTTP 200 if successful

6. WAYBEO EXECUTES TRANSFER
   ├─ Routes call to configured dealer number
   ├─ Customer hears ringing
   └─ Dealer picks up and continues conversation

7. VOICE AGENT SAVES TRANSCRIPT
   ├─ Marks transcript_saved = true
   ├─ Saves transcript JSON file
   └─ Creates queue entry for processing

8. VOICE AGENT WAITS FOR CLOSE EVENT
   ├─ Observing: Does Waybeo send WebSocket close?
   ├─ Timeout: 60 seconds
   └─ Then: Manual cleanup if needed
```

### 9.2 Transfer Message Examples

**Hindi:**
```
धन्यवाद सभी विवरण के लिए। मैं आपको आपके नजदीकी महिंद्रा डीलर से जोड़ती हूं। कृपया प्रतीक्षा करें।
```

**English:**
```
Thank you for all the details. Let me transfer you to a Mahindra dealer closest to you. Please hold on.
```

**Telugu:**
```
అన్ని వివరాలకు ధన్యవాదాలు. నేను మిమ్మల్ని మీకు దగ్గరగా ఉన్న మహీంద్రా డీలర్‌కు కనెక్ట్ చేస్తాను. దయచేసి వేచి ఉండండి.
```

### 9.3 Transfer Timing Considerations

**Why 5-second delay before API call?**

1. **Problem**: Voice AI invokes `transfer_call` function **while still generating speech**
2. **Risk**: If we call Waybeo API immediately, call might transfer **mid-sentence**
3. **Customer Experience**: Customer hears "Thank you for all the de—" [TRANSFER] → Confusing!
4. **Solution**: Wait 5 seconds for speech to complete, **then** execute API call
5. **Result**: Customer hears full message, then smooth transfer

---

## 10. Security & Scalability

### 10.1 Security Measures

#### **API Authentication**
- Voice AI API: API key in environment variable
- Waybeo API: Bearer token authentication
- MySpotlight API: Bearer token authentication

#### **Data Protection**
- Customer phone numbers: Captured from DID field
- Sensitive data: Stored in JSON files (file system permissions)
- API keys: Environment variables (not in code)

#### **Webhook Security**
- HTTPS: All webhook endpoints use TLS
- Bearer tokens: Secure authentication
- Retry limits: Prevent infinite loops

### 10.2 Scalability

#### **Concurrent Calls**
- Architecture: Async/await with asyncio
- Connections: Each call = separate WebSocket + voice AI connection
- Limit: System resources (CPU, memory, network)
- Typical: 10-50 concurrent calls per server

#### **Horizontal Scaling**
- Load balancer: Distribute calls across multiple servers
- Stateless: Each session is independent
- Shared storage: Queue files can be processed by any worker

#### **Performance Metrics**
- **Latency**: <200ms audio pipeline
- **Memory**: ~50MB per call session
- **CPU**: Moderate (librosa resampling)
- **Network**: ~128 kbps per call (audio streaming)

### 10.3 Monitoring & Logging

#### **Log Levels**
- **Info**: Call start, end, data points captured
- **Warning**: No response for >20s, retry attempts
- **Error**: API failures, connection issues
- **Debug**: Audio chunk details (first 5 chunks only)

#### **Key Metrics to Monitor**
- Active sessions count
- Average call duration
- Data capture rate (complete vs. partial)
- Webhook success rate
- Audio processing latency
- Voice AI API latency

---

## 11. Deployment Architecture

### 11.1 Production Deployment

**Server Configuration:**
- OS: Ubuntu 20.04 LTS
- Python: 3.9+
- Process Manager: PM2 / nohup
- Port: 8080 (production), 8081 (testing/hybrid)

**Environment Variables:**
```bash
# Voice AI
LLM_API_KEY=AIza...

# Telephony
WAYBEO_AUTH_TOKEN=Bearer_token_here
WAYBEO_WEBHOOK_URL=https://pbx-uat.waybeo.com/bot-call

# CRM
MYSPOTLIGHT_WEBHOOK_URL=https://testing.myspotlight.co/api/voicebot-lead-save
MYSPOTLIGHT_AUTH_TOKEN=Bearer_token_here

# Server
HOST=0.0.0.0
PYTHON_PORT=8080
```

**Service Management:**
```bash
# Start service
PYTHONUNBUFFERED=1 PYTHON_PORT=8080 \
  nohup python3 src/server/telephony-python/main.py \
  > logs/python-telephony.log 2>&1 &

# Monitor logs
tail -f logs/python-telephony.log

# Stop service
pkill -f "python3 src/server/telephony-python/main.py"
```

### 11.2 Testing/Hybrid Deployment

**Parallel Deployment (Port 8081):**
- Run alongside production (8080)
- Different WebSocket endpoint: `/wsNew1`
- Test new features without affecting production
- Easy rollback if issues

---

## 12. Troubleshooting

### 12.1 Common Issues

#### **No Audio Heard by Customer**
- **Check**: Telephony connection established?
- **Check**: Audio buffer accumulating?
- **Check**: WebSocket messages being sent?
- **Debug**: Enable detailed audio logging

#### **Voice AI Not Responding**
- **Check**: API key valid?
- **Check**: Voice AI connection established?
- **Check**: Audio being sent to API?
- **Debug**: Check voice AI connection logs

#### **Transcripts Not Saving**
- **Check**: `data/transcripts/` directory exists?
- **Check**: Write permissions?
- **Check**: Disk space available?
- **Debug**: Check save_transcript() logs

#### **Webhooks Not Delivered**
- **Check**: Webhook endpoints reachable?
- **Check**: Bearer tokens valid?
- **Check**: Queue processor running?
- **Debug**: Check webhook service logs

### 12.2 Diagnostic Commands

```bash
# Check active sessions
ps aux | grep "python3 src/server/telephony-python/main.py"

# Monitor real-time logs
tail -f logs/python-telephony.log

# Check specific call
grep "ucid-pattern" logs/python-telephony.log

# Verify transcripts
ls -lh data/transcripts/ | tail -10

# Verify queue processing
ls -lh data/processing/ | tail -10
ls -lh data/results/ | tail -10

# Test API connectivity
curl -X POST https://pbx-uat.waybeo.com/bot-call \
  -H "Authorization: Bearer $WAYBEO_AUTH_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"command": "ping"}'
```

---

## 13. Future Enhancements

### 13.1 Roadmap

- [ ] **Cached Greeting**: Instant greeting playback (<1s)
- [ ] **Context Caching**: Reduce latency by 50-200ms
- [ ] **Voice Selection**: Multiple voice options
- [ ] **Recording Storage**: Save audio recordings
- [ ] **Real-time Dashboard**: Monitor active calls
- [ ] **Advanced Analytics**: Sentiment analysis, intent classification
- [ ] **A/B Testing**: Test different prompts and flows

### 13.2 Optimization Opportunities

- **Latency Reduction**: Implicit/explicit caching for voice AI
- **Audio Quality**: Experiment with different resampling algorithms
- **Buffering**: Optimize chunk sizes for latency vs. stability
- **Concurrent Processing**: Parallel webhook delivery
- **Database Storage**: Replace file-based queue with database

---

## Conclusion

This voice-to-voice agent system provides a **production-ready, scalable solution** for automotive dealership lead capture. Key strengths:

✅ **Low Latency**: <200ms audio pipeline  
✅ **High Quality**: Crystal-clear voice with librosa  
✅ **Multilingual**: 10 languages with auto-detection  
✅ **Robust**: Health monitoring, auto-transfer, retry logic  
✅ **Integrated**: Seamless webhooks to partners  
✅ **Async Processing**: Non-blocking data extraction  

The system handles the complete call lifecycle from greeting to transfer, with comprehensive data extraction and webhook delivery to CRM systems.


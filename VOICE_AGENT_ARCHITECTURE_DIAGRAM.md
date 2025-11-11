# Voice Agent System Architecture Diagram
## Visual Reference for End-to-End Voice-to-Voice System

**Version:** 4.4.0  
**Last Updated:** 2025-01-29

---

## 1. System Overview Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                                                                                 │
│                         VOICE AGENT SYSTEM ARCHITECTURE                         │
│                         End-to-End Voice-to-Voice Flow                          │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘


                                   CUSTOMER
                                      │
                                      │ (Phone Call)
                                      ▼
                        ┌──────────────────────────┐
                        │   TELEPHONY PROVIDER     │
                        │       (Waybeo)           │
                        │                          │
                        │  • PSTN → WebSocket      │
                        │  • 8kHz PCM16 Audio      │
                        │  • Metadata (DID, etc)   │
                        └────────────┬─────────────┘
                                     │
                                     │ WebSocket (ws://host:8080/ws)
                                     │ JSON Messages + Audio Samples
                                     ▼
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃                          VOICE AGENT SERVER (Python)                          ┃
┃                                                                                ┃
┃  ┌──────────────────────────────────────────────────────────────────────┐    ┃
┃  │                      WebSocket Handler (main.py)                     │    ┃
┃  │  • Listens on port 8080                                              │    ┃
┃  │  • Creates session per call (UCID)                                   │    ┃
┃  │  • Manages call lifecycle                                            │    ┃
┃  └──────────────────────────────────────────────────────────────────────┘    ┃
┃                                     │                                          ┃
┃                                     │                                          ┃
┃            ┌────────────────────────┼────────────────────────┐                ┃
┃            │                        │                        │                ┃
┃            ▼                        ▼                        ▼                ┃
┃  ┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐       ┃
┃  │ Session Manager  │    │ Audio Processor  │    │  Voice AI        │       ┃
┃  │  (Session class) │    │  (Echo cancel)   │    │  Connector       │       ┃
┃  │                  │    │                  │    │  (llm_conn)      │       ┃
┃  │ • State tracking │    │ • 8kHz → 16kHz   │    │  • API client    │       ┃
┃  │ • Buffers        │    │ • 24kHz → 8kHz   │    │  • Streaming     │       ┃
┃  │ • Transcripts    │    │ • Echo removal   │    │  • Transcription │       ┃
┃  │ • Customer data  │    │ • Anti-aliasing  │    │  • Functions     │       ┃
┃  └──────────────────┘    └──────────────────┘    └──────────────────┘       ┃
┃            │                        │                        │                ┃
┃            └────────────────────────┼────────────────────────┘                ┃
┃                                     │                                          ┃
┃                                     ▼                                          ┃
┃  ┌──────────────────────────────────────────────────────────────────────┐    ┃
┃  │                     Transcript Manager                               │    ┃
┃  │  • Accumulates word-by-word transcriptions                           │    ┃
┃  │  • Buffers into complete sentences                                   │    ┃
┃  │  • Saves to JSON files                                               │    ┃
┃  └──────────────────────────────────────────────────────────────────────┘    ┃
┃                                                                                ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
                                     │
                                     │
                  ┌──────────────────┼──────────────────┐
                  │                  │                  │
                  ▼                  ▼                  ▼
        ┌──────────────────┐ ┌──────────────┐ ┌──────────────────┐
        │  Voice AI API    │ │  Waybeo      │ │  File Storage    │
        │  (Cloud Service) │ │  Transfer    │ │  (data/)         │
        │                  │ │  API         │ │                  │
        │  • Audio in/out  │ │  • Call      │ │  • Transcripts   │
        │  • Transcription │ │    handoff   │ │  • Queue         │
        │  • NLU           │ │  • Routing   │ │  • Results       │
        │  • Voice gen     │ │              │ │                  │
        └──────────────────┘ └──────────────┘ └──────────────────┘
                                                        │
                                                        │
                                                        ▼
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃                      ASYNC PROCESSING PIPELINE (Node.js)                       ┃
┃                                                                                ┃
┃  ┌──────────────────────────────────────────────────────────────────────┐    ┃
┃  │                      Queue Processor                                 │    ┃
┃  │  • Watches data/processing/ directory                                │    ┃
┃  │  • Picks up new queue entries                                        │    ┃
┃  │  • Triggers transcript analysis                                      │    ┃
┃  └────────────────────────────┬─────────────────────────────────────────┘    ┃
┃                                │                                              ┃
┃                                ▼                                              ┃
┃  ┌──────────────────────────────────────────────────────────────────────┐    ┃
┃  │                      Transcript Agent (LLM-based)                    │    ┃
┃  │  • Analyzes conversation                                             │    ┃
┃  │  • Extracts: Name, Car Model, Email                                  │    ┃
┃  │  • Validates data                                                    │    ┃
┃  │  • Generates analytics                                               │    ┃
┃  │  • Saves results to data/results/                                    │    ┃
┃  └────────────────────────────┬─────────────────────────────────────────┘    ┃
┃                                │                                              ┃
┃                                ▼                                              ┃
┃  ┌──────────────────────────────────────────────────────────────────────┐    ┃
┃  │                      Webhook Service                                 │    ┃
┃  │  • Transforms data to partner formats                                │    ┃
┃  │  • Delivers to Waybeo (telephony status)                             │    ┃
┃  │  • Delivers to MySpotlight (CRM lead data)                           │    ┃
┃  │  • Retry logic (3 attempts)                                          │    ┃
┃  └────────────────────────────┬─────────────────────────────────────────┘    ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┻━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
                                 │
                                 │
                  ┌──────────────┴──────────────┐
                  │                             │
                  ▼                             ▼
        ┌──────────────────┐          ┌──────────────────┐
        │  Waybeo Webhook  │          │  MySpotlight     │
        │  (Status Update) │          │  Webhook (CRM)   │
        │                  │          │                  │
        │  • Call complete │          │  • Full lead     │
        │  • Data status   │          │  • All fields    │
        └──────────────────┘          └──────────────────┘
```

---

## 2. Call Flow Sequence Diagram

```
CUSTOMER    TELEPHONY    VOICE AGENT         AUDIO          VOICE AI       TRANSCRIPT    WEBHOOK
  │            │            │              PROCESSOR          API            MANAGER      SERVICE
  │            │            │                 │                │                │            │
  │ Call       │            │                 │                │                │            │
  ├───────────>│            │                 │                │                │            │
  │            │            │                 │                │                │            │
  │            │ WebSocket  │                 │                │                │            │
  │            │ CONNECT    │                 │                │                │            │
  │            ├───────────>│                 │                │                │            │
  │            │            │                 │                │                │            │
  │            │            │ Create Session  │                │                │            │
  │            │            ├────────────────>│                │                │            │
  │            │            │                 │                │                │            │
  │            │            │                 │  Connect       │                │            │
  │            │            │                 │  to API        │                │            │
  │            │            ├────────────────────────────────>│                │            │
  │            │            │                 │                │                │            │
  │            │ "start"    │                 │                │                │            │
  │            │ event      │                 │                │                │            │
  │            ├───────────>│                 │                │                │            │
  │            │            │                 │                │                │            │
  │            │            │                 │                │  Generate      │            │
  │            │            │                 │                │  greeting      │            │
  │            │            │                 │                │  audio         │            │
  │            │            │<────────────────────────────────┤                │            │
  │            │            │                 │                │                │            │
  │            │            │  Downsample     │                │                │            │
  │            │            ├────────────────>│                │                │            │
  │            │            │<────────────────┤                │                │            │
  │            │            │                 │                │                │            │
  │            │<───────────┤ Stream audio    │                │                │            │
  │<───────────┤            │                 │                │                │            │
  │            │            │                 │                │                │            │
  │ "Namaskar..│            │                 │                │                │            │
  │  Welcome..." (GREETING) │                 │                │                │            │
  │            │            │                 │                │                │            │
  │ "Mera naam │            │                 │                │                │            │
  │  Rajesh..." (CUSTOMER SPEAKS)             │                │                │            │
  ├───────────>│            │                 │                │                │            │
  │            │ "media"    │                 │                │                │            │
  │            │ (audio)    │                 │                │                │            │
  │            ├───────────>│                 │                │                │            │
  │            │            │  Upsample       │                │                │            │
  │            │            ├────────────────>│                │                │            │
  │            │            │<────────────────┤                │                │            │
  │            │            │                 │                │                │            │
  │            │            │  Stream to API  │                │                │            │
  │            │            ├────────────────────────────────>│                │            │
  │            │            │                 │                │                │            │
  │            │            │                 │                │  Transcribe    │            │
  │            │            │                 │                │  user speech   │            │
  │            │            │<────────────────────────────────┤                │            │
  │            │            │                 │                │                │            │
  │            │            │  Buffer         │                │                │            │
  │            │            │  transcript     │                │                │            │
  │            │            ├─────────────────────────────────────────────────>│            │
  │            │            │                 │                │                │            │
  │            │            │                 │                │  Generate      │            │
  │            │            │                 │                │  response      │            │
  │            │            │                 │                │  audio         │            │
  │            │            │<────────────────────────────────┤                │            │
  │            │            │                 │                │                │            │
  │            │            │  Downsample     │                │                │            │
  │            │            ├────────────────>│                │                │            │
  │            │            │<────────────────┤                │                │            │
  │            │            │                 │                │                │            │
  │            │<───────────┤ Stream audio    │                │                │            │
  │<───────────┤            │                 │                │                │            │
  │            │            │                 │                │                │            │
  │ "धन्यवाद..."(ASSISTANT SPEAKS)            │                │                │            │
  │            │            │                 │                │                │            │
  │  (REPEAT CONVERSATION LOOP FOR: CAR MODEL, EMAIL)          │                │            │
  │            │            │                 │                │                │            │
  │            │            │                 │                │  Call          │            │
  │            │            │                 │                │  transfer_call │            │
  │            │            │                 │                │  function      │            │
  │            │            │<────────────────────────────────┤                │            │
  │            │            │                 │                │                │            │
  │            │  Call      │                 │                │                │            │
  │            │  Waybeo    │                 │                │                │            │
  │            │  Transfer  │                 │                │                │            │
  │            │  API       │                 │                │                │            │
  │            │<───────────┤                 │                │                │            │
  │            │            │                 │                │                │            │
  │            │ TRANSFER   │                 │                │                │            │
  │            │ TO DEALER  │                 │                │                │            │
  │            ├───────────>│                 │                │                │            │
  │            │            │                 │                │                │            │
  │ (Connected │            │                 │                │                │            │
  │  to dealer)│            │                 │                │                │            │
  │            │            │                 │                │                │            │
  │            │ "close"    │                 │                │                │            │
  │            │ event      │                 │                │                │            │
  │            ├───────────>│                 │                │                │            │
  │            │            │                 │                │                │            │
  │            │            │  Close API      │                │                │            │
  │            │            ├────────────────────────────────>│                │            │
  │            │            │                 │                │                │            │
  │            │            │  Save           │                │                │            │
  │            │            │  transcript     │                │                │            │
  │            │            ├─────────────────────────────────────────────────>│            │
  │            │            │                 │                │                │            │
  │            │            │                 │                │                │  Process   │
  │            │            │                 │                │                │  async     │
  │            │            │                 │                │                ├───────────>│
  │            │            │                 │                │                │            │
  │            │            │                 │                │                │  Deliver   │
  │            │            │                 │                │                │  webhooks  │
  │            │            │                 │                │                │            │
```

---

## 3. Audio Processing Pipeline Diagram

```
┌────────────────────────────────────────────────────────────────────────────┐
│                        INPUT AUDIO PIPELINE                                │
│                     (Customer → Voice AI)                                  │
└────────────────────────────────────────────────────────────────────────────┘

   TELEPHONY PROVIDER                    VOICE AGENT                VOICE AI
         │                                    │                         │
         │                                    │                         │
         │  8kHz PCM16 Audio                  │                         │
         │  (Mono, Little-Endian)             │                         │
         │  Chunk: ~40ms (320 samples)        │                         │
         ├──────────────────────────────────>│                         │
         │                                    │                         │
         │                                    │  1. JSON → NumPy array  │
         │                                    │     (int16)             │
         │                                    │                         │
         │                                    │  2. Upsample 8kHz→16kHz │
         │                                    │     • Audio resampling  │
         │                                    │     • linear method     │
         │                                    │     • ratio: 2.0x       │
         │                                    │     • 320 → 640 samples │
         │                                    │                         │
         │                                    │  3. NumPy → bytes       │
         │                                    │     • tobytes()         │
         │                                    │                         │
         │                                    │  4. Base64 encode       │
         │                                    │                         │
         │                                    │  16kHz PCM16 Audio      │
         │                                    │  (Base64-encoded)       │
         │                                    ├────────────────────────>│
         │                                    │                         │


┌────────────────────────────────────────────────────────────────────────────┐
│                        OUTPUT AUDIO PIPELINE                               │
│                     (Voice AI → Customer)                                  │
└────────────────────────────────────────────────────────────────────────────┘

   VOICE AI                           VOICE AGENT             TELEPHONY PROVIDER
      │                                    │                         │
      │                                    │                         │
      │  24kHz PCM16 Audio                 │                         │
      │  (Base64-encoded)                  │                         │
      │  Chunk: streaming (~50-100ms)      │                         │
      ├───────────────────────────────────>│                         │
      │                                    │                         │
      │                                    │  1. Base64 decode       │
      │                                    │                         │
      │                                    │  2. bytes → NumPy array │
      │                                    │     (int16)             │
      │                                    │                         │
      │                                    │  3. Downsample          │
      │                                    │     24kHz→8kHz          │
      │                                    │     • Audio resampling  │
      │                                    │     • HQ method         │
      │                                    │     • anti-aliasing     │
      │                                    │     • ratio: 0.333x     │
      │                                    │     • 800→267 samples   │
      │                                    │                         │
      │                                    │  4. Buffer samples      │
      │                                    │     • Accumulate to     │
      │                                    │       1600 samples      │
      │                                    │     • 200ms @ 8kHz      │
      │                                    │     • Eliminates jitter │
      │                                    │                         │
      │                                    │  5. NumPy → list (JSON) │
      │                                    │                         │
      │                                    │  8kHz PCM16 Audio       │
      │                                    │  (JSON samples array)   │
      │                                    ├────────────────────────>│
      │                                    │                         │
```

---

## 4. Data Processing & Webhook Flow

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    ASYNC DATA PROCESSING PIPELINE                          │
└────────────────────────────────────────────────────────────────────────────┘


       CALL ENDS
           │
           ▼
  ┌─────────────────┐
  │ Save Transcript │
  │                 │
  │ File:           │
  │ data/transcripts│
  │ /call_XXX_      │
  │ transcript.json │
  └────────┬────────┘
           │
           ▼
  ┌─────────────────┐
  │ Create Queue    │
  │ Entry           │
  │                 │
  │ File:           │
  │ data/processing/│
  │ call_XXX_       │
  │ queue.json      │
  └────────┬────────┘
           │
           │ (Queue Processor monitors this directory)
           │
           ▼
  ┌─────────────────────────────────────────┐
  │     QUEUE PROCESSOR (Node.js)           │
  │                                         │
  │  1. Detects new queue entry             │
  │  2. Reads transcript file               │
  │  3. Invokes Transcript Agent            │
  └────────────────┬────────────────────────┘
                   │
                   ▼
  ┌─────────────────────────────────────────┐
  │   TRANSCRIPT AGENT (LLM-based)          │
  │                                         │
  │  Analyzes conversation:                 │
  │  • Extract Name                         │
  │  • Extract Car Model                    │
  │  • Extract Email                        │
  │  • Validate data                        │
  │  • Generate analytics                   │
  │  • Detect language                      │
  │  • Calculate attempts                   │
  └────────────────┬────────────────────────┘
                   │
                   ▼
  ┌─────────────────┐
  │ Save Results    │
  │                 │
  │ File:           │
  │ data/results/   │
  │ call_XXX_       │
  │ result.json     │
  └────────┬────────┘
           │
           │
           ▼
  ┌─────────────────────────────────────────┐
  │     WEBHOOK SERVICE                     │
  │                                         │
  │  Parallel delivery:                     │
  │                                         │
  │  ┌───────────────────────────────────┐ │
  │  │  Waybeo Webhook                   │ │
  │  │  (Telephony Status)               │ │
  │  │                                   │ │
  │  │  Transform to Waybeo format:      │ │
  │  │  • callId                         │ │
  │  │  • command: "data_record"         │ │
  │  │  • data_capture_status            │ │
  │  │    (complete/partial/none)        │ │
  │  │                                   │ │
  │  │  POST to:                         │ │
  │  │  pbx-uat.waybeo.com/bot-call      │ │
  │  └────────────┬──────────────────────┘ │
  │               │                         │
  │               │ (Retry 3x if fail)      │
  │               │                         │
  │  ┌────────────▼──────────────────────┐ │
  │  │  MySpotlight Webhook              │ │
  │  │  (CRM Lead Data)                  │ │
  │  │                                   │ │
  │  │  Transform to MySpotlight format: │ │
  │  │  • customer_name                  │ │
  │  │  • call_ref_id                    │ │
  │  │  • duration, store_code           │ │
  │  │  • customer_number                │ │
  │  │  • language (welcome + conv)      │ │
  │  │  • dealer_routing (status)        │ │
  │  │  • response_data (all fields)     │ │
  │  │                                   │ │
  │  │  POST to:                         │ │
  │  │  testing.myspotlight.co/api/      │ │
  │  │  voicebot-lead-save               │ │
  │  └────────────┬──────────────────────┘ │
  │               │                         │
  │               │ (Retry 3x if fail)      │
  │               │                         │
  └───────────────┼─────────────────────────┘
                  │
                  ▼
       ┌────────────────────┐
       │  PARTNER SYSTEMS   │
       │                    │
       │  • Waybeo          │
       │  • MySpotlight     │
       └────────────────────┘
```

---

## 5. Call Transfer Protocol Diagram

```
┌────────────────────────────────────────────────────────────────────────────┐
│                        CALL TRANSFER FLOW                                  │
└────────────────────────────────────────────────────────────────────────────┘


VOICE AI            VOICE AGENT           WAYBEO API        CUSTOMER
   │                     │                     │                │
   │                     │                     │                │
   │  (All data collected: Name + Model + Email)                │
   │                     │                     │                │
   │                     │                     │                │
   │  Generate transfer  │                     │                │
   │  message audio      │                     │                │
   │  (in customer's     │                     │                │
   │   language)         │                     │                │
   ├────────────────────>│                     │                │
   │                     │                     │                │
   │                     │  Stream audio       │                │
   │                     ├────────────────────────────────────>│
   │                     │                     │                │
   │  Call transfer_call │                     │                │
   │  function           │                     │                │
   ├────────────────────>│                     │                │
   │                     │                     │                │
   │                     │  ⏰ WAIT 5 SECONDS  │                │
   │                     │  (for speech        │                │
   │                     │   completion)       │                │
   │                     │                     │                │
   │                     │  "Thank you..."     │                │
   │                     │  (Customer hears    │                │
   │                     │   complete message) │                │
   │                     │                     │                │
   │                     │  Save transcript    │                │
   │                     │  (mark as saved)    │                │
   │                     │                     │                │
   │                     │  POST /bot-call     │                │
   │                     │  {                  │                │
   │                     │    "command":       │                │
   │                     │      "transfer",    │                │
   │                     │    "callId": "XXX"  │                │
   │                     │  }                  │                │
   │                     ├────────────────────>│                │
   │                     │                     │                │
   │                     │  HTTP 200 OK        │                │
   │                     │<────────────────────┤                │
   │                     │                     │                │
   │                     │                     │  Route call    │
   │                     │                     │  to dealer     │
   │                     │                     │                │
   │                     │                     │  (Ringing...)  │
   │                     │                     ├───────────────>│
   │                     │                     │                │
   │                     │  (Observing:        │                │
   │                     │   Wait for Waybeo   │                │
   │                     │   WebSocket close)  │                │
   │                     │                     │                │
   │                     │<───── "close" ──────┤                │
   │                     │                     │                │
   │                     │  Cleanup:           │                │
   │                     │  • Close Voice AI   │                │
   │                     │  • Remove session   │                │
   │                     │                     │                │
   │                     │                     │  ☎️ DEALER     │
   │                     │                     │     ANSWERS     │
   │                     │                     │                │
   │                     │                     │  Customer      │
   │                     │                     │  talks to      │
   │                     │                     │  dealer        │
   │                     │                     │<──────────────>│
   │                     │                     │                │


KEY TIMING CONSIDERATIONS:

1. Function call happens DURING speech generation
2. We wait 5 seconds for speech to complete
3. Then call Waybeo transfer API
4. Customer hears full transfer message before transfer
5. Clean handoff to dealer
```

---

## 6. Multilingual Language Detection Flow

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    MULTILINGUAL LANGUAGE DETECTION                         │
└────────────────────────────────────────────────────────────────────────────┘

   CALL START
       │
       ▼
  ┌─────────────────────────────────────┐
  │  VOICE AI GREETS IN ENGLISH         │
  │  (ALWAYS)                           │
  │                                     │
  │  "Namaskar... Welcome to Dee Emm    │
  │   Mahindra dealer... How may I      │
  │   help you today?"                  │
  └──────────────┬──────────────────────┘
                 │
                 ▼
  ┌─────────────────────────────────────┐
  │  CUSTOMER RESPONDS                  │
  │  (Voice AI transcribes)             │
  └──────────────┬──────────────────────┘
                 │
                 ▼
  ┌─────────────────────────────────────────────────────────────┐
  │  LANGUAGE DETECTION                                         │
  │                                                             │
  │  Method 1: Unicode Character Range                         │
  │  ├─ Devanagari (U+0900-097F) → Hindi/Marathi              │
  │  ├─ Telugu (U+0C00-0C7F) → Telugu                         │
  │  ├─ Tamil (U+0B80-0BFF) → Tamil                           │
  │  ├─ Malayalam (U+0D00-0D7F) → Malayalam                   │
  │  └─ ... (other languages)                                  │
  │                                                             │
  │  Method 2: Common Word Patterns                            │
  │  ├─ Hindi: haan, nahin, ji, mera, main                    │
  │  ├─ Telugu: ledu, nenu, kavali                            │
  │  └─ Tamil: illa, naan, vanakkam                           │
  │                                                             │
  │  Threshold: ≥75% of messages in one language              │
  │  Default: English (if below threshold)                     │
  └──────────────┬──────────────────────────────────────────────┘
                 │
                 ▼
  ┌─────────────────────────────────────┐
  │  VOICE AI SWITCHES TO DETECTED      │
  │  LANGUAGE                           │
  │                                     │
  │  Example (Hindi detected):          │
  │  "जी बिल्कुल, मैं आपकी मदद करूंगी।  │
  │   कृपया अपना नाम बताएं?"           │
  └──────────────┬──────────────────────┘
                 │
                 ▼
  ┌─────────────────────────────────────┐
  │  LANGUAGE PERSISTENCE               │
  │  (STAY IN DETECTED LANGUAGE)        │
  │                                     │
  │  ⚠️ CRITICAL RULE:                  │
  │  Do NOT switch back to English      │
  │  even if customer says:             │
  │  • Car model names (Scorpio)        │
  │  • Email addresses                  │
  │  • Single English words             │
  │                                     │
  │  Example:                           │
  │  User: "मैं Scorpio चाहता हूं"      │
  │  Agent: "धन्यवाद। Scorpio बहुत..."  │
  │  (Still in Hindi!)                  │
  └─────────────────────────────────────┘


SUPPORTED LANGUAGES:
├─ Hindi (हिन्दी)
├─ English
├─ Marathi (मराठी)
├─ Telugu (తెలుగు)
├─ Tamil (தமிழ்)
├─ Malayalam (മലയാളം)
├─ Gujarati (ગુજરાતી)
├─ Punjabi (ਪੰਜਾਬੀ)
├─ Kannada (ಕನ್ನಡ)
└─ Bengali (বাংলা)
```

---

## 7. File Storage & Directory Structure

```
┌────────────────────────────────────────────────────────────────────────────┐
│                    FILE STORAGE ARCHITECTURE                               │
└────────────────────────────────────────────────────────────────────────────┘

project-root/
│
├── src/
│   └── server/
│       └── telephony-python/
│           ├── main.py                    (WebSocket server, session manager)
│           ├── config.py                  (Configuration management)
│           ├── audio_processor.py         (Echo cancellation & audio processing)
│           └── llm_connection.py          (Voice AI API client)
│
├── data/
│   │
│   ├── transcripts/                       📁 TRANSCRIPT STORAGE
│   │   │                                  (Saved after each call)
│   │   ├── call_{ucid}_{timestamp}_transcript.json
│   │   ├── call_{ucid}_{timestamp}_transcript.json
│   │   └── ...
│   │
│   ├── processing/                        📁 QUEUE DIRECTORY
│   │   │                                  (Monitored by queue processor)
│   │   ├── call_{ucid}_{timestamp}_queue.json
│   │   ├── call_{ucid}_{timestamp}_queue.json
│   │   └── ...
│   │
│   ├── results/                           📁 PROCESSING RESULTS
│   │   │                                  (Extracted data + analytics)
│   │   ├── call_{ucid}_{timestamp}_result.json
│   │   ├── call_{ucid}_{timestamp}_result.json
│   │   └── ...
│   │
│   └── cached_audio/                      📁 CACHED AUDIO FILES
│       │                                  (Pre-recorded greetings, etc.)
│       ├── greeting_english.pcm
│       ├── fallback_transfer_english.pcm
│       └── ...
│
├── logs/
│   ├── python-telephony.log              📝 SERVICE LOGS
│   ├── python-telephony-hybrid.log       📝 HYBRID SERVICE LOGS
│   └── queue-processor.log               📝 ASYNC PROCESSING LOGS
│
└── src/
    └── services/
        └── webhookService.js             🔗 WEBHOOK DELIVERY
```

---

## 8. Session State Machine

```
┌────────────────────────────────────────────────────────────────────────────┐
│                        SESSION STATE MACHINE                               │
└────────────────────────────────────────────────────────────────────────────┘

   START
     │
     ▼
┌─────────────┐
│   CREATED   │  Session object initialized
│             │  • UCID assigned
│             │  • Buffers created
│             │  • connected = True
└──────┬──────┘
       │
       │ Voice AI connection established
       │
       ▼
┌─────────────┐
│  CONNECTED  │  Ready to process audio
│             │  • Voice AI ready
│             │  • Telephony connected
│             │  • Greeting played
└──────┬──────┘
       │
       │ Customer speaks
       │
       ▼
┌─────────────┐
│ CONVERSING  │  Active conversation
│             │  • Audio streaming (both ways)
│             │  • Transcripts accumulating
│             │  • Data being collected
└──────┬──────┘
       │
       ├─────────────────────────────────────────┐
       │                                         │
       │ All data collected                      │ Customer hangs up
       │                                         │
       ▼                                         ▼
┌─────────────┐                          ┌─────────────┐
│ TRANSFERRING│                          │  ENDING     │
│             │                          │             │
│ • Speak msg │                          │ • Save data │
│ • Wait 5s   │                          │ • Cleanup   │
│ • Call API  │                          │             │
└──────┬──────┘                          └──────┬──────┘
       │                                         │
       │ Transfer API success                    │
       │                                         │
       ▼                                         │
┌─────────────┐                                 │
│ TRANSFERRED │                                 │
│             │                                 │
│ • Waiting   │                                 │
│   for close │                                 │
└──────┬──────┘                                 │
       │                                         │
       │ "close" event                           │
       │                                         │
       └─────────────────┬───────────────────────┘
                         │
                         ▼
                  ┌─────────────┐
                  │   CLOSED    │
                  │             │
                  │ • Voice AI  │
                  │   closed    │
                  │ • Buffers   │
                  │   flushed   │
                  │ • Transcript│
                  │   saved     │
                  │ • Queue     │
                  │   created   │
                  │ • Session   │
                  │   removed   │
                  └─────────────┘
                         │
                         ▼
                       END
```

---

## Summary

This architecture provides:

✅ **Scalable**: Handle multiple concurrent calls  
✅ **Low Latency**: <200ms audio pipeline  
✅ **High Quality**: Professional echo cancellation processing  
✅ **Multilingual**: Auto-detect & switch (10 languages)  
✅ **Robust**: Health monitoring, auto-transfer, retry logic  
✅ **Integrated**: Seamless webhooks to CRM & telephony provider  
✅ **Async**: Non-blocking data extraction & delivery  

The system is production-ready for automotive dealership lead capture with end-to-end voice-to-voice capabilities.


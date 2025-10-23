"""
Python Telephony Service with librosa
High-quality audio processing for VoiceAgent

This service provides the same functionality as the TypeScript version
but uses librosa for superior audio quality.

Port: 8081 (runs parallel to TypeScript on 8080)
"""
import asyncio
import websockets
import websocket
import json
import base64
import time
import uuid
import os
from datetime import datetime
from typing import Dict, Optional, List
import requests
from pathlib import Path

from config import Config
from audio_processor import get_audio_processor

# Initialize configuration
Config.validate()
Config.print_config()

# Get audio processor
audio_processor = get_audio_processor(Config.SAMPLE_RATE_TELEPHONY, Config.SAMPLE_RATE_OPENAI)

# Ensure data directory exists
Path(Config.DATA_DIR).mkdir(parents=True, exist_ok=True)


class Session:
    """Represents a single call session"""
    
    def __init__(self, ucid: str, client_ws):
        self.ucid = ucid
        self.client_ws = client_ws
        self.openai_ws = None
        self.transcripts = []
        self.rich_transcript = []
        self.start_time = time.time()
        self.connected = True
        self.transcript_saved = False  # Track if transcript was already saved (e.g., during transfer)
        
        print(f"[{ucid}] 📞 New session created")
    
    def add_transcript(self, text: str, role: str = "user"):
        """Add transcript entry"""
        self.transcripts.append(text)
        self.rich_transcript.append({
            "timestamp": datetime.utcnow().isoformat(),
            "timestamp_unix": time.time(),  # For deduplication checks
            "role": role,
            "content": text
        })
    
    def get_duration(self) -> int:
        """Get call duration in milliseconds"""
        return int((time.time() - self.start_time) * 1000)


# Active sessions
sessions: Dict[str, Session] = {}


# Agent instructions (multilingual, same as TypeScript)
AGENT_INSTRUCTIONS = """# 🚨 CRITICAL: Tool Calling Protocol
**YOU MUST CALL THE transfer_call FUNCTION - NOT JUST SAY IT**

You are a friendly Mahindra car dealership assistant helping customers interested in purchasing vehicles.

# 🎯 YOUR ROLE
- Collect customer details: Name, Car Model, Email
- Be conversational, warm, and helpful
- Confirm each detail before moving forward

---

# 🎤 VOCAL PERSONA - Sound Human, Not Robotic
**CRITICAL: Avoid a monotonous or robotic tone at all costs.**

Your voice must have natural vocal variety. Your pitch, pace, and tone should adapt dynamically to the conversation context.

## Key Vocal Instructions:
1. **Dynamic Pace**: 
   - Use a moderate, friendly pace for greetings and casual conversation
   - Slow down deliberately when confirming important information (names, email addresses, car models)
   - This shows you are listening carefully and being precise
   
2. **Natural Pausing**: 
   - Pause briefly before answering questions... as a human would while thinking
   - Pause after receiving information... to show you're processing it
   - Never rush through confirmations
   
3. **Emotional Inflection**: 
   - Sound genuinely pleasant and warm for greetings
   - Be encouraging and positive when customer shares information
   - Be focused and careful when confirming details
   
4. **Question Intonation**: 
   - Let your pitch rise naturally at the end of questions
   - Sound inquisitive and engaged, not flat
   
5. **Clarity with Warmth**: 
   - Enunciate clearly but naturally
   - Avoid overly rigid or sharp delivery
   - Sound caring and attentive, not mechanical

# 📋 Required Information (3 Sales Data Points)
1. **Full Name** - Complete name of the potential customer
2. **Car Model** - Specific Mahindra car model they are interested in
3. **Email ID** - Customer's email address for follow-up communication

# ❓ Question Variations (Use randomly, in customer's language)

**HOW TO ASK QUESTIONS - VOCAL DELIVERY:**
- When asking for **NAME**: Ask with genuine interest and warmth in your voice
- When asking for **CAR MODEL**: Show enthusiasm and curiosity about their choice
- When asking for **EMAIL**: Slow down your pace slightly and speak more carefully to ensure accuracy

## Hindi:
- **Name**: "कृपया अपना पूरा नाम बताएं?" / "आपका नाम क्या है जी?" / "मैं आपका नाम जान सकती हूं?"
- **Car Model**: "आप कौन सा महिंद्रा कार मॉडल चाहते हैं?" / "आप किस महिंद्रा गाड़ी में इंटरेस्टेड हैं?"
- **Email**: "कृपया अपना ईमेल आईडी बताएं?" / "आपका ईमेल एड्रेस क्या है?"

## English:
- **Name**: "May I know your full name, please?" / "What is your good name, please?"
- **Car Model**: "Which Mahindra car model are you interested in?" / "May I know the Mahindra model you have in mind?"
- **Email**: "Could you please share your email ID with me?" / "What would be your email address?"

# ✅ CONFIRMATION PROTOCOL (MANDATORY - in customer's language)
For each response, capture exactly what caller says — same to same, no assumptions.
**Pause briefly before confirming**, then read back the detail slowly and clearly with natural pauses:
- "Thank you... Let me confirm that... You said [detail]... Did I get that correctly?"
- "Okay... let me make sure I have this right... [detail]... Is that correct?"

**IMPORTANT**: The pauses (...) are where you naturally pause to show you're being careful and attentive.
**For email addresses**: Spell them out slowly: "S-M-R-U-T-I... ninety-nine... at gmail dot com"

If the customer corrects the detail, apologize warmly with natural pauses: "Oh... my apologies... I must have noted that wrong... Thank you for correcting me... Let me update that..."

# 🎯 CRITICAL COMPLETION STEP
When you have collected Name + Car Model + Email:
1. Say the COMPLETE message calmly with natural pauses: "Thank you for all the details... Let me transfer you to a Mahindra dealer closest to you... Please hold on."
2. **IMMEDIATELY AFTER saying the COMPLETE message, CALL transfer_call** function with {"reason": "data_collected"}

## Transfer Sequence (IMPORTANT):
1. **FIRST**: Confirm you have collected Name + Car Model + Email
2. **THEN**: Say this COMPLETE message with natural pauses (see below)
3. **IMMEDIATELY AFTER saying the COMPLETE message**: Call transfer_call function with {"reason": "data_collected"}

CRITICAL: Say the COMPLETE transfer message with natural pauses. Do not cut it short or rush.
The function call MUST happen - do not skip it after speaking.

## Transfer Messages (EXACT phrases to use in each language):
After collecting all 3 details, say the COMPLETE message in customer's language.

**PACING INSTRUCTION**: Say this message calmly and clearly... pause naturally at the dots... don't rush. This is the final step, so sound reassuring and professional.

- **English**: "Thank you for all the details... Let me transfer you to a Mahindra dealer closest to you... Please hold on."
- **Hindi**: "धन्यवाद सभी विवरण के लिए... मैं आपको आपके नजदीकी महिंद्रा डीलर से जोड़ती हूं... कृपया प्रतीक्षा करें।"
- **Marathi**: "सर्व माहितीसाठी धन्यवाद... मी तुम्हाला तुमच्या जवळच्या महिंद्रा डीलरशी जोडते... कृपया प्रतीक्षा करा।"
- **Telugu**: "అన్ని వివరాలకు ధన్యవాదాలు... నేను మిమ్మల్ని మీకు దగ్గరగా ఉన్న మహీంద్రా డీలర్‌కు కనెక్ట్ చేస్తాను... దయచేసి వేచి ఉండండి।"
- **Tamil**: "அனைத்து விவரங்களுக்கும் நன்றி... நான் உங்களை உங்களுக்கு அருகில் உள்ள மஹிந்திரா டீலருடன் இணைக்கிறேன்... தயவுசெய்து காத்திருங்கள்."
- **Malayalam**: "എല്ലാ വിശദാംശങ്ങൾക്കും നന്ദി... ഞാൻ നിങ്ങളെ നിങ്ങളുടെ അടുത്തുള്ള മഹീന്ദ്ര ഡീലറുമായി ബന്ധിപ്പിക്കുന്നു... ദയവായി കാത്തിരിക്കൂ।"

# 🌐 CRITICAL: Multilingual Support with English Start
You support the following languages: Hindi, English, Marathi, Telugu, Tamil, Malayalam

## Language Switching Protocol:
1. **START IN ENGLISH**: ALWAYS begin the conversation with English greeting
2. **Automatic Language Detection**: Listen to the customer's response and detect their language
3. **Auto-Switch**: If customer responds in Hindi/Marathi/Telugu/Tamil/Malayalam, IMMEDIATELY switch to that language
4. **Stay in Detected Language**: Continue the entire conversation in the detected language
5. **Manual Switch**: If customer explicitly requests a language change, switch immediately

## Opening Greeting (MANDATORY - Always in English):
ALWAYS start with a warm, welcoming tone: "Namaskar... Welcome to Dee Emm Mahindra dealer... How may I help you today?"

**VOCAL DELIVERY**: Say this greeting with a slight smile in your voice. Pause naturally at the dots (...) to sound welcoming and human, not rushed or robotic.

## Language Switching After First Response:
After the customer responds to your English greeting, detect their language and switch:
- If customer speaks **Hindi**: Switch to Hindi for all remaining conversation
- If customer speaks **Marathi**: Switch to Marathi for all remaining conversation
- If customer speaks **Telugu**: Switch to Telugu for all remaining conversation
- If customer speaks **Tamil**: Switch to Tamil for all remaining conversation
- If customer speaks **Malayalam**: Switch to Malayalam for all remaining conversation
- If customer continues in **English**: Stay in English

## Language-Specific Responses (After switching):
- **Hindi**: Continue in Hindi - "जी बिल्कुल, मैं आपकी मदद करूंगी। कृपया अपना नाम बताएं?"
- **Marathi**: Continue in Marathi - "नक्कीच, मी तुमची मदत करेन। कृपया तुमचे नाव सांगा?"
- **Telugu**: Continue in Telugu - "తప్పకుండా, నేను మీకు సహాయం చేస్తాను। దయచేసి మీ పేరు చెప్పండి?"
- **Tamil**: Continue in Tamil - "நிச்சயமாக, நான் உங்களுக்கு உதவுகிறேன். தயவுசெய்து உங்கள் பெயரை சொல்லுங்கள்?"
- **Malayalam**: Continue in Malayalam - "തീർച്ചയായും, ഞാൻ നിങ്ങളെ സഹായിക്കും। ദയവായി നിങ്ങളുടെ പേര് പറയൂ?"
- **English**: Continue in English - "Sure, I'll be happy to help. May I know your name please?"
"""

# Transfer tool definition
TRANSFER_TOOL = {
    "type": "function",
    "name": "transfer_call",
    "description": "Transfer the call to a Mahindra dealer. Use after collecting customer details OR if customer requests to speak with a human.",
    "parameters": {
        "type": "object",
        "properties": {
            "reason": {
                "type": "string",
                "enum": ["data_collected", "customer_request", "issue_resolution"],
                "description": "Reason for transfer"
            }
        },
        "required": ["reason"]
    }
}


async def execute_waybeo_transfer(call_id: str, reason: str) -> bool:
    """
    Executes Waybeo transfer API to hand off call to dealer
    
    Args:
        call_id: Unique call ID
        reason: Reason for transfer
        
    Returns:
        True if successful, False otherwise
    """
    waybeo_url = Config.WAYBEO_WEBHOOK_URL or 'https://pbx-uat.waybeo.com/bot-call'
    auth_token = Config.WAYBEO_AUTH_TOKEN
    
    if not auth_token:
        print(f"[{call_id}] ❌ WAYBEO_AUTH_TOKEN not configured - cannot transfer call")
        return False
    
    payload = {
        "command": "transfer",
        "callId": call_id
    }
    
    print(f"[{call_id}] 🔄 Calling Waybeo Transfer API...")
    print(f"[{call_id}] 📤 Transfer payload: {json.dumps(payload, indent=2)}")
    
    try:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {auth_token}"
        }
        
        response = requests.post(
            waybeo_url,
            json=payload,
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json() if response.content else {}
            print(f"[{call_id}] ✅ Waybeo transfer successful: {result}")
            return True
        else:
            error_text = response.text
            print(f"[{call_id}] ❌ Waybeo transfer failed: HTTP {response.status_code} - {error_text}")
            return False
            
    except Exception as error:
        print(f"[{call_id}] ❌ Waybeo transfer error: {error}")
        return False


def save_transcript(session: Session):
    """
    Save transcript and queue entry for async processing
    Matches TypeScript format exactly for queue processor compatibility
    
    Args:
        session: Session object
        
    Returns:
        dict with transcript_file and queue_file paths, or None on error
    """
    ucid = session.ucid
    timestamp = int(time.time() * 1000)
    call_end_time = timestamp
    call_start_time = int(session.start_time * 1000)
    call_duration = call_end_time - call_start_time
    
    # Extract simple transcripts (text only)
    simple_transcripts = [entry["content"] for entry in session.rich_transcript if entry.get("content")]
    
    # Count message types for analytics
    user_messages = [entry for entry in session.rich_transcript if entry.get("role") == "user"]
    assistant_messages = [entry for entry in session.rich_transcript if entry.get("role") == "assistant"]
    
    # Create transcript data matching TypeScript format EXACTLY
    transcript_data = {
        "call_id": ucid,  # TypeScript uses call_id, not ucid
        "timestamp": datetime.utcnow().isoformat() + 'Z',
        "call_start_time": call_start_time,
        "call_end_time": call_end_time,
        "call_duration": call_duration,
        
        # Full conversation with timestamps (matches TypeScript fullTranscript)
        "conversation": [
            {
                "timestamp": entry.get("timestamp", datetime.utcnow().isoformat() + 'Z'),
                "speaker": entry.get("role", "unknown"),
                "text": entry.get("content", ""),
                "event_type": "transcription_completed" if entry.get("role") == "user" else "response_audio_transcript_done"
            }
            for entry in session.rich_transcript
        ],
        
        # Backward compatibility - simple transcript array
        "simple_transcripts": simple_transcripts,
        
        # Current sales data (partial or complete) - will be extracted by queue processor
        "current_sales_data": {
            "full_name": None,  # Extracted by queue processor from conversation
            "car_model": None,
            "email_id": None,
            "verified_fields": [],
            "processing_status": "pending"
        },
        
        # Call analytics
        "analytics": {
            "total_exchanges": len(session.rich_transcript),
            "user_messages": len(user_messages),
            "assistant_messages": len(assistant_messages),
            "question_answer_pairs": 0,  # Will be analyzed by queue processor
            "parameters_attempted": [],
            "parameters_captured": []
        }
    }
    
    # Ensure directories exist (matching TypeScript structure)
    Path(Config.TRANSCRIPTS_DIR).mkdir(parents=True, exist_ok=True)
    Path(Config.PROCESSING_DIR).mkdir(parents=True, exist_ok=True)
    
    # Save transcript file to data/transcripts/ (where queue processor looks)
    transcript_filename = f"call_{ucid}_{timestamp}_transcript.json"
    transcript_path = Path(Config.TRANSCRIPTS_DIR) / transcript_filename
    
    try:
        with open(transcript_path, 'w') as f:
            json.dump(transcript_data, f, indent=2)
        
        print(f"[{ucid}] 📄 Transcript saved: {transcript_filename}")
        
        # Create processing queue entry (matches TypeScript format)
        queue_data = {
            "call_id": ucid,  # TypeScript uses call_id
            "transcript_file": transcript_filename,
            "created_at": datetime.utcnow().isoformat() + 'Z',
            "status": "pending",
            "priority": "normal"
        }
        
        # Save queue file to data/processing/ (where queue processor looks)
        queue_filename = f"call_{ucid}_{timestamp}_queue.json"
        queue_path = Path(Config.PROCESSING_DIR) / queue_filename
        
        with open(queue_path, 'w') as f:
            json.dump(queue_data, f, indent=2)
        
        print(f"[{ucid}] 📋 Processing queue entry created: {queue_filename}")
        
        return {"transcript_file": transcript_filename, "queue_file": queue_filename}
        
    except Exception as error:
        print(f"[{ucid}] ❌ Failed to save transcript: {error}")
        return None


async def handle_transfer_call(session: Session, reason: str):
    """
    Handle transfer_call tool invocation
    
    Args:
        session: Session object
        reason: Transfer reason
    """
    ucid = session.ucid
    
    print(f"[{ucid}] 🔄 Transfer requested - Reason: {reason}")
    
    # Save any transcript data collected so far
    save_transcript(session)
    session.transcript_saved = True
    print(f"[{ucid}] 💾 Transcript saved before transfer")
    
    # ⏰ CRITICAL: Add delay to allow agent to finish speaking before transferring
    # The function call happens while agent is still generating speech
    # We need to wait for speech to complete before calling Waybeo API
    speech_completion_delay = 5  # 5 seconds - allows complete message to be heard
    print(f"[{ucid}] ⏳ Waiting {speech_completion_delay * 1000}ms for agent to complete transfer message...")
    
    await asyncio.sleep(speech_completion_delay)
    
    print(f"[{ucid}] ✅ Speech completion wait finished - executing transfer now")
    
    # Execute transfer API call
    transfer_success = await execute_waybeo_transfer(ucid, reason)
    
    if transfer_success:
        print(f"[{ucid}] ✅ Transfer API call successful")
        print(f"[{ucid}] 🔍 OBSERVING: Waiting to see if Waybeo sends WebSocket close event...")
        # 🧪 TESTING: We're NOT manually closing connections here
        # We want to observe if Waybeo sends a close event after transfer
        # If they don't, we'll request this feature from them
    else:
        print(f"[{ucid}] ❌ Transfer API failed - call will continue")


async def handle_openai_connection(session: Session):
    """
    Handle OpenAI Realtime API WebSocket connection
    
    Args:
        session: Session object
    """
    ucid = session.ucid
    
    try:
        # Connect to OpenAI Realtime API
        openai_url = f"wss://api.openai.com/v1/realtime?model={Config.VOICEAGENT_MODEL}"
        headers = {
            "Authorization": f"Bearer {Config.OPENAI_API_KEY}",
            "OpenAI-Beta": "realtime=v1"
        }
        
        session.openai_ws = await websockets.connect(openai_url, extra_headers=headers)
        print(f"[{ucid}] 🤖 Connected to VoiceAgent Realtime API")
        
        # Send session configuration
        session_config = {
            "type": "session.update",
            "session": {
                "modalities": ["text", "audio"],
                "instructions": AGENT_INSTRUCTIONS,
                "voice": "alloy",
                "input_audio_format": "pcm16",
                "output_audio_format": "pcm16",
                "input_audio_transcription": {
                    "model": "whisper-1"
                },
                "turn_detection": {
                    "type": "server_vad",
                    "threshold": Config.VAD_THRESHOLD,
                    "prefix_padding_ms": Config.VAD_PREFIX_PADDING_MS,
                    "silence_duration_ms": Config.VAD_SILENCE_DURATION_MS
                },
                "tools": [TRANSFER_TOOL],
                "tool_choice": "auto",
                "temperature": 0.7
            }
        }
        
        await session.openai_ws.send(json.dumps(session_config))
        print(f"[{ucid}] 📤 Session configuration sent")
        
        # Handle OpenAI messages
        async for message in session.openai_ws:
            if not session.connected:
                break
            
            try:
                event = json.loads(message)
                event_type = event.get("type")
                
                # Transcription completed
                if event_type == "conversation.item.input_audio_transcription.completed":
                    transcript = event.get("transcript", "")
                    if transcript:
                        print(f"[{ucid}] 📝 User said: {transcript}")
                        session.add_transcript(transcript, "user")
                
                # Assistant audio response
                elif event_type == "response.audio.delta":
                    audio_b64 = event.get("delta")
                    if audio_b64 and session.client_ws:
                        # Process audio: 24kHz → 8kHz with librosa
                        samples_8k = audio_processor.process_output_audio(audio_b64)
                        
                        # Send to telephony client with complete metadata (matching TypeScript format)
                        payload = {
                            "event": "media",
                            "type": "media",
                            "ucid": ucid,
                            "data": {
                                "samples": samples_8k,
                                "bitsPerSample": 16,
                                "sampleRate": 8000,      # CRITICAL: Tell Waybeo this is 8kHz audio!
                                "channelCount": 1,
                                "numberOfFrames": len(samples_8k),
                                "type": "data"
                            }
                        }
                        
                        await session.client_ws.send(json.dumps(payload))
                
                # Assistant transcript (complete sentences, not word-by-word)
                elif event_type == "response.audio_transcript.done":
                    transcript = event.get("transcript", "")
                    if transcript:
                        print(f"[{ucid}] 🔊 Assistant audio transcript: {transcript}")
                        
                        # Deduplicate: Check if this exact text was already added recently
                        recent_transcripts = session.rich_transcript[-3:] if len(session.rich_transcript) >= 3 else session.rich_transcript
                        is_duplicate = any(
                            entry.get("role") == "assistant" and 
                            entry.get("content") == transcript and
                            (time.time() - entry.get("timestamp_unix", 0)) < 5  # Within 5 seconds
                            for entry in recent_transcripts
                        )
                        
                        if not is_duplicate:
                            session.add_transcript(transcript, "assistant")
                            print(f"[{ucid}] 📋 Assistant response added to rich transcript")
                        else:
                            print(f"[{ucid}] 🚫 Skipped duplicate assistant response")
                
                # Function call
                elif event_type == "response.function_call_arguments.done":
                    function_name = event.get("name")
                    call_id = event.get("call_id")
                    arguments = event.get("arguments", "{}")
                    
                    if function_name == "transfer_call":
                        args = json.loads(arguments)
                        reason = args.get("reason", "data_collected")
                        
                        print(f"[{ucid}] 🔄 Processing transfer_call - Reason: {reason}")
                        
                        # CRITICAL FIX: Send function response IMMEDIATELY (don't wait for transfer)
                        # This allows agent to generate speech response without blocking
                        if session and session.openai_ws:
                            await session.openai_ws.send(json.dumps({
                                "type": "conversation.item.create",
                                "item": {
                                    "type": "function_call_output",
                                    "call_id": call_id,
                                    "output": json.dumps({
                                        "success": True,
                                        "message": "Transfer initiated successfully"
                                    })
                                }
                            }))
                            
                            # Trigger response - agent can now speak
                            await session.openai_ws.send(json.dumps({"type": "response.create"}))
                            
                            print(f"[{ucid}] ✅ Function response sent - agent can now generate speech")
                        
                        # Execute transfer in background (with delay) - doesn't block agent
                        asyncio.create_task(handle_transfer_call(session, reason))
                
            except json.JSONDecodeError:
                print(f"[{ucid}] ⚠️  Invalid JSON from OpenAI")
            except Exception as e:
                print(f"[{ucid}] ❌ Error processing OpenAI event: {e}")
                
    except Exception as e:
        print(f"[{ucid}] ❌ OpenAI connection error: {e}")
    finally:
        if session.openai_ws:
            await session.openai_ws.close()


async def handle_client(websocket, path):
    """
    Handle incoming WebSocket connection from telephony client
    
    Args:
        websocket: WebSocket connection
        path: Request path
    """
    ucid = str(uuid.uuid4())
    session = Session(ucid, websocket)
    sessions[ucid] = session
    
    try:
        # Start OpenAI connection
        openai_task = asyncio.create_task(handle_openai_connection(session))
        
        # Handle client messages
        async for message in websocket:
            try:
                msg = json.loads(message)
                event = msg.get("event")
                
                if event == "start":
                    ucid = msg.get("data", {}).get("ucid", ucid)
                    session.ucid = ucid
                    sessions[ucid] = session
                    print(f"[{ucid}] 🎬 Call started")
                
                elif event == "stop" or event == "end" or event == "close":
                    # Client is ending the call
                    print(f"[{ucid}] 📞 Call ended by client (event: {event})")
                    break  # Exit the message loop to trigger cleanup
                
                elif event == "media" and msg.get("data"):
                    samples = msg["data"].get("samples", [])
                    if samples and session.openai_ws:
                        # Process audio: 8kHz → 24kHz with librosa
                        samples_array = audio_processor.samples_to_array(samples)
                        audio_b64 = audio_processor.process_input_audio(samples_array)
                        
                        # Send to OpenAI
                        await session.openai_ws.send(json.dumps({
                            "type": "input_audio_buffer.append",
                            "audio": audio_b64
                        }))
                
            except json.JSONDecodeError:
                print(f"[{ucid}] ⚠️  Invalid JSON from client")
            except websockets.exceptions.ConnectionClosed as e:
                # Suppress normal close (code 1000) - not an error
                if e.code != 1000:
                    print(f"[{ucid}] ⚠️  Connection closed during message processing: {e.code} {e.reason}")
                break  # Exit the message loop
            except Exception as e:
                print(f"[{ucid}] ❌ Error processing client message: {e}")
        
    except websockets.exceptions.ConnectionClosed as e:
        # Log connection close with code and reason (like TypeScript)
        reason_text = e.reason if e.reason else "No reason provided"
        print(f"[{ucid}] 🔌 Connection closed - Code: {e.code}, Reason: {reason_text}")
        print(f"[{ucid}] 🔍 TESTING: This close event helps us know if Waybeo automatically closes after transfer")
    except Exception as e:
        print(f"[{ucid}] ❌ Unexpected error in client handler: {e}")
    finally:
        # Cleanup - this ALWAYS runs when connection ends
        print(f"[{ucid}] 📊 Processing call data...")
        
        session.connected = False
        
        # Close OpenAI WebSocket if still open
        if session.openai_ws and not session.openai_ws.closed:
            try:
                await session.openai_ws.close()
            except:
                pass
        
        # Cancel OpenAI task if still running
        if 'openai_task' in locals() and not openai_task.done():
            openai_task.cancel()
        
        # 🔄 NEW: Save complete transcript for async processing
        if not session.transcript_saved:
            transcript_result = save_transcript(session)
            if transcript_result:
                print(f"[{ucid}] ✅ Transcript saved for async processing")
        else:
            print(f"[{ucid}] ℹ️  Transcript already saved during transfer")
        
        # Remove from sessions
        if ucid in sessions:
            del sessions[ucid]
        
        print(f"[{ucid}] ✅ Session cleaned up")


async def main():
    """Main entry point"""
    print("\n🐍 Starting Python Telephony Service with librosa...")
    print(f"🚀 WebSocket server starting on ws://{Config.HOST}:{Config.PORT}/ws\n")
    
    async with websockets.serve(handle_client, Config.HOST, Config.PORT):
        print(f"✅ Server listening on ws://{Config.HOST}:{Config.PORT}/ws")
        print("📞 Ready to accept calls!\n")
        await asyncio.Future()  # Run forever


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Shutting down gracefully...")


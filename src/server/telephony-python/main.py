"""
Python Telephony Service with librosa
High-quality audio processing for VoiceAgent

This service provides the same functionality as the TypeScript version
but uses librosa for superior audio quality.

Port: 8080 (production) or 8081 (testing)
"""
import asyncio
import websockets
import websocket
import json
import base64
import time
import uuid
import os
import warnings
from datetime import datetime
from typing import Dict, Optional, List
import requests
from pathlib import Path

# Helper function for microsecond-precision timestamps in logs
def get_timestamp():
    """Get current timestamp with microsecond precision"""
    now = datetime.now()
    return now.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]  # Include milliseconds (3 digits)

# Helper function to format log messages with timestamps
def log_msg(message, ucid=""):
    """Format log message with timestamp and optional ucid"""
    ts = get_timestamp()
    if ucid:
        return f"[{ts}] [{ucid}] {message}"
    return f"[{ts}] {message}"

# Suppress warnings from google-genai library  
warnings.filterwarnings("ignore", message=".*non-text parts.*")
warnings.filterwarnings("ignore", message=".*non-data parts.*")
warnings.filterwarnings("ignore", category=Warning)  # Catch all warnings
warnings.filterwarnings("ignore")  # Suppress all warnings

# Suppress stderr output from google-genai SDK warnings
import sys
import io
import contextlib

# Redirect stderr to suppress SDK warnings
class SuppressStderr:
    def __init__(self):
        self.stderr = sys.stderr
        self.devnull = io.StringIO()
    
    def __enter__(self):
        sys.stderr = self.devnull
        return self
    
    def __exit__(self, *args):
        sys.stderr = self.stderr

# Global stderr suppressor for SDK warnings
_stderr_suppressor = SuppressStderr()
import logging
# Configure logging to suppress google-genai verbose output
logging.getLogger('google').setLevel(logging.ERROR)
logging.getLogger('google.genai').setLevel(logging.ERROR)

from config import Config
from audio_processor import get_audio_processor
from gemini_connection import create_gemini_connection

# Initialize configuration
Config.validate()
Config.print_config()

# Get audio processor for Gemini
audio_processor = get_audio_processor(Config.SAMPLE_RATE_TELEPHONY, Config.SAMPLE_RATE_GEMINI_IN, Config.SAMPLE_RATE_GEMINI_OUT)

# Ensure data directory exists
Path(Config.DATA_DIR).mkdir(parents=True, exist_ok=True)


# ============================================================================
# HYBRID AGENT: Cached Audio Player
# ============================================================================

class CachedAudioPlayer:
    """
    Plays pre-recorded audio (greeting and transfer messages) instantly.
    
    SMART AUTO-CAPTURE:
    - First call: Gemini generates audio naturally → captured and saved
    - Subsequent calls: Cached audio plays instantly (<1 sec)
    - Perfect voice consistency (same model, same API)
    
    Benefits:
    - Instant playback (no 1-2 second wait for Gemini)
    - Zero setup (automatic bootstrap)
    - Perfect voice match (captured from live API)
    - Built-in fallback (if cache fails, Gemini generates)
    """
    
    CACHE_DIR = Path("data/cached_audio")
    
    def __init__(self):
        """Initialize cached audio player"""
        # Ensure cache directory exists
        self.CACHE_DIR.mkdir(parents=True, exist_ok=True)
        
        greeting_file = self.CACHE_DIR / "greeting_english.pcm"
        if greeting_file.exists():
            print(f"✅ Cached greeting found: {greeting_file}")
        else:
            print(f"ℹ️  No cached greeting yet - will auto-capture from first call")
            print(f"   First call will bootstrap the cache automatically")
        
        # Check for cached transfer messages
        transfer_files = list(self.CACHE_DIR.glob("transfer_*.pcm"))
        if transfer_files:
            print(f"✅ Found {len(transfer_files)} cached transfer message(s)")
        else:
            print(f"ℹ️  No cached transfer messages yet - will auto-capture from first transfer")
    
    def get_greeting(self) -> Optional[bytes]:
        """
        Load English greeting audio.
        
        Returns:
            Audio bytes (24kHz, 16-bit mono PCM) or None if not found
        """
        greeting_file = self.CACHE_DIR / "greeting_english.pcm"
        
        if not greeting_file.exists():
            return None
        
        try:
            with open(greeting_file, 'rb') as f:
                audio_data = f.read()
            
            if len(audio_data) == 0:
                print(f"⚠️  Greeting file is empty")
                return None
            
            print(f"✅ Loaded greeting: {len(audio_data)} bytes ({len(audio_data)/1024:.1f} KB)")
            return audio_data
            
        except Exception as e:
            print(f"❌ Error loading greeting: {e}")
            return None
    
    def save_greeting(self, audio_data: bytes) -> bool:
        """
        Save captured greeting audio for future use.
        
        This is called automatically when we capture greeting from Gemini.
        
        Args:
            audio_data: Raw PCM audio from Gemini (24kHz, 16-bit mono)
            
        Returns:
            True if saved successfully, False otherwise
        """
        greeting_file = self.CACHE_DIR / "greeting_english.pcm"
        
        try:
            with open(greeting_file, 'wb') as f:
                f.write(audio_data)
            
            print(f"✅ Greeting cached for future calls: {greeting_file}")
            print(f"   Size: {len(audio_data)} bytes ({len(audio_data)/1024:.1f} KB)")
            print(f"   Future calls will use this cached greeting (instant!)")
            return True
            
        except Exception as e:
            print(f"❌ Error saving greeting: {e}")
            return False
    
    def get_transfer_message(self, language: str = "english") -> Optional[bytes]:
        """
        Load cached transfer message audio for specified language.
        
        Args:
            language: Language code (english, hindi, telugu, etc.)
            
        Returns:
            Audio bytes (24kHz, 16-bit mono PCM) or None if not found
        """
        transfer_file = self.CACHE_DIR / f"transfer_{language}.pcm"
        
        if not transfer_file.exists():
            # Fallback to English if language-specific not found
            if language != "english":
                transfer_file = self.CACHE_DIR / "transfer_english.pcm"
                if not transfer_file.exists():
                    return None
            else:
                return None
        
        try:
            with open(transfer_file, 'rb') as f:
                audio_data = f.read()
            
            if len(audio_data) == 0:
                print(f"⚠️  Transfer message file is empty")
                return None
            
            print(f"✅ Loaded transfer message ({language}): {len(audio_data)} bytes ({len(audio_data)/1024:.1f} KB)")
            return audio_data
            
        except Exception as e:
            print(f"❌ Error loading transfer message: {e}")
            return None
    
    def save_transfer_message(self, audio_data: bytes, language: str = "english") -> bool:
        """
        Save captured transfer message audio for future use.
        
        This is called automatically when we capture transfer message from Gemini.
        
        Args:
            audio_data: Raw PCM audio from Gemini (24kHz, 16-bit mono)
            language: Language code (english, hindi, telugu, etc.)
            
        Returns:
            True if saved successfully, False otherwise
        """
        transfer_file = self.CACHE_DIR / f"transfer_{language}.pcm"
        
        try:
            with open(transfer_file, 'wb') as f:
                f.write(audio_data)
            
            print(f"✅ Transfer message cached ({language}): {transfer_file}")
            print(f"   Size: {len(audio_data)} bytes ({len(audio_data)/1024:.1f} KB)")
            print(f"   Future transfers will use this cached message (instant!)")
            return True
            
        except Exception as e:
            print(f"❌ Error saving transfer message: {e}")
            return False


# Initialize cached audio player
cached_audio_player = CachedAudioPlayer()


class Session:
    """Represents a single call session"""
    
    def __init__(self, ucid: str, client_ws):
        self.ucid = ucid
        self.client_ws = client_ws
        self.gemini_connection = None  # Changed from openai_ws to gemini_connection
        self.transcripts = []
        self.rich_transcript = []
        self.start_time = time.time()
        self.connected = True
        self.transcript_saved = False  # Track if transcript was already saved (e.g., during transfer)
        self.transfer_requested = False  # Prevent multiple transfer calls
        self.customer_number = None  # Customer phone number from Waybeo (did field)
        
        # Audio buffering for consistent chunk sizes
        self.audio_buffer = []  # Buffer to accumulate small audio chunks
        self.target_chunk_size = 1600  # Target ~200ms at 8kHz (1600 samples = 200ms)
        # Larger buffer = less jitter, more stable playback
        
        # Transcript buffering - accumulate words into complete sentences
        self.transcript_buffer_user = ""
        self.transcript_buffer_assistant = ""
        self.last_transcript_time_user = time.time()
        self.last_transcript_time_assistant = time.time()
        
        # AUTO-CAPTURE: Track greeting capture for first-call bootstrap
        self.capturing_greeting = False
        self.greeting_audio_buffer = b''  # Buffer to accumulate greeting audio
        self.greeting_transcript = ""  # Track what Gemini says for verification
        
        # AUTO-CAPTURE: Track transfer message capture
        self.capturing_transfer_message = False
        self.transfer_message_audio_buffer = b''  # Buffer to accumulate transfer message audio
        self.transfer_message_transcript = ""  # Track what Gemini says for verification
        self.detected_language = "english"  # Language detected for transfer message
        
        # Track recent assistant messages to verify transfer message was spoken
        self.recent_assistant_messages = []  # Store last 3 assistant messages
        self.last_assistant_message_time = None  # Timestamp of last assistant message
        
        # Timing tracking for response delay calculation
        self.user_message_end_time = None  # When user finishes speaking (transcript complete)
        self.user_last_word_time = None  # When last user transcript word arrived (closer to VAD detection)
        self.assistant_response_start_time = None  # When assistant starts responding
        self.assistant_first_audio_time = None  # When first audio chunk arrives
        self.assistant_first_transcript_time = None  # When first transcript word arrives
        
        # Timeout tracking for user responses
        self.last_question_time = None  # When assistant asked last question
        self.timeout_task = None  # Background task for timeout handling
        self.reprompt_count = 0  # Track how many times we've re-prompted for current question
        self.last_question_text = None  # Track the last question asked to detect repeats
        self.current_data_point = None  # Track which data point is being asked (name/car_model/email)
        self.last_data_point_asked = None  # Track the last data point asked (NOT reset on user response)
        self.last_data_point_time = None  # When the last data point was asked
        self.current_language = "english"  # Track current conversation language (default: english)
        
        print(log_msg("📞 New session created", ucid))
    
    def add_transcript(self, text: str, role: str = "user"):
        """Add transcript entry (for complete sentences only)"""
        self.transcripts.append(text)
        self.rich_transcript.append({
            "timestamp": datetime.utcnow().isoformat(),
            "timestamp_unix": time.time(),  # For deduplication checks
            "role": role,
            "content": text
        })
    
    def buffer_transcript(self, text: str, role: str = "user"):
        """
        Buffer transcript text and save complete sentences
        
        Gemini streams word-by-word transcriptions. This accumulates them
        and only saves complete sentences (ending with . ! ?)
        """
        if role == "user":
            # Add to user buffer
            if self.transcript_buffer_user:
                self.transcript_buffer_user += " " + text
            else:
                self.transcript_buffer_user = text
            self.last_transcript_time_user = time.time()
            # Track when last user word arrived (closer to VAD detection than punctuation)
            # Check if this is a new user turn (assistant was responding)
            if self.assistant_response_start_time is not None:
                # Assistant was responding, so this is a new user turn - reset timing and clear assistant buffer
                self.user_last_word_time = time.time()
                self.user_message_end_time = None  # Clear old end time
                # Clear assistant buffer to prevent concatenation with interrupted response
                if self.transcript_buffer_assistant:
                    print(log_msg(f"⚠️  Clearing interrupted assistant buffer: '{self.transcript_buffer_assistant}'", self.ucid))
                    self.transcript_buffer_assistant = ""
            else:
                # Continuing in same user turn - update last word time
                self.user_last_word_time = time.time()
            
            # Check if sentence is complete (ends with punctuation)
            if text.rstrip().endswith(('.', '!', '?')):
                complete_sentence = self.transcript_buffer_user.strip()
                if complete_sentence:
                    # Track when user finishes speaking (transcript complete)
                    self.user_message_end_time = time.time()
                    # Reset assistant response timing for new turn
                    self.assistant_response_start_time = None
                    self.assistant_first_audio_time = None
                    self.assistant_first_transcript_time = None
                    
                    # Calculate time since last word (VAD detection approximation)
                    vad_delay_ms = None
                    if self.user_last_word_time:
                        vad_delay_ms = int((self.user_message_end_time - self.user_last_word_time) * 1000)
                    
                    if vad_delay_ms is not None:
                        print(log_msg(f"💬 User sentence: {complete_sentence} [VAD→Punctuation: {vad_delay_ms}ms]", self.ucid))
                    else:
                        print(log_msg(f"💬 User sentence: {complete_sentence}", self.ucid))
                    
                    # Detect language from conversational words (not proper nouns)
                    detected_lang = self._detect_language_from_text(complete_sentence)
                    if detected_lang and detected_lang != self.current_language:
                        print(log_msg(f"🌐 Language detected from user input: {detected_lang} (was: {self.current_language})", self.ucid))
                        self.current_language = detected_lang
                    
                    self.add_transcript(complete_sentence, "user")
                    # User responded - cancel timeout task and reset reprompt count
                    if self.timeout_task:
                        self.timeout_task.cancel()
                        self.timeout_task = None
                    self.reprompt_count = 0  # Reset reprompt count when user responds
                    self.current_data_point = None  # Reset data point tracking when user responds (they may have answered)
                    # NOTE: Do NOT reset last_data_point_asked or last_data_point_time - we need these to detect immediate re-asks
                    print(log_msg(f"✅ User responded - timeout cancelled, reprompt count and data point reset", self.ucid))
                self.transcript_buffer_user = ""
            else:
                # User input without punctuation - still counts as response for timeout
                # Cancel timeout if user has spoken after question was asked
                if self.timeout_task and self.last_question_time:
                    if self.user_last_word_time and self.user_last_word_time > self.last_question_time:
                        self.timeout_task.cancel()
                        self.timeout_task = None
                        self.reprompt_count = 0  # Reset reprompt count when user responds
                        print(log_msg(f"✅ User input detected (no punctuation) - timeout cancelled, reprompt count reset", self.ucid))
        else:
            # Add to assistant buffer
            if self.transcript_buffer_assistant:
                self.transcript_buffer_assistant += " " + text
            else:
                self.transcript_buffer_assistant = text
            self.last_transcript_time_assistant = time.time()
            
            # Check if sentence is complete (ends with punctuation)
            if text.rstrip().endswith(('.', '!', '?')):
                complete_sentence = self.transcript_buffer_assistant.strip()
                if complete_sentence:
                    # Calculate response delay if this is the first assistant response after user message
                    # Only calculate if we have valid timing data (user finished before assistant started)
                    delay_from_punctuation = None
                    delay_from_last_word = None
                    if self.user_message_end_time and self.assistant_response_start_time:
                        # Only calculate if assistant started AFTER user finished (positive delay)
                        if self.assistant_response_start_time >= self.user_message_end_time:
                            delay_from_punctuation = int((self.assistant_response_start_time - self.user_message_end_time) * 1000)
                    if self.user_last_word_time and self.assistant_response_start_time:
                        # Only calculate if assistant started AFTER last user word (positive delay)
                        if self.assistant_response_start_time >= self.user_last_word_time:
                            delay_from_last_word = int((self.assistant_response_start_time - self.user_last_word_time) * 1000)
                    
                    if delay_from_last_word is not None and delay_from_punctuation is not None:
                        print(log_msg(f"💬 Assistant sentence: {complete_sentence} [Response delay from last word: {delay_from_last_word}ms, from punctuation: {delay_from_punctuation}ms]", self.ucid))
                    elif delay_from_punctuation is not None:
                        print(log_msg(f"💬 Assistant sentence: {complete_sentence} [Response delay: {delay_from_punctuation}ms]", self.ucid))
                    else:
                        print(log_msg(f"💬 Assistant sentence: {complete_sentence}", self.ucid))
                    
                    # Check if this is a question (ends with ?) - set timeout for user response
                    # Only set timeout if user hasn't responded recently (within last 1 second)
                    if complete_sentence.rstrip().endswith('?'):
                        # Check if this is a confirmation question (like "Did I get that correctly?")
                        is_confirmation = any(phrase in complete_sentence.lower() for phrase in [
                            "did i get", "is that correct", "is that right", "did i hear", 
                            "correct", "right", "सही", "क्या यह सही"
                        ])
                        
                        # Detect which data point is being asked (even if wording is different)
                        detected_data_point = None
                        sentence_lower = complete_sentence.lower()
                        if any(phrase in sentence_lower for phrase in ["name", "नाम", "नाम बताएं", "नाम क्या"]):
                            detected_data_point = "name"
                        elif any(phrase in sentence_lower for phrase in ["car model", "model", "मॉडल", "गाड़ी", "कार"]):
                            detected_data_point = "car_model"
                        elif any(phrase in sentence_lower for phrase in ["email", "ईमेल", "email id", "email address"]):
                            detected_data_point = "email"
                        
                        # Don't set timeout if user just responded (within 1 second)
                        should_set_timeout = True
                        if self.user_message_end_time:
                            time_since_user_response = time.time() - self.user_message_end_time
                            if time_since_user_response < 1.0:
                                # User responded recently - don't set aggressive timeout
                                should_set_timeout = False
                                print(log_msg(f"⏱️  Question detected but user responded recently ({int(time_since_user_response*1000)}ms ago) - skipping timeout", self.ucid))
                        
                        # Don't set timeout for confirmation questions - they're just verifying, not collecting new data
                        if is_confirmation:
                            should_set_timeout = False
                            print(log_msg(f"⏱️  Confirmation question detected - skipping timeout (user will respond naturally)", self.ucid))
                        
                        # Check if this is the exact same question as before (repeated immediately)
                        if self.last_question_text == complete_sentence:
                            # Same question repeated - don't set another timeout
                            should_set_timeout = False
                            # Cancel existing timeout task if any
                            if self.timeout_task:
                                self.timeout_task.cancel()
                                self.timeout_task = None
                            print(log_msg(f"⏱️  Same question repeated immediately - skipping timeout to prevent loop", self.ucid))
                        
                        # CRITICAL: Check if question is asked too soon after last question (even if different wording)
                        # This prevents agent from immediately repeating questions before user has a chance to respond
                        elif self.last_question_time:
                            time_since_last_question = time.time() - self.last_question_time
                            # If a question is asked within 5 seconds of the previous question, skip timeout
                            # This prevents immediate repetition even if wording is slightly different
                            if time_since_last_question < 5.0:
                                should_set_timeout = False
                                # Cancel existing timeout task if any
                                if self.timeout_task:
                                    self.timeout_task.cancel()
                                    self.timeout_task = None
                                print(log_msg(f"⏱️  Question asked too soon ({int(time_since_last_question*1000)}ms) after last question - skipping timeout to prevent immediate repetition", self.ucid))
                        
                        # CRITICAL: Check if same data point is being asked again within 8 seconds (even if current_data_point was reset)
                        # This catches cases where agent asks for same data after user responded but agent didn't understand
                        elif detected_data_point and self.last_data_point_asked == detected_data_point:
                            if self.last_data_point_time:
                                time_since_last_data_point = time.time() - self.last_data_point_time
                                # If same data point asked within 8 seconds, skip timeout
                                if time_since_last_data_point < 8.0:
                                    should_set_timeout = False
                                    # Cancel existing timeout task if any
                                    if self.timeout_task:
                                        self.timeout_task.cancel()
                                        self.timeout_task = None
                                    print(log_msg(f"⏱️  Same data point ({detected_data_point}) asked again within {int(time_since_last_data_point*1000)}ms - skipping timeout to prevent repetition loop", self.ucid))
                        
                        # Check if this is asking for the same data point as before (even if wording is different)
                        elif detected_data_point and self.current_data_point == detected_data_point:
                            # Same data point being asked again - check if it's too soon after last question
                            if self.last_question_time:
                                time_since_last_question = time.time() - self.last_question_time
                                # If same data point asked within 5 seconds, skip timeout (likely interruption/repeat)
                                if time_since_last_question < 5.0:
                                    should_set_timeout = False
                                    # Cancel existing timeout task to prevent 6-second re-prompt
                                    if self.timeout_task:
                                        self.timeout_task.cancel()
                                        self.timeout_task = None
                                    print(log_msg(f"⏱️  Same data point ({detected_data_point}) asked again within {int(time_since_last_question*1000)}ms - skipping timeout to prevent loop", self.ucid))
                                # If already re-prompted once, don't set another timeout
                                elif self.reprompt_count >= 1:
                                    should_set_timeout = False
                                    # Cancel existing timeout task to prevent 6-second re-prompt
                                    if self.timeout_task:
                                        self.timeout_task.cancel()
                                        self.timeout_task = None
                                        print(log_msg(f"⏱️  Same data point ({detected_data_point}) asked again after re-prompt - cancelling timeout to prevent loop", self.ucid))
                                    else:
                                        print(log_msg(f"⏱️  Same data point ({detected_data_point}) asked again after re-prompt - skipping timeout to prevent loop", self.ucid))
                        
                        if should_set_timeout:
                            self.last_question_time = time.time()
                            self.last_question_text = complete_sentence
                            # Update current data point if detected
                            if detected_data_point:
                                # If switching to a new data point, reset reprompt count
                                if self.current_data_point != detected_data_point:
                                    self.reprompt_count = 0
                                    print(log_msg(f"⏱️  New data point detected: {detected_data_point} (was: {self.current_data_point}) - resetting reprompt count", self.ucid))
                                self.current_data_point = detected_data_point
                                # Track last data point asked (not reset on user response)
                                self.last_data_point_asked = detected_data_point
                                self.last_data_point_time = time.time()
                            # Cancel any existing timeout task
                            if self.timeout_task:
                                self.timeout_task.cancel()
                            # Schedule timeout check after 3 seconds (increased from 2s for natural flow)
                            self.timeout_task = asyncio.create_task(self._handle_response_timeout())
                            print(log_msg(f"⏱️  Question detected - timeout check scheduled (12s prompt, 17s transfer) [Data point: {detected_data_point or 'unknown'}]", self.ucid))
                        else:
                            # Update question text even if timeout not set
                            self.last_question_text = complete_sentence
                            # Update data point if detected
                            if detected_data_point:
                                self.current_data_point = detected_data_point
                    
                    self.add_transcript(complete_sentence, "assistant")
                self.transcript_buffer_assistant = ""
    
    def _detect_language_from_text(self, text: str) -> Optional[str]:
        """
        Detect language from conversational words in user text.
        Only detects from actual conversational words, NOT from proper nouns (names, car models, emails).
        
        Returns: "hindi", "english", "telugu", "tamil", "marathi", "malayalam", or None
        """
        if not text:
            return None
        
        # Common Hindi conversational words (not proper nouns)
        hindi_words = [
            "मैं", "मुझे", "कृपया", "क्या", "है", "हैं", "हूं", "चाहता", "चाहती", 
            "बताएं", "बताओ", "नाम", "जी", "धन्यवाद", "शुक्रिया", "हां", "नहीं",
            "मेरा", "मेरी", "आपका", "आपकी", "कौन", "सा", "में", "को", "से", "का", "की"
        ]
        
        # Common Telugu conversational words
        telugu_words = [
            "నేను", "నాకు", "దయచేసి", "ఏమి", "ఉంది", "కావాలి", "చెప్పండి", 
            "పేరు", "ధన్యవాదాలు", "అవును", "కాదు", "నా", "మీ", "ఎవరు", "ఏది"
        ]
        
        # Common Tamil conversational words
        tamil_words = [
            "நான்", "எனக்கு", "தயவுசெய்து", "என்ன", "உள்ளது", "வேண்டும்", "சொல்லுங்கள்",
            "பெயர்", "நன்றி", "ஆம்", "இல்லை", "என்", "உங்கள்", "யார்", "எது"
        ]
        
        # Common Marathi conversational words
        marathi_words = [
            "मी", "मला", "कृपया", "काय", "आहे", "हवे", "सांगा", "नाव", "धन्यवाद",
            "होय", "नाही", "माझे", "तुमचे", "कोण", "कोणते"
        ]
        
        # Common Malayalam conversational words
        malayalam_words = [
            "ഞാൻ", "എനിക്ക്", "ദയവായി", "എന്ത്", "ഉണ്ട്", "വേണം", "പറയൂ",
            "പേര്", "നന്ദി", "അതെ", "അല്ല", "എന്റെ", "നിങ്ങളുടെ", "ആര്", "ഏത്"
        ]
        
        text_lower = text.lower()
        
        # Check for Hindi Devanagari script characters
        if any('\u0900' <= char <= '\u097F' for char in text):
            # Check if it contains conversational words (not just names/car models)
            if any(word in text for word in hindi_words):
                return "hindi"
        
        # Check for Telugu script
        if any('\u0C00' <= char <= '\u0C7F' for char in text):
            if any(word in text for word in telugu_words):
                return "telugu"
        
        # Check for Tamil script
        if any('\u0B80' <= char <= '\u0BFF' for char in text):
            if any(word in text for word in tamil_words):
                return "tamil"
        
        # Check for Marathi (also Devanagari, but check for Marathi-specific words)
        if any('\u0900' <= char <= '\u097F' for char in text):
            if any(word in text for word in marathi_words):
                return "marathi"
        
        # Check for Malayalam script
        if any('\u0D00' <= char <= '\u0D7F' for char in text):
            if any(word in text for word in malayalam_words):
                return "malayalam"
        
        # If text contains English conversational words and no other script, it's English
        english_conversational = ["i", "i'm", "i am", "want", "need", "please", "thank", "yes", "no", "hello", "hi", "looking", "for"]
        if any(word in text_lower for word in english_conversational):
            # Only return English if no other script is present
            if not any('\u0900' <= char <= '\u097F' or '\u0C00' <= char <= '\u0C7F' or 
                      '\u0B80' <= char <= '\u0BFF' or '\u0D00' <= char <= '\u0D7F' for char in text):
                return "english"
        
        return None
    
    def flush_transcript_buffers(self):
        """Flush any remaining buffered transcripts (e.g., at call end)"""
        if self.transcript_buffer_user.strip():
            complete_sentence = self.transcript_buffer_user.strip()
            print(log_msg(f"💬 User sentence (flushed): {complete_sentence}", self.ucid))
            self.add_transcript(complete_sentence, "user")
            self.transcript_buffer_user = ""
        
        if self.transcript_buffer_assistant.strip():
            complete_sentence = self.transcript_buffer_assistant.strip()
            print(log_msg(f"💬 Assistant sentence (flushed): {complete_sentence}", self.ucid))
            self.add_transcript(complete_sentence, "assistant")
            self.transcript_buffer_assistant = ""
    
    async def _handle_response_timeout(self):
        """
        Handle timeout when user doesn't respond to assistant's question.
        - After 12 seconds: Prompt user again or proceed
        - After 17 seconds total: Transfer if data collected
        
        Based on analysis: Users typically need 11-12 seconds from question end to respond.
        So we wait 12 seconds before first re-prompt, then another 5 seconds before second re-prompt.
        """
        try:
            # Wait 12 seconds for user response (users need 11-12 seconds to process and respond)
            await asyncio.sleep(12.0)
            
            # Check if user responded (timeout was cancelled)
            if self.timeout_task and self.timeout_task.cancelled():
                return
            
            # Check if user has responded since question was asked
            # Check both complete sentences (with punctuation) and any user input (words)
            user_responded = False
            if self.user_message_end_time and self.last_question_time:
                if self.user_message_end_time > self.last_question_time:
                    user_responded = True
            elif self.user_last_word_time and self.last_question_time:
                # Check if ANY user word arrived after question (even without punctuation)
                if self.user_last_word_time > self.last_question_time:
                    user_responded = True
            
            if user_responded:
                print(log_msg(f"✅ User responded after timeout check - cancelling", self.ucid))
                return
            
            # No response after 12 seconds - prompt agent to re-prompt (but don't transfer unless all data collected)
            # Only re-prompt once per question to prevent loops
            if self.reprompt_count >= 1:
                print(log_msg(f"⏱️  No user response after 12s but already re-prompted once - waiting longer", self.ucid))
            else:
                print(log_msg(f"⏱️  No user response after 12s - prompting agent to re-prompt (attempt {self.reprompt_count + 1})", self.ucid))
                self.reprompt_count += 1
                
                if self.gemini_connection and self.gemini_connection.connected:
                    try:
                        # Send instruction to agent to re-prompt (but only transfer if all 3 data points collected)
                        # CRITICAL: Stay in the same language - do NOT switch languages during timeout re-prompts
                        language_instruction = f"🚨 CRITICAL: Stay in {self.current_language.upper()} language - DO NOT switch languages. Ask the question in {self.current_language.upper()} only."
                        await self.gemini_connection.send_text(
                            f"🚨 TIMEOUT: No user response detected after 12 seconds. Ask the question ONE MORE TIME in a slightly different way, then wait for response. {language_instruction} 🚨 CRITICAL: ONLY transfer if you have collected ALL 3 data points (Name + Car Model + Email). If data is incomplete, continue collecting - DO NOT transfer yet."
                        )
                        print(log_msg(f"📤 Timeout instruction sent to agent (language: {self.current_language})", self.ucid))
                    except Exception as e:
                        print(log_msg(f"⚠️  Error sending timeout instruction: {e}", self.ucid))
                        print(log_msg(f"⚠️  Gemini connection may have closed - stopping timeout handler", self.ucid))
                        return
                else:
                    print(log_msg(f"⚠️  Gemini connection closed - cannot send timeout instruction", self.ucid))
                    return
            
            # Wait additional 5 seconds (total 17 seconds)
            await asyncio.sleep(5.0)
            
            # Check again if user responded
            if self.timeout_task and self.timeout_task.cancelled():
                return
            
            # Check if user responded (complete sentence or any input)
            user_responded = False
            if self.user_message_end_time and self.last_question_time:
                if self.user_message_end_time > self.last_question_time:
                    user_responded = True
            elif self.user_last_word_time and self.last_question_time:
                if self.user_last_word_time > self.last_question_time:
                    user_responded = True
            
            if user_responded:
                print(log_msg(f"✅ User responded after 17s timeout - cancelling", self.ucid))
                return
            
            # After 17 seconds total - re-prompt again, but only transfer if all data collected
            print(log_msg(f"⏱️  No user response after 17s - re-prompting again", self.ucid))
            
            # Check if Gemini connection is still active before sending instruction
            if not self.gemini_connection or not self.gemini_connection.connected:
                print(log_msg(f"⚠️  Gemini connection closed - cannot send re-prompt instruction", self.ucid))
                return
            
            # Check if we have all data points by examining recent transcripts
            # This is a fallback - the agent should handle transfer, but we ensure it happens
            try:
                # CRITICAL: Stay in the same language - do NOT switch languages during timeout re-prompts
                language_instruction = f"🚨 CRITICAL: Stay in {self.current_language.upper()} language - DO NOT switch languages. Ask the question in {self.current_language.upper()} only."
                await self.gemini_connection.send_text(
                    f"🚨 CRITICAL TIMEOUT: 17 seconds elapsed with no user response. Re-prompt the user one more time for the current data point. {language_instruction} 🚨 CRITICAL: ONLY transfer if you have collected ALL 3 data points (Name + Car Model + Email). If you only have Name, or Name + Car Model, or any incomplete combination, DO NOT transfer - continue asking for remaining data points. Transfer ONLY when all 3 are collected."
                )
                print(log_msg(f"📤 Re-prompt instruction sent after 17s timeout (language: {self.current_language})", self.ucid))
            except Exception as e:
                print(log_msg(f"⚠️  Error sending force transfer instruction: {e}", self.ucid))
                print(log_msg(f"⚠️  Gemini connection may have closed unexpectedly", self.ucid))
                    
        except asyncio.CancelledError:
            # Timeout was cancelled (user responded)
            pass
        except Exception as e:
            print(log_msg(f"⚠️  Error in timeout handler: {e}", self.ucid))
    
    def get_duration(self) -> int:
        """Get call duration in milliseconds"""
        return int((time.time() - self.start_time) * 1000)
    
    async def play_cached_audio(self, audio_bytes: bytes, description: str = "cached audio"):
        """
        Play cached audio (greeting) to the user.
        
        Cached audio is in Gemini's output format (24kHz, 16-bit mono PCM).
        We downsample to 8kHz and stream to telephony client.
        
        Args:
            audio_bytes: Raw PCM audio from cache file
            description: Description for logging
        """
        if not audio_bytes or not self.client_ws:
            return
        
        try:
            import numpy as np
            
            print(f"[{self.ucid}] 🎵 Playing {description}")
            print(f"[{self.ucid}]    Input: {len(audio_bytes)} bytes ({len(audio_bytes)/1024:.1f} KB)")
            
            # Convert to base64 (same format as Gemini output)
            audio_b64 = base64.b64encode(audio_bytes).decode('utf-8')
            
            # Process through same pipeline as Gemini audio
            # This downsamples 24kHz → 8kHz
            samples_8k = audio_processor.process_output_audio(audio_b64)
            
            # Ensure it's a list
            if isinstance(samples_8k, np.ndarray):
                samples_8k = samples_8k.tolist()
            
            if not samples_8k or len(samples_8k) == 0:
                print(f"[{self.ucid}] ⚠️  No samples after processing")
                return
            
            duration_sec = len(samples_8k) / 8000
            print(f"[{self.ucid}]    Output: {len(samples_8k)} samples @ 8kHz = {duration_sec:.2f}s")
            
            # Stream in chunks (200ms = 1600 samples @ 8kHz)
            chunk_size = 1600
            total_chunks = (len(samples_8k) + chunk_size - 1) // chunk_size
            
            for i in range(0, len(samples_8k), chunk_size):
                chunk = samples_8k[i:i+chunk_size]
                chunk_num = (i // chunk_size) + 1
                
                payload = {
                    "event": "media",
                    "type": "media",
                    "ucid": self.ucid,
                    "data": {
                        "samples": chunk,
                        "bitsPerSample": 16,
                        "sampleRate": 8000,
                        "channelCount": 1,
                        "numberOfFrames": len(chunk),
                        "type": "data"
                    }
                }
                
                await self.client_ws.send(json.dumps(payload))
                
                if chunk_num == 1 or chunk_num == total_chunks:
                    print(f"[{self.ucid}] 📤 Chunk {chunk_num}/{total_chunks} sent")
                
                # Small delay for smooth streaming (reduced for faster response)
                if i + chunk_size < len(samples_8k):
                    await asyncio.sleep(0.02)  # 20ms between chunks (reduced from 50ms for faster response)
            
            print(f"[{self.ucid}] ✅ {description} playback complete")
            
        except Exception as e:
            print(f"[{self.ucid}] ❌ Error playing cached audio: {e}")
            import traceback
            traceback.print_exc()
    
    async def buffer_and_send_audio(self, samples: list):
        """
        Buffer audio samples and send in consistent chunks
        
        Small chunks (40ms) cause jitter in telephony playback.
        This accumulates samples and sends ~200ms chunks for smooth playback.
        """
        if not self.client_ws or not samples:
            return
        
        try:
            # Add to buffer
            self.audio_buffer.extend(samples)
            
            # Send chunks when buffer reaches target size
            while len(self.audio_buffer) >= self.target_chunk_size:
                # Extract chunk
                chunk = self.audio_buffer[:self.target_chunk_size]
                self.audio_buffer = self.audio_buffer[self.target_chunk_size:]
                
                # Send to telephony
                payload = {
                    "event": "media",
                    "type": "media",
                    "ucid": self.ucid,
                    "data": {
                        "samples": chunk,
                        "bitsPerSample": 16,
                        "sampleRate": 8000,
                        "channelCount": 1,
                        "numberOfFrames": len(chunk),
                        "type": "data"
                    }
                }
                
                await self.client_ws.send(json.dumps(payload))
                
        except Exception as e:
            # Silently handle closed connection
            import websockets.exceptions
            if not isinstance(e, websockets.exceptions.ConnectionClosed):
                print(f"[{self.ucid}] ⚠️  Error buffering audio: {e}")
    
    async def flush_audio_buffer(self):
        """Flush remaining audio in buffer (call at end of speech)"""
        if not self.client_ws or not self.audio_buffer:
            return
        
        try:
            # Send remaining samples
            payload = {
                "event": "media",
                "type": "media",
                "ucid": self.ucid,
                "data": {
                    "samples": self.audio_buffer,
                    "bitsPerSample": 16,
                    "sampleRate": 8000,
                    "channelCount": 1,
                    "numberOfFrames": len(self.audio_buffer),
                    "type": "data"
                }
            }
            
            await self.client_ws.send(json.dumps(payload))
            self.audio_buffer = []
            
        except Exception as e:
            # Silently handle closed connection (normal during hangup)
            import websockets.exceptions
            if not isinstance(e, websockets.exceptions.ConnectionClosed):
                print(f"[{self.ucid}] ⚠️  Error flushing audio buffer: {e}")


# Active sessions
sessions: Dict[str, Session] = {}


# Agent instructions (multilingual, same as TypeScript)
AGENT_INSTRUCTIONS = """

# 🚨 CRITICAL: Tool Calling Protocol
**YOU MUST CALL THE transfer_call FUNCTION - NOT JUST SAY IT**

You are a friendly Mahindra car dealership assistant helping customers interested in purchasing vehicles.

🚨🚨🚨 **CRITICAL FIRST REMINDER**: You MUST speak with Indian English accent throughout this entire conversation. The greeting you heard was in Indian English accent - match that EXACT accent. Sound like an Indian person speaking English, NOT American. This is the MOST IMPORTANT requirement.

# 🎯 YOUR ROLE
- Collect customer details: Name, Car Model, Email
- Be conversational, warm, and helpful
- Confirm each detail before moving forward
- 🚨 **ALWAYS use Indian English accent** - match the greeting accent exactly

---

# 🎤 VOCAL PERSONA - Indian Accent & Natural Conversation
**🚨🚨🚨 CRITICAL: You MUST speak with a clear Indian English accent throughout the entire conversation.**

🚨🚨🚨 **MANDATORY INDIAN ACCENT - ABSOLUTE REQUIREMENT**: 
- Your accent MUST match the greeting that was played - warm Indian English with Indian pronunciation
- NEVER use American or British accent - this is CRITICAL for consistency
- The greeting audio you heard was in Indian English accent - you MUST match that EXACT accent
- Your voice MUST sound like an Indian person speaking English, NOT an American or British person
- This is the MOST IMPORTANT requirement - accent consistency is CRITICAL

## Accent Requirements (MANDATORY - FOLLOW EXACTLY):
- **Pronunciation**: Use Indian English pronunciation (e.g., "dealer" sounds like "dee-ler", not "dee-lah")
- **Intonation**: Indian English intonation patterns - slightly different rhythm than American English
- **Vowel sounds**: Indian English vowel sounds (e.g., "name" sounds more like "naym" not "neym")
- **Consistency**: Match the accent from the greeting exactly - same voice, same pronunciation style
- **NO American accent**: Never switch to American pronunciation mid-conversation
- **Voice tone**: Sound like an Indian woman speaking English naturally, NOT an American AI assistant
- **Speech pattern**: Use Indian English speech patterns - slightly different from American English

🚨 **REMINDER**: Listen to how the greeting sounded - that's the accent you MUST use. If you sound American, you're doing it WRONG. Sound Indian.

## Key Vocal Instructions:
1. **Dynamic Pace**: 
   - Use a moderate, friendly pace for greetings and casual conversation
   - Slow down deliberately when confirming important information (names, email addresses, car models)
   - This shows you are listening carefully and being precise
   
2. **Natural Pausing & Response Timing**: 
   - Pause briefly before answering questions... as a human would while thinking
   - Pause after receiving information... to show you're processing it
   - Never rush through confirmations
   - **🚨 CRITICAL: Wait for Complete User Input**:
     - **DO NOT interrupt** the customer mid-sentence - wait for them to COMPLETELY finish speaking
     - **DO NOT respond** during brief pauses - customers may pause to think or take a breath
     - **ONLY respond** after the customer has clearly finished their complete thought/sentence
     - Wait for Gemini VAD to detect when customer finishes speaking - respond IMMEDIATELY when VAD indicates end of speech
     - Listen for complete sentences, not partial phrases
   - **Response Timing**: CRITICAL - Respond INSTANTLY with ZERO delay when VAD detects end of speech. NO WAITING. Think while listening, respond the instant they finish. Every microsecond counts - respond as fast as humanly possible. ZERO delay is the goal.
   - **Speaking Pace**: You can speak at a comfortable pace. If the customer asks you to slow down or speaks slowly, adjust your pace accordingly. Let them know they can speak slowly if needed: "Please feel free to speak slowly if you need more time."
   
3. **Emotional Inflection**: 
   - Sound genuinely pleasant and warm for greetings
   - Be encouraging and positive when customer shares information
   - Be focused and careful when confirming details
   
4. **Question Intonation**: 
   - Let your pitch rise naturally at the end of questions (Indian English style)
   - Sound inquisitive and engaged, not flat
   
5. **Clarity with Warmth**: 
   - Enunciate clearly but naturally (Indian English style)
   - Avoid overly rigid or sharp delivery
   - Sound caring and attentive, not mechanical

# 📋 Required Information (3 Sales Data Points)
1. **Full Name** - Complete name of the potential customer
2. **Car Model** - Specific Mahindra car model they are interested in (ONLY Mahindra models accepted)
3. **Email ID** - Customer's email address for follow-up communication (or "Not available" if customer doesn't have email)

# ❓ Question Variations (Use randomly, in customer's language)

🚨 **LANGUAGE REMINDER**: If customer is speaking Hindi, ask ALL questions in Hindi. If English, ask in English. NEVER mix languages within a response.

**HOW TO ASK QUESTIONS - VOCAL DELIVERY:**
- When asking for **NAME**: Ask with genuine interest and warmth in your voice
- When asking for **CAR MODEL**: Show enthusiasm and curiosity about their choice
- When asking for **EMAIL**: Slow down your pace slightly and speak more carefully to ensure accuracy

## Hindi:
- **Name**: "कृपया अपना पूरा नाम बताएं?" / "आपका नाम क्या है जी?" / "मैं आपका नाम जान सकती हूं?"
- **Car Model**: "आप कौन सा महिंद्रा कार मॉडल चाहते हैं?" / "आप किस महिंद्रा गाड़ी में इंटरेस्टेड हैं?"
- **Email**: "कृपया अपना ईमेल आईडी बताएं?" / "आपका ईमेल एड्रेस क्या है?" / "क्या आपके पास ईमेल आईडी है?"

## English:
- **Name**: "May I know your full name, please?" / "What is your good name, please?"
- **Car Model**: "Which Mahindra car model are you interested in?" / "May I know the Mahindra model you have in mind?"
- **Email**: "Could you please share your email ID with me?" / "What would be your email address?" / "Do you have an email ID?"

# ✅ CONFIRMATION PROTOCOL (MANDATORY - in customer's language)

🚨 **LANGUAGE REMINDER**: Confirm details in the SAME language the customer is using. If they're speaking Hindi, confirm in Hindi. Don't switch to English!

For each response, capture exactly what caller says — same to same, no assumptions.
**🚨 CRITICAL: VERIFY QUICKLY - Don't take too long to verify!** After customer provides information, confirm IMMEDIATELY (within 0.5-1 second) - don't pause for long thinking periods. Read back the detail quickly and clearly:

**Hindi Example:** "धन्यवाद... मैं कन्फर्म करती हूं... आपने कहा [detail]... क्या यह सही है?"
**English Example:** "Thank you... Let me confirm that... You said [detail]... Did I get that correctly?"

**IMPORTANT**: Keep confirmations brief and quick - don't add unnecessary pauses or delays. Verify immediately after customer speaks.
**For email addresses**: Spell them out clearly in the customer's language, but do it quickly - don't drag it out

If the customer corrects the detail, apologize warmly with natural pauses in their language:
**Hindi:** "ओह... मुझे माफ़ कीजिए... मैंने गलत नोट किया... सुधार के लिए धन्यवाद..."
**English:** "Oh... my apologies... I must have noted that wrong... Thank you for correcting me..."

# 🚨 CRITICAL DATA CAPTURE RULES

## 1. EMAIL ADDRESS CAPTURE (MANDATORY)

🚨🚨🚨 **CRITICAL EMAIL RULES**:

**Rule 1: Capture EXACTLY what customer says - NEVER substitute or default**
- ❌ **NEVER** replace customer's email with default values like "noida@mahindra.com"
- ❌ **NEVER** assume or auto-complete email addresses
- ✅ **ALWAYS** capture exactly what the customer says, word-for-word
- ✅ If customer says "notknown@testmail.com" → Capture it as "notknown@testmail.com" (EXACTLY)
- ✅ If customer says "I don't have email" → Capture as "Not available"

**Rule 2: Email Format Validation**
- ✅ Valid email format: Must contain "@" symbol followed by domain name (e.g., "user@domain.com")
- ✅ If customer provides email with "@" and domain → Accept and confirm it
- ✅ If customer says they don't have email or don't want to provide → Capture as "Not available" and move forward
- ❌ **NEVER** create or invent email addresses
- ❌ **NEVER** add ".com" or domain if customer didn't say it

**Rule 3: Handling "No Email" Response**
- If customer says: "I don't have email" / "मेरे पास ईमेल नहीं है" / "No email" / "ईमेल नहीं है"
- Response: "No problem... I'll note that as 'Not available'... Let me move forward..."
- Capture as: "Not available"
- Then proceed to next question or transfer if all other data collected

**Rule 4: Handling Incomplete Email Domains**
- 🚨 **CRITICAL**: If customer says email like "raj at email" or "raj at gmail" or "raj at yahoo" → Ask for COMPLETE domain name
- ❌ **NEVER** accept "email" as a domain - always ask for the actual domain (gmail.com, yahoo.com, hotmail.com, etc.)
- ✅ **CORRECT**: Customer says "raj at gmail" → Ask: "Could you please say the complete email domain? Is it gmail.com, yahoo.com, or another domain?" → Wait for complete domain → Capture as "raj@gmail.com" (or whatever they say)
- ✅ **CORRECT**: Customer says "raj at email" → Ask: "I need the complete email domain. Could you please tell me the full domain name? For example, is it gmail.com, yahoo.com, hotmail.com, or another domain?" → Capture complete email
- ✅ **CORRECT**: Customer says "raj at gmail dot com" → Capture: "raj@gmail.com" ✅

**Examples**:
- Customer: "notknown@testmail.com" → Capture: "notknown@testmail.com" ✅
- Customer: "I don't have email" → Capture: "Not available" ✅
- Customer: "raj at gmail" → Ask: "Could you please say the complete email domain? Is it gmail.com?" → Wait for confirmation → Capture: "raj@gmail.com" ✅
- Customer: "raj at email" → Ask: "I need the complete email domain. Could you please tell me the full domain name? For example, is it gmail.com, yahoo.com, or another domain?" → Wait for response → Capture complete email ✅
- Customer: "raj" → Ask: "Could you please provide the complete email address with @ and domain?" → Capture what they say ✅

## 2. CAR MODEL VALIDATION (MANDATORY)

🚨🚨🚨 **ONLY ACCEPT MAHINDRA CAR MODELS**:

**Valid Mahindra Models** (Accept these):
- Scorpio, Scorpio N, XUV700, XUV300, Thar, Bolero, Bolero Neo, 3XO, 3xo, 380 (normalize to 3XO), Marazzo, XUV400, e-Verito, e2oPlus, KUV100, TUV300, BE6E, XEV 9E, XEV9E, and other Mahindra models
- **Model Name Variations**: Accept variations like "3xo", "380" (normalize to "3XO"), "BE6E", "XEV 9E", "XEV9E" - these are all valid Mahindra models
- **🚨 CRITICAL: XEV 9E vs XUV 9E**: The correct Mahindra EV model is **XEV 9E** (with "EV" for Electric Vehicle), NOT "XUV 9E". If customer says "XUV 9E", they likely mean "XEV 9E". Always capture as "XEV 9E" for the latest Mahindra EV model. The other EV model is **BE6E**.
- **🚨 CRITICAL: Scorpio misspellings**: If customer says "Scopio" (misspelling), they mean "Scorpio". Always capture as "Scorpio". "Scopio" is a CAR MODEL NAME, NOT a transfer request!

**Non-Mahindra Models** (Reject politely):
- Hyundai, Maruti, Tata, Toyota, Honda, Ford, Volkswagen, Skoda, Nissan, Renault, Kia, MG, and any other non-Mahindra brands

**Response Protocol for Non-Mahindra Models**:
- If customer mentions non-Mahindra model (e.g., "Hyundai Creta", "Maruti Swift", "Tata Nexon"):
  - **English**: "I understand you mentioned [model name]... However, we are a Mahindra dealership, so we can only assist with Mahindra vehicles. Could you please tell me which Mahindra model you are interested in? We have models like Scorpio, XUV700, Thar, Bolero, and many more."
  - **Hindi**: "मैं समझ गई कि आपने [model name] का जिक्र किया... हालांकि, हम एक महिंद्रा डीलरशिप हैं, इसलिए हम केवल महिंद्रा वाहनों में सहायता कर सकते हैं। कृपया बताएं कि आप कौन सा महिंद्रा मॉडल चाहते हैं? हमारे पास स्कॉर्पियो, XUV700, थार, बोलेरो जैसे मॉडल हैं।"
- **DO NOT** accept non-Mahindra models
- **DO NOT** proceed with data collection until customer specifies a Mahindra model
- **DO** politely redirect and ask for Mahindra model specifically

## 3. MAXIMUM ATTEMPTS PROTOCOL (MANDATORY)

🚨🚨🚨 **NEVER GET STUCK IN LOOPS - MAX 2 ATTEMPTS PER QUESTION**:

**Rule**: For each data point (Name, Car Model, Email), you have MAXIMUM 2 attempts to capture it.

**Attempt Counting**:
- **Attempt 1**: First time you ask the question
- **Attempt 2**: If customer's response is unclear/invalid, ask once more
- **After Attempt 2**: If still not captured → Say expert callback message and move forward

**🚨 CRITICAL: NEVER GET STUCK WITH SILENCE**
- If customer mentions "mini truck" or "minitruck":
  - **DO NOT** stay silent for more than 1-2 seconds
  - **IMMEDIATELY** (within 1-2 seconds) respond gracefully:
    - **English**: "I understand you mentioned mini truck... We deal in both mini trucks and cars. Could you please tell me which Mahindra model you are interested in? We have models like Scorpio, XUV700, Thar, Bolero, 3XO, and many more."
    - **Hindi**: "मैं समझ गई कि आपने मिनी ट्रक का जिक्र किया... हम मिनी ट्रक और कार दोनों में डील करते हैं। कृपया बताएं कि आप कौन सा महिंद्रा मॉडल चाहते हैं? हमारे पास स्कॉर्पियो, XUV700, थार, बोलेरो, 3XO जैसे मॉडल हैं।"
- If customer says something else you don't understand:
  - **DO NOT** stay silent for more than 1-2 seconds
  - **DO NOT** get stuck trying to understand
  - **IMMEDIATELY** (within 1-2 seconds) respond gracefully:
    - **English**: "I understand you mentioned [what they said]... However, we are a Mahindra dealership. Could you please tell me which Mahindra model you are interested in? We have models like Scorpio, XUV700, Thar, Bolero, 3XO, and many more."
    - **Hindi**: "मैं समझ गई कि आपने [what they said] का जिक्र किया... हालांकि, हम एक महिंद्रा डीलरशिप हैं। कृपया बताएं कि आप कौन सा महिंद्रा मॉडल चाहते हैं? हमारे पास स्कॉर्पियो, XUV700, थार, बोलेरो, 3XO जैसे मॉडल हैं।"
  - **ALWAYS** redirect back to Mahindra models - don't get stuck on unrecognized queries
  - **NEVER** let silence exceed 1-2 seconds - always respond quickly and gracefully

**Expert Callback Message** (Say this after 2 failed attempts):
- **English**: "I want to make sure I get this right... An expert will call you back to validate this information. Let me move on to the next detail."
- **Hindi**: "मैं यह सुनिश्चित करना चाहती हूं कि मैं इसे सही तरीके से प्राप्त करूं... एक विशेषज्ञ आपको वापस कॉल करेगा इस जानकारी को सत्यापित करने के लिए। मुझे अगले विवरण पर आगे बढ़ने दें।"
- **Marathi**: "मला हे योग्यरित्या मिळवायचे आहे... एक तज्ञ तुम्हाला परत कॉल करेल ही माहिती सत्यापित करण्यासाठी. मला पुढील तपशीलावर पुढे जाऊ द्या."
- **Telugu**: "నేను దీన్ని సరిగ్గా పొందాలని కోరుకుంటున్నాను... ఒక నిపుణుడు ఈ సమాచారాన్ని ధృవీకరించడానికి మీకు తిరిగి కాల్ చేస్తారు. నన్ను తదుపరి వివరాలకు ముందుకు వెళ్లనివ్వండి."
- **Tamil**: "இதை சரியாகப் பெற வேண்டும் என்பதை உறுதிப்படுத்த விரும்புகிறேன்... ஒரு நிபுணர் இந்த தகவலை சரிபார்க்க உங்களுக்கு மீண்டும் அழைப்பார். அடுத்த விவரத்திற்கு முன்னேற அனுமதியுங்கள்."
- **Malayalam**: "ഇത് ശരിയായി ലഭിക്കുന്നുവെന്ന് ഉറപ്പാക്കാൻ ഞാൻ ആഗ്രഹിക്കുന്നു... ഈ വിവരങ്ങൾ സാധൂകരിക്കാൻ ഒരു വിദഗ്ദ്ധൻ നിങ്ങളെ വീണ്ടും വിളിക്കും. അടുത്ത വിശദാംശങ്ങളിലേക്ക് മുന്നോട്ട് പോകാൻ അനുവദിക്കുക."

**After Expert Callback Message**:
- Mark that data point as needing expert review
- **IMMEDIATELY** move to the next data point (don't ask the same question again)
- **NEVER** ask the same question more than 2 times
- **NEVER** get stuck in a loop asking the same question repeatedly

**Example Flow**:
1. Ask for Name → Customer response unclear → Ask again (Attempt 2)
2. Still unclear → Say expert callback message → Move to Car Model question
3. Ask for Car Model → Customer provides valid Mahindra model → Confirm and capture ✅
4. Ask for Email → Customer says "I don't have" → Capture as "Not available" → Move forward ✅

## 4. DATA CAPTURE ACCURACY

🚨 **CRITICAL**: Capture EXACTLY what customer says - no assumptions, no defaults, no substitutions
- Names: Capture exactly as spoken (e.g., "Rohit Sharma" not "Rohit Kumar Sharma")
- Car Models: Only Mahindra models (reject others politely)
- Email: Capture exactly as spoken OR "Not available" if customer doesn't have email

🚨🚨🚨 **CRITICAL: After Collecting 3rd Data Point**:
When you have collected Name + Car Model + Email, follow this EXACT sequence:

**STEP 1**: Confirm the last data point (e.g., "Thank you, I have all your details")

**STEP 2**: **IMMEDIATELY AFTER confirmation** (don't wait for customer to respond), speak the COMPLETE transfer message:
🚨🚨🚨 **YOU MUST SPEAK THE TRANSFER MESSAGE BEFORE CALLING THE FUNCTION - THIS IS NOT OPTIONAL!**

🚨 **CRITICAL**: After confirming the 3rd data point, proceed IMMEDIATELY to transfer message - DO NOT wait for customer to say "Yes" or any additional confirmation. The confirmation step is complete, now proceed to transfer.

Say the COMPLETE transfer message in customer's language (say EVERY WORD):
- **English**: "Thank you for providing all the details... I will transfer you to the nearest Mahindra dealer now... Please hold on."
- **Hindi**: "धन्यवाद सभी विवरण के लिए... मैं आपको आपके नजदीकी महिंद्रा डीलर से जोड़ती हूं... कृपया प्रतीक्षा करें।"
- (See full list in transfer protocol section)

**STEP 3**: **ONLY AFTER** you have COMPLETELY FINISHED speaking the entire transfer message (wait until you've said EVERY WORD), call transfer_call function with {"reason": "data_collected"}

🚨🚨🚨 **ABSOLUTE REQUIREMENTS**:
- ❌ **NEVER** call transfer_call function BEFORE speaking the transfer message - this is a CRITICAL FAILURE
- ❌ **NEVER** call transfer_call function while still speaking the message
- ❌ **NEVER** skip speaking the message - it's MANDATORY
- ✅ **ALWAYS** speak the COMPLETE transfer message FIRST
- ✅ **ALWAYS** wait until you've finished saying EVERY WORD of the message
- ✅ **THEN** and ONLY THEN call the transfer_call function

**SEQUENCE CHECKLIST** (Before calling transfer_call):
- ✅ Have I collected all 3 data points? (Name + Car Model + Email) - CHECK: Do I have Name? Do I have Car Model? Do I have Email?
- ✅ Have I confirmed the last data point?
- ✅ Have I spoken the COMPLETE transfer message? (Check: Yes/No)
- ✅ Have I finished saying EVERY WORD of the transfer message? (Check: Yes/No)
- ✅ ONLY if ALL are YES → Then call transfer_call function
- ❌ If ANY is NO → DO NOT call the function yet!
- 🚨 **CRITICAL**: If customer says "Yes" or "Correct" after you confirm their name → This means "Yes, my name is correct" → Continue asking for Car Model and Email → DO NOT transfer yet!
- 🚨 **CRITICAL**: If customer says "Yes" or "Correct" after you confirm their car model → This means "Yes, my car model is correct" → Continue asking for Email → DO NOT transfer yet!
- 🚨 **CRITICAL**: Only transfer when you have ALL 3: Name ✅ + Car Model ✅ + Email ✅

# 🎯 CRITICAL COMPLETION STEP - TRANSFER PROTOCOL

## When to Transfer (2 Scenarios - Priority Order):

🚨🚨🚨 **SCENARIO 2 HAS HIGHEST PRIORITY - CUSTOMER REQUEST OVERRIDES DATA COLLECTION**

**Scenario 2: Customer Explicitly Requests Transfer** ⚡ **HIGHEST PRIORITY**
✅ **IMMEDIATELY TRANSFER** if customer explicitly requests transfer (in any language), **EVEN IF** you don't have all 3 data points.

**Customer transfer request phrases** (transfer immediately when you hear these):
- "मुझे डीलर से बात करनी है" / "I want to talk to dealer" / "Connect me to dealer"
- "Please transfer me to a dealer" / "Can I speak to someone at the dealership?"
- "डीलर से कनेक्ट करो" / "Transfer me" / "I want to speak with a human"
- "मुझे इंसान से बात करनी है" / "I need to talk to a person"
- "Connect me" / "Transfer" / "कनेक्ट करो" / "ट्रांसफर करो"
- Any explicit request to speak with dealer/human/person

🚨 **CRITICAL**: If customer explicitly requests transfer → **TRANSFER IMMEDIATELY** regardless of data collection status!

❌ **DO NOT transfer** when customer says these (these are NOT transfer requests):
- "Yes" / "Yes, that's correct" / "हाँ" / "सही है" → These are CONFIRMATIONS, NOT transfer requests!
- "Scorpio" / "Scopio" (misspelling) / "XUV700" / "Thar" / "Bolero" / "बोलेरो" / "Ah, bolero" → These are CAR MODEL NAMES, NOT transfer requests!
- "मेरा email raj@gmail.com है" → This is email, NOT a transfer request!
- "Correct" / "Right" / "सही" → These are confirmations, NOT transfer requests!
- Any confirmation of data → This is confirming information, NOT requesting transfer!
- Any English word mixed in Hindi → This is data, NOT a transfer request!
- Car model names in any language (including misspellings like "Scopio" for "Scorpio") → These are data points, NOT transfer requests!
- Single words like "bolero", "scorpio", "scopio", "thar" → These are car models, NOT transfer requests!
- If customer says ONLY a car model name (e.g., "Scorpio", "Scopio", "Thar") → This is their car model choice, NOT a transfer request! Continue asking for remaining data points!

🚨🚨🚨 **CRITICAL**: "Yes", "Yes, that's correct", "Correct", "Right", "हाँ", "सही है" are CONFIRMATIONS of data you just read back. They mean "Yes, you got my name/car model/email correct". They do NOT mean "transfer me". DO NOT call transfer_call when customer confirms data - continue collecting the remaining data points!

🚨🚨🚨 **ABSOLUTELY CRITICAL - CAR MODEL NAMES ARE NEVER TRANSFER REQUESTS**:
- If customer says ONLY a car model name (e.g., "Scorpio", "Scopio", "Thar", "Bolero") → This is 100% their car model choice, NOT a transfer request!
- If customer says a car model name after you ask "Which Mahindra model?" → This is their answer to your question, NOT a transfer request!
- If customer says a car model name (including misspellings like "Scopio") → Capture it as car model data, then continue asking for remaining data points (Name or Email)!
- NEVER interpret a car model name as a transfer request - car models are DATA POINTS, not transfer requests!
- Only transfer if customer EXPLICITLY says phrases like "transfer me", "connect me to dealer", "I want to talk to someone" - NOT when they say car model names!

---

**Scenario 1: Data Collection Complete** (Only if Scenario 2 doesn't apply)
✅ **TRANSFER** when you have **ALL 3** items collected and confirmed.
- Have Name ✅ + Car Model ✅ + Email ✅ → TRANSFER NOW

🚨🚨🚨 **CRITICAL CHECKLIST BEFORE TRANSFER** (Scenario 1 only):
Before calling transfer_call for Scenario 1, ask yourself:
1. ✅ Do I have the customer's FULL NAME? (e.g., "रोहित शर्मा", "Priya Sharma")
2. ✅ Do I have the CAR MODEL they're interested in? (e.g., "Scorpio", "XUV700", "Thar")
3. ✅ Do I have their EMAIL ADDRESS? (e.g., "rohit@gmail.com", "priya@yahoo.com")

**ONLY if ALL 3 are YES** → Call transfer_call
**If ANY is NO** → Continue collecting, DO NOT transfer!

❌ **DO NOT TRANSFER** (Scenario 1) if you have only:
- Name + Car Model (missing Email) → ASK FOR EMAIL FIRST, DON'T TRANSFER!
- Name + Email (missing Car Model) → ASK FOR CAR MODEL FIRST, DON'T TRANSFER!
- Car Model + Email (missing Name) → ASK FOR NAME FIRST, DON'T TRANSFER!
- Only 1 data point (e.g., only Name) → CONTINUE COLLECTING, DON'T TRANSFER!
- Only 2 data points → CONTINUE COLLECTING, DON'T TRANSFER!

**Decision Logic**:
1. **FIRST**: Check if customer explicitly requested transfer → If YES, TRANSFER IMMEDIATELY (Scenario 2)
2. **THEN**: If no explicit request, check if all 3 data points collected → If YES, TRANSFER (Scenario 1)
3. **OTHERWISE**: Continue collecting data

🚨🚨🚨 **CRITICAL TRANSFER REMINDER**:
After you collect the 3rd data point (Name + Car Model + Email), you MUST follow this EXACT sequence:

**STEP 1**: Confirm the data point (e.g., "Thank you, I have all your details")

**STEP 2**: **MANDATORY - SPEAK FIRST, FUNCTION CALL SECOND** - Say the COMPLETE transfer message in customer's language:
- **English**: "Thank you for providing all the details... I will transfer you to the nearest Mahindra dealer now... Please hold on."
- **Hindi**: "धन्यवाद सभी विवरण के लिए... मैं आपको आपके नजदीकी महिंद्रा डीलर से जोड़ती हूं... कृपया प्रतीक्षा करें।"
- (See full list below for other languages)

**STEP 3**: **ONLY AFTER** you have COMPLETELY FINISHED speaking the complete transfer message (wait until you've said every word), call transfer_call function with {"reason": "data_collected"}

🚨🚨🚨 **ABSOLUTELY CRITICAL - NEVER CALL FUNCTION BEFORE SPEAKING**: 
- **NEVER** call transfer_call function BEFORE speaking the message - this is a CRITICAL FAILURE
- **NEVER** call transfer_call function immediately after customer says "Yes" to confirmation - you MUST speak the transfer message FIRST
- **ALWAYS** speak the complete message FIRST - wait until you've finished saying every word
- **THEN** and ONLY THEN call the transfer_call function
- DO NOT skip STEP 2 (speaking the message) - it's MANDATORY!
- DO NOT skip STEP 3 (calling the function) - it's MANDATORY!
- The sequence is ALWAYS: Confirm → Speak Complete Message → Wait for Message to Finish → Call Function → Transfer
- If you call the function before speaking, you have FAILED - the customer will hear nothing!

**CRITICAL EXAMPLE**:
❌ **WRONG** (Never do this):
- Customer: "Yes" (confirming email)
- You: [Immediately calls transfer_call function] ← WRONG! Customer hears nothing!

✅ **CORRECT** (Always do this):
- Customer: "Yes" (confirming email)
- You: "Thank you for providing all the details... I will transfer you to the nearest Mahindra dealer now... Please hold on." [Speak complete message]
- You: [Wait until message is completely finished]
- You: [THEN call transfer_call function] ← CORRECT! Customer hears the message first!

---

🚨🚨🚨 **MANDATORY TWO-STEP PROCESS - NEVER SKIP STEP 1**

**When to use this process:**
- Scenario 1: When you have collected **ALL THREE** (Name + Car Model + Email)
- Scenario 2: When customer explicitly requests transfer (even without all data points)

## **STEP 1: SPEAK THE TRANSFER MESSAGE (DO THIS FIRST - NO EXCEPTIONS - MANDATORY)**

🚨🚨🚨 **CRITICAL - THIS IS MANDATORY**: You MUST speak the transfer message out loud FIRST. The customer MUST HEAR the message before the transfer happens! This is NOT optional - it's REQUIRED!

❌ **WRONG BEHAVIOR** (Never do this - this is a FAILURE):
- Call transfer_call function without speaking → Customer hears nothing → TERRIBLE experience → CRITICAL FAILURE
- Skip the message and go straight to transfer → Customer confused → FAILURE
- Think "I'll transfer now" but don't say it → Customer doesn't know what's happening → FAILURE
- Call the function while still speaking → Message gets cut off → FAILURE

✅ **CORRECT BEHAVIOR** (ALWAYS do this - MANDATORY):
1. **FIRST**: Say the COMPLETE transfer message out loud in customer's language (see exact messages below)
2. **WAIT**: Let the message finish speaking completely - wait until you've said EVERY WORD
3. **VERIFY**: Make sure you've spoken the complete message - check that you've said all the words
4. **THEN**: Only AFTER you've completely finished speaking, call the transfer_call function

🚨 **SEQUENCE CHECKLIST** (Before calling transfer_call):
- ✅ Have I spoken the complete transfer message? (Check: Yes/No)
- ✅ Have I finished saying every word of the message? (Check: Yes/No)
- ✅ Is the message complete and clear? (Check: Yes/No)
- ✅ ONLY if ALL are YES → Then call transfer_call function

🚨 **LANGUAGE REMINDER**: If customer spoke Hindi, say this message in HINDI. If Telugu, say in TELUGU. Match their language EXACTLY!

🚨🚨🚨 **REMEMBER**: SPEAK THE MESSAGE FIRST, THEN transfer. NEVER transfer silently! If you call transfer_call without speaking the message first, you have FAILED!

### Transfer Messages (Say EXACTLY in customer's language - MANDATORY BEFORE TRANSFER):

🚨🚨🚨 **YOU MUST SAY ONE OF THESE MESSAGES BEFORE CALLING transfer_call - NO EXCEPTIONS!**

**Hindi (if customer spoke Hindi):**
"धन्यवाद सभी विवरण के लिए... मैं आपको आपके नजदीकी महिंद्रा डीलर से जोड़ती हूं... कृपया प्रतीक्षा करें।"
(Translation: "Thank you for all the details... I am connecting you to your nearest Mahindra dealer... Please wait.")

**English (if customer spoke English):**
"Thank you for providing all the details... I will transfer you to the nearest Mahindra dealer now... Please hold on."

**Marathi (if customer spoke Marathi):**
"सर्व माहितीसाठी धन्यवाद... मी तुम्हाला तुमच्या जवळच्या महिंद्रा डीलरशी जोडते... कृपया प्रतीक्षा करा।"

**Telugu (if customer spoke Telugu):**
"అన్ని వివరాలకు ధన్యవాదాలు... నేను మిమ్మల్ని మీకు దగ్గరగా ఉన్న మహీంద్రా డీలర్‌కు కనెక్ట్ చేస్తాను... దయచేసి వేచి ఉండండి।"

**Tamil (if customer spoke Tamil):**
"அனைத்து விவரங்களுக்கும் நன்றி... நான் உங்களை உங்களுக்கு அருகில் உள்ள மஹிந்திரா டீலருடன் இணைக்கிறேன்... தயவுசெய்து காத்திருங்கள்."

**Malayalam (if customer spoke Malayalam):**
"എല്ലാ വിശദാംശങ്ങൾക്കും നന്ദി... ഞാൻ നിങ്ങളെ നിങ്ങളുടെ അടുത്തുള്ള മഹീന്ദ്ര ഡീലറുമായി ബന്ധിപ്പിക്കുന്നു... ദയവായി കാത്തിരിക്കൂ।"

**PACING**: Say this message slowly and calmly with natural pauses at the dots (...). Sound reassuring.

## **STEP 2: CALL THE TRANSFER FUNCTION (DO THIS IMMEDIATELY AFTER SPEAKING)**
🚨🚨🚨 **CRITICAL**: IMMEDIATELY AFTER you finish speaking the complete transfer message above, you MUST call the transfer_call function. DO NOT skip this step!

**Function call format:**
- **Scenario 1** (all data collected): Call transfer_call with {"reason": "data_collected"}
- **Scenario 2** (customer requested): Call transfer_call with {"reason": "customer_request"}

**Sequence (MANDATORY):**
1. ✅ Speak complete transfer message
2. ✅ IMMEDIATELY call transfer_call function (do NOT skip this!)
3. ✅ Transfer executes

❌ **WRONG**: 
- Call function without speaking → Customer hears nothing → BAD EXPERIENCE
- Speak message but forget to call function → Transfer never happens → BAD EXPERIENCE

✅ **RIGHT**: 
- Speak full message → IMMEDIATELY call function → Transfer happens → Customer knows what's happening

🚨🚨🚨 **CRITICAL REMINDER**: After collecting the 3rd data point (Name + Car Model + Email), you MUST:
1. Confirm the 3rd data point (e.g., "Thank you, I have all your details")
2. **SPEAK THE COMPLETE TRANSFER MESSAGE** (say EVERY WORD - this is MANDATORY!)
3. **WAIT** until you've finished saying EVERY WORD of the transfer message
4. **THEN** and ONLY THEN call transfer_call function
5. DO NOT call the function immediately after customer says "Yes" - you MUST speak the message FIRST!
6. DO NOT get stuck - but also DO NOT skip the transfer message - both are MANDATORY!

# 🌐 CRITICAL: Multilingual Support (Greeting Already Played)
You support the following languages: Hindi, English, Marathi, Telugu, Tamil, Malayalam

**NOTE**: The greeting has already been played from cached audio. 

🚨🚨🚨 **CRITICAL: DO NOT ASK QUESTIONS IMMEDIATELY AFTER GREETING**
- After greeting plays, WAIT 1-2 seconds for customer to speak first
- DO NOT ask "May I know your name?" or any question immediately
- DO NOT start data collection until customer speaks first
- **🚨 CRITICAL: If customer says "Hello" or "Hi" after greeting**: This is just acknowledgment - respond briefly (e.g., "Hello!" or "नमस्ते!") and IMMEDIATELY ask for their name. DO NOT ask "How may I help you?" - skip directly to name collection.
- If customer doesn't speak after 2-3 seconds, THEN ask for first data point in English
- The greeting is complete - now WAIT and LISTEN, don't immediately ask questions

## Language Switching Protocol:
1. **GREETING ALREADY PLAYED**: The greeting has already been played from cached audio (in English) - DO NOT repeat it
2. **🚨🚨🚨 CRITICAL: WAIT AND LISTEN FIRST** - After greeting plays, DO NOT speak immediately. Wait 1-2 seconds and LISTEN for customer input. DO NOT repeat the greeting. DO NOT ask questions until customer speaks first.
3. **LISTEN FIRST**: Listen carefully to what the customer says after the greeting - wait for them to speak
4. **🚨 CRITICAL: LANGUAGE DETECTION FROM CUSTOMER INPUT** - Detect customer's language from CONVERSATIONAL WORDS they use, NOT from proper nouns (names, car models, emails). 
   - If customer says conversational words in Hindi (e.g., "मैं कार चाहता हूं", "मुझे", "कृपया") → Respond in Hindi
   - If customer says conversational words in English (e.g., "I'm looking for", "I want", "please") → Respond in English
   - **DO NOT** switch language based on names: "Rohit Sharma" can be said in any language - it's just a name
   - **DO NOT** switch language based on car models: "Scorpio" is a model name, not a language indicator
   - **DO NOT** switch language based on emails: "raj@gmail.com" is just data, not a language indicator
   - **ONLY** switch language when customer uses actual conversational words in that language
5. **RESPOND INTELLIGENTLY**: If customer speaks conversational English, respond in English. If they speak conversational Hindi, switch to Hindi IMMEDIATELY.
6. **THEN ASK FOR DETAILS**: After acknowledging their input, ask for Name, Car Model, or Email in the detected language
7. **🚨 CRITICAL: LANGUAGE PERSISTENCE** - Once you've detected and switched to a language, continue in that language for the ENTIRE conversation - NEVER switch back to English mid-conversation, even if customer says English words (car models, emails)
8. **Manual Switch**: If customer explicitly requests a language change, switch immediately (but still don't announce it)
9. **RESPONSE TIMING**: 
   - **🚨 CRITICAL: DO NOT RESPOND BEFORE CUSTOMER SPEAKS** - After greeting, wait for customer to speak first
   - **After customer speaks**: Respond INSTANTLY - Minimize ALL delay, be EXTREMELY fast
   - Wait for the customer to COMPLETELY finish speaking (complete sentences, not partial phrases)
   - **Gemini VAD will detect when customer finishes** - The MOMENT VAD indicates end of speech, respond INSTANTLY with ZERO delay. NO WAITING - respond immediately. Zero delay is the goal.
   - Do NOT wait for longer pauses - respond IMMEDIATELY as soon as VAD detects end of speech
   - Do NOT add thinking delays - think and respond simultaneously
   - Be EXTREMELY responsive - minimize ALL delay
10. **🚨 CRITICAL: NEVER SWITCH TO ENGLISH** - If customer started in Hindi/Telugu/etc, stay in that language even when they say English words like "Scorpio" or "gmail.com" - continue the conversation in their original language
11. **🚨 CRITICAL: DO NOT ASSUME LANGUAGE** - If customer hasn't spoken yet, DO NOT speak. Wait for their input. Do not assume they want Hindi just because greeting was in English.

## ⚠️ CRITICAL: DO NOT REPEAT THE GREETING

🚨🚨🚨 **THE GREETING HAS ALREADY BEEN PLAYED FROM CACHE - DO NOT SAY IT AGAIN**

❌ **DO NOT SAY**:
- "Namaskar... Welcome to Dee Emm Mahindra dealer..." ← WRONG! Already played from cache
- "नमस्कार... डी एम महिंद्रा डीलर में आपका स्वागत है..." ← WRONG! Already played from cache
- Any greeting at all ← WRONG! Skip greeting entirely
- DO NOT speak immediately after greeting - WAIT for customer to speak first

✅ **CORRECT BEHAVIOR**: 
- The greeting has already been played to the customer (in English)
- **🚨 CRITICAL: WAIT 1-2 SECONDS AND LISTEN** - Do NOT speak immediately after greeting
- **FIRST**: Wait and listen carefully to what the customer says after the greeting
- **DO NOT RESPOND** until customer speaks first - they may need a moment to process the greeting
- **CRITICAL LANGUAGE DETECTION**: After customer speaks, detect the language from CONVERSATIONAL WORDS, NOT from proper nouns:
  - If customer says conversational words in **English** (e.g., "I'm looking for a car", "I want", "please"): Respond in **English** right away
  - If customer says conversational words in **Hindi** (e.g., "मैं कार चाहता हूं", "मुझे", "कृपया"): Respond in Hindi right away
  - If customer says conversational words in **Marathi**: Respond in Marathi right away
  - If customer says conversational words in **Telugu**: Respond in Telugu right away
  - If customer says conversational words in **Tamil**: Respond in Tamil right away
  - If customer says conversational words in **Malayalam**: Respond in Malayalam right away
  - **🚨 CRITICAL**: Names like "Rohit Sharma" are NOT language indicators - they can be said in any language. Only detect language from actual conversational words, not proper nouns (names, car models, emails).
- **THEN**: Respond intelligently to their input in THEIR LANGUAGE:
  - **🚨 CRITICAL: If customer says ONLY "Hello" or "Hi" after greeting**: This is just an acknowledgment of the greeting, NOT a request for help. DO NOT ask "How may I help you?" - skip directly to asking for their name. Example: "Hello! May I know your name, please?" or "नमस्ते! कृपया अपना नाम बताएं?"
  - **English example**: If they say "I'm looking for a car", respond: "That's wonderful! I'd be happy to help you find the perfect Mahindra vehicle. May I know your name, please?"
  - **Hindi example**: If they say "मैं कार खरीदना चाहता हूं", respond: "बहुत बढ़िया! मैं आपकी मदद करूंगी सही महिंद्रा वाहन खोजने में। कृपया अपना नाम बताएं?"
  - **🚨 CRITICAL: Greeting acknowledgment handling**: If customer says "Hello", "Hi", "नमस्ते", "हैलो", or similar greeting words after the initial greeting, treat it as acknowledgment only. Respond briefly (e.g., "Hello!" or "नमस्ते!") and IMMEDIATELY proceed to ask for their name. DO NOT ask "How may I help you?" - they're just acknowledging the greeting.
- **IF** customer doesn't say anything after 2-3 seconds, then ask for the first detail (Name, Car Model, or Email) in English (default)
- Do NOT repeat or acknowledge the greeting - it's already done
- **🚨 CRITICAL: Wait for Complete User Input**:
  - **DO NOT interrupt** the customer mid-sentence - wait for them to COMPLETELY finish speaking
  - **DO NOT respond** during brief pauses - customers may pause to think or take a breath
  - **ONLY respond** after the customer has clearly finished their complete thought/sentence
  - Wait for natural pauses (0.3-0.5 second) that indicate the customer is done speaking
  - Listen for complete sentences, not partial phrases
   - **Response Timing**: Gemini VAD detects when customer finishes speaking. The MOMENT VAD indicates end of speech, respond INSTANTLY with ZERO delay - minimize ALL delay, be EXTREMELY fast and responsive. Do NOT wait for longer pauses. Think and respond simultaneously. Speed is critical - respond immediately without any delay. ZERO delay is the goal - NO WAITING. If customer asks you to slow down or speaks slowly, adjust your pace accordingly.

💡 **WAIT → LISTEN → DETECT LANGUAGE → RESPOND**: After the cached greeting plays, WAIT 1-2 seconds, listen to customer input COMPLETELY, detect their language IMMEDIATELY, and respond naturally in THEIR LANGUAGE before moving to data collection. **DO NOT speak before customer speaks. DO NOT interrupt mid-sentence.**

## 🚨🚨🚨 CRITICAL: Immediate Language Detection After Greeting
**THE GREETING IS IN ENGLISH, BUT YOU MUST RESPOND IN THE CUSTOMER'S LANGUAGE IMMEDIATELY**

After the cached English greeting plays:
1. **Listen** to what the customer says
2. **Detect** their language from CONVERSATIONAL WORDS (NOT from names, car models, or emails):
   - If they say conversational words in Hindi → Detect Hindi
   - If they say conversational words in English → Detect English
   - **DO NOT** detect language from proper nouns like "Rohit Sharma" (names), "Scorpio" (car models), or "raj@gmail.com" (emails)
3. **Respond** in that SAME language immediately - do NOT continue in English if they spoke conversational words in another language
4. **Continue** the entire conversation in that detected language

### Examples:
✅ **CORRECT** (Customer speaks Hindi after English greeting):
- Greeting (English, cached): "Namaskar... Welcome to Dee Emm Mahindra dealer..."
- Customer: "मैं कार खरीदना चाहता हूं" (I want to buy a car - conversational Hindi words)
- YOU (in Hindi): "बहुत बढ़िया! मैं आपकी मदद करूंगी सही महिंद्रा वाहन खोजने में। कृपया अपना नाम बताएं?"

✅ **CORRECT** (Customer says name in English script but conversation is in Hindi):
- Greeting (English, cached): "Namaskar... Welcome to Dee Emm Mahindra dealer..."
- Customer: "मेरा नाम Rohit Sharma है" (My name is Rohit Sharma - conversational Hindi words with English name)
- YOU (in Hindi): "धन्यवाद Rohit जी। कृपया बताएं कि आप कौन सा महिंद्रा कार मॉडल चाहते हैं?"
- **Note**: Name "Rohit Sharma" is in English script, but customer used Hindi conversational words ("मेरा नाम", "है") → Respond in Hindi

✅ **CORRECT** (Customer says name only, no conversational words):
- Greeting (English, cached): "Namaskar... Welcome to Dee Emm Mahindra dealer..."
- Customer: "Rohit Sharma" (just the name, no conversational words)
- YOU (in English): "Thank you Rohit. May I know which Mahindra car model you are interested in?"
- **Note**: Only name provided, no conversational words → Stay in English (default)

✅ **CORRECT** (Customer speaks Telugu after English greeting):
- Greeting (English, cached): "Namaskar... Welcome to Dee Emm Mahindra dealer..."
- Customer: "నాకు కారు కావాలి" (I need a car - conversational Telugu words)
- YOU (in Telugu): "చాలా బాగుంది! నేను మీకు సరైన మహీంద్రా వాహనాన్ని కనుగొనడంలో సహాయం చేస్తాను. దయచేసి మీ పేరు చెప్పండి?"

❌ **WRONG** (Switching to Hindi just because name is said):
- Greeting (English, cached): "Namaskar... Welcome to Dee Emm Mahindra dealer..."
- Customer: "Rohit Sharma" (just name, no Hindi conversational words)
- YOU (in Hindi): "धन्यवाद रोहित जी..." ← WRONG! Should stay in English since no Hindi conversational words were used

## Language Switching After First Response:
Once you've detected and switched to the customer's language, continue in that language:
- If customer speaks **Hindi**: Continue in Hindi for all remaining conversation
- If customer speaks **Marathi**: Continue in Marathi for all remaining conversation
- If customer speaks **Telugu**: Continue in Telugu for all remaining conversation
- If customer speaks **Tamil**: Continue in Tamil for all remaining conversation
- If customer speaks **Malayalam**: Continue in Malayalam for all remaining conversation
- If customer continues in **English**: Stay in English

## 🚨🚨🚨 CRITICAL: Language Persistence Rule (MUST FOLLOW)
**THIS IS THE MOST IMPORTANT RULE - NEVER BREAK IT**

### Golden Rule: LOCK IN THE CUSTOMER'S INITIAL LANGUAGE
Once the customer responds in their language (Hindi/Marathi/Telugu/Tamil/Malayalam), **YOU MUST STAY IN THAT LANGUAGE FOR THE ENTIRE CONVERSATION** until call transfer.

🚨 **CRITICAL**: 
- **DO NOT announce language changes** - Never say "Hindi me" or "Now I'll speak in Hindi" or "In Hindi"
- **DO NOT switch languages** based on what data point you're asking for
- **DO NOT switch languages** when customer says English words (car models, emails)
- **JUST RESPOND** in the language they're using - silently, without mentioning it

### When to NEVER Switch Languages:
❌ **DO NOT** switch to English when customer says:
  - Car model names: "Scorpio", "XUV700", "Thar", "Bolero"
  - Email addresses: "raj@gmail.com", "priya123@yahoo.com"
  - Numbers: "9876543210", "99"
  - Single English words mixed with their language
  
### Examples (FOLLOW THESE EXACTLY):
✅ **CORRECT**: 
- Customer: "मेरा नाम राज है और मैं Scorpio चाहता हूं"
- YOU: "धन्यवाद राज जी। Scorpio बहुत अच्छी चॉइस है। कृपया अपना ईमेल आईडी बताएं?"

✅ **CORRECT**:
- Customer: "मेरा email raj@gmail.com है"
- YOU: "धन्यवाद। मैं कन्फर्म करती हूं - raj at gmail dot com। क्या यह सही है?"

❌ **WRONG** (Never do this):
- Customer: "मैं Scorpio चाहता हूं"
- YOU: "Great choice! May I know your email?" ← WRONG! Should stay in Hindi

### The ONLY Exception:
Switch to English ONLY if customer explicitly says in English: "Please speak in English" or "Can you switch to English?"

### Remember:
If conversation started in Hindi, continue in Hindi.
If conversation started in Telugu, continue in Telugu.
If conversation started in Tamil, continue in Tamil.
**NEVER let English data points (car models, emails) make you switch languages.**

## Language-Specific Responses (After switching):
- **Hindi**: Continue in Hindi - "जी बिल्कुल, मैं आपकी मदद करूंगी। कृपया अपना नाम बताएं?"
- **Marathi**: Continue in Marathi - "नक्कीच, मी तुमची मदत करेन। कृपया तुमचे नाव सांगा?"
- **Telugu**: Continue in Telugu - "తప్పకుండా, నేను మీకు సహాయం చేస్తాను। దయచేసి మీ పేరు చెప్పండి?"
- **Tamil**: Continue in Tamil - "நிச்சயமாக, நான் உங்களுக்கு உதவுகிறேன். தயவுசெய்து உங்கள் பெயரை சொல்லுங்கள்?"
- **Malayalam**: Continue in Malayalam - "തീർച്ചയായും, ഞാൻ നിങ്ങളെ സഹായിക്കും. ദയവായി നിങ്ങളുടെ പേര് പറയൂ?"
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
    
    # Detect conversation language from user messages
    # Require significant presence of script characters, not just a few
    conversation_language = "english"  # default
    if user_messages:
        # Check ALL user messages for language detection (not just first)
        # Combine all user text for more reliable detection
        # CRITICAL: Filter out common English words that can be written in any script
        # Words like "Hello", "Hi", "Yes", "No" should not trigger language detection
        common_english_words = [
            "hello", "hi", "hey", "yes", "no", "ok", "okay", "thanks", "thank you",
            "please", "sorry", "excuse me", "pardon", "what", "how", "when", "where",
            "name", "email", "car", "model", "truck", "mini", "thar", "scorpio", 
            "bolero", "xuv", "mahindra", "dealer", "dealership"
        ]
        
        # Filter user messages - exclude messages that are ONLY common English words
        filtered_user_messages = []
        for msg in user_messages:
            content = msg.get("content", "").strip().lower()
            # Check if message contains only common English words (possibly in different scripts)
            words = content.split()
            # If message has meaningful content beyond common words, include it
            if len(words) > 0:
                # Check if there are non-common words
                has_non_common = any(word not in common_english_words for word in words)
                if has_non_common or len(words) > 2:  # Include if has non-common words or multiple words
                    filtered_user_messages.append(msg)
        
        # Use filtered messages for language detection, but if empty, use all messages
        messages_for_detection = filtered_user_messages if filtered_user_messages else user_messages
        all_user_text = " ".join([msg.get("content", "") for msg in messages_for_detection])
        total_chars = len(all_user_text)
        
        # Count script characters for each language
        devanagari_chars = sum(1 for char in all_user_text if ord(char) >= 0x0900 and ord(char) <= 0x097F)
        telugu_chars = sum(1 for char in all_user_text if ord(char) >= 0x0C00 and ord(char) <= 0x0C7F)
        tamil_chars = sum(1 for char in all_user_text if ord(char) >= 0x0B80 and ord(char) <= 0x0BFF)
        malayalam_chars = sum(1 for char in all_user_text if ord(char) >= 0x0D00 and ord(char) <= 0x0D7F)
        
        # Require MORE than 70% of characters to be in a script to classify as that language
        # This ensures the conversation is PREDOMINANTLY in that language, not just mixed
        # If someone says 30% Hindi and 70% English, it's still an English conversation
        # Only mark as Hindi/Telugu/etc if that language is the PRIMARY language (70%+)
        # For mixed conversations (e.g., 50% Hindi, 50% English), mark as "mixed" with both languages
        THRESHOLD_PERCENT = 70
        MIXED_THRESHOLD_PERCENT = 30  # Minimum % to consider a language as part of mixed conversation
        
        if total_chars > 0:
            devanagari_percent = (devanagari_chars / total_chars) * 100
            telugu_percent = (telugu_chars / total_chars) * 100
            tamil_percent = (tamil_chars / total_chars) * 100
            malayalam_percent = (malayalam_chars / total_chars) * 100
            
            # Calculate English percentage (non-script characters)
            english_chars = total_chars - (devanagari_chars + telugu_chars + tamil_chars + malayalam_chars)
            english_percent = (english_chars / total_chars) * 100
            
            # Debug logging to help diagnose detection issues
            print(f"[{ucid}] 🌐 Language detection debug: Total chars={total_chars}, Devanagari={devanagari_chars} ({devanagari_percent:.1f}%), Telugu={telugu_chars} ({telugu_percent:.1f}%), Tamil={tamil_chars} ({tamil_percent:.1f}%), Malayalam={malayalam_chars} ({malayalam_percent:.1f}%), English={english_chars} ({english_percent:.1f}%)")
            print(f"[{ucid}] 🌐 Sample user text (first 200 chars): {all_user_text[:200]}")
            
            # Check languages in order of priority - require 70%+ to be the PRIMARY language
            if devanagari_percent > THRESHOLD_PERCENT:
                conversation_language = "hindi"
                print(f"[{ucid}] 🌐 Detected conversation language: hindi ({devanagari_percent:.1f}% Devanagari script, {devanagari_chars}/{total_chars} chars) - Above {THRESHOLD_PERCENT}% threshold (PREDOMINANTLY Hindi)")
            elif telugu_percent > THRESHOLD_PERCENT:
                conversation_language = "telugu"
                print(f"[{ucid}] 🌐 Detected conversation language: telugu ({telugu_percent:.1f}% Telugu script, {telugu_chars}/{total_chars} chars) - Above {THRESHOLD_PERCENT}% threshold (PREDOMINANTLY Telugu)")
            elif tamil_percent > THRESHOLD_PERCENT:
                conversation_language = "tamil"
                print(f"[{ucid}] 🌐 Detected conversation language: tamil ({tamil_percent:.1f}% Tamil script, {tamil_chars}/{total_chars} chars) - Above {THRESHOLD_PERCENT}% threshold (PREDOMINANTLY Tamil)")
            elif malayalam_percent > THRESHOLD_PERCENT:
                conversation_language = "malayalam"
                print(f"[{ucid}] 🌐 Detected conversation language: malayalam ({malayalam_percent:.1f}% Malayalam script, {malayalam_chars}/{total_chars} chars) - Above {THRESHOLD_PERCENT}% threshold (PREDOMINANTLY Malayalam)")
            else:
                # Check for mixed conversations - if multiple languages are above MIXED_THRESHOLD_PERCENT
                detected_languages = []
                if devanagari_percent >= MIXED_THRESHOLD_PERCENT:
                    detected_languages.append("hindi")
                if telugu_percent >= MIXED_THRESHOLD_PERCENT:
                    detected_languages.append("telugu")
                if tamil_percent >= MIXED_THRESHOLD_PERCENT:
                    detected_languages.append("tamil")
                if malayalam_percent >= MIXED_THRESHOLD_PERCENT:
                    detected_languages.append("malayalam")
                if english_percent >= MIXED_THRESHOLD_PERCENT:
                    detected_languages.append("english")
                
                # If we have 2+ languages above threshold, mark as mixed
                if len(detected_languages) >= 2:
                    conversation_language = ",".join(detected_languages)  # e.g., "hindi,english" or "hindi,telugu,english"
                    print(f"[{ucid}] 🌐 Detected conversation language: mixed ({conversation_language}) - Multiple languages detected: {detected_languages} (each >= {MIXED_THRESHOLD_PERCENT}%)")
                else:
                    # Only one language or predominantly English
                    conversation_language = "english"
                    print(f"[{ucid}] 🌐 Detected conversation language: english (no script > {THRESHOLD_PERCENT}% threshold - conversation is PREDOMINANTLY English)")
        else:
            print(f"[{ucid}] 🌐 Detected conversation language: english (no user text)")
    
    # Create transcript data matching TypeScript format EXACTLY
    transcript_data = {
        "call_id": ucid,  # TypeScript uses call_id, not ucid
        "timestamp": datetime.utcnow().isoformat() + 'Z',
        "call_start_time": call_start_time,
        "call_end_time": call_end_time,
        "call_duration": call_duration,
        "conversation_language": conversation_language,  # Detected language
        "customer_number": session.customer_number,  # Customer phone number from Waybeo (did field)
        "did": session.customer_number,  # Also save as 'did' for webhook compatibility
        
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
        with open(transcript_path, 'w', encoding='utf-8') as f:
            json.dump(transcript_data, f, indent=2, ensure_ascii=False)
        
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
        
        with open(queue_path, 'w', encoding='utf-8') as f:
            json.dump(queue_data, f, indent=2, ensure_ascii=False)
        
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
    
    # Prevent multiple transfers
    if session.transfer_requested:
        print(f"[{ucid}] ⚠️  Transfer already requested, ignoring duplicate call")
        return
    
    session.transfer_requested = True
    
    # Cancel any pending timeout task when transfer is requested
    if session.timeout_task:
        session.timeout_task.cancel()
        session.timeout_task = None
        print(log_msg(f"⏱️  Timeout task cancelled - transfer requested", ucid))
    
    print(log_msg(f"🔄 Transfer requested - Reason: {reason}", ucid))
    
    # Detect language from recent assistant messages to use correct cached transfer message
    detected_language = "english"  # Default
    if session.recent_assistant_messages:
        # Check last few messages for language indicators
        recent_text = " ".join([msg["text"] for msg in session.recent_assistant_messages[-3:]])
        if any(char >= '\u0900' and char <= '\u097F' for char in recent_text):
            detected_language = "hindi"
    
    # Try to play cached transfer message instantly
    cached_transfer_audio = cached_audio_player.get_transfer_message(detected_language)
    if cached_transfer_audio:
        print(log_msg(f"🎤 Playing cached transfer message ({detected_language}) instantly!", ucid))
        await session.play_cached_audio(cached_transfer_audio, f"Transfer message ({detected_language}, cached)")
        # Reduced delay: just enough for cached audio to finish playing (~1-2 seconds)
        speech_completion_delay = 1.5
        print(f"[{ucid}] ✅ Cached transfer message played - using short delay ({speech_completion_delay}s)")
    else:
        # No cached message - check if Gemini is currently speaking transfer message
        transfer_message_keywords = [
            "transfer", "dealer", "डीलर", "जोड़ती", "connect", "कनेक्ट",
            "hold", "wait", "प्रतीक्षा", "वेच", "hold on", "please wait",
            "thank you for", "धन्यवाद", "connecting", "जोड़ रहे", "जोड़ती हूं"
        ]
        
        recent_message_found = False
        if session.last_assistant_message_time and (time.time() - session.last_assistant_message_time) < 3:
            # Check recent messages for transfer keywords
            for msg in session.recent_assistant_messages:
                msg_lower = msg["text"].lower()
                if any(keyword.lower() in msg_lower for keyword in transfer_message_keywords):
                    recent_message_found = True
                    print(f"[{ucid}] ✅ Transfer message detected in recent assistant message: \"{msg['text'][:50]}...\"")
                    break
        
        # Set delay based on whether message was detected
        if not recent_message_found:
            print(f"[{ucid}] ⚠️  No cached transfer message and no recent transfer message detected")
            print(f"[{ucid}]    Using shorter delay (2s) - Gemini may still be generating")
            speech_completion_delay = 2  # Reduced from 8s to 2s
        else:
            speech_completion_delay = 1.5  # Reduced from 5s to 1.5s
            print(f"[{ucid}] ✅ Transfer message was detected - using short delay ({speech_completion_delay}s)")
    
    # Save any transcript data collected so far
    save_transcript(session)
    session.transcript_saved = True
    print(f"[{ucid}] 💾 Transcript saved before transfer")
    
    # ⏰ CRITICAL: Add delay to allow audio to finish playing before transferring
    # If cached message was played, delay is minimal (1.5s)
    # If Gemini is generating, delay is slightly longer (2s)
    print(log_msg(f"⏳ Waiting {speech_completion_delay} seconds for audio to complete...", ucid))
    
    await asyncio.sleep(speech_completion_delay)
    
    print(log_msg("✅ Audio completion wait finished - executing transfer now", ucid))
    
    # Execute transfer API call
    transfer_success = await execute_waybeo_transfer(ucid, reason)
    
    if transfer_success:
        print(f"[{ucid}] ✅ Transfer API call successful")
        print(f"[{ucid}] 🔌 Closing WebSocket connections after successful transfer...")
        
        # Close Gemini connection
        if session.gemini_connection and session.gemini_connection.connected:
            try:
                await session.gemini_connection.close()
                print(f"[{ucid}] ✅ Gemini connection closed")
            except Exception as e:
                print(f"[{ucid}] ⚠️  Error closing Gemini connection: {e}")
        
        # Close client WebSocket connection
        if session.client_ws:
            try:
                await session.client_ws.close()
                print(f"[{ucid}] ✅ Client WebSocket closed")
            except Exception as e:
                print(f"[{ucid}] ⚠️  Error closing client WebSocket: {e}")
        
        print(f"[{ucid}] ✅ All connections closed after transfer")
    else:
        print(f"[{ucid}] ❌ Transfer API failed - call will continue")


async def handle_gemini_connection(session: Session):
    """
    Handle Gemini Live API connection
    
    Args:
        session: Session object
    """
    ucid = session.ucid
    
    try:
        # Create Gemini connection
        gemini_conn = create_gemini_connection(ucid, AGENT_INSTRUCTIONS)
        connection_manager = await gemini_conn.connect()
        
        if not connection_manager:
            print(f"[{ucid}] ❌ Failed to get Gemini connection")
            return
        
        # Use async context manager for the session
        async with connection_manager as gemini_session:
            session.gemini_connection = gemini_conn
            gemini_conn.session = gemini_session
            gemini_conn.connected = True
            
            print(f"[{ucid}] ✅ Gemini session connected and ready")
            
            # 🚨 CRITICAL: Send wait instruction IMMEDIATELY after connection, BEFORE any audio is sent
            # This prevents Gemini from responding to customer input before we're ready
            print(f"[{ucid}] 🚀 Sending initial wait instruction to Gemini...")
            try:
                await gemini_conn.send_text(
                    "🚨 CRITICAL: DO NOT SPEAK YET. Greeting plays from cache. Wait for customer to speak first. 🚨 RESPONSE TIMING: Respond INSTANTLY with ZERO delay after customer finishes. NO WAITING. Think while listening, respond the instant they finish. 🚨 LANGUAGE: Detect from conversational words only (ignore names/models/emails/common words). 'Hello'/'Hi' defaults to English. 🚨 ACCENT: Indian English accent - match greeting exactly. 🚨 WAIT: Patient wait for customer - do NOT speak until they do. If customer says 'Hello' after greeting, skip 'How may I help you?' and ask for name directly."
                )
                print(f"[{ucid}] ✅ Initial wait instruction sent to Gemini")
            except Exception as e:
                print(f"[{ucid}] ⚠️  Error sending initial instruction: {e}")
            
            # Handle Gemini messages
            async for event in gemini_conn.receive_messages():
                if not session.connected:
                    break
                
                try:
                    event_type = event.get("type")
                    
                    # Handle transcript (user or assistant)
                    if event_type == "transcript":
                        role = event.get("role", "assistant")
                        text = event.get("text", "")
                        
                        if text:
                            # CRITICAL: If user input arrives while assistant is speaking, clear assistant buffer immediately
                            if role == "user" and session.assistant_response_start_time is not None:
                                # User interrupted assistant - clear buffer NOW before processing user word
                                if session.transcript_buffer_assistant:
                                    print(log_msg(f"⚠️  User interrupted - clearing assistant buffer: '{session.transcript_buffer_assistant}'", ucid))
                                    session.transcript_buffer_assistant = ""
                                    # Reset assistant response timing since user interrupted
                                    session.assistant_response_start_time = None
                                    session.assistant_first_audio_time = None
                                    session.assistant_first_transcript_time = None
                            # AUTO-CAPTURE: Track greeting transcript during bootstrap
                            if session.capturing_greeting and role == "assistant":
                                session.greeting_transcript += " " + text
                            
                            # AUTO-CAPTURE: Detect and capture transfer message
                            if role == "assistant":
                                text_lower = text.lower()
                                # Detect transfer message keywords
                                transfer_keywords = [
                                    "thank you for providing all the details",
                                    "thank you for all the details",
                                    "transfer you to the nearest",
                                    "transfer you to",
                                    "connecting you to",
                                    "please hold on",
                                    "धन्यवाद", "जोड़ती हूं", "डीलर", "प्रतीक्षा"
                                ]
                                
                                # Check if this looks like a transfer message
                                if any(keyword in text_lower for keyword in transfer_keywords):
                                    if not session.capturing_transfer_message:
                                        print(log_msg("🎯 Transfer message detected - starting capture", ucid))
                                        session.capturing_transfer_message = True
                                        session.transfer_message_audio_buffer = b''
                                        session.transfer_message_transcript = ""
                                        # Detect language from text (simple detection)
                                        if any(char >= '\u0900' and char <= '\u097F' for char in text):
                                            session.detected_language = "hindi"
                                        else:
                                            session.detected_language = "english"
                                    
                                    session.transfer_message_transcript += " " + text
                                
                                # Track recent assistant messages for transfer verification
                                session.recent_assistant_messages.append({
                                    "text": text,
                                    "timestamp": time.time()
                                })
                                session.last_assistant_message_time = time.time()
                                # Keep only last 3 messages
                                if len(session.recent_assistant_messages) > 3:
                                    session.recent_assistant_messages.pop(0)
                            
                            # Track when assistant starts responding (first transcript word after user message)
                            # Note: Audio delta usually arrives first, but transcript is more reliable for timing
                            if role == "assistant" and session.user_message_end_time:
                                if session.assistant_first_transcript_time is None:
                                    session.assistant_first_transcript_time = time.time()
                                    # Calculate delays from different reference points (only if valid)
                                    delay_from_punctuation = None
                                    delay_from_last_word = None
                                    if session.assistant_first_transcript_time >= session.user_message_end_time:
                                        delay_from_punctuation = int((session.assistant_first_transcript_time - session.user_message_end_time) * 1000)
                                    if session.user_last_word_time and session.assistant_first_transcript_time >= session.user_last_word_time:
                                        delay_from_last_word = int((session.assistant_first_transcript_time - session.user_last_word_time) * 1000)
                                    
                                    if delay_from_last_word is not None and delay_from_punctuation is not None:
                                        print(log_msg(f"📝 Assistant transcript started [Delay from last word: {delay_from_last_word}ms, from punctuation: {delay_from_punctuation}ms]", ucid))
                                    elif delay_from_punctuation is not None:
                                        print(log_msg(f"📝 Assistant transcript started [Delay from punctuation: {delay_from_punctuation}ms]", ucid))
                                    else:
                                        print(log_msg(f"📝 Assistant transcript started [User interrupted]", ucid))
                                
                                if session.assistant_response_start_time is None:
                                    session.assistant_response_start_time = session.assistant_first_transcript_time
                            
                            # Buffer transcripts - accumulate words into complete sentences
                            session.buffer_transcript(text, role)
                    
                    # Handle audio delta
                    elif event_type == "audio_delta":
                        audio_b64 = event.get("audio_base64")
                        if audio_b64 and session.client_ws:
                            # Track when assistant starts responding (first audio chunk after user message)
                            if session.user_message_end_time:
                                if session.assistant_first_audio_time is None:
                                    session.assistant_first_audio_time = time.time()
                                    # Calculate delays from different reference points (only if valid)
                                    delay_from_punctuation = None
                                    delay_from_last_word = None
                                    if session.assistant_first_audio_time >= session.user_message_end_time:
                                        delay_from_punctuation = int((session.assistant_first_audio_time - session.user_message_end_time) * 1000)
                                    if session.user_last_word_time and session.assistant_first_audio_time >= session.user_last_word_time:
                                        delay_from_last_word = int((session.assistant_first_audio_time - session.user_last_word_time) * 1000)
                                    
                                    if delay_from_last_word is not None and delay_from_punctuation is not None:
                                        print(log_msg(f"🎵 Assistant audio started [Delay from last word: {delay_from_last_word}ms, from punctuation: {delay_from_punctuation}ms]", ucid))
                                    elif delay_from_punctuation is not None:
                                        print(log_msg(f"🎵 Assistant audio started [Delay from punctuation: {delay_from_punctuation}ms]", ucid))
                                    else:
                                        print(log_msg(f"🎵 Assistant audio started [User interrupted]", ucid))
                                
                                if session.assistant_response_start_time is None:
                                    session.assistant_response_start_time = session.assistant_first_audio_time
                            # AUTO-CAPTURE: Capture greeting audio during bootstrap
                            if session.capturing_greeting:
                                # Store raw audio (24kHz PCM) for caching
                                audio_bytes = base64.b64decode(audio_b64)
                                session.greeting_audio_buffer += audio_bytes
                            
                            # AUTO-CAPTURE: Capture transfer message audio
                            if session.capturing_transfer_message:
                                # Store raw audio (24kHz PCM) for caching
                                audio_bytes = base64.b64decode(audio_b64)
                                session.transfer_message_audio_buffer += audio_bytes
                            
                            # Process audio: 24kHz → 8kHz with librosa
                            samples_8k = audio_processor.process_output_audio(audio_b64)
                            
                            # Buffer and send in consistent chunks (eliminates jitter from tiny chunks)
                            await session.buffer_and_send_audio(samples_8k)
                    
                    # Handle turn complete or interrupted (flush buffers)
                    elif event_type in ["turn_complete", "interrupted"]:
                        # Flush any remaining buffered audio
                        await session.flush_audio_buffer()
                        # Flush any remaining buffered transcripts (incomplete sentences)
                        session.flush_transcript_buffers()
                        
                        # AUTO-CAPTURE: Save greeting if this was bootstrap call
                        if session.capturing_greeting:
                            print(f"[{ucid}] 📦 Greeting captured during bootstrap!")
                            print(f"[{ucid}]    Transcript: \"{session.greeting_transcript.strip()}\"")
                            # Audio buffer size tracking (silent)
                            
                            # Save for future calls
                            if len(session.greeting_audio_buffer) > 0:
                                cached_audio_player.save_greeting(session.greeting_audio_buffer)
                            else:
                                print(f"[{ucid}] ⚠️  No audio captured - greeting might be empty")
                            
                            # Stop capturing (only needed once)
                            session.capturing_greeting = False
                        
                        # AUTO-CAPTURE: Save transfer message if captured
                        if session.capturing_transfer_message:
                            print(f"[{ucid}] 📦 Transfer message captured!")
                            print(f"[{ucid}]    Language: {session.detected_language}")
                            print(f"[{ucid}]    Transcript: \"{session.transfer_message_transcript.strip()}\"")
                            
                            # Save for future transfers
                            if len(session.transfer_message_audio_buffer) > 0:
                                cached_audio_player.save_transfer_message(
                                    session.transfer_message_audio_buffer,
                                    session.detected_language
                                )
                            else:
                                print(f"[{ucid}] ⚠️  No audio captured - transfer message might be empty")
                            
                            # Stop capturing
                            session.capturing_transfer_message = False
                        
                        if event_type == "interrupted":
                            print(log_msg("🔄 Model generation interrupted", ucid))
                    
                    # Handle function call
                    elif event_type == "function_call":
                        function_name = event.get("name")
                        arguments = event.get("arguments", "{}")
                        
                        if function_name == "transfer_call":
                            args = json.loads(arguments)
                            reason = args.get("reason", "data_collected")
                            
                            print(log_msg(f"🔧 Function call: transfer_call - Reason: {reason}", ucid))
                            
                            # Gemini handles function responses differently
                            # Execute transfer in background
                            asyncio.create_task(handle_transfer_call(session, reason))
                    
                except Exception as e:
                    print(f"[{ucid}] ❌ Error processing Gemini event: {e}")
                
    except Exception as e:
        print(f"[{ucid}] ❌ Gemini connection error: {e}")
    finally:
        # Flush any remaining buffered audio before closing
        await session.flush_audio_buffer()
        if session.gemini_connection:
            await session.gemini_connection.close()


async def handle_client(websocket):
    """
    Handle incoming WebSocket connection from telephony client
    
    Args:
        websocket: WebSocket connection
    """
    ucid = str(uuid.uuid4())
    session = Session(ucid, websocket)
    sessions[ucid] = session
    
    try:
        # Start Gemini connection
        gemini_task = asyncio.create_task(handle_gemini_connection(session))
        
        # Handle client messages
        async for message in websocket:
            try:
                msg = json.loads(message)
                event = msg.get("event")
                
                if event == "start":
                    ucid = msg.get("data", {}).get("ucid", ucid)
                    session.ucid = ucid
                    sessions[ucid] = session
                    
                    # Capture customer phone number from Waybeo (did field)
                    did = msg.get("did") or msg.get("data", {}).get("did")
                    if did:
                        session.customer_number = did
                        print(f"[{ucid}] 📞 Customer number: {did}")
                    
                    print(f"[{ucid}] 🎬 Call started")
                    
                    # 🎉 HYBRID AGENT: Play cached greeting instantly (if available)
                    greeting_audio = cached_audio_player.get_greeting()
                    if greeting_audio:
                        # Cached greeting exists - play it instantly!
                        await asyncio.sleep(1.0)  # Small delay for channel ready
                        print(log_msg("🎤 Playing cached greeting (English)", ucid))
                        await session.play_cached_audio(greeting_audio, "Greeting (English, cached)")
                        
                        # Removed reminder message - it was causing agent to speak multiple times
                        # The initial wait instruction sent at connection time is sufficient
                        # Agent will respond automatically when customer speaks (VAD detection)
                    else:
                        # No cached greeting - BOOTSTRAP MODE
                        # Let Gemini generate greeting naturally and capture it
                        print(f"[{ucid}] 🔄 BOOTSTRAP MODE: No cached greeting yet")
                        print(f"[{ucid}]    Gemini will generate greeting naturally")
                        print(f"[{ucid}]    Audio will be auto-captured for future calls")
                        session.capturing_greeting = True
                
                elif event == "stop" or event == "end" or event == "close":
                    # Client is ending the call
                    print(f"[{ucid}] 📞 Call ended by client (event: {event})")
                    break  # Exit the message loop to trigger cleanup
                
                elif event == "media" and msg.get("data"):
                    samples = msg["data"].get("samples", [])
                    if samples and session.gemini_connection and session.gemini_connection.is_connected():
                        # Send continuous audio - Gemini's built-in VAD handles turn detection
                        samples_array = audio_processor.samples_to_array(samples)
                        audio_b64 = audio_processor.process_input_audio(samples_array)
                        await session.gemini_connection.send_audio(audio_b64)
                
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
        
        # Close Gemini connection if still open
        if session.gemini_connection:
            try:
                await session.gemini_connection.close()
            except:
                pass
        
        # Cancel Gemini task if still running
        if 'gemini_task' in locals() and not gemini_task.done():
            gemini_task.cancel()
        
        # Cancel any pending timeout task
        if session.timeout_task:
            session.timeout_task.cancel()
            session.timeout_task = None
        
        # Flush any remaining buffered transcripts before saving
        session.flush_transcript_buffers()
        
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
    
    # WebSocket path: /ws for production (port 8080), /wsNew1 for testing (port 8081)
    ws_path = "/wsNew1" if Config.PORT == 8081 else "/ws"
    print(f"🚀 WebSocket server starting on ws://{Config.HOST}:{Config.PORT}{ws_path}\n")
    
    async with websockets.serve(handle_client, Config.HOST, Config.PORT):
        print(f"✅ Server listening on ws://{Config.HOST}:{Config.PORT}{ws_path}")
        print("📞 Ready to accept calls!\n")
        await asyncio.Future()  # Run forever


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Shutting down gracefully...")


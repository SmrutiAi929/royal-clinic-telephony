"""
Gemini Live API Connection Handler
Handles WebSocket connection using google-genai SDK v1.46.0
"""
import asyncio
import json
import base64
import warnings
import logging
import websockets
from typing import Dict, Any, Optional
from google import genai
from google.genai import types

from config import Config

# Suppress SDK warnings about non-text parts in responses (expected for audio responses)
warnings.filterwarnings("ignore", message=".*non-text parts.*")
warnings.filterwarnings("ignore", message=".*non-data parts.*")
# Suppress google-genai SDK verbose warnings
logging.getLogger("google.genai").setLevel(logging.ERROR)


# Transfer tool definition in Gemini format  
def create_transfer_tool():
    """Create transfer tool with proper schema"""
    return types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="transfer_call",
                description="🚨🚨🚨 CRITICAL FUNCTION - Transfer call to Mahindra dealer. MANDATORY to call this function in two scenarios ONLY: (1) After collecting ALL 3 data points (Name + Car Model + Email) AND confirming the last one - use reason 'data_collected'. CRITICAL CHECKLIST: Do I have Name? Do I have Car Model? Do I have Email? ONLY if ALL 3 are YES, proceed. CRITICAL: You MUST FIRST speak the transfer message out loud (e.g., 'Thank you for providing all the details... I will transfer you to the nearest Mahindra dealer now... Please hold on.' in English, or equivalent in customer's language). ONLY AFTER you have finished speaking the complete transfer message, call this function. DO NOT call this function without speaking the message first - that is a FAILURE! (2) If customer explicitly requests transfer (e.g., 'I want to talk to dealer', 'transfer me', 'connect me') - use reason 'customer_request' and transfer immediately (but still speak the transfer message first). 🚨🚨🚨 CRITICAL: 'Yes', 'Yes that's correct', 'Correct', 'Right', 'हाँ', 'सही है' are CONFIRMATIONS of data, NOT transfer requests. DO NOT call this function when customer confirms data - continue collecting remaining data points! 🚨🚨🚨 CRITICAL: Car model names like 'Bolero', 'Scorpio', 'Scopio' (misspelling), 'Thar', 'XUV700', 'बोलेरो', 'Ah, bolero', 'Scopio' are CAR MODEL NAMES, NOT transfer requests! DO NOT call this function when customer mentions car models (including misspellings like 'Scopio' for 'Scorpio') - continue collecting remaining data points! If customer says ONLY a car model name (e.g., 'Scorpio', 'Scopio', 'Thar'), that is their car model choice, NOT a transfer request! This function MUST be called - not calling it means transfer will never happen!",
                parameters=types.Schema(
                    type="OBJECT",
                    properties={
                        "reason": types.Schema(
                            type="STRING",
                            description="Reason for transfer: 'data_collected' after getting all 3 details, 'customer_request' if customer asks for transfer",
                            enum=["data_collected", "customer_request", "issue_resolution"]
                        )
                    },
                    required=["reason"]
                )
            )
        ]
    )


class GeminiConnection:
    """
    Manages connection to Gemini Live API
    Compatible with google-genai SDK v1.46.0
    """
    
    def __init__(self, ucid: str, agent_instructions: str):
        """
        Initialize Gemini connection
        
        Args:
            ucid: Unique call ID
            agent_instructions: System instructions for the agent
        """
        self.ucid = ucid
        self.agent_instructions = agent_instructions
        self.client = None
        self.session = None
        self.connected = False
        
    async def connect(self):
        """
        Connect to Gemini Live API and return the context manager
        
        Returns:
            Context manager for the session
        """
        try:
            # Initialize Gemini client
            self.client = genai.Client(api_key=Config.GEMINI_API_KEY)
            
            # Create config dict - matching official Google API documentation
            # https://ai.google.dev/api/multimodal-live#audio-transcriptions
            config = {
                "system_instruction": self.agent_instructions,
                "response_modalities": ["AUDIO"],
                "tools": [create_transfer_tool()],
                # Enable transcription alongside audio (snake_case as per official docs)
                "output_audio_transcription": {},  # Transcribe assistant's spoken audio → server_content.output_transcription.text
                "input_audio_transcription": {},   # Transcribe user's spoken audio → server_content.input_transcription.text
            }
            
            # Return the connection context manager
            print(f"[{self.ucid}] 🤖 Connecting to Gemini Live API ({Config.GEMINI_MODEL})")
            return self.client.aio.live.connect(
                model=Config.GEMINI_MODEL,
                config=config
            )
            
        except Exception as e:
            print(f"[{self.ucid}] ❌ Gemini connection setup failed: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    async def send_audio(self, audio_base64: str):
        """
        Send audio data to Gemini using send_realtime_input
        
        Matches official Google cookbook example format.
        
        Args:
            audio_base64: Base64 encoded PCM16 audio at 16kHz
        """
        if not self.session or not self.connected:
            return
        
        try:
            # Decode base64 to bytes
            audio_bytes = base64.b64decode(audio_base64)
            
            # Audio sending (silent - no verbose logging)
            
            # Send using send_realtime_input - official API method
            # Format: {"data": bytes, "mime_type": "audio/pcm"}
            await self.session.send_realtime_input(
                audio={"data": audio_bytes, "mime_type": "audio/pcm"}
            )
            
        except websockets.exceptions.ConnectionClosed as e:
            # Connection closed - normal when call ends
            if e.code == 1000:
                print(f"[{self.ucid}] 🔌 Gemini connection closed normally while sending audio")
            elif e.code == 1011:
                # Internal error - often happens after call ends, suppress noisy logging
                pass  # Don't log - this is expected after call ends
            else:
                print(f"[{self.ucid}] 🔌 Gemini connection closed while sending audio - Code: {e.code}")
            self.connected = False
        except Exception as e:
            print(f"[{self.ucid}] ⚠️  Error sending audio to Gemini: {e}")
            import traceback
            traceback.print_exc()
    
    async def send_text(self, text: str):
        """
        Send text prompt to Gemini to trigger immediate response
        
        Args:
            text: Text prompt to send
        """
        if not self.session or not self.connected:
            return
        
        try:
            print(f"[{self.ucid}] 📤 Sending text prompt to trigger response: {text[:50]}...")
            await self.session.send_realtime_input(text=text)
        except Exception as e:
            print(f"[{self.ucid}] ⚠️  Error sending text to Gemini: {e}")
            import traceback
            traceback.print_exc()
    
    async def receive_messages(self):
        """
        Generator that yields messages from Gemini
        
        Based on official Google cookbook pattern - much simpler!
        Official pattern: session.receive() returns turns, each turn is async iterable
        
        Yields:
            dict: Parsed message events
        """
        if not self.session or not self.connected:
            return
        
        try:
            message_count = 0
            
            # Official pattern: iterate over turns
            while True:
                turn = self.session.receive()
                
                async for response in turn:
                    message_count += 1
                    
                    # Try multiple methods to extract transcription
                    
                    # Method 1: Check server_content for transcriptions
                    if hasattr(response, 'server_content') and response.server_content:
                        server_content = response.server_content
                        
                        # User speech transcription
                        if hasattr(server_content, 'input_transcription') and server_content.input_transcription:
                            trans = server_content.input_transcription
                            if hasattr(trans, 'text') and trans.text:
                                print(f"[{self.ucid}] 🎤 User: {trans.text}")
                                yield {
                                    "type": "transcript",
                                    "role": "user",
                                    "text": trans.text
                                }
                        
                        # Assistant speech transcription
                        if hasattr(server_content, 'output_transcription') and server_content.output_transcription:
                            trans = server_content.output_transcription
                            if hasattr(trans, 'text') and trans.text:
                                print(f"[{self.ucid}] 🤖 Assistant: {trans.text}")
                                yield {
                                    "type": "transcript",
                                    "role": "assistant",
                                    "text": trans.text
                                }
                    
                    # Method 2: Use response.text (if no audio data, this might be assistant's spoken text)
                    # Only use this if there IS audio data accompanying it (means it was spoken)
                    # Suppress SDK warnings about non-text parts - this is expected for audio responses
                    import warnings
                    import sys
                    import io
                    # Suppress warnings and stderr for SDK warnings
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        # Temporarily redirect stderr to suppress SDK warnings
                        old_stderr = sys.stderr
                        sys.stderr = io.StringIO()
                        try:
                            if hasattr(response, 'text') and response.text and hasattr(response, 'data') and response.data:
                                # This text accompanies audio, so it's a transcription of what's being spoken
                                print(f"[{self.ucid}] 🤖 Assistant: {response.text}")
                                yield {
                                    "type": "transcript",
                                    "role": "assistant",
                                    "text": response.text
                                }
                        finally:
                            sys.stderr = old_stderr
                    
                    # Handle audio data (silent - no logging unless first message)
                    if hasattr(response, 'data') and response.data:
                        audio_b64 = base64.b64encode(response.data).decode('utf-8')
                        yield {
                            "type": "audio_delta",
                            "audio_base64": audio_b64
                        }
                    
                    # Handle tool calls (function calls)
                    if hasattr(response, 'tool_call') and response.tool_call:
                        tool_call = response.tool_call
                        if hasattr(tool_call, 'function_calls'):
                            for fc in tool_call.function_calls:
                                print(f"[{self.ucid}] 🔧 Function call: {fc.name}")
                                yield {
                                    "type": "function_call",
                                    "name": fc.name,
                                    "arguments": json.dumps(dict(fc.args)) if fc.args else "{}"
                                }
                
                # Turn complete - could clear audio buffer here for interruptions
                # (like official example does)
                    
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
            # ConnectionClosedError from websockets is expected when connection closes
            if "ConnectionClosed" not in str(type(e).__name__):
                print(f"[{self.ucid}] ⚠️  Error receiving from Gemini: {e}")
                import traceback
                traceback.print_exc()
            else:
                # Connection closed - normal, just mark as disconnected
                print(f"[{self.ucid}] 🔌 Gemini connection closed")
            self.connected = False

    async def close(self):
        """Close the Gemini connection"""
        self.connected = False
        # Session will be closed automatically by context manager
        print(f"[{self.ucid}] 🔌 Gemini connection closed")
    
    def is_connected(self) -> bool:
        """Check if connection is active"""
        return self.connected


def create_gemini_connection(ucid: str, agent_instructions: str) -> GeminiConnection:
    """
    Factory function to create Gemini connection
    
    Args:
        ucid: Unique call ID
        agent_instructions: System instructions for the agent
        
    Returns:
        GeminiConnection instance
    """
    return GeminiConnection(ucid, agent_instructions)

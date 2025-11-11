"""
Gemini Live API Connection Handler
Handles WebSocket connection using google-genai SDK v1.46.0
"""
import asyncio
import json
import base64
from typing import Dict, Any, Optional
from google import genai
from google.genai import types

from config import Config


# Transfer tool definition in Gemini format  
def create_transfer_tool():
    """Create transfer tool with proper schema"""
    return types.Tool(
        function_declarations=[
            types.FunctionDeclaration(
                name="transfer_call",
                description="Transfer call to Mahindra dealer. Use ONLY when: (1) Have ALL 3 items (Name+Car+Email) with reason 'data_collected' OR (2) Customer explicitly asks for dealer with reason 'customer_request'. DO NOT use if missing any data point or if customer just said car model name.",
                parameters=types.Schema(
                    type="OBJECT",
                    properties={
                        "reason": types.Schema(
                            type="STRING",
                            description="Reason for transfer",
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
            
            # Debug: Log first few chunks being sent
            if not hasattr(self, '_send_count'):
                self._send_count = 0
            self._send_count += 1
            
            if self._send_count <= 3:
                print(f"[{self.ucid}] 📤 Sending audio chunk #{self._send_count}:")
                print(f"[{self.ucid}]    Bytes: {len(audio_bytes)}")
                print(f"[{self.ucid}]    Expected samples: {len(audio_bytes) // 2} (PCM16)")
            
            # Send using send_realtime_input - official API method
            # Format: {"data": bytes, "mime_type": "audio/pcm"}
            await self.session.send_realtime_input(
                audio={"data": audio_bytes, "mime_type": "audio/pcm"}
            )
            
        except Exception as e:
            # Don't log connection closed errors (expected when call ends)
            import websockets.exceptions
            if isinstance(e, websockets.exceptions.ConnectionClosed):
                print(f"[{self.ucid}] 🔌 Gemini connection closed while sending audio")
                self.connected = False
            else:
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
                    
                    # DEBUG: Show actual response structure for first few messages
                    if message_count <= 5:
                        print(f"[{self.ucid}] 🔍 Response #{message_count} structure:")
                        attrs = [attr for attr in dir(response) if not attr.startswith('_')]
                        print(f"[{self.ucid}]    Available attributes: {attrs}")
                        
                        # Check specific fields
                        has_data = hasattr(response, 'data') and response.data
                        has_text = hasattr(response, 'text') and response.text
                        has_thought = hasattr(response, 'thought') and response.thought
                        has_server_content = hasattr(response, 'server_content') and response.server_content
                        
                        print(f"[{self.ucid}]    data: {has_data}")
                        print(f"[{self.ucid}]    text: {has_text}")
                        print(f"[{self.ucid}]    thought: {has_thought}")
                        print(f"[{self.ucid}]    server_content: {has_server_content}")
                        
                        if has_text:
                            print(f"[{self.ucid}]    text content (first 100 chars): {str(response.text)[:100]}")
                        if has_thought:
                            print(f"[{self.ucid}]    thought content (first 100 chars): {str(response.thought)[:100]}")
                        
                        if has_server_content:
                            sc_attrs = [attr for attr in dir(response.server_content) if not attr.startswith('_')]
                            print(f"[{self.ucid}]    server_content attributes: {sc_attrs}")
                    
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
                    if hasattr(response, 'text') and response.text and hasattr(response, 'data') and response.data:
                        # This text accompanies audio, so it's a transcription of what's being spoken
                        print(f"[{self.ucid}] 🤖 Assistant: {response.text}")
                        yield {
                            "type": "transcript",
                            "role": "assistant",
                            "text": response.text
                        }
                    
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
                    
        except Exception as e:
            print(f"[{self.ucid}] ⚠️  Error receiving from Gemini: {e}")
            import traceback
            traceback.print_exc()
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

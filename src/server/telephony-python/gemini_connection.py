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
                description="Transfer the call to a Mahindra dealer. Use after collecting customer details OR if customer requests to speak with a human.",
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
            
            # Create proper LiveConnectConfig with built-in VAD
            # Based on working TypeScript implementation
            config = types.LiveConnectConfig(
                response_modalities=["AUDIO"],
                system_instruction=types.Content(
                    parts=[types.Part(text=self.agent_instructions)]
                ),
                tools=[create_transfer_tool()],
                # Enable Gemini's built-in VAD (automatic turn detection)
                realtime_input_config=types.RealtimeInputConfig(
                    automatic_activity_detection=types.AutomaticActivityDetection(
                        disabled=False,  # Enable VAD
                        end_of_speech_sensitivity=types.EndSensitivity.END_SENSITIVITY_LOW,
                        silence_duration_ms=200,  # 200ms silence = end of turn
                    )
                ),
                # Enable transcription for debugging
                output_audio_transcription=types.OutputAudioTranscription(),
                input_audio_transcription=types.InputAudioTranscription(),
            )
            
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
        Send audio data to Gemini using realtime input
        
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
                print(f"[{self.ucid}]    MIME: audio/pcm;rate=16000")
            
            # Create Blob with proper MIME type for PCM16 at 16kHz
            # According to Live API docs: audio field expects Blob with mime_type
            audio_blob = types.Blob(
                mime_type="audio/pcm;rate=16000",
                data=audio_bytes
            )
            
            # Send audio as realtime input
            await self.session.send(input=audio_blob, end_of_turn=False)
            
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
    
    async def receive_messages(self):
        """
        Generator that yields messages from Gemini
        Parses responses from the Live API session
        
        Yields:
            dict: Parsed message events
        """
        if not self.session or not self.connected:
            return
        
        try:
            message_count = 0
            # Iterate over responses from the session
            async for response in self.session.receive():
                # Debug: Print response structure for first 3 messages
                message_count += 1
                if message_count <= 3:
                    print(f"[{self.ucid}] 📥 Message #{message_count} type: {type(response).__name__}")
                    print(f"[{self.ucid}] 📥 Available attrs: {[attr for attr in dir(response) if not attr.startswith('_')]}")
                
                # Handle setup complete
                if hasattr(response, 'setup_complete') and response.setup_complete:
                    print(f"[{self.ucid}] ✅ Setup complete")
                    continue
                
                # Handle tool call (function call)
                if hasattr(response, 'tool_call') and response.tool_call:
                    tool_call = response.tool_call
                    for fc in tool_call.function_calls:
                        yield {
                            "type": "function_call",
                            "name": fc.name,
                            "arguments": json.dumps(dict(fc.args)) if fc.args else "{}"
                        }
                    continue
                
                # Handle server content (main response structure)
                if hasattr(response, 'server_content') and response.server_content:
                    server_content = response.server_content
                    
                    # Check for interrupted flag
                    if hasattr(server_content, 'interrupted') and server_content.interrupted:
                        print(f"[{self.ucid}] 🔄 Model generation interrupted")
                    
                    # Handle model turn (assistant messages)
                    if hasattr(server_content, 'model_turn') and server_content.model_turn:
                        model_turn = server_content.model_turn
                        
                        # Extract parts from model turn
                        if hasattr(model_turn, 'parts') and model_turn.parts:
                            for part in model_turn.parts:
                                # Text transcript
                                if hasattr(part, 'text') and part.text:
                                    yield {
                                        "type": "transcript",
                                        "role": "assistant",
                                        "text": part.text
                                    }
                                
                                # Inline audio data
                                if hasattr(part, 'inline_data') and part.inline_data:
                                    inline_data = part.inline_data
                                    if hasattr(inline_data, 'data') and inline_data.data:
                                        # Debug: Check MIME type and data size
                                        if message_count <= 5:
                                            mime = getattr(inline_data, 'mime_type', 'unknown')
                                            data_len = len(inline_data.data)
                                            print(f"[{self.ucid}] 🎵 Audio chunk #{message_count}:")
                                            print(f"[{self.ucid}]    MIME: {mime}")
                                            print(f"[{self.ucid}]    Bytes: {data_len}")
                                            print(f"[{self.ucid}]    Samples: {data_len // 2} (if PCM16)")
                                            if data_len >= 2:
                                                # Show first sample as sanity check
                                                import struct
                                                first_sample = struct.unpack('<h', inline_data.data[:2])[0]
                                                print(f"[{self.ucid}]    First sample: {first_sample}")
                                        
                                        audio_b64 = base64.b64encode(inline_data.data).decode('utf-8')
                                        yield {
                                            "type": "audio_delta",
                                            "audio_base64": audio_b64
                                        }
                                
                                # Function calls (in parts)
                                if hasattr(part, 'function_call') and part.function_call:
                                    func_call = part.function_call
                                    yield {
                                        "type": "function_call",
                                        "name": func_call.name,
                                        "arguments": json.dumps(dict(func_call.args)) if func_call.args else "{}"
                                    }
                    
                    # Handle input transcription (user speech transcribed by Gemini)
                    if hasattr(server_content, 'input_transcription') and server_content.input_transcription:
                        transcription = server_content.input_transcription
                        if hasattr(transcription, 'text') and transcription.text:
                            yield {
                                "type": "transcript",
                                "role": "user",
                                "text": transcription.text
                            }
                    
                    # Handle output transcription (assistant speech transcribed by Gemini)
                    if hasattr(server_content, 'output_transcription') and server_content.output_transcription:
                        transcription = server_content.output_transcription
                        if hasattr(transcription, 'text') and transcription.text:
                            yield {
                                "type": "transcript",
                                "role": "assistant",
                                "text": transcription.text
                            }
                    
                    # Handle turn complete
                    if hasattr(server_content, 'turn_complete') and server_content.turn_complete:
                        yield {
                            "type": "turn_complete"
                        }
                
                # Handle direct audio data (alternative response format)
                if hasattr(response, 'data') and response.data:
                    # Debug: Check if there's mime_type info
                    if message_count <= 5:
                        print(f"[{self.ucid}] 🎵 Direct audio data received (format unknown, assuming 24kHz)")
                    
                    audio_b64 = base64.b64encode(response.data).decode('utf-8')
                    yield {
                        "type": "audio_delta",
                        "audio_base64": audio_b64
                    }
                
                # Handle text response (alternative format)
                if hasattr(response, 'text') and response.text:
                    yield {
                        "type": "transcript",
                        "role": "assistant",
                        "text": response.text
                    }
                
                # Handle tool call message (alternative format)
                if hasattr(response, 'tool_call_message') and response.tool_call_message:
                    for tc in response.tool_call_message.tool_calls:
                        if hasattr(tc, 'function_call'):
                            fc = tc.function_call
                            yield {
                                "type": "function_call",
                                "name": fc.name,
                                "arguments": json.dumps(dict(fc.args)) if fc.args else "{}"
                            }
                    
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

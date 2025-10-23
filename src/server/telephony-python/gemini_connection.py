"""
Gemini Live API Connection Handler
Handles WebSocket connection, message formatting, and function calling for Gemini Live API
"""
import asyncio
import json
import base64
from typing import Dict, Any, Optional
from google import genai
from google.genai import types

from config import Config


# Transfer tool definition in Gemini format
TRANSFER_TOOL = types.FunctionDeclaration(
    name="transfer_call",
    description="Transfer the call to a Mahindra dealer. Use after collecting customer details OR if customer requests to speak with a human.",
    parameters={
        "type": "OBJECT",
        "properties": {
            "reason": {
                "type": "STRING",
                "description": "Reason for transfer",
                "enum": ["data_collected", "customer_request", "issue_resolution"]
            }
        },
        "required": ["reason"]
    }
)


class GeminiConnection:
    """
    Manages connection to Gemini Live API
    Provides same interface as OpenAI version for easy integration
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
        
    async def connect(self) -> bool:
        """
        Connect to Gemini Live API
        
        Returns:
            True if connected successfully
        """
        try:
            # Initialize Gemini client
            self.client = genai.Client(api_key=Config.GEMINI_API_KEY)
            
            # Session configuration
            config = {
                "response_modalities": ["AUDIO"],
                "system_instruction": self.agent_instructions,
                "tools": [TRANSFER_TOOL],
            }
            
            # Connect to Live API
            self.session = await self.client.aio.live.connect(
                model=Config.GEMINI_MODEL,
                config=config
            )
            
            self.connected = True
            print(f"[{self.ucid}] 🤖 Connected to Gemini Live API ({Config.GEMINI_MODEL})")
            return True
            
        except Exception as e:
            print(f"[{self.ucid}] ❌ Gemini connection failed: {e}")
            return False
    
    async def send_audio(self, audio_base64: str):
        """
        Send audio data to Gemini
        
        Args:
            audio_base64: Base64 encoded PCM16 audio at 16kHz
        """
        if not self.session or not self.connected:
            return
        
        try:
            await self.session.send_realtime_input(
                audio=types.Blob(
                    data=base64.b64decode(audio_base64),
                    mime_type="audio/pcm;rate=16000"
                )
            )
        except Exception as e:
            print(f"[{self.ucid}] ⚠️  Error sending audio to Gemini: {e}")
    
    async def receive_messages(self):
        """
        Generator that yields messages from Gemini
        
        Yields:
            dict: Parsed message events
        """
        if not self.session or not self.connected:
            return
        
        try:
            async for response in self.session.receive():
                # Audio data response
                if response.data is not None:
                    audio_b64 = base64.b64encode(response.data).decode('utf-8')
                    yield {
                        "type": "audio_delta",
                        "audio_base64": audio_b64
                    }
                
                # Server content (including transcripts and function calls)
                if response.server_content:
                    server_content = response.server_content
                    
                    # Handle turn complete
                    if server_content.turn_complete:
                        yield {
                            "type": "turn_complete"
                        }
                    
                    # Handle model turn (includes transcript and function calls)
                    if server_content.model_turn:
                        model_turn = server_content.model_turn
                        
                        # Extract transcript from text parts
                        for part in model_turn.parts:
                            if hasattr(part, 'text') and part.text:
                                yield {
                                    "type": "transcript",
                                    "role": "assistant",
                                    "text": part.text
                                }
                            
                            # Extract function calls
                            if hasattr(part, 'function_call') and part.function_call:
                                func_call = part.function_call
                                yield {
                                    "type": "function_call",
                                    "name": func_call.name,
                                    "arguments": json.dumps(func_call.args) if func_call.args else "{}"
                                }
                
                # Handle user turn (transcription of user speech)
                if response.server_content and response.server_content.grounding_metadata:
                    # Note: Gemini's transcription is embedded in server_content
                    # We'll need to extract it from the appropriate field
                    pass
                
                # Handle setup complete
                if hasattr(response, 'setup_complete') and response.setup_complete:
                    yield {
                        "type": "setup_complete"
                    }
                    
        except Exception as e:
            print(f"[{self.ucid}] ⚠️  Error receiving from Gemini: {e}")
            self.connected = False
    
    async def send_function_result(self, call_id: str, result: str):
        """
        Send function call result back to Gemini
        
        Args:
            call_id: Function call ID
            result: Result of the function call (JSON string)
        """
        # Note: Gemini Live API handles function results differently
        # For now, we'll just log it as the transfer happens externally
        print(f"[{self.ucid}] ✅ Function result logged: {result}")
    
    async def close(self):
        """Close the Gemini connection"""
        if self.session:
            try:
                self.session.close()
                print(f"[{self.ucid}] 🔌 Gemini connection closed")
            except Exception as e:
                print(f"[{self.ucid}] ⚠️  Error closing Gemini connection: {e}")
        
        self.connected = False
    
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


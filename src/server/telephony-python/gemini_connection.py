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
TRANSFER_TOOL = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="transfer_call",
            description="Transfer the call to a Mahindra dealer. Use after collecting customer details OR if customer requests to speak with a human.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "reason": types.Schema(
                        type=types.Type.STRING,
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
        
    async def connect(self):
        """
        Connect to Gemini Live API and return the context manager
        
        Returns:
            Context manager for the session
        """
        try:
            # Initialize Gemini client
            self.client = genai.Client(api_key=Config.GEMINI_API_KEY)
            
            # Session configuration
            config = types.LiveConnectConfig(
                response_modalities=["AUDIO"],
                system_instruction=self.agent_instructions,
                tools=[TRANSFER_TOOL],
            )
            
            # Return the connection context manager (don't await it)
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
        Send audio data to Gemini
        
        Args:
            audio_base64: Base64 encoded PCM16 audio at 16kHz
        """
        if not self.session or not self.connected:
            return
        
        try:
            # Decode base64 to bytes
            audio_bytes = base64.b64decode(audio_base64)
            
            # Send to Gemini using the correct method
            await self.session.send(
                input=audio_bytes,
                end_of_turn=False  # Continuous audio streaming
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
            # Iterate over responses from the session
            async for response in self.session.receive():
                
                # Handle server content (text, function calls, etc.)
                if hasattr(response, 'server_content') and response.server_content:
                    server_content = response.server_content
                    
                    # Handle model turn (assistant messages)
                    if hasattr(server_content, 'model_turn') and server_content.model_turn:
                        model_turn = server_content.model_turn
                        
                        # Extract text transcript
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
                                    "arguments": json.dumps(dict(func_call.args)) if func_call.args else "{}"
                                }
                    
                    # Handle turn complete
                    if hasattr(server_content, 'turn_complete') and server_content.turn_complete:
                        yield {
                            "type": "turn_complete"
                        }
                
                # Handle audio data
                if hasattr(response, 'data') and response.data:
                    audio_b64 = base64.b64encode(response.data).decode('utf-8')
                    yield {
                        "type": "audio_delta",
                        "audio_base64": audio_b64
                    }
                
                # Handle tool call response (if we sent one)
                if hasattr(response, 'tool_call') and response.tool_call:
                    print(f"[{self.ucid}] 📞 Tool call response received")
                    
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

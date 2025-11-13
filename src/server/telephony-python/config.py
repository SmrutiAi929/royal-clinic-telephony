"""
Configuration management for Python Telephony Service
Reads environment variables and provides defaults
"""
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class Config:
    """Configuration class for telephony service"""
    
    # Server Configuration
    HOST = os.getenv('HOST', '0.0.0.0')
    PORT = int(os.getenv('PYTHON_PORT', 8080))  # Default to production port 8080
    
    # Voice API Configuration
    # Using Gemini Live API for v4.4.0
    GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')
    GEMINI_MODEL = os.getenv('GEMINI_MODEL', 'gemini-2.5-flash-preview-native-audio-09-2025')
    
    # Legacy OpenAI Configuration (for reference/rollback)
    OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
    VOICEAGENT_MODEL = os.getenv('VOICEAGENT_MODEL', 'gpt-realtime')
    
    # Waybeo Configuration
    WAYBEO_AUTH_TOKEN = os.getenv('WAYBEO_AUTH_TOKEN')
    WAYBEO_WEBHOOK_URL = os.getenv('WAYBEO_WEBHOOK_URL', 'https://pbx-uat.waybeo.com/bot-call')
    
    # Audio Configuration
    SAMPLE_RATE_TELEPHONY = 8000   # 8kHz from telephony vendors
    SAMPLE_RATE_GEMINI_IN = 16000  # 16kHz for Gemini Live API input
    SAMPLE_RATE_GEMINI_OUT = 24000 # 24kHz for Gemini Live API output (confirmed via MIME type)
    
    # VAD Configuration (matching TypeScript version)
    VAD_THRESHOLD = float(os.getenv('VAD_THRESHOLD', 0.5))
    VAD_PREFIX_PADDING_MS = int(os.getenv('VAD_PREFIX_PADDING_MS', 300))
    VAD_SILENCE_DURATION_MS = int(os.getenv('VAD_SILENCE_DURATION_MS', 300))  # Reduced from 600ms to 300ms for faster response
    
    # Paths (matching TypeScript directory structure)
    DATA_DIR = 'data/calls'  # Base directory for backward compatibility
    TRANSCRIPTS_DIR = 'data/transcripts'  # Transcript files for queue processor
    PROCESSING_DIR = 'data/processing'    # Queue files for queue processor
    RESULTS_DIR = 'data/results'          # Processing results
    
    # Feature Flags
    ENABLE_CALL_TRANSFER = os.getenv('ENABLE_CALL_TRANSFER', 'true').lower() == 'true'
    
    @classmethod
    def validate(cls):
        """Validate required configuration"""
        if not cls.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY environment variable is required")
        
        if cls.ENABLE_CALL_TRANSFER and not cls.WAYBEO_AUTH_TOKEN:
            print("⚠️  Warning: WAYBEO_AUTH_TOKEN not set - call transfer will be disabled")
            cls.ENABLE_CALL_TRANSFER = False
    
    @classmethod
    def print_config(cls):
        """Print configuration (for debugging)"""
        print("=" * 60)
        print("🐍 Python Telephony Service Configuration - v4.4.2")
        print("=" * 60)
        # WebSocket path: /ws for production (port 8080), /wsNew1 for testing (port 8081)
        ws_path = "/wsNew1" if cls.PORT == 8081 else "/ws"
        print(f"🌐 Server: ws://{cls.HOST}:{cls.PORT}{ws_path}")
        print(f"🤖 Voice API: Gemini Live API")
        print(f"📦 Model: {cls.GEMINI_MODEL}")
        print(f"🎵 Audio: {cls.SAMPLE_RATE_TELEPHONY}Hz → {cls.SAMPLE_RATE_GEMINI_IN}Hz (input, 2x upsample)")
        print(f"🎵        {cls.SAMPLE_RATE_GEMINI_OUT}Hz → {cls.SAMPLE_RATE_TELEPHONY}Hz (output, 3x downsample)")
        print(f"🔇 VAD: Built-in Gemini VAD")
        print(f"📞 Call Transfer: {'✅ Enabled' if cls.ENABLE_CALL_TRANSFER else '❌ Disabled'}")
        print(f"📁 Transcripts: {cls.TRANSCRIPTS_DIR}")
        print(f"📁 Queue: {cls.PROCESSING_DIR}")
        print("=" * 60)


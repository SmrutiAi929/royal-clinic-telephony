#!/usr/bin/env python3
"""
Generate cached greeting audio for hybrid voice agent.

This script generates a single English greeting audio file that will be
played instantly when a call connects, eliminating the 1-2 second delay
of waiting for Gemini to generate audio.

Usage:
    python3 scripts/generate_greeting.py

Output:
    data/cached_audio/greeting_english.pcm (24kHz, 16-bit mono PCM)
"""

import asyncio
import os
import sys
from pathlib import Path
import base64

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from google import genai
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

# NOTE: Preview model (gemini-2.5-flash-native-audio-preview-09-2025) 
# doesn't support generateContent API, only Live API.
# Use stable model for greeting generation instead.
GEMINI_MODEL = 'gemini-1.5-flash-8b'  # Stable model with audio generation support

# Output directory
OUTPUT_DIR = project_root / "data" / "cached_audio"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Greeting text (English only, always the same)
GREETING_TEXT = "Hello! Welcome to Dee Emm Mahindra dealer. How may I help you today?"


async def generate_greeting():
    """Generate greeting audio using Gemini"""
    
    print("=" * 70)
    print("🎤 Greeting Audio Generator for Hybrid Agent")
    print("=" * 70)
    print()
    
    # Check API key
    if not GEMINI_API_KEY:
        print("❌ ERROR: GEMINI_API_KEY not set")
        print("   Set in .env file or environment")
        return None
    
    print(f"✅ API Key: {GEMINI_API_KEY[:10]}...{GEMINI_API_KEY[-4:]}")
    print(f"✅ Model: {GEMINI_MODEL}")
    print(f"✅ Output: {OUTPUT_DIR / 'greeting_english.pcm'}")
    print()
    
    # Vocal instructions for natural Indian English
    system_instruction = """You are a warm, professional voice for a Mahindra car dealership.

CRITICAL VOCAL REQUIREMENTS:
- Natural Indian English accent
- Warm, welcoming tone (like greeting a guest)
- Clear enunciation
- Moderate, friendly pace
- Professional but approachable

Speak ONLY this exact greeting:
"Hello! Welcome to Dee Emm Mahindra dealer. How may I help you today?"

DELIVERY NOTES:
- Smile in your voice
- Emphasize "Welcome" warmly
- "Dee Emm" = two separate words, clearly pronounced
- "Mahindra" = Indian pronunciation (muh-HIN-drah)
- End with upward inflection on "today?" (friendly question)

Do NOT add any extra words, just speak this greeting naturally."""

    print(f"📝 Generating greeting:")
    print(f'   "{GREETING_TEXT}"')
    print()
    print("🔊 Vocal style: Warm Indian English, professional tone")
    print()
    
    try:
        # Initialize client
        client = genai.Client(api_key=GEMINI_API_KEY)
        
        print("🔌 Connecting to Gemini...")
        
        # Generate audio
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=GREETING_TEXT,
            config={
                'system_instruction': system_instruction,
                'response_modalities': ['AUDIO'],
            }
        )
        
        print("✅ Audio generated")
        print()
        
        # Extract audio data
        audio_data = b''
        
        for part in response.candidates[0].content.parts:
            if hasattr(part, 'inline_data') and part.inline_data:
                # Audio is in inline_data.data (base64 encoded)
                if hasattr(part.inline_data, 'data'):
                    audio_b64 = part.inline_data.data
                    audio_bytes = base64.b64decode(audio_b64)
                    audio_data += audio_bytes
        
        if not audio_data:
            print("❌ No audio data in response")
            return None
        
        # Verify audio
        print("🔍 Verifying audio quality...")
        
        # Basic size check
        size_kb = len(audio_data) / 1024
        duration_estimate = len(audio_data) / 48000  # 24kHz * 2 bytes = 48000 bytes/sec
        
        print(f"   📊 Size: {len(audio_data)} bytes ({size_kb:.1f} KB)")
        print(f"   ⏱️  Duration: ~{duration_estimate:.1f} seconds")
        
        if len(audio_data) < 10000:  # Less than ~0.2 seconds
            print(f"   ⚠️  WARNING: Audio seems too short")
        elif len(audio_data) > 200000:  # More than ~4 seconds
            print(f"   ⚠️  WARNING: Audio seems too long")
        else:
            print(f"   ✅ Size looks good")
        
        # Check for silence (basic check on first/last bytes)
        import struct
        first_samples = struct.unpack('<10h', audio_data[:20])
        last_samples = struct.unpack('<10h', audio_data[-20:])
        
        if max(abs(s) for s in first_samples + last_samples) < 100:
            print(f"   ⚠️  WARNING: Audio appears very quiet or silent")
        else:
            print(f"   ✅ Audio has content")
        
        print()
        
        # Save file
        output_file = OUTPUT_DIR / "greeting_english.pcm"
        
        print(f"💾 Saving audio to: {output_file}")
        with open(output_file, 'wb') as f:
            f.write(audio_data)
        
        print(f"✅ Saved successfully")
        print()
        
        # Show hex preview (first 64 bytes)
        print("📋 Hex preview (first 64 bytes):")
        preview = audio_data[:64]
        for i in range(0, len(preview), 16):
            hex_str = ' '.join(f'{b:02x}' for b in preview[i:i+16])
            print(f"   {i:04x}  {hex_str}")
        print()
        
        # Instructions for testing
        print("=" * 70)
        print("✅ GREETING AUDIO GENERATED SUCCESSFULLY!")
        print("=" * 70)
        print()
        print("📋 NEXT STEPS:")
        print()
        print("1. TEST AUDIO LOCALLY (if you have ffplay):")
        print(f"   ffplay -f s16le -ar 24000 -ac 1 {output_file}")
        print()
        print("2. OR CONVERT TO WAV FOR EASIER TESTING:")
        print(f"   ffmpeg -f s16le -ar 24000 -ac 1 -i {output_file} greeting_test.wav")
        print("   # Then play: aplay greeting_test.wav")
        print()
        print("3. DEPLOY TO GCP VM:")
        print("   scp data/cached_audio/greeting_english.pcm \\")
        print("       vm:/opt/voiceagent/data/cached_audio/")
        print()
        print("4. VERIFY IT SOUNDS LIKE:")
        print(f'   "{GREETING_TEXT}"')
        print()
        print("   Should NOT sound like:")
        print('   - "is this" (corrupted)')
        print('   - Silent or garbled')
        print('   - Wrong language')
        print()
        
        return audio_data
        
    except Exception as e:
        print(f"❌ Error generating audio: {e}")
        import traceback
        traceback.print_exc()
        return None


if __name__ == "__main__":
    result = asyncio.run(generate_greeting())
    
    if result:
        print("🎉 SUCCESS - Greeting audio ready for hybrid agent!")
        sys.exit(0)
    else:
        print("❌ FAILED - Could not generate greeting audio")
        sys.exit(1)


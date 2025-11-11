#!/usr/bin/env python3
"""
Manual Greeting Generator
Generates and saves the cached greeting file for hybrid agent

Usage:
    python3 scripts/generate_greeting.py

Output:
    data/cached_audio/greeting_english.pcm (24kHz, 16-bit mono PCM)
"""
import asyncio
import sys
import os
import time
from pathlib import Path
import numpy as np
import base64

# Add parent directory to path to import modules
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import config (handle hyphenated module name)
import importlib.util
config_path = Path(__file__).parent.parent / "src" / "server" / "telephony-python" / "config.py"
spec = importlib.util.spec_from_file_location("config", config_path)
config_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(config_module)
Config = config_module.Config
from google import genai
from google.genai import types

# Greeting text (must match agent instructions)
GREETING_TEXT = "Namaskar... Welcome to Dee Emm Mahindra dealer... How may I help you today?"

async def generate_greeting():
    """
    Generate greeting audio using Gemini API and save to cache
    """
    print("🎤 Generating greeting audio...")
    print(f"📝 Greeting text: {GREETING_TEXT}")
    print()
    
    # Validate config
    Config.validate()
    
    # Print config info
    print(f"📋 Configuration:")
    print(f"   Model: {Config.GEMINI_MODEL}")
    print(f"   API Key: {Config.GEMINI_API_KEY[:20]}..." if Config.GEMINI_API_KEY else "   API Key: Not set")
    print()
    
    # Ensure output directory exists
    output_dir = Path("data/cached_audio")
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "greeting_english.pcm"
    
    try:
        # Initialize Gemini client
        client = genai.Client(api_key=Config.GEMINI_API_KEY)
        
        # Create config for audio-only response
        config = {
            "system_instruction": f"You are a friendly Mahindra car dealership assistant. Say this greeting exactly: '{GREETING_TEXT}'",
            "response_modalities": ["AUDIO"],
            "output_audio_transcription": {},
        }
        
        print(f"🤖 Connecting to Gemini Live API...")
        print(f"   Model: {Config.GEMINI_MODEL}")
        print(f"   Using: client.aio.live.connect() (Live API)")
        print()
        
        # Connect to Gemini
        async with client.aio.live.connect(
            model=Config.GEMINI_MODEL,
            config=config
        ) as session:
            print("✅ Connected to Gemini")
            
            # Send text prompt to generate greeting
            # Live API uses send_realtime_input for both text and audio
            print("📤 Sending greeting request...")
            await session.send_realtime_input(
                text="Say the greeting now."
            )
            
            # Collect audio chunks
            audio_chunks = []
            transcript = ""
            audio_received = False
            last_audio_time = time.time()
            timeout = 10  # 10 second timeout
            
            print("🎧 Receiving audio...")
            
            # Use session.receive() pattern (returns a turn that is async iterable)
            turn = session.receive()
            async for response in turn:
                current_time = time.time()
                
                # Collect audio from response.data (raw PCM bytes)
                if hasattr(response, 'data') and response.data:
                    audio_bytes = response.data
                    audio_chunks.append(audio_bytes)
                    audio_received = True
                    last_audio_time = current_time
                    print(f"   📦 Received audio chunk: {len(audio_bytes)} bytes")
                
                # Collect transcript from server_content
                if hasattr(response, 'server_content') and response.server_content:
                    content = response.server_content
                    
                    # Collect transcript
                    if hasattr(content, 'output_transcription') and content.output_transcription:
                        if hasattr(content.output_transcription, 'text'):
                            transcript_text = content.output_transcription.text
                            if transcript_text:
                                transcript = transcript_text
                                print(f"   📝 Transcript: {transcript}")
                
                # Also check response.text (might be transcription)
                if hasattr(response, 'text') and response.text:
                    transcript = response.text
                    print(f"   📝 Transcript (from text): {transcript}")
                
                # Check timeout - if no audio for 2 seconds, consider complete
                if audio_received and (current_time - last_audio_time) > 2.0:
                    print("   ⏱️  No more audio chunks (2s timeout)")
                    break
            
            # Wait a bit more for any final chunks
            if audio_received:
                await asyncio.sleep(0.5)
            
            if not audio_chunks:
                print("❌ No audio received from Gemini")
                return False
            
            # Combine all audio chunks
            print(f"\n📊 Processing {len(audio_chunks)} audio chunks...")
            combined_audio = b''.join(audio_chunks)
            
            # Convert audio bytes to numpy array
            # Gemini outputs 24kHz, 16-bit mono PCM
            audio_array = np.frombuffer(combined_audio, dtype=np.int16)
            
            # Validate audio size (should be 48KB-240KB for 1-5 seconds)
            audio_size_kb = len(combined_audio) / 1024
            duration_sec = len(audio_array) / 24000  # 24kHz sample rate
            
            print(f"✅ Audio received:")
            print(f"   Size: {len(combined_audio)} bytes ({audio_size_kb:.1f} KB)")
            print(f"   Duration: {duration_sec:.2f} seconds")
            print(f"   Sample rate: 24kHz")
            print(f"   Format: 16-bit mono PCM")
            
            # Validate size (48KB-240KB expected)
            if audio_size_kb < 48:
                print(f"⚠️  Warning: Audio size ({audio_size_kb:.1f} KB) is below minimum (48 KB)")
                print("   This might be too short. Consider regenerating.")
            elif audio_size_kb > 240:
                print(f"⚠️  Warning: Audio size ({audio_size_kb:.1f} KB) exceeds expected maximum (240 KB)")
                print("   This might be too long. Consider regenerating.")
            
            # Save as PCM file (24kHz, 16-bit mono)
            with open(output_path, 'wb') as f:
                f.write(combined_audio)
            
            print(f"\n✅ Greeting saved successfully!")
            print(f"   File: {output_path}")
            print(f"   Size: {audio_size_kb:.1f} KB")
            print(f"   Duration: {duration_sec:.2f} seconds")
            print(f"   Transcript: {transcript}")
            print()
            print("🎯 Next steps:")
            print("   1. Restart hybrid agent: pkill -f 'PYTHON_PORT=8081' && <restart command>")
            print("   2. Make a test call - greeting should play instantly!")
            
            return True
            
    except Exception as e:
        print(f"❌ Error generating greeting: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("🎤 Manual Greeting Generator")
    print("=" * 60)
    print()
    
    success = asyncio.run(generate_greeting())
    
    if success:
        print("✅ Greeting generation completed successfully!")
        sys.exit(0)
    else:
        print("❌ Greeting generation failed!")
        sys.exit(1)

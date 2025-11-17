#!/usr/bin/env python3
"""
Manual Transfer Message Generator
Generates and saves cached transfer message files for hybrid agent

Usage:
    python3 scripts/generate_transfer_message.py [language]
    
    Examples:
    python3 scripts/generate_transfer_message.py english
    python3 scripts/generate_transfer_message.py hindi
    python3 scripts/generate_transfer_message.py all  # Generate all languages

Output:
    data/cached_audio/transfer_{language}.pcm (24kHz, 16-bit mono PCM)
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

# Transfer message texts (must match agent instructions)
TRANSFER_MESSAGES = {
    "english": "Thank you for providing all the details... I will transfer you to the nearest Mahindra dealer now... Please hold on.",
    "hindi": "धन्यवाद सभी विवरण के लिए... मैं आपको आपके नजदीकी महिंद्रा डीलर से जोड़ती हूं... कृपया प्रतीक्षा करें।",
    "marathi": "सर्व माहितीसाठी धन्यवाद... मी तुम्हाला तुमच्या जवळच्या महिंद्रा डीलरशी जोडते... कृपया प्रतीक्षा करा।",
    "telugu": "అన్ని వివరాలకు ధన్యవాదాలు... నేను మిమ్మల్ని మీకు దగ్గరగా ఉన్న మహీంద్రా డీలర్‌కు కనెక్ట్ చేస్తాను... దయచేసి వేచి ఉండండి।",
    "tamil": "அனைத்து விவரங்களுக்கும் நன்றி... நான் உங்களை உங்களுக்கு அருகில் உள்ள மஹிந்திரா டீலருடன் இணைக்கிறேன்... தயவுசெய்து காத்திருங்கள்.",
    "malayalam": "എല്ലാ വിശദാംശങ്ങൾക്കും നന്ദി... ഞാൻ നിങ്ങളെ നിങ്ങളുടെ അടുത്തുള്ള മഹീന്ദ്ര ഡീലറുമായി ബന്ധിപ്പിക്കുന്നു... ദയവായി കാത്തിരിക്കൂ।"
}

async def generate_transfer_message(language: str):
    """
    Generate transfer message audio using Gemini API and save to cache
    
    Args:
        language: Language code (english, hindi, etc.)
    """
    if language not in TRANSFER_MESSAGES:
        print(f"❌ Unknown language: {language}")
        print(f"   Supported languages: {', '.join(TRANSFER_MESSAGES.keys())}")
        return False
    
    transfer_text = TRANSFER_MESSAGES[language]
    
    print(f"🎤 Generating transfer message audio ({language})...")
    print(f"📝 Transfer message text: {transfer_text}")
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
    output_path = output_dir / f"transfer_{language}.pcm"
    
    try:
        # Initialize Gemini client
        client = genai.Client(api_key=Config.GEMINI_API_KEY)
        
        # Create config for audio-only response
        # Use Indian English accent instructions to match greeting
        system_instruction = f"""You are a friendly Mahindra car dealership assistant speaking with a clear Indian English accent.
Say this transfer message exactly with natural pauses at the dots (...): '{transfer_text}'
Speak slowly and calmly with natural pauses. Sound reassuring and professional."""
        
        config = {
            "system_instruction": system_instruction,
            "response_modalities": ["AUDIO"],
            "output_audio_transcription": {},
        }
        
        print(f"🤖 Connecting to Gemini Live API...")
        print(f"   Model: {Config.GEMINI_MODEL}")
        print()
        
        # Connect to Gemini
        async with client.aio.live.connect(
            model=Config.GEMINI_MODEL,
            config=config
        ) as session:
            print("✅ Connected to Gemini")
            
            # Send text prompt to generate transfer message
            print("📤 Sending transfer message request...")
            await session.send_realtime_input(
                text="Say the transfer message now."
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
            
            # Validate audio size (should be reasonable for transfer message)
            audio_size_kb = len(combined_audio) / 1024
            duration_sec = len(audio_array) / 24000  # 24kHz sample rate
            
            print(f"✅ Audio received:")
            print(f"   Size: {len(combined_audio)} bytes ({audio_size_kb:.1f} KB)")
            print(f"   Duration: {duration_sec:.2f} seconds")
            print(f"   Sample rate: 24kHz")
            print(f"   Format: 16-bit mono PCM")
            
            # Validate size (reasonable range for transfer message: 20KB-150KB)
            if audio_size_kb < 20:
                print(f"⚠️  Warning: Audio size ({audio_size_kb:.1f} KB) is below minimum (20 KB)")
                print("   This might be too short. Consider regenerating.")
            elif audio_size_kb > 150:
                print(f"⚠️  Warning: Audio size ({audio_size_kb:.1f} KB) exceeds expected maximum (150 KB)")
                print("   This might be too long. Consider regenerating.")
            
            # Save as PCM file (24kHz, 16-bit mono)
            with open(output_path, 'wb') as f:
                f.write(combined_audio)
            
            print(f"\n✅ Transfer message saved successfully!")
            print(f"   File: {output_path}")
            print(f"   Size: {audio_size_kb:.1f} KB")
            print(f"   Duration: {duration_sec:.2f} seconds")
            print(f"   Transcript: {transcript}")
            print()
            
            return True
            
    except Exception as e:
        print(f"❌ Error generating transfer message: {e}")
        import traceback
        traceback.print_exc()
        return False


async def generate_all_languages():
    """Generate transfer messages for all supported languages"""
    print("🌍 Generating transfer messages for all languages...")
    print()
    
    results = {}
    for language in TRANSFER_MESSAGES.keys():
        print(f"\n{'=' * 60}")
        print(f"Generating: {language.upper()}")
        print('=' * 60)
        success = await generate_transfer_message(language)
        results[language] = success
        
        # Small delay between languages
        if language != list(TRANSFER_MESSAGES.keys())[-1]:
            await asyncio.sleep(2)
    
    print("\n" + "=" * 60)
    print("📊 Generation Summary")
    print("=" * 60)
    for language, success in results.items():
        status = "✅" if success else "❌"
        print(f"{status} {language}: {'Success' if success else 'Failed'}")
    
    return all(results.values())


if __name__ == "__main__":
    print("=" * 60)
    print("🎤 Manual Transfer Message Generator")
    print("=" * 60)
    print()
    
    # Parse command line argument
    if len(sys.argv) > 1:
        language_arg = sys.argv[1].lower()
        
        if language_arg == "all":
            success = asyncio.run(generate_all_languages())
        elif language_arg in TRANSFER_MESSAGES:
            success = asyncio.run(generate_transfer_message(language_arg))
        else:
            print(f"❌ Unknown language: {language_arg}")
            print(f"   Supported languages: {', '.join(TRANSFER_MESSAGES.keys())}, or 'all'")
            sys.exit(1)
    else:
        # Default: generate English only
        print("ℹ️  No language specified, generating English (default)")
        print("   Usage: python3 scripts/generate_transfer_message.py [language|all]")
        print(f"   Supported languages: {', '.join(TRANSFER_MESSAGES.keys())}")
        print()
        success = asyncio.run(generate_transfer_message("english"))
    
    if success:
        print("\n✅ Transfer message generation completed successfully!")
        print("\n🎯 Next steps:")
        print("   1. Copy files to GCP VM:")
        print("      scp data/cached_audio/transfer_*.pcm info@voiceagentindia2.pragyaa.in:/opt/voiceagent/data/cached_audio/")
        print("   2. Restart service on GCP VM")
        print("   3. Test transfer - message should play instantly!")
        sys.exit(0)
    else:
        print("\n❌ Transfer message generation failed!")
        sys.exit(1)





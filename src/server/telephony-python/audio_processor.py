"""
Audio Processing with librosa
High-quality resampling for crystal-clear voice
"""
import numpy as np
import librosa
from typing import List
import base64

class AudioProcessor:
    """
    Audio processor using librosa for professional-grade resampling
    
    This is the KEY advantage over TypeScript - librosa provides
    superior audio quality that eliminates white noise.
    """
    
    def __init__(self, telephony_sr: int = 8000, gemini_in_sr: int = 16000, gemini_out_sr: int = 24000):
        """
        Initialize audio processor for Gemini Live API
        
        Args:
            telephony_sr: Sample rate from telephony vendor (8kHz)
            gemini_in_sr: Sample rate for Gemini input (16kHz)
            gemini_out_sr: Sample rate for Gemini output (24kHz)
        """
        self.telephony_sr = telephony_sr
        self.gemini_in_sr = gemini_in_sr
        self.gemini_out_sr = gemini_out_sr
        self.resample_ratio_up = gemini_in_sr / telephony_sr  # 2.0 (8kHz -> 16kHz)
        self.resample_ratio_down = telephony_sr / gemini_out_sr  # 0.333... (24kHz -> 8kHz)
        
        print(f"🎵 Audio Processor initialized (Gemini Live API):")
        print(f"   Telephony: {telephony_sr}Hz")
        print(f"   Gemini Input: {gemini_in_sr}Hz")
        print(f"   Gemini Output: {gemini_out_sr}Hz (from MIME type)")
        print(f"   Upsampling ratio: {self.resample_ratio_up}x")
        print(f"   Downsampling ratio: {self.resample_ratio_down:.3f}x")
        print(f"   Upsample method: librosa (linear)")
        print(f"   Downsample method: librosa (soxr_hq - crystal clear)")
        print(f"   Buffer size: 200ms (reduced jitter)")
        print(f"   🔍 Detailed logging enabled for first 5 audio chunks")
    
    def int16_to_float32(self, samples: np.ndarray) -> np.ndarray:
        """
        Convert int16 PCM to float32 [-1.0, 1.0]
        
        Args:
            samples: numpy array of int16 samples
            
        Returns:
            numpy array of float32 samples
        """
        return samples.astype(np.float32) / 32768.0
    
    def float32_to_int16(self, samples: np.ndarray) -> np.ndarray:
        """
        Convert float32 [-1.0, 1.0] to int16 PCM
        
        Args:
            samples: numpy array of float32 samples
            
        Returns:
            numpy array of int16 samples
        """
        # Apply gentle gain reduction to prevent clipping/distortion (0.90 = 90% volume)
        samples = samples * 0.90
        
        # Clip to prevent overflow
        samples = np.clip(samples, -1.0, 1.0)
        
        # Convert to int16 with proper rounding
        return np.round(samples * 32767.0).astype(np.int16)
    
    def upsample_8k_to_16k(self, samples_8k: np.ndarray) -> np.ndarray:
        """
        Upsample from 8kHz to 16kHz using librosa
        
        This is the INPUT audio processing for Gemini:
        Telephony (8kHz) → Gemini (16kHz)
        
        Args:
            samples_8k: numpy array of int16 samples at 8kHz
            
        Returns:
            numpy array of int16 samples at 16kHz
        """
        if len(samples_8k) == 0:
            return np.array([], dtype=np.int16)
        
        # Convert to float32
        samples_float = self.int16_to_float32(samples_8k)
        
        # Resample using librosa with linear interpolation (smoothest, no ringing artifacts)
        # This provides the cleanest sound for voice
        samples_16k_float = librosa.resample(
            samples_float,
            orig_sr=self.telephony_sr,
            target_sr=self.gemini_in_sr,
            res_type='linear'
        )
        
        # Convert back to int16
        samples_16k = self.float32_to_int16(samples_16k_float)
        
        return samples_16k
    
    def downsample_gemini_to_8k(self, samples_gemini: np.ndarray) -> np.ndarray:
        """
        Downsample from 24kHz to 8kHz using librosa with anti-aliasing
        
        Simple decimation causes aliasing (high freq artifacts that sound like jitter).
        librosa.resample applies proper low-pass filter before downsampling.
        
        Args:
            samples_gemini: numpy array of int16 samples at 24kHz
            
        Returns:
            numpy array of int16 samples at 8kHz
        """
        if len(samples_gemini) == 0:
            return np.array([], dtype=np.int16)
        
        # Convert to float32 for librosa
        samples_float = self.int16_to_float32(samples_gemini)
        
        # Resample with soxr_hq (highest quality available)
        # soxr_hq provides better quality than kaiser_best for large ratios (3:1)
        # Uses SoXR library's high-quality resampler with optimal anti-aliasing
        samples_8k_float = librosa.resample(
            samples_float,
            orig_sr=self.gemini_out_sr,
            target_sr=self.telephony_sr,
            res_type='soxr_hq'  # Highest quality, best for 3:1 downsampling
        )
        
        # Convert back to int16 with minimal rounding error
        samples_8k = self.float32_to_int16(samples_8k_float)
        
        return samples_8k
    
    def apply_fade(self, samples: np.ndarray, fade_samples: int = 16) -> np.ndarray:
        """
        Apply gentle fade in/out to prevent clicks
        
        Args:
            samples: audio samples
            fade_samples: number of samples for fade (default: 16 = ~2ms at 8kHz)
            
        Returns:
            faded audio samples
        """
        if len(samples) < fade_samples * 2:
            return samples
        
        # Create fade curve
        fade_in = np.linspace(0, 1, fade_samples)
        fade_out = np.linspace(1, 0, fade_samples)
        
        # Apply fade
        samples_faded = samples.copy()
        samples_faded[:fade_samples] = (samples_faded[:fade_samples] * fade_in).astype(np.int16)
        samples_faded[-fade_samples:] = (samples_faded[-fade_samples:] * fade_out).astype(np.int16)
        
        return samples_faded
    
    def process_input_audio(self, samples_8k: np.ndarray) -> str:
        """
        Process input audio from telephony: 8kHz → 16kHz → base64 (for Gemini)
        
        Args:
            samples_8k: int16 audio samples at 8kHz
            
        Returns:
            base64 encoded audio for Gemini
        """
        # Upsample to 16kHz for Gemini
        samples_16k = self.upsample_8k_to_16k(samples_8k)
        
        # Convert to bytes and encode to base64
        audio_bytes = samples_16k.tobytes()
        audio_b64 = base64.b64encode(audio_bytes).decode('utf-8')
        
        return audio_b64
    
    def process_output_audio(self, audio_b64: str) -> List[int]:
        """
        Process output audio from Gemini: base64 → 24kHz → 8kHz
        
        Args:
            audio_b64: base64 encoded audio from Gemini
            
        Returns:
            list of int16 audio samples at 8kHz (for JSON serialization)
        """
        # Decode from base64
        audio_bytes = base64.b64decode(audio_b64)
        
        # Convert to numpy array (Gemini output rate - 24kHz int16)
        samples_gemini = np.frombuffer(audio_bytes, dtype=np.int16)
        
        # Debug logging for first few chunks
        if not hasattr(self, '_audio_chunk_count'):
            self._audio_chunk_count = 0
        self._audio_chunk_count += 1
        
        if self._audio_chunk_count <= 5:
            duration_ms_in = (len(samples_gemini) / self.gemini_out_sr) * 1000
            print(f"🔊 Audio chunk #{self._audio_chunk_count} BEFORE processing:")
            print(f"   Received: {len(samples_gemini)} samples @ {self.gemini_out_sr}Hz = {duration_ms_in:.1f}ms of audio")
        
        # Downsample to 8kHz with highest quality
        samples_8k = self.downsample_gemini_to_8k(samples_gemini)
        
        if self._audio_chunk_count <= 5:
            duration_ms_out = (len(samples_8k) / self.telephony_sr) * 1000
            ratio = len(samples_gemini) / len(samples_8k) if len(samples_8k) > 0 else 0
            print(f"   Sending: {len(samples_8k)} samples @ {self.telephony_sr}Hz = {duration_ms_out:.1f}ms of audio")
            print(f"   Downsample ratio: {ratio:.2f}:1 (expected 3.0:1)")
            print(f"   Duration match: {duration_ms_in:.1f}ms → {duration_ms_out:.1f}ms (should be equal!)")
        
        # Note: Fade disabled - buffering provides smooth playback without artifacts
        # Large buffers (200ms) eliminate clicks naturally
        
        # Convert to list for JSON serialization
        return samples_8k.tolist()
    
    def samples_to_array(self, samples: List[int]) -> np.ndarray:
        """Convert list of samples to numpy array"""
        return np.array(samples, dtype=np.int16)
    
    def array_to_samples(self, array: np.ndarray) -> List[int]:
        """Convert numpy array to list of samples"""
        return array.tolist()


# Global audio processor instance
_audio_processor = None

def get_audio_processor(telephony_sr: int = 8000, gemini_in_sr: int = 16000, gemini_out_sr: int = 24000) -> AudioProcessor:
    """
    Get global audio processor instance (singleton)
    
    Args:
        telephony_sr: Sample rate from telephony vendor
        gemini_in_sr: Sample rate for Gemini input
        gemini_out_sr: Sample rate for Gemini output
        
    Returns:
        AudioProcessor instance
    """
    global _audio_processor
    if _audio_processor is None:
        _audio_processor = AudioProcessor(telephony_sr, gemini_in_sr, gemini_out_sr)
    return _audio_processor


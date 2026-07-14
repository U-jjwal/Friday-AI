"""
voice.py — Voice I/O handling for FRIDAY.

Provides `SpeechListener` for speech-to-text (STT) and `Speaker` for text-to-speech (TTS).
These tools are opt-in and layer on top of the text-based CLI.
"""

from __future__ import annotations

import ctypes
import logging
import os
import re
import threading
from typing import Any

from friday.utils.logger import get_console

logger = logging.getLogger("friday")


class SpeechListener:
    """Captures voice input from the microphone and converts to text."""

    def __init__(self, energy_threshold: int = 300, pause_threshold: float = 2.5) -> None:
        # Suppress noisy ALSA/JACK errors before importing PyAudio
        global _alsa_error_handler
        try:
            _alsa = ctypes.cdll.LoadLibrary("libasound.so.2")
            _alsa_error_handler = ctypes.CFUNCTYPE(
                None, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p
            )(lambda *_: None)
            _alsa.snd_lib_error_set_handler(_alsa_error_handler)
        except (OSError, AttributeError):
            pass

        # Redirect stderr briefly to suppress PyAudio/JACK init warnings
        _stderr_fd = os.dup(2)
        _devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(_devnull, 2)

        import speech_recognition as sr
        self.sr = sr

        # Restore stderr
        os.dup2(_stderr_fd, 2)
        os.close(_devnull)
        os.close(_stderr_fd)

        self.recognizer = self.sr.Recognizer()
        self.recognizer.energy_threshold = energy_threshold
        self.recognizer.pause_threshold = pause_threshold
        self.recognizer.dynamic_energy_threshold = True
        self._calibrated = False

    def calibrate(self, duration: float = 1.5) -> None:
        """Calibrate the recognizer for ambient noise."""
        console = get_console()
        try:
            with self.sr.Microphone() as source:
                console.print("[dim]🎤 Calibrating for ambient noise...[/dim]")
                self.recognizer.adjust_for_ambient_noise(source, duration=duration)
                self._calibrated = True
                console.print("[dim]🎤 Calibration complete.[/dim]")
        except OSError as e:
            logger.error(f"Microphone error during calibration: {e}")
            console.print(f"[red bold]❌ Microphone not available: {e}[/]")
            raise

    def listen(self, timeout: float = 8.0, phrase_time_limit: float = 30.0) -> str | None:
        """
        Listen for voice input and return transcribed text.

        Returns
        -------
        str | None
            Transcribed text, or None if nothing was understood/timeout occurred.
        """
        console = get_console()

        if not self._calibrated:
            try:
                self.calibrate()
            except OSError:
                return None

        try:
            with self.sr.Microphone() as source:
                console.print("\n[bold #7C3AED]🎙️  Listening...[/] [dim](speak now)[/dim]")

                audio = self.recognizer.listen(
                    source,
                    timeout=timeout,
                    phrase_time_limit=phrase_time_limit,
                )

                console.print("[dim]⏳ Processing speech...[/dim]")

                text = self.recognizer.recognize_google(audio)
                logger.info(f"Voice input recognized: {text}")
                console.print(f"[bold cyan]💬 You said:[/] [white]{text}[/]")
                return text

        except self.sr.WaitTimeoutError:
            console.print("[dim]⏸️  No speech detected.[/dim]")
            return None
        except self.sr.UnknownValueError:
            console.print("[yellow]🤔 Couldn't understand that.[/yellow]")
            return None
        except self.sr.RequestError as e:
            logger.error(f"Speech recognition API error: {e}")
            console.print(f"[red]❌ Speech API error: {e}[/]")
            return None
        except OSError as e:
            logger.error(f"Microphone error: {e}")
            console.print(f"[red]❌ Microphone error: {e}[/]")
            return None


class Speaker:
    """Speaks text aloud using the system TTS engine."""

    def __init__(self, rate: int = 175) -> None:
        import pyttsx3
        self.pyttsx3 = pyttsx3
        self._engine = None
        self._rate = rate
        self._lock = threading.Lock()

    def _get_engine(self) -> Any:
        if self._engine is None:
            self._engine = self.pyttsx3.init()
            self._engine.setProperty("rate", self._rate)
            
            # Select a sweet female voice
            voices = self._engine.getProperty("voices")
            for v in voices:
                if "gmw/en-us+f3" in v.id or "english-us+f3" in v.id or "zira" in v.id.lower() or "samantha" in v.id.lower():
                    self._engine.setProperty("voice", v.id)
                    break
            else:
                for v in voices:
                    if "en" in v.id.lower() and ("+f" in v.id or "female" in v.id.lower() or "f1" in v.id or "f2" in v.id or "f3" in v.id or "f4" in v.id):
                        self._engine.setProperty("voice", v.id)
                        break
                        
        return self._engine

    def summarize_for_speech(self, text: str) -> str:
        """
        Trim long text, code blocks, and markdown to provide a short spoken summary.
        """
        if not text or not text.strip():
            return ""

        clean = text

        # If it's a very short casual response, leave it mostly as-is
        if len(clean) < 150:
            clean = re.sub(r"#{1,6}\s*", "", clean)
            clean = re.sub(r"\*{1,3}([^*]+)\*{1,3}", r"\1", clean)
            return clean.strip()

        # Remove code blocks
        clean = re.sub(r"```[\s\S]*?```", " [code block] ", clean)
        # Remove inline code
        clean = re.sub(r"`([^`]+)`", r"\1", clean)
        # Remove markdown headers
        clean = re.sub(r"#{1,6}\s*", "", clean)
        # Remove bold/italic markers
        clean = re.sub(r"\*{1,3}([^*]+)\*{1,3}", r"\1", clean)
        # Remove links
        clean = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", clean)

        # Split into sentences and take only the first one or two.
        sentences = [s.strip() for s in re.split(r'(?<=[.!?]) +', clean) if s.strip()]
        
        if not sentences:
            return "Done."

        summary = " ".join(sentences[:2])
        if len(sentences) > 2:
            summary += " Check the terminal for more details."
        
        return summary

    def say(self, text: str) -> None:
        """Speak text aloud sequentially."""
        console = get_console()
        speech_text = self.summarize_for_speech(text)

        if not speech_text:
            return

        try:
            with self._lock:
                engine = self._get_engine()
                engine.say(speech_text)
                engine.runAndWait()
        except Exception as e:
            logger.error(f"TTS error: {e}")
            console.print(f"[dim]🔇 Voice output unavailable: {e}[/dim]")

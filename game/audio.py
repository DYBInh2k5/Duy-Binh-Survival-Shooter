from __future__ import annotations

import array
import math

import pygame


class SoundManager:
    """Synthesizes lightweight retro SFX in memory without external audio files."""

    def __init__(self) -> None:
        self.enabled = False
        self.muted = False
        self.sounds: dict[str, pygame.mixer.Sound] = {}
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.enabled = True
            self._build_sounds()
        except Exception:
            self.enabled = False

    def _make_tone(
        self,
        freq_start: float,
        freq_end: float,
        duration: float,
        volume: float = 0.25,
        noise: float = 0.0,
    ) -> pygame.mixer.Sound:
        sample_rate = 22050
        n_samples = max(1, int(sample_rate * duration))
        buf = array.array("h")
        phase = 0.0
        seed = 1337
        for i in range(n_samples):
            t = i / n_samples
            freq = freq_start + (freq_end - freq_start) * t
            phase += 2.0 * math.pi * freq / sample_rate
            env = (1.0 - t) ** 1.6
            val = math.sin(phase) * (1.0 - noise)
            if noise > 0.0:
                seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
                rnd = (seed / 0x7FFFFFFF) * 2.0 - 1.0
                val += rnd * noise
            sample = max(-32767, min(32767, int(val * env * volume * 32767)))
            buf.append(sample)
        return pygame.mixer.Sound(buffer=buf)

    def _build_sounds(self) -> None:
        self.sounds["shoot"] = self._make_tone(720, 220, 0.08, volume=0.18, noise=0.15)
        self.sounds["shotgun"] = self._make_tone(320, 90, 0.14, volume=0.25, noise=0.55)
        self.sounds["hit"] = self._make_tone(240, 110, 0.07, volume=0.18, noise=0.2)
        self.sounds["hurt"] = self._make_tone(180, 65, 0.20, volume=0.28, noise=0.3)
        self.sounds["bomb"] = self._make_tone(160, 35, 0.45, volume=0.35, noise=0.75)
        self.sounds["pickup"] = self._make_tone(520, 980, 0.14, volume=0.20)
        self.sounds["slow"] = self._make_tone(640, 260, 0.30, volume=0.20)
        self.sounds["gameover"] = self._make_tone(320, 80, 0.55, volume=0.28)

    def play(self, name: str) -> None:
        if not self.enabled or self.muted:
            return
        snd = self.sounds.get(name)
        if snd is not None:
            try:
                snd.play()
            except Exception:
                pass

    def toggle_mute(self) -> bool:
        self.muted = not self.muted
        return self.muted

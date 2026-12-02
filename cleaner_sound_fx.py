"""Procedurally synthesized 16-bit mono PCM retro sound effects and 20s BGM for Scene 4."""

from __future__ import annotations

import array
import math
import random
from typing import Dict, Iterable, List, Optional, Tuple

import pygame

SAMPLE_RATE = 22050
SAMPLE_WIDTH = -16
CHANNELS = 1
BUFFER_SIZE = 512
MAX_AMP = 32767
ROUND_DURATION_SEC = 20.0


def _clamp_sample(value: float) -> int:
    return int(max(-MAX_AMP, min(MAX_AMP, round(value * MAX_AMP))))


def _envelope(t: float, duration: float, attack: float = 0.006, release: float = 0.03) -> float:
    if duration <= 0.0 or t < 0.0 or t > duration:
        return 0.0
    if attack > 0.0 and t < attack:
        return t / attack
    if release > 0.0 and t > duration - release:
        return max(0.0, (duration - t) / release)
    return 1.0


def _square_wave(phase: float, duty: float = 0.5) -> float:
    return 1.0 if (phase % 1.0) < duty else -1.0


def _triangle_wave(phase: float) -> float:
    return 4.0 * abs((phase % 1.0) - 0.5) - 1.0


def _saw_wave(phase: float) -> float:
    return 2.0 * (phase % 1.0) - 1.0


def _render_sequence(
    notes: Iterable[Tuple[float, float, str, float]],
    gap: float = 0.008,
) -> array.array:
    """Render a sequence of (freq_hz, duration_s, wave_type, volume) notes."""
    samples: List[int] = []
    phase = 0.0
    for freq, dur, wave_type, vol in notes:
        total_samples = max(1, int(dur * SAMPLE_RATE))
        attack = min(0.008, dur * 0.15)
        release = min(0.035, dur * 0.35)
        for i in range(total_samples):
            t = i / SAMPLE_RATE
            phase += freq / SAMPLE_RATE
            if wave_type == "square":
                raw = _square_wave(phase, duty=0.5)
            elif wave_type == "pulse25":
                raw = _square_wave(phase, duty=0.25)
            elif wave_type == "triangle":
                raw = _triangle_wave(phase)
            elif wave_type == "saw":
                raw = _saw_wave(phase)
            else:
                raw = math.sin(2.0 * math.pi * phase)
            env = _envelope(t, dur, attack=attack, release=release)
            samples.append(_clamp_sample(raw * vol * env))
        gap_samples = int(gap * SAMPLE_RATE)
        samples.extend([0] * gap_samples)
    return array.array("h", samples)


def _synth_shift_start() -> array.array:
    """Bright 4:00 PM afternoon lab bell + upbeat shift-start chime."""
    return _render_sequence(
        [
            (659.25, 0.065, "pulse25", 0.36),   # E5
            (783.99, 0.065, "pulse25", 0.38),   # G5
            (1046.50, 0.135, "triangle", 0.42), # C6 bell ring
        ],
        gap=0.006,
    )


def _synth_catch_trash() -> array.array:
    """Crisp upward retro coin/scoop chime."""
    return _render_sequence(
        [
            (987.77, 0.060, "pulse25", 0.42),   # B5
            (1318.51, 0.135, "pulse25", 0.44),  # E6
        ],
        gap=0.004,
    )


def _synth_broom_whoosh() -> array.array:
    """Brisk air-sweep whoosh when swinging the walis tambo broom."""
    duration = 0.14
    total = int(duration * SAMPLE_RATE)
    rng = random.Random(104)
    samples = array.array("h")
    lp = 0.0
    phase = 0.0
    for i in range(total):
        t = i / SAMPLE_RATE
        progress = t / duration
        noise = rng.uniform(-1.0, 1.0)
        cutoff = 0.14 + 0.52 * math.sin(math.pi * progress)
        lp = lp + cutoff * (noise - lp)
        whoosh_env = math.sin(math.pi * progress) ** 1.15

        freq = 360.0 + 520.0 * progress
        phase += freq / SAMPLE_RATE
        air_tone = _triangle_wave(phase) * _envelope(t, duration, attack=0.012, release=0.05)
        mixed = (0.44 * lp * whoosh_env) + (0.14 * air_tone)
        samples.append(_clamp_sample(mixed))
    return samples


def _synth_broom_swat() -> array.array:
    """Sparkling zap-whoosh chime when swatting tangled cables or glitching PCs."""
    duration = 0.20
    total = int(duration * SAMPLE_RATE)
    rng = random.Random(211)
    samples = array.array("h")
    lp = 0.0
    p1 = 0.0
    p2 = 0.0
    for i in range(total):
        t = i / SAMPLE_RATE
        progress = t / duration
        noise = rng.uniform(-1.0, 1.0)
        lp = lp + 0.45 * (noise - lp)
        whoosh_env = math.sin(math.pi * progress) ** 1.4

        # Stepped upward sparkle chime (E5 -> B5 -> E6)
        freq = 659.25 if progress < 0.3 else (987.77 if progress < 0.6 else 1318.51)
        p1 += freq / SAMPLE_RATE
        p2 += (freq * 1.5) / SAMPLE_RATE
        tone = 0.65 * _square_wave(p1, 0.25) + 0.35 * math.sin(2.0 * math.pi * p2)
        env = _envelope(t, duration, attack=0.005, release=0.055)
        mixed = (0.24 * lp * whoosh_env) + (0.40 * tone * env)
        samples.append(_clamp_sample(mixed))
    return samples


def _synth_stun_zap() -> array.array:
    """Short electric cable-shock buzz when a hazard hits the squad directly."""
    duration = 0.22
    total = int(duration * SAMPLE_RATE)
    rng = random.Random(409)
    samples = array.array("h")
    p_buzz = 0.0
    p_drop = 0.0
    for i in range(total):
        t = i / SAMPLE_RATE
        progress = t / duration
        jitter = 1.0 + 0.25 * _square_wave(t * 42.0)
        p_buzz += (220.0 * jitter) / SAMPLE_RATE
        p_drop += (320.0 - 210.0 * progress) / SAMPLE_RATE
        buzz = 0.5 * _saw_wave(p_buzz) + 0.3 * _square_wave(p_drop, 0.3)
        spark = 0.2 * rng.uniform(-1.0, 1.0) * math.exp(-10.0 * t)
        env = _envelope(t, duration, attack=0.004, release=0.06)
        samples.append(_clamp_sample((buzz * 0.45 + spark) * env))
    return samples


def _synth_powerup_spawn() -> array.array:
    """Subtle twinkling chime when a Golden Flash Drive / Duster Star spawns."""
    return _render_sequence(
        [
            (783.99, 0.055, "triangle", 0.28),   # G5
            (1174.66, 0.055, "triangle", 0.30),  # D6
            (1567.98, 0.110, "sine", 0.32),      # G6
        ],
        gap=0.004,
    )


def _synth_powerup() -> array.array:
    """Rising 3-note Super Mario-inspired power-up arpeggio."""
    notes = [
        (523.25, 0.080, "pulse25", 0.42),  # C5
        (659.25, 0.080, "pulse25", 0.44),  # E5
        (783.99, 0.090, "pulse25", 0.46),  # G5
        (1046.50, 0.175, "square", 0.44),  # C6 bright resolve
    ]
    head = _render_sequence(notes[:3], gap=0.004)
    dur = notes[3][1]
    total = int(dur * SAMPLE_RATE)
    tail = array.array("h")
    phase = 0.0
    for i in range(total):
        t = i / SAMPLE_RATE
        vibrato = 1.0 + 0.014 * math.sin(2.0 * math.pi * 14.0 * t)
        phase += (notes[3][0] * vibrato) / SAMPLE_RATE
        raw = 0.7 * _square_wave(phase, 0.35) + 0.3 * _triangle_wave(phase * 2.0)
        env = _envelope(t, dur, attack=0.006, release=0.065)
        tail.append(_clamp_sample(raw * notes[3][3] * env))
    head.extend(tail)
    return head


def _synth_splat() -> array.array:
    """Low thud + descending buzz when mess hits the lab floor."""
    duration = 0.22
    total = int(duration * SAMPLE_RATE)
    rng = random.Random(307)
    samples = array.array("h")
    phase_thud = 0.0
    phase_buzz = 0.0
    for i in range(total):
        t = i / SAMPLE_RATE
        progress = t / duration
        thud_freq = 155.0 * ((0.28) ** progress)
        buzz_freq = 190.0 - 115.0 * progress
        phase_thud += thud_freq / SAMPLE_RATE
        phase_buzz += buzz_freq / SAMPLE_RATE

        thud = math.sin(2.0 * math.pi * phase_thud) * math.exp(-8.5 * t)
        buzz = _saw_wave(phase_buzz) * _envelope(t, duration, attack=0.005, release=0.07)
        grit = rng.uniform(-1.0, 1.0) * math.exp(-16.0 * t)
        mixed = 0.42 * thud + 0.24 * buzz + 0.14 * grit
        samples.append(_clamp_sample(mixed))
    return samples


def _synth_alarm_tick() -> array.array:
    """Crisp warning tick during the final 5 seconds before 4:15 PM."""
    duration = 0.06
    total = int(duration * SAMPLE_RATE)
    samples = array.array("h")
    phase = 0.0
    for i in range(total):
        t = i / SAMPLE_RATE
        phase += 1046.5 / SAMPLE_RATE
        tone = 0.65 * _triangle_wave(phase) + 0.35 * math.sin(2.0 * math.pi * phase * 2.0)
        env = _envelope(t, duration, attack=0.003, release=0.042)
        samples.append(_clamp_sample(tone * 0.34 * env))
    return samples


def _synth_stage_clear() -> array.array:
    """Upbeat 8-bit Mario-style stage-clear fanfare."""
    melody = [
        (392.00, 0.085, "square", 0.36),   # G4
        (523.25, 0.085, "square", 0.38),   # C5
        (659.25, 0.085, "square", 0.40),   # E5
        (783.99, 0.110, "square", 0.42),   # G5
        (659.25, 0.090, "square", 0.38),   # E5
        (783.99, 0.160, "square", 0.44),   # G5
        (1046.50, 0.440, "pulse25", 0.46), # C6 triumphant hold
    ]
    pcm = _render_sequence(melody[:-1], gap=0.012)
    dur = melody[-1][1]
    total = int(dur * SAMPLE_RATE)
    p1 = 0.0
    p2 = 0.0
    p_bass = 0.0
    for i in range(total):
        t = i / SAMPLE_RATE
        p1 += 1046.50 / SAMPLE_RATE
        p2 += 1318.51 / SAMPLE_RATE
        p_bass += 261.63 / SAMPLE_RATE
        val = (
            0.55 * _square_wave(p1, 0.35)
            + 0.25 * _triangle_wave(p2)
            + 0.20 * _triangle_wave(p_bass)
        )
        env = _envelope(t, dur, attack=0.008, release=0.14)
        pcm.append(_clamp_sample(val * 0.48 * env))
    return pcm


def _synth_gameover() -> array.array:
    """Descending retro synth tones if the 20s clock runs out before 100%."""
    notes = [
        (392.00, 0.14, "square", 0.36),   # G4
        (369.99, 0.14, "square", 0.35),   # F#4
        (349.23, 0.14, "square", 0.34),   # F4
        (329.63, 0.15, "square", 0.34),   # E4
    ]
    pcm = _render_sequence(notes, gap=0.016)
    dur = 0.34
    total = int(dur * SAMPLE_RATE)
    phase = 0.0
    for i in range(total):
        t = i / SAMPLE_RATE
        freq = 261.63 - 42.0 * (t / dur)
        phase += freq / SAMPLE_RATE
        val = 0.7 * _square_wave(phase, 0.5) + 0.3 * _triangle_wave(phase * 0.5)
        env = _envelope(t, dur, attack=0.008, release=0.13)
        pcm.append(_clamp_sample(val * 0.36 * env))
    return pcm


def _synth_bgm_20s() -> array.array:
    """Synthesize a 20.0-second upbeat retro chiptune track synced to the 20s round.

    0.0s - 14.0s (70 steps @ 0.20s): Cheerful afternoon lab cleaning groove in C.
    14.0s - 20.0s (40 steps @ 0.15s): Faster D-major final-stretch urgency build.
    """
    # 8-bar cheerful pattern (16 eighth-note steps per phrase)
    lead_bar_a = [
        523.25, 659.25, 783.99, 659.25, 880.00, 783.99, 659.25, 523.25,
        587.33, 698.46, 880.00, 783.99, 659.25, 587.33, 523.25, 0.0,
    ]
    lead_bar_b = [
        659.25, 783.99, 1046.50, 880.00, 783.99, 659.25, 587.33, 659.25,
        698.46, 880.00, 783.99, 659.25, 587.33, 523.25, 587.33, 783.99,
    ]
    bass_bar = [
        130.81, 0.0, 196.00, 0.0, 164.81, 0.0, 196.00, 0.0,
        174.61, 0.0, 220.00, 0.0, 196.00, 0.0, 146.83, 196.00,
    ]

    # Phase 2 urgency phrase (transposed up + faster 0.15s steps for final 6s)
    rush_lead = [
        587.33, 739.99, 880.00, 739.99, 987.77, 880.00, 739.99, 587.33,
        659.25, 783.99, 987.77, 880.00, 739.99, 880.00, 1174.66, 0.0,
    ]
    rush_bass = [
        146.83, 220.00, 146.83, 220.00, 196.00, 246.94, 196.00, 246.94,
        164.81, 246.94, 164.81, 246.94, 220.00, 293.66, 220.00, 293.66,
    ]

    steps: List[Tuple[float, float, float]] = []
    # 70 steps * 0.20s = 14.00s
    for i in range(70):
        idx = i % 16
        lead_seq = lead_bar_a if (i // 16) % 2 == 0 else lead_bar_b
        steps.append((0.20, lead_seq[idx], bass_bar[idx]))
    # 40 steps * 0.15s = 6.00s (total = 20.00s exact)
    for i in range(40):
        idx = i % 16
        steps.append((0.15, rush_lead[idx], rush_bass[idx]))

    samples = array.array("h")
    rng = random.Random(77)
    p_lead = 0.0
    p_bass = 0.0
    inv_sr = 1.0 / SAMPLE_RATE
    lead_scale = 0.14
    bass_scale = 0.12

    for step_idx, (step_dur, f_lead, f_bass) in enumerate(steps):
        n = int(round(step_dur * SAMPLE_RATE))
        tick_len = min(n, int(0.025 * SAMPLE_RATE))
        has_hat = (step_idx % 2 == 1)
        for j in range(n):
            # Subtle per-note decay envelope
            env_lead = 1.0 - 0.55 * (j / n)
            if j < 66:
                env_lead *= j / 66.0
            val = 0.0
            if f_lead > 0.0:
                p_lead += f_lead * inv_sr
                val += (1.0 if (p_lead % 1.0) < 0.25 else -1.0) * lead_scale * env_lead
            if f_bass > 0.0:
                p_bass += f_bass * inv_sr
                frac = p_bass % 1.0
                tri = 4.0 * abs(frac - 0.5) - 1.0
                val += tri * bass_scale * (1.0 - 0.35 * (j / n))
            if has_hat and j < tick_len:
                hat_env = 1.0 - (j / tick_len)
                val += rng.uniform(-1.0, 1.0) * 0.035 * hat_env
            samples.append(_clamp_sample(val))
    return samples


class SoundBank:
    """Synthesizes and plays 16-bit mono retro SFX and 20s BGM without external files."""

    def __init__(self, muted: bool = False) -> None:
        self.muted: bool = muted
        self.available: bool = False
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        self.bgm_sound: Optional[pygame.mixer.Sound] = None
        self.bgm_channel: Optional[pygame.mixer.Channel] = None
        self._init_mixer_and_load()

    @staticmethod
    def pre_init() -> None:
        """Safely pre-initialize pygame mixer before pygame.init()."""
        try:
            pygame.mixer.pre_init(
                frequency=SAMPLE_RATE,
                size=SAMPLE_WIDTH,
                channels=CHANNELS,
                buffer=BUFFER_SIZE,
            )
        except (pygame.error, OSError):
            pass

    def _init_mixer_and_load(self) -> None:
        try:
            cfg = pygame.mixer.get_init()
            if cfg is None:
                pygame.mixer.init(
                    frequency=SAMPLE_RATE,
                    size=SAMPLE_WIDTH,
                    channels=CHANNELS,
                    buffer=BUFFER_SIZE,
                )
            elif cfg != (SAMPLE_RATE, SAMPLE_WIDTH, CHANNELS):
                pygame.mixer.quit()
                pygame.mixer.init(
                    frequency=SAMPLE_RATE,
                    size=SAMPLE_WIDTH,
                    channels=CHANNELS,
                    buffer=BUFFER_SIZE,
                )

            # Reserve channel 0 exclusively for the 20s BGM bed so SFX never interrupt it.
            pygame.mixer.set_num_channels(8)
            pygame.mixer.set_reserved(1)
            self.bgm_channel = pygame.mixer.Channel(0)

            generators = {
                "shift_start": _synth_shift_start,
                "catch_trash": _synth_catch_trash,
                "broom_whoosh": _synth_broom_whoosh,
                "broom_swat": _synth_broom_swat,
                "stun_zap": _synth_stun_zap,
                "powerup_spawn": _synth_powerup_spawn,
                "powerup": _synth_powerup,
                "splat": _synth_splat,
                "alarm_tick": _synth_alarm_tick,
                "stage_clear": _synth_stage_clear,
                "gameover": _synth_gameover,
            }
            for name, gen in generators.items():
                pcm = gen()
                self.sounds[name] = pygame.mixer.Sound(buffer=pcm.tobytes())

            bgm_pcm = _synth_bgm_20s()
            self.bgm_sound = pygame.mixer.Sound(buffer=bgm_pcm.tobytes())
            self.available = True
        except (pygame.error, OSError, MemoryError):
            self.sounds.clear()
            self.bgm_sound = None
            self.bgm_channel = None
            self.available = False

    def start_bgm(self, volume: float = 0.36) -> None:
        """Start the 20-second round BGM track from the beginning (synced to 4:00->4:15)."""
        if not self.available or self.bgm_sound is None or self.bgm_channel is None:
            return
        try:
            self.bgm_channel.stop()
            self.bgm_channel.set_volume(0.0 if self.muted else max(0.0, min(1.0, volume)))
            self.bgm_channel.play(self.bgm_sound, loops=0)
            if self.muted:
                self.bgm_channel.pause()
        except pygame.error:
            pass

    def stop_bgm(self) -> None:
        if not self.available or self.bgm_channel is None:
            return
        try:
            self.bgm_channel.stop()
        except pygame.error:
            pass

    def toggle_mute(self) -> bool:
        """Toggle mute state and return the updated muted flag."""
        self.set_muted(not self.muted)
        return self.muted

    def set_muted(self, muted: bool) -> None:
        self.muted = bool(muted)
        if not self.available:
            return
        try:
            if self.muted:
                for ch_idx in range(1, pygame.mixer.get_num_channels()):
                    pygame.mixer.Channel(ch_idx).stop()
                if self.bgm_channel is not None:
                    self.bgm_channel.pause()
                    self.bgm_channel.set_volume(0.0)
            else:
                if self.bgm_channel is not None:
                    self.bgm_channel.set_volume(0.36)
                    self.bgm_channel.unpause()
        except pygame.error:
            pass

    def play(self, name: str, volume: float = 0.85) -> None:
        """Play a named sound effect if unmuted and audio device is available."""
        if self.muted or not self.available:
            return
        snd = self.sounds.get(name)
        if snd is None:
            return
        try:
            snd.set_volume(max(0.0, min(1.0, volume)))
            snd.play()
        except pygame.error:
            pass

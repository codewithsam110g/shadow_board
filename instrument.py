import atexit
import os
import subprocess
import sys
import time

# --- 1. ARCH LINUX ALSA FIX ---
if os.path.exists('/usr/share/alsa/alsa.conf'):
    os.environ['ALSA_CONFIG_PATH'] = '/usr/share/alsa/alsa.conf'

import pygame
import pygame.midi


# --- 2. AUDIO ENGINE WRAPPER (One-Click Logic) ---
class AudioEngine:
    def __init__(self):
        self.process = None

    def start(self):
        # Check if already running
        try:
            subprocess.check_call(["pgrep", "fluidsynth"], stdout=subprocess.DEVNULL)
            print("Engine: FluidSynth already active.")
            return
        except subprocess.CalledProcessError:
            pass

        print("Engine: Starting FluidSynth...")
        # Arch/Linux specific command
        self.process = subprocess.Popen(
            ["fluidsynth", "-a", "pulseaudio", "-m", "alsa_seq", "-g", "1.0", "-i", "/usr/share/soundfonts/FluidR3_GM.sf2"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        time.sleep(2) # Allow initialization

    def stop(self):
        if self.process:
            print("Engine: Shutting down.")
            self.process.terminate()

# --- 3. KEY MAP (Split Ortholinear Layout) ---
KEY_TO_OFFSET = {
    # Low Row (Left Hand area)
    'z': 0, 's': 1, 'x': 2, 'd': 3, 'c': 4, 'v': 5, 'g': 6, 'b': 7, 'h': 8, 'n': 9, 'j': 10, 'm': 11,
    # High Row (Right Hand area)
    'q': 12, '2': 13, 'w': 14, '3': 15, 'e': 16, 'r': 17, '5': 18, 't': 19, '6': 20, 'y': 21, '7': 22, 'u': 23,
    'i': 24, '9': 25, 'o': 26, '0': 27, 'p': 28
}

NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

def get_note_name(midi_val):
    octave = (midi_val // 12) - 1
    note = NOTE_NAMES[midi_val % 12]
    return f"{note}{octave}"

def main():
    # 1. Start Engine
    engine = AudioEngine()
    engine.start()
    atexit.register(engine.stop)

    pygame.init()
    pygame.midi.init()

    # 2. Connect MIDI
    output_id = 2 # Target FluidSynth
    try:
        player = pygame.midi.Output(output_id, 0)
        player.set_instrument(1) # Bright Piano
    except:
        print("MIDI Error: Check output_id (usually 2 or 3)")
        return

    # 3. UI Setup
    W, H = 400, 200
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("GemBrain Instrument")

    font_main = pygame.font.SysFont("monospace", 40, bold=True)
    font_small = pygame.font.SysFont("monospace", 16)

    base_octave = 48 # Starts at C3
    active_notes = {} # Tracks {key_char: midi_note_played}
    last_played_str = "..."

    running = True
    while running:
        screen.fill((30, 30, 30))

        # Draw UI
        title = font_small.render("FREE PLAY MODE", True, (100, 255, 100))
        screen.blit(title, (W//2 - title.get_width()//2, 20))

        octave_txt = font_small.render(f"Base Octave: {base_octave} (Use UP/DOWN)", True, (150, 150, 150))
        screen.blit(octave_txt, (W//2 - octave_txt.get_width()//2, 50))

        # Show Last Note (Big)
        note_lbl = font_main.render(last_played_str, True, (255, 255, 255))
        screen.blit(note_lbl, (W//2 - note_lbl.get_width()//2, 100))

        pygame.display.flip()

        # Input Handling
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                key = pygame.key.name(event.key)

                # Octave Control
                if key == 'up':
                    base_octave += 12
                    last_played_str = "Octave Up"
                elif key == 'down':
                    base_octave -= 12
                    last_played_str = "Octave Down"
                elif key == 'escape':
                    running = False

                # Play Note
                elif key in KEY_TO_OFFSET:
                    note = base_octave + KEY_TO_OFFSET[key]
                    player.note_on(note, 127)
                    active_notes[key] = note # Remember exact pitch played
                    last_played_str = get_note_name(note)

            if event.type == pygame.KEYUP:
                key = pygame.key.name(event.key)
                if key in active_notes:
                    # Stop the EXACT note that was triggered by this key
                    # (Prevents stuck notes if you shifted octaves while holding)
                    player.note_off(active_notes[key], 127)
                    del active_notes[key]

    del player
    pygame.midi.quit()
    pygame.quit()

if __name__ == '__main__':
    main()

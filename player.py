import os
import sys
import threading
import time

# --- 1. CONFIG ---
TICK_SPEED = 0.12  # Lower = Faster. 0.12 is good for Zankoku.
BASE_OCTAVE = 48   # C3 (Low C)

# --- 2. ARCH LINUX FIX ---
if os.path.exists('/usr/share/alsa/alsa.conf'):
    os.environ['ALSA_CONFIG_PATH'] = '/usr/share/alsa/alsa.conf'

import pygame
import pygame.midi

# --- 3. NOTE PARSING LOGIC ---
NOTE_OFFSETS = {
    'c': 0, 'C': 1, 'd': 2, 'D': 3, 'e': 4, 'f': 5, 'F': 6,
    'g': 7, 'G': 8, 'a': 9, 'A': 10, 'b': 11
}

def parse_tab_grid(raw_text):
    """Converts the text block into a timeline of events."""
    lines = raw_text.strip().split('\n')

    # Filter for lines containing music data
    blocks = []
    current_block = []

    for line in lines:
        line = line.strip()
        if not line: continue
        if line.isdigit():
            if current_block: blocks.append(current_block)
            current_block = []
        elif "|" in line:
            current_block.append(line)
    if current_block: blocks.append(current_block)

    final_sequence = []

    for block in blocks:
        block_len = 0
        block_events = {}

        for line in block:
            try:
                oct_str, content = line.split('|')[:2]
                octave = int(oct_str)

                for i, char in enumerate(content):
                    if i >= block_len: block_len = i + 1

                    if char in NOTE_OFFSETS:
                        offset = NOTE_OFFSETS[char]
                        # Calc MIDI: Tab Octave 3 ~= MIDI Octave 4
                        midi_note = BASE_OCTAVE + ((octave - 2) * 12) + offset

                        if i not in block_events: block_events[i] = []
                        block_events[i].append(midi_note)
            except: pass

        for i in range(block_len):
            if i in block_events:
                final_sequence.append(block_events[i])
            else:
                final_sequence.append([])

    return final_sequence

def play_tab(player, sequence):
    print(f"\n--- PLAYING SONG ({len(sequence)} ticks) ---")
    print(f"Speed: {TICK_SPEED}s")

    active_notes = []

    try:
        for tick_notes in sequence:
            # Stop previous
            if tick_notes:
                for n in active_notes: player.note_off(n, 100)
                active_notes = []

                # Start new
                print("|", end="", flush=True)
                for note in tick_notes:
                    player.note_on(note, 110)
                    active_notes.append(note)
            else:
                print(".", end="", flush=True)

            time.sleep(TICK_SPEED)
    except Exception as e:
        print(f"\nStopped: {e}")

    # Cleanup
    for n in active_notes: player.note_off(n, 100)
    print("\n--- DONE ---")

def main():
    pygame.init()
    pygame.midi.init()

    # --- DEVICE SELECT (ID 2 for FluidSynth) ---
    output_id = 2
    try:
        player = pygame.midi.Output(output_id, 0)
    except:
        print("Could not find ID 2. Update output_id variable.")
        return

    player.set_instrument(0) # Piano

    # --- FILE LOADING LOGIC ---
    if len(sys.argv) < 2:
        print("Usage: python piano_player.py <filename.txt>")
        print("Running internal demo...")
        raw_tab = """
3|c---D---f--D--f-f---A-G-gf|
4|--------------c-----------|
3|-g----g---A------f--D-A---|
        """
        song_name = "Demo"
    else:
        filename = sys.argv[1]
        try:
            with open(filename, 'r') as f:
                raw_tab = f.read()
            song_name = filename
            print(f"Loaded: {filename}")
        except FileNotFoundError:
            print(f"Error: File '{filename}' not found.")
            return

    print("Parsing Tab...")
    song_sequence = parse_tab_grid(raw_tab)

    # Minimal UI just to capture keys
    screen = pygame.display.set_mode((400, 150))
    pygame.display.set_caption(f"Playing: {song_name}")
    font = pygame.font.SysFont("monospace", 16)

    # Auto-start the thread immediately? Or wait for space?
    # Let's wait for space so you can get ready.
    playing_thread = None

    running = True
    while running:
        screen.fill((20, 20, 20))

        if playing_thread and playing_thread.is_alive():
            status = "Playing..."
            col = (0, 255, 100)
        else:
            status = "Press SPACE to Start"
            col = (200, 200, 200)

        text = font.render(status, True, col)
        screen.blit(text, (50, 60))
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    if not playing_thread or not playing_thread.is_alive():
                        playing_thread = threading.Thread(target=play_tab, args=(player, song_sequence))
                        playing_thread.daemon = True # Kills thread if main program exits
                        playing_thread.start()
                elif event.key == pygame.K_ESCAPE:
                    running = False

    del player
    pygame.midi.quit()

if __name__ == '__main__':
    main()

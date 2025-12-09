import os
import threading
import time

# --- 1. CONFIG ---
TICK_SPEED = 0.12  # Lower = Faster. 0.12 is good for this song.
BASE_OCTAVE = 48   # C3 (Low C)

# --- 2. ARCH LINUX FIX ---
if os.path.exists('/usr/share/alsa/alsa.conf'):
    os.environ['ALSA_CONFIG_PATH'] = '/usr/share/alsa/alsa.conf'

import pygame
import pygame.midi

# --- 3. THE "GODSEND" TAB DATA ---
# I pasted your exact text here.
RAW_TAB = """
3|c---D---f--D--f-f---A-G-gf|
1
4|--------------c-----------|
3|-g----g---A------f--D-A---|
2
4|-------c------------------|
3|g-A-A-------c---D---f--D--|
3
3|f-f-f-A-G-gf-g----g---A---|
4
4|c------------------c------|
3|---f--D-A-A-g-A-A---------|
5
3|--D---------D-D--f--------|
2|----A-A-------------A-A---|
6
3|----g--G--g-f--D--f-g--G--|
2|--A-----------------------|
7
3|g-c-----cdD--D--d-d-----df|
8
3|G--g--f-D-----g-g--f--e-f-|
9
3|--c---c-----d-d-----------|
10
3|D---------D-D--f----------|
2|--A-A-------------A-A-----|
11
3|--g--G--g-f--D--f-g--G--g-|
2|A-------------------------|
12
3|c-----cdD--D--d-d-----dfG-|
13
3|-g--f-D-----g-g--f--e-f--g|
14
3|--G-g---------------D--D--|
15
3|d-D--D--d-f--f--D-d--c--d-|
16
3|D--D--d-f--d--c-f---g---G-|
2|----------------A---------|
17
4|------c-------------------|
3|--A---D--D--d-D--D--d-f--f|
18
3|--D-d--D--f-g--G--g-f--D--|
19
4|----------------------c---|
3|f-g-------g--a--b-c---D---|
20
3|f--D--f-f---A-G-gf-g----g-|
21
4|------c-------------------|
3|--A------f--D-d-d-c-d-dd-D|
22
4|----c---------------------|
3|----c---D---f--D--f-f-f-A-|
23
4|------------------c-------|
3|G-gf-g----g---A------f--D-|
24
4|-----------c--------c-----|
3|A-A-g-A-A-------c---D---f-|
25
3|-D--f-f-f-A-G-gf-g----g---|
26
4|----c------------------c--|
3|A------f--D-A-A-g-A-A-----|
"""

RAW_TAB_2 = """
4|e-e-e-e-e-e-e-e-e-e-e-e-e-|
1
4|e-e-e-e-e-e-e-e-f-e-D-e---|
2
5|----c-------d-d-d-d-d-c---|
4|a-----------------------b-|
3
5|d-c-c-c-c-c-----c---------|
4|------------b-a---b-b-b-b-|
4
4|F---b---G---------------e-|
5
4|e-e-e-e-e-e-e-e-e-e-e-e-e-|
6
4|e-e-e-f-e-D-e-----c-e---a-|
3|----------------a---------|
7
5|--c-------d-c---d-c-----c-|
4|--------------b-----b-a---|
8
4|b-a-G-b-a-e-c---f-e-d-c---|
3|--------------a---------b-|
9
4|----------------------d--C|
3|a-G-b-a-------------------|
10
4|d-e-f-e-d-f-e--dc-d-e-----|
11
4|c-------c-d-c---d-c---c-e-|
3|--b--Ab-------b-----a-----|
12
4|a-e-c---d--Cd-e-f-e-d-f-e-|
3|------a-------------------|
13
4|-dc-d-e---a-----d---f-e-c-|
14
4|d---------e-a-------------|
3|--b-a---------------------|
15
"""
RAW_TAB_3 = """
4|e-e-e-e-e-e-e-e-e-e-e-e-e-|
1
4|e-e-e-e-e-e-e-e-f-e-D-e---|
2
5|----c-------d-d-d-d-d-c---|
4|a-----------------------b-|
3
5|d-c-c-c-c-c-----c---------|
4|------------b-a---b-b-b-b-|
4
4|F---b---G---------------e-|
5
4|e-e-e-e-e-e-e-e-e-e-e-e-e-|
6
4|e-e-e-f-e-D-e-----c-e---a-|
3|----------------a---------|
7
5|--c-------d-c---d-c-----c-|
4|--------------b-----b-a---|
8
4|b-a-G-b-a-e-c---f-e-d-c---|
3|--------------a---------b-|
9
4|----------------------d--C|
3|a-G-b-a-------------------|
10
4|d-e-f-e-d-f-e--dc-d-e-----|
11
4|c-------c-d-c---d-c---c-e-|
3|--b--Ab-------b-----a-----|
12
4|a-e-c---d--Cd-e-f-e-d-f-e-|
3|------a-------------------|
13
4|-dc-d-e---a-----d---f-e-c-|
14
4|d---------e-a-------------|
3|--b-a---------------------|
15
"""
# --- 4. NOTE PARSING LOGIC ---
# Maps ASCII chars to Semitone offsets (C=0, C#=1...)
NOTE_OFFSETS = {
    'c': 0, 'C': 1,
    'd': 2, 'D': 3,
    'e': 4,
    'f': 5, 'F': 6,
    'g': 7, 'G': 8,
    'a': 9, 'A': 10,
    'b': 11
}

def parse_tab_grid(raw_text):
    """
    Converts the text block into a timeline of events.
    Returns: A list of lists [[(note, octave), (note, octave)], ...]
    """
    lines = raw_text.strip().split('\n')

    # We need to group lines between numbers (measures)
    # But strictly speaking, we can just process every line that starts with "number|"

    # Find the maximum length of the song to build the timeline
    max_ticks = 0
    parsed_lines = []

    current_block_start = 0

    # Simple parser: Treat all lines as parallel, but offset by their block?
    # Actually, standard tabs like this usually stack lines that play TOGETHER.
    # The numbers (1, 2, 3) are just markers.

    # Strategy:
    # 1. Identify "Active Lines" in the current block.
    # 2. Parse them into a grid.

    timeline = []

    # Clean inputs
    active_lines = [l for l in lines if "|" in l]

    # We assume all lines in the text run sequentially unless they are stacked.
    # The format provided is "Stacked Blocks".
    # Example: Block 1 has a 4| line and a 3| line. They play together.

    # Let's rebuild the grid by splitting on the "Measure Numbers" (digits on their own line)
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

    # Process blocks
    final_sequence = []

    for block in blocks:
        # specific block length
        block_len = 0
        block_events = {} # index -> list of notes

        for line in block:
            try:
                oct_str, content = line.split('|')[:2]
                octave = int(oct_str)

                for i, char in enumerate(content):
                    if i >= block_len: block_len = i + 1

                    if char in NOTE_OFFSETS:
                        offset = NOTE_OFFSETS[char]
                        # Calculate MIDI Note
                        # Octave 3 in Tab ~= MIDI Octave 4 (Base + 12)
                        # Octave 4 in Tab ~= MIDI Octave 5 (Base + 24)
                        # Octave 2 in Tab ~= MIDI Octave 3 (Base)
                        midi_note = BASE_OCTAVE + ((octave - 2) * 12) + offset

                        if i not in block_events: block_events[i] = []
                        block_events[i].append(midi_note)
            except:
                pass # Ignore malformed lines

        # Flatten block to sequence
        for i in range(block_len):
            if i in block_events:
                final_sequence.append(block_events[i])
            else:
                final_sequence.append([]) # Rest/Sustain

    return final_sequence

def play_tab(player, sequence):
    print(f"\n--- PLAYING SONG ({len(sequence)} ticks) ---")
    print(f"Speed: {TICK_SPEED}s per tick")

    active_notes = []

    for tick_notes in sequence:
        # Stop previous notes (Staccato style for clarity, or let them ring?)
        # For tabs, usually we let them ring until the next note, but for simplicity:
        if tick_notes:
            # Note OFF previous
            for n in active_notes:
                player.note_off(n, 100)
            active_notes = []

            # Note ON new
            print("|", end="", flush=True) # Visual Metronome
            for note in tick_notes:
                player.note_on(note, 110)
                active_notes.append(note)
        else:
            print(".", end="", flush=True) # Visual Wait

        time.sleep(TICK_SPEED)

    # Cleanup final notes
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

    player.set_instrument(1) # Piano

    # Parse the song
    print("Parsing Tab...")
    song_sequence = parse_tab_grid(RAW_TAB)

    screen = pygame.display.set_mode((400, 200))
    pygame.display.set_caption("Tab Player")
    font = pygame.font.SysFont("monospace", 16)

    running = True
    while running:
        screen.fill((20, 20, 20))
        text = font.render("Press SPACE to Play Zankoku", True, (0, 255, 0))
        screen.blit(text, (50, 90))
        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE:
                    threading.Thread(target=play_tab, args=(player, song_sequence)).start()
                elif event.key == pygame.K_ESCAPE:
                    running = False

    del player
    pygame.midi.quit()

if __name__ == '__main__':
    main()

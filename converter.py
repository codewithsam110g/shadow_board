import sys

# --- CONFIG ---
# Z-Row starts at MIDI 48 (C3)
BASE_OCTAVE = 48

# Map Offsets (0-28) to Keys
KEY_TO_OFFSET = {
    'z': 0, 's': 1, 'x': 2, 'd': 3, 'c': 4, 'v': 5, 'g': 6, 'b': 7, 'h': 8, 'n': 9, 'j': 10, 'm': 11,
    'q': 12, '2': 13, 'w': 14, '3': 15, 'e': 16, 'r': 17, '5': 18, 't': 19, '6': 20, 'y': 21, '7': 22, 'u': 23,
    'i': 24, '9': 25, 'o': 26, '0': 27, 'p': 28
}
OFFSET_TO_KEY = {v: k for k, v in KEY_TO_OFFSET.items()}
NOTE_NAMES = {'c': 0, 'd': 2, 'e': 4, 'f': 5, 'g': 7, 'a': 9, 'b': 11}

def parse_tab(raw_text):
    """Core parser logic (same as the game)."""
    lines = raw_text.strip().split('\n')
    blocks = []
    current_block = []

    for line in lines:
        if "|" in line: current_block.append(line)
        elif line.strip().isdigit() and current_block:
            blocks.append(current_block)
            current_block = []
    if current_block: blocks.append(current_block)

    dense_timeline = {}
    max_tick = 0

    for block in blocks:
        block_len = 0
        for line in block:
            try:
                header, content = line.split('|')[:2]
                octave_idx = int(header)
                row_base = (octave_idx + 1) * 12

                for i, char in enumerate(content):
                    tick = max_tick + i
                    lower = char.lower()
                    if lower in NOTE_NAMES:
                        offset = NOTE_NAMES[lower]
                        if char.isupper(): offset += 1
                        midi_note = row_base + offset
                        if tick not in dense_timeline: dense_timeline[tick] = set()
                        dense_timeline[tick].add(midi_note)
                    block_len = max(block_len, i + 1)
            except: pass
        max_tick += block_len

    steps = []
    sorted_ticks = sorted(dense_timeline.keys())
    if not sorted_ticks: return []

    for i in range(len(sorted_ticks)):
        current_tick = sorted_ticks[i]
        notes = dense_timeline[current_tick]
        if i + 1 < len(sorted_ticks):
            duration = sorted_ticks[i+1] - current_tick
        else:
            duration = 4
        steps.append({'notes': sorted(list(notes)), 'duration': duration}) # Sort notes for consistency
    return steps

def format_sequence(sequence):
    """Converts MIDI sequence to Key String representation."""
    output_lines = []
    output_lines.append(f"--- KEYMAP EXPORT (Base Octave: {BASE_OCTAVE}) ---")
    output_lines.append(f"{'STEP':<6} | {'KEYS':<15} | {'DURATION':<10} | {'STATUS'}")
    output_lines.append("-" * 50)

    current_base = BASE_OCTAVE

    for i, step in enumerate(sequence):
        notes = step['notes']
        duration = step['duration']

        display_keys = []
        status_flags = []

        # Check if we need to suggest an octave shift
        # Simple logic: If ALL notes are out of range in the same direction
        low_count = 0
        high_count = 0

        for note in notes:
            offset = note - current_base
            if offset < 0: low_count += 1
            elif offset > 28: high_count += 1

        # Insert Shift Instruction if needed
        if low_count == len(notes):
            output_lines.append(f"{' ':6} | {'<< SHIFT DOWN':<15} | {' ':10} | {'ADJUST'}")
            current_base -= 12
        elif high_count == len(notes):
            output_lines.append(f"{' ':6} | {'SHIFT UP >>':<15} | {' ':10} | {'ADJUST'}")
            current_base += 12

        # Now map keys based on (potentially adjusted) base
        for note in notes:
            offset = note - current_base
            if offset in OFFSET_TO_KEY:
                display_keys.append(OFFSET_TO_KEY[offset].upper())
            elif offset < 0:
                display_keys.append("?")
                status_flags.append("LOW")
            else:
                display_keys.append("?")
                status_flags.append("HIGH")

        key_str = "+".join(display_keys)
        status_str = ", ".join(status_flags) if status_flags else "OK"

        # Formatting specific hold vs tap
        dur_label = f"Hold ({duration})" if duration > 2 else "Tap"

        output_lines.append(f"{i+1:<6} | {key_str:<15} | {dur_label:<10} | {status_str}")

    return "\n".join(output_lines)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python tab_exporter.py <filename.txt>")
        sys.exit(1)

    filename = sys.argv[1]
    try:
        with open(filename, 'r') as f:
            raw_tab = f.read()

        sequence = parse_tab(raw_tab)
        result = format_sequence(sequence)
        print(result)

    except FileNotFoundError:
        print(f"Error: File {filename} not found.")

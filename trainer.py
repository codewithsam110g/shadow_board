import os
import sys
import time

# --- 1. CONFIG ---
if os.path.exists('/usr/share/alsa/alsa.conf'):
    os.environ['ALSA_CONFIG_PATH'] = '/usr/share/alsa/alsa.conf'

import pygame
import pygame.midi

# --- 2. MAPS ---
KEY_TO_OFFSET = {
    'z': 0, 's': 1, 'x': 2, 'd': 3, 'c': 4, 'v': 5, 'g': 6, 'b': 7, 'h': 8, 'n': 9, 'j': 10, 'm': 11,
    'q': 12, '2': 13, 'w': 14, '3': 15, 'e': 16, 'r': 17, '5': 18, 't': 19, '6': 20, 'y': 21, '7': 22, 'u': 23,
    'i': 24, '9': 25, 'o': 26, '0': 27, 'p': 28
}
OFFSET_TO_KEY = {v: k for k, v in KEY_TO_OFFSET.items()}
NOTE_NAMES = {'c': 0, 'd': 2, 'e': 4, 'f': 5, 'g': 7, 'a': 9, 'b': 11}

# --- 3. PARSER ---
def parse_tab_with_duration(raw_text):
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
        steps.append({'notes': notes, 'duration': duration})
    return steps

# --- 4. FORMATTER ---
def get_label_for_step(step_data, base_octave):
    """Returns string like 'Z4' or 'Q+W8' and a color status."""
    notes = step_data['notes']
    duration = step_data['duration']

    keys = []
    status = "OK"

    for note in notes:
        offset = note - base_octave
        if offset in OFFSET_TO_KEY:
            keys.append(OFFSET_TO_KEY[offset].upper())
        elif offset < 0:
            status = "LOW"
        else:
            status = "HIGH"

    if not keys:
        text = "?"
    elif status == "LOW":
        text = "LOW"
    elif status == "HIGH":
        text = "HIGH"
    else:
        # Join keys and append duration
        # Example: "Z" + "4" -> "Z4"
        text = "+".join(keys) + str(duration)

    return text, status, keys

# --- 5. RENDERER ---
def draw_hud(screen, W, H, fonts, current_step, sequence, base_octave, notes_to_hit, sustain_progress=None):
    screen.fill((20, 20, 30))
    font_main, font_queue, font_small = fonts

    # Define Layout
    CENTER_X = W // 2 - 50 # Slightly left to make room for queue
    QUEUE_START_X = CENTER_X + 180
    QUEUE_SPACING = 140
    Y_POS = H // 2 - 50

    # --- DRAW QUEUE (FUTURE NOTES) ---
    # We draw 5 future notes to the right
    for i in range(5):
        idx = current_step + (i + 1)
        if idx < len(sequence):
            text, status, _ = get_label_for_step(sequence[idx], base_octave)

            # Fade color based on distance
            brightness = 200 - (i * 30)
            if brightness < 50: brightness = 50

            color = (brightness, brightness, brightness)
            if status != "OK": color = (brightness, 50, 50) # Red tint if out of range

            # Position: Right side moving left
            pos_x = QUEUE_START_X + (i * QUEUE_SPACING)

            # Draw Arrow connector
            if i < 4:
                pygame.draw.line(screen, (50,50,50), (pos_x - 20, Y_POS+30), (pos_x - 60, Y_POS+30), 4)

            lbl = font_queue.render(text, True, color)
            screen.blit(lbl, (pos_x, Y_POS))

    # --- DRAW CURRENT NOTE (ACTIVE) ---
    curr_data = sequence[current_step]
    text, status, raw_keys = get_label_for_step(curr_data, base_octave)

    # Determine Main Color
    if status == "LOW":
        text = "SHIFT DOWN!"
        main_color = (255, 50, 50)
    elif status == "HIGH":
        text = "SHIFT UP!"
        main_color = (255, 50, 50)
    elif sustain_progress is not None:
        main_color = (0, 255, 100) # Green (Holding)
    else:
        main_color = (255, 255, 255)
        # Check Sharps
        if any(k in ['S','D','G','H','J','2','3','5','6','7'] for k in raw_keys):
            main_color = (255, 100, 100)

    # Draw Main Text
    lbl_main = font_main.render(text, True, main_color)
    screen.blit(lbl_main, (CENTER_X - lbl_main.get_width()//2, Y_POS - 20))

    # Draw "Active" Box around it
    box_rect = (CENTER_X - 100, Y_POS - 40, 200, 120)
    pygame.draw.rect(screen, main_color, box_rect, 4, border_radius=10)

    # --- DRAW PROGRESS BAR ---
    # The bar is now BELOW the active note
    bar_w = 200
    bar_h = 10
    bar_x = CENTER_X - bar_w//2
    bar_y = Y_POS + 100

    # BG
    pygame.draw.rect(screen, (50,50,50), (bar_x, bar_y, bar_w, bar_h))

    if sustain_progress is not None:
        # Fill (Drain effect)
        fill_w = bar_w * (1.0 - sustain_progress)
        pygame.draw.rect(screen, (0,255,100), (bar_x, bar_y, fill_w, bar_h))
    else:
        # Static full bar
        pygame.draw.rect(screen, (100,100,100), (bar_x, bar_y, bar_w, bar_h))

    # --- INFO TEXT ---
    info = f"Step {current_step+1}/{len(sequence)} | Base Octave: {base_octave}"
    screen.blit(font_small.render(info, True, (80,80,80)), (20, H-40))

def main():
    pygame.init()
    pygame.midi.init()

    try:
        player = pygame.midi.Output(2, 0)
        player.set_instrument(1)
    except: return

    RAW_TAB = """
3|c---D---f--D--f-f---A-G-gf|
4|--------------c-----------|
3|-g----g---A------f--D-A---|
    """
    if len(sys.argv) > 1:
        with open(sys.argv[1], 'r') as f: RAW_TAB = f.read()

    sequence = parse_tab_with_duration(RAW_TAB)

    W, H = 1000, 400 # Wider screen for the queue
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Piano Hero: Arch Edition")

    fonts = (
        pygame.font.SysFont("monospace", 80, bold=True), # Main
        pygame.font.SysFont("monospace", 50, bold=True), # Queue
        pygame.font.SysFont("monospace", 20)             # Small
    )

    current_step = 0
    base_octave = 48
    notes_to_hit = set(sequence[current_step]['notes'])
    step_duration = sequence[current_step]['duration']

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False

            if event.type == pygame.KEYDOWN:
                key = pygame.key.name(event.key)
                if key == 'up': base_octave += 12
                elif key == 'down': base_octave -= 12
                elif key == 'escape': running = False
                elif key in KEY_TO_OFFSET:
                    played = base_octave + KEY_TO_OFFSET[key]
                    player.note_on(played, 127)
                    if played in notes_to_hit: notes_to_hit.remove(played)

            if event.type == pygame.KEYUP:
                 if pygame.key.name(event.key) in KEY_TO_OFFSET:
                     n = base_octave + KEY_TO_OFFSET[pygame.key.name(event.key)]
                     player.note_off(n, 127)

        if len(notes_to_hit) == 0:
            # SUSTAIN ANIMATION
            ticks = step_duration * 1.5
            for i in range(int(ticks)):
                progress = i / ticks
                for e in pygame.event.get():
                    if e.type == pygame.QUIT: running = False; break

                draw_hud(screen, W, H, fonts, current_step, sequence, base_octave, notes_to_hit, progress)
                pygame.display.flip()
                time.sleep(0.05)

            current_step += 1
            if current_step >= len(sequence): break
            notes_to_hit = set(sequence[current_step]['notes'])
            step_duration = sequence[current_step]['duration']

        draw_hud(screen, W, H, fonts, current_step, sequence, base_octave, notes_to_hit, None)
        pygame.display.flip()

    player.close()
    pygame.midi.quit()
    pygame.quit()

if __name__ == '__main__':
    main()

import pygame
import pygame.midi

pygame.init()
pygame.midi.init()

count = pygame.midi.get_count()
print(f"Pygame found {count} devices.\n")

print("ID  |  Interface  |  Name")
print("-" * 30)

for i in range(count):
    info = pygame.midi.get_device_info(i)
    # info format: (interface, name, input, output, opened)
    interf = info[0].decode('utf-8')
    name = info[1].decode('utf-8')
    is_output = info[3]

    # We only care about Output devices
    if is_output:
        print(f"{i}   |  {interf}       |  {name}")

pygame.midi.quit()

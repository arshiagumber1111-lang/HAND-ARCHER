
import cv2
import mp_solutions_compat
import mediapipe as mp
import pygame
import os
import sys
import math
import random

pygame.init()

# ---------------- SETTINGS ----------------

WIDTH, HEIGHT = 1280, 720
GAME_TIME = 60
TOTAL_ARROWS = 10

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("HAND-ARCHER | Fantasy Archery Arena")

clock = pygame.time.Clock()

font = pygame.font.Font(None, 38)
big_font = pygame.font.Font(None, 65)
small_font = pygame.font.Font(None, 30)

WHITE = (255, 255, 255)
GOLD = (255, 190, 60)
PURPLE = (190, 100, 255)
CYAN = (70, 220, 255)
GREEN = (70, 255, 120)
RED = (255, 70, 70)

# ---------------- BACKGROUND ----------------

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

background_path = os.path.join(
    BASE_DIR, "assets", "fantasy_background.png"
)

background = pygame.image.load(background_path)
background = pygame.transform.scale(background, (WIDTH, HEIGHT))

# ---------------- SOUND EFFECTS ----------------

SOUND_DIR = os.path.join(BASE_DIR, "assets", "sounds")

# Sound is optional: the game will still run if audio cannot initialize
# or an individual sound file is missing.
try:
    if not pygame.mixer.get_init():
        pygame.mixer.init()
    pygame.mixer.set_num_channels(8)
except pygame.error as error:
    print("Audio could not be initialized:", error)

def load_sound(filename, volume=0.65):
    sound_path = os.path.join(SOUND_DIR, filename)
    try:
        sound = pygame.mixer.Sound(sound_path)
        sound.set_volume(volume)
        return sound
    except (pygame.error, FileNotFoundError) as error:
        print(f"Sound not loaded ({filename}): {error}")
        return None

def play_sound(sound):
    if sound is not None and pygame.mixer.get_init():
        try:
            sound.play()
        except pygame.error:
            pass

bow_pull_sound = load_sound("bow_pull.wav", 0.45)
arrow_shoot_sound = load_sound("arrow_shoot.wav", 0.65)
target_hit_sound = load_sound("target_hit.wav", 0.70)
arrow_miss_sound = load_sound("arrow_miss.wav", 0.55)

# ---------------- WEBCAM ----------------

camera = cv2.VideoCapture(0)

if not camera.isOpened():
    print("Webcam not detected!")
    pygame.quit()
    sys.exit()

# ---------------- MEDIAPIPE ----------------

mp_hands = mp.solutions.hands

hands = mp_hands.Hands(
    max_num_hands=1,
    min_detection_confidence=0.7,
    min_tracking_confidence=0.7
)

# ---------------- GAME POSITIONS ----------------

bow_x, bow_y = 190, 360
target_x, target_y = 1080, 360

PINCH_THRESHOLD = 0.075
STABLE_FRAMES = 3

gesture_candidate = "NONE"
gesture_frames = 0
stable_gesture = "NONE"

bow_loaded = False
arrow_ready = True
reload_at = None

pull_amount = 0
pinch_start_x = None

charge_started_at = None
power_level = 0

fist_was_active = False
aim_angle = 0

# ---------------- GAME DATA ----------------

arrows = []
particles = []

score = 0
hits = 0
misses = 0
arrows_left = TOTAL_ARROWS

hit_message = ""
hit_message_timer = 0

game_start_time = pygame.time.get_ticks()
game_over = False

running = True


# ---------------- DRAW BOW ----------------

def draw_bow(surface, pull_distance):

    points = []

    for i in range(41):
        t = i / 40
        y = -110 + t * 220
        x = 45 * math.sin(t * math.pi)

        points.append((
            int(bow_x + x),
            int(bow_y + y)
        ))

    pygame.draw.lines(surface, GOLD, False, points, 9)

    top = (bow_x, bow_y - 110)
    bottom = (bow_x, bow_y + 110)

    pull_x = int(pull_distance)
    middle = (bow_x - pull_x, bow_y)

    pygame.draw.line(surface, WHITE, top, middle, 2)
    pygame.draw.line(surface, WHITE, middle, bottom, 2)


# ---------------- DRAW ARROW ----------------

def draw_arrow(surface, x, y, angle, color=GOLD):

    length = 95

    end_x = x + math.cos(angle) * length
    end_y = y + math.sin(angle) * length

    start = (int(x), int(y))
    end = (int(end_x), int(end_y))

    pygame.draw.line(surface, color, start, end, 5)

    pygame.draw.circle(
        surface,
        CYAN,
        (
            int(x + math.cos(angle) * 12),
            int(y + math.sin(angle) * 12)
        ),
        5
    )

    head_size = 15

    left = (
        end_x - head_size * math.cos(angle - 0.5),
        end_y - head_size * math.sin(angle - 0.5)
    )

    right = (
        end_x - head_size * math.cos(angle + 0.5),
        end_y - head_size * math.sin(angle + 0.5)
    )

    pygame.draw.polygon(surface, WHITE, [end, left, right])


# ---------------- DRAW POWER BAR ----------------

def draw_power_bar(surface, power):

    bar_x, bar_y = 30, 300
    bar_width, bar_height = 220, 18

    pygame.draw.rect(
        surface,
        (35, 30, 45),
        (bar_x, bar_y, bar_width, bar_height),
        border_radius=8
    )

    fill_width = int(
        bar_width * max(0, min(100, power)) / 100
    )

    if fill_width > 0:
        pygame.draw.rect(
            surface,
            GOLD,
            (bar_x, bar_y, fill_width, bar_height),
            border_radius=8
        )

    pygame.draw.rect(
        surface,
        WHITE,
        (bar_x, bar_y, bar_width, bar_height),
        2,
        border_radius=8
    )


# ---------------- DRAW TARGET ----------------

def draw_target(surface):

    colors = [
        (100, 20, 35),
        (230, 180, 70),
        (160, 35, 55),
        (245, 220, 160)
    ]

    radii = [65, 50, 34, 17]

    for color, radius in zip(colors, radii):

        pygame.draw.circle(
            surface,
            color,
            (target_x, target_y),
            radius
        )

    pygame.draw.circle(
        surface,
        GOLD,
        (target_x, target_y),
        65,
        3
    )

    # Soft outer magical ring.
    pulse = 4 + int((math.sin(pygame.time.get_ticks() / 220) + 1) * 3)

    pygame.draw.circle(
        surface,
        (150, 100, 255),
        (target_x, target_y),
        72 + pulse,
        2
    )


# ---------------- VISUAL EFFECTS ----------------

def create_burst(x, y, color, count=18):
    """Create small glowing particles for release and target-hit effects."""

    for _ in range(count):
        angle = random.uniform(0, math.tau)
        speed = random.uniform(2.0, 7.0)

        particles.append({
            "x": float(x),
            "y": float(y),
            "vx": math.cos(angle) * speed,
            "vy": math.sin(angle) * speed,
            "life": random.randint(16, 30),
            "max_life": 30,
            "color": color,
            "radius": random.randint(2, 5)
        })


def update_and_draw_particles(surface):

    for particle in particles[:]:

        particle["x"] += particle["vx"]
        particle["y"] += particle["vy"]

        particle["vx"] *= 0.94
        particle["vy"] *= 0.94

        particle["life"] -= 1

        if particle["life"] <= 0:
            particles.remove(particle)
            continue

        fade = particle["life"] / particle["max_life"]
        radius = max(1, int(particle["radius"] * fade))

        pygame.draw.circle(
            surface,
            particle["color"],
            (int(particle["x"]), int(particle["y"])),
            radius
        )


def draw_arrow_trail(surface, trail, color):
    """Draw a fading trail behind an arrow."""

    if len(trail) < 2:
        return

    for i in range(1, len(trail)):

        fade = i / len(trail)
        width = max(1, int(7 * fade))

        trail_color = (
            int(color[0] * fade),
            int(color[1] * fade),
            int(color[2] * fade)
        )

        pygame.draw.line(
            surface,
            trail_color,
            (int(trail[i - 1][0]), int(trail[i - 1][1])),
            (int(trail[i][0]), int(trail[i][1])),
            width
        )


# ---------------- SHOOT ARROW ----------------

def shoot_arrow(angle, power=50):

    global arrows_left, arrow_ready, power_level, reload_at

    if game_over or arrows_left <= 0 or not arrow_ready:
        return

    power = max(0, min(100, power))

    play_sound(arrow_shoot_sound)

    speed = 12 + (power / 100) * 12

    arrows.append({
        "x": float(bow_x + 60),
        "y": float(bow_y),
        "vx": math.cos(angle) * speed,
        "vy": math.sin(angle) * speed,
        "trail": []
    })

    # Magical release burst.
    create_burst(bow_x + 60, bow_y, CYAN, 12)

    arrows_left -= 1
    arrow_ready = False
    reload_at = None
    power_level = 0

    print("ARROW FIRED! POWER:", int(power), "%")
    print("ARROWS LEFT:", arrows_left)


# ---------------- REGISTER HIT ----------------

def register_hit(distance):

    global score, hits, hit_message, hit_message_timer

    if distance <= 17:

        points = 50
        hit_message = "BULLSEYE! +50"

    elif distance <= 34:

        points = 30
        hit_message = "GREAT HIT! +30"

    else:

        points = 10
        hit_message = "TARGET HIT! +10"

    score += points
    hits += 1

    play_sound(target_hit_sound)

    # Golden spark burst at the target on every successful hit.
    create_burst(target_x, target_y, GOLD, 28)
    create_burst(target_x, target_y, CYAN, 12)

    hit_message_timer = 60

    print(hit_message)
    print("CURRENT SCORE:", score)


# ---------------- RESTART GAME ----------------

def restart_game():

    global arrows, particles, score, hits, misses
    global arrows_left, game_start_time, game_over

    global bow_loaded, arrow_ready, reload_at
    global pull_amount, pinch_start_x
    global charge_started_at, power_level
    global fist_was_active

    global hit_message, hit_message_timer

    global gesture_candidate
    global gesture_frames
    global stable_gesture

    arrows = []
    particles = []

    score = 0
    hits = 0
    misses = 0

    arrows_left = TOTAL_ARROWS

    game_start_time = pygame.time.get_ticks()
    game_over = False

    bow_loaded = False
    arrow_ready = True
    reload_at = None

    pull_amount = 0
    pinch_start_x = None

    charge_started_at = None
    power_level = 0

    fist_was_active = False

    hit_message = ""
    hit_message_timer = 0

    gesture_candidate = "NONE"
    gesture_frames = 0
    stable_gesture = "NONE"

    print("NEW GAME STARTED!")


# ---------------- MENU AND HIGH SCORE ----------------

MENU = "MENU"
INSTRUCTIONS = "INSTRUCTIONS"
PLAYING = "PLAYING"

game_state = MENU
high_score_file = os.path.join(BASE_DIR, "high_score.txt")
high_score = 0
high_score_saved = False

try:
    if os.path.exists(high_score_file):
        with open(high_score_file, "r", encoding="utf-8") as score_file:
            high_score = int(score_file.read().strip() or 0)
except (ValueError, OSError):
    high_score = 0


def save_high_score(value):
    try:
        with open(high_score_file, "w", encoding="utf-8") as score_file:
            score_file.write(str(value))
    except OSError as error:
        print("High score could not be saved:", error)


def draw_menu_button(label, rect, mouse_position):
    button_color = (75, 42, 120)
    border_color = GOLD
    if rect.collidepoint(mouse_position):
        button_color = (115, 65, 175)
        border_color = CYAN
    pygame.draw.rect(screen, button_color, rect, border_radius=14)
    pygame.draw.rect(screen, border_color, rect, 3, border_radius=14)
    text_surface = font.render(label, True, WHITE)
    screen.blit(text_surface, text_surface.get_rect(center=rect.center))


def draw_menu():
    screen.blit(background, (0, 0))
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((5, 3, 20, 175))
    screen.blit(shade, (0, 0))

    title = pygame.font.Font(None, 100).render("HAND-ARCHER", True, GOLD)
    subtitle = small_font.render("AI GESTURE CONTROLLED ARCHERY", True, CYAN)
    screen.blit(title, title.get_rect(center=(WIDTH // 2, 145)))
    screen.blit(subtitle, subtitle.get_rect(center=(WIDTH // 2, 210)))

    mouse = pygame.mouse.get_pos()
    play_rect = pygame.Rect(WIDTH // 2 - 160, 285, 320, 65)
    instructions_rect = pygame.Rect(WIDTH // 2 - 160, 375, 320, 65)
    exit_rect = pygame.Rect(WIDTH // 2 - 160, 465, 320, 65)
    draw_menu_button("PLAY GAME", play_rect, mouse)
    draw_menu_button("HOW TO PLAY", instructions_rect, mouse)
    draw_menu_button("EXIT", exit_rect, mouse)

    best = big_font.render(f"HIGH SCORE: {high_score}", True, GOLD)
    screen.blit(best, best.get_rect(center=(WIDTH // 2, 590)))
    return play_rect, instructions_rect, exit_rect


def draw_instructions():
    screen.blit(background, (0, 0))
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((5, 3, 20, 195))
    screen.blit(shade, (0, 0))

    title = big_font.render("HOW TO PLAY", True, GOLD)
    screen.blit(title, title.get_rect(center=(WIDTH // 2, 105)))

    instructions = [
        "1. Show one hand in front of the webcam.",
        "2. Point your INDEX FINGER to aim at the target.",
        "3. PINCH your thumb and index finger to pull the bow.",
        "4. Hold the pinch to charge shooting power.",
        "5. OPEN your palm to release the arrow.",
        "6. Make a CLOSED FIST to reload the next arrow.",
        "7. SPACE = keyboard backup shot     Q = quit",
        "Bullseye: 50 points | Inner ring: 30 | Outer ring: 10"
    ]
    y = 190
    for line in instructions:
        rendered = small_font.render(line, True, WHITE)
        screen.blit(rendered, rendered.get_rect(center=(WIDTH // 2, y)))
        y += 48

    back_rect = pygame.Rect(WIDTH // 2 - 150, 590, 300, 60)
    draw_menu_button("BACK TO MENU", back_rect, pygame.mouse.get_pos())
    return back_rect


# ---------------- GAME START ----------------

print("--------------------------------")
print("HAND-ARCHER STARTED")
print("FIST = Reload arrow")
print("PINCH = Pull bow and charge power")
print("OPEN PALM = Shoot")
print("VISUAL EFFECTS = Arrow trails and target-hit sparks")
print("SPACE = Keyboard backup shooting")
print("R = Restart after game over")
print("Q = Exit")
print("--------------------------------")


# ---------------- MAIN LOOP ----------------

while running:

    # The timer starts only when PLAY GAME is selected.
    if game_state == PLAYING:
        elapsed_seconds = (pygame.time.get_ticks() - game_start_time) // 1000
        time_left = max(0, GAME_TIME - elapsed_seconds)
    else:
        time_left = GAME_TIME

    # ---------------- EVENTS ----------------
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_q:
                running = False
            elif event.key == pygame.K_r and game_state == PLAYING and game_over:
                restart_game()
                high_score_saved = False
            elif event.key == pygame.K_SPACE and game_state == PLAYING and not game_over:
                shoot_arrow(aim_angle, 50)
            elif event.key == pygame.K_ESCAPE:
                if game_state == INSTRUCTIONS:
                    game_state = MENU
                elif game_state == PLAYING and game_over:
                    game_state = MENU
                    game_over = False

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mouse_position = event.pos

            if game_state == MENU:
                play_rect = pygame.Rect(WIDTH // 2 - 160, 285, 320, 65)
                instructions_rect = pygame.Rect(WIDTH // 2 - 160, 375, 320, 65)
                exit_rect = pygame.Rect(WIDTH // 2 - 160, 465, 320, 65)
                if play_rect.collidepoint(mouse_position):
                    restart_game()
                    high_score_saved = False
                    game_state = PLAYING
                elif instructions_rect.collidepoint(mouse_position):
                    game_state = INSTRUCTIONS
                elif exit_rect.collidepoint(mouse_position):
                    running = False

            elif game_state == INSTRUCTIONS:
                back_rect = pygame.Rect(WIDTH // 2 - 150, 590, 300, 60)
                if back_rect.collidepoint(mouse_position):
                    game_state = MENU

            elif game_state == PLAYING and game_over:
                main_menu_rect = pygame.Rect(WIDTH // 2 - 150, 590, 300, 55)
                if main_menu_rect.collidepoint(mouse_position):
                    game_state = MENU
                    game_over = False

    # ---------------- CAMERA ----------------
    # Keep the webcam initialized, but only use gestures during gameplay.
    success, frame = camera.read()
    if not success:
        screen.fill((10, 8, 20))
        warning = font.render("WEBCAM FRAME NOT AVAILABLE", True, RED)
        screen.blit(warning, warning.get_rect(center=(WIDTH // 2, HEIGHT // 2)))
        pygame.display.flip()
        clock.tick(30)
        continue

    frame = cv2.flip(frame, 1)
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = hands.process(rgb_frame)

    if game_state == MENU:
        draw_menu()

    elif game_state == INSTRUCTIONS:
        draw_instructions()

    elif game_state == PLAYING:
        # Automatically make the next arrow ready shortly after the previous
        # arrow reaches the target or leaves the screen.
        if (
            not game_over
            and not arrow_ready
            and reload_at is not None
            and pygame.time.get_ticks() >= reload_at
            and arrows_left > 0
        ):
            arrow_ready = True
            reload_at = None
            print("NEXT ARROW READY!")

        screen.blit(background, (0, 0))
        raw_gesture = "NONE"

        # ---------------- HAND TRACKING ----------------

        if results.multi_hand_landmarks and not game_over:

            hand = results.multi_hand_landmarks[0]
            landmarks = hand.landmark

            index = landmarks[8]
            thumb = landmarks[4]

            finger_x = int(index.x * WIDTH)
            finger_y = int(index.y * HEIGHT)

            distance = math.hypot(
                index.x - thumb.x,
                index.y - thumb.y
            )

            # ROBUST GESTURE DETECTION

            wrist = landmarks[0]

            finger_pairs = [
                (8, 6),
                (12, 10),
                (16, 14),
                (20, 18)
            ]

            extended_fingers = 0
            curled_fingers = 0

            for tip_id, pip_id in finger_pairs:

                tip = landmarks[tip_id]
                pip = landmarks[pip_id]

                tip_distance = math.hypot(
                    tip.x - wrist.x,
                    tip.y - wrist.y
                )

                pip_distance = math.hypot(
                    pip.x - wrist.x,
                    pip.y - wrist.y
                )

                if tip_distance > pip_distance * 1.08:
                    extended_fingers += 1

                elif tip_distance < pip_distance * 1.02:
                    curled_fingers += 1

            open_palm = extended_fingers >= 3
            closed_fist = curled_fingers >= 3

            # PINCH HAS PRIORITY

            if distance < PINCH_THRESHOLD:

                raw_gesture = "PINCH"

            elif closed_fist:

                raw_gesture = "FIST"

            elif open_palm:

                raw_gesture = "OPEN"

            # AIMING

            aim_angle = math.atan2(
                finger_y - bow_y,
                max(finger_x - bow_x, 1)
            )

            aim_angle = max(-0.8, min(0.8, aim_angle))

            pygame.draw.circle(
                screen,
                PURPLE,
                (finger_x, finger_y),
                17,
                3
            )

        # ---------------- GESTURE STABILIZATION ----------------

        if not game_over:

            if raw_gesture == gesture_candidate:

                gesture_frames += 1

            else:

                gesture_candidate = raw_gesture
                gesture_frames = 1

            if gesture_frames >= STABLE_FRAMES:

                stable_gesture = gesture_candidate

            # FIST = RELOAD

            if stable_gesture == "FIST":

                if not fist_was_active:

                    if not arrow_ready and arrows_left > 0:

                        arrow_ready = True
                        reload_at = None
                        print("ARROW RELOADED!")

                    elif arrow_ready:

                        print("ARROW ALREADY LOADED!")

                    else:

                        print("NO ARROWS LEFT!")

                    bow_loaded = False
                    pull_amount = 0
                    pinch_start_x = None

                    charge_started_at = None
                    power_level = 0

                fist_was_active = True

            else:

                fist_was_active = False

            # PINCH = PULL AND CHARGE

            if stable_gesture == "PINCH" and arrow_ready:

                if not bow_loaded:

                    play_sound(bow_pull_sound)

                    pinch_start_x = finger_x
                    pull_amount = 35

                    charge_started_at = pygame.time.get_ticks()
                    power_level = 0

                bow_loaded = True

                if pinch_start_x is not None:

                    pull_amount = max(
                        35,
                        min(120, 35 + pinch_start_x - finger_x)
                    )

                if charge_started_at is not None:

                    charge_elapsed = (
                        pygame.time.get_ticks() - charge_started_at
                    )

                    power_level = min(
                        100,
                        int(charge_elapsed / 15)
                    )

            # OPEN PALM = SHOOT

            elif (
                stable_gesture == "OPEN"
                and bow_loaded
                and arrow_ready
            ):

                shoot_arrow(aim_angle, power_level)

                bow_loaded = False
                pull_amount = 0
                pinch_start_x = None

                charge_started_at = None
                power_level = 0

                stable_gesture = "NONE"
                gesture_candidate = "NONE"
                gesture_frames = 0

            elif stable_gesture == "NONE" and not bow_loaded:

                pull_amount = 0
                charge_started_at = None
                power_level = 0

        # ---------------- DRAW GAME ----------------

        draw_target(screen)

        draw_bow(screen, pull_amount)

        if arrow_ready:

            draw_arrow(
                screen,
                bow_x + 55 - pull_amount,
                bow_y,
                aim_angle,
                CYAN if bow_loaded else GOLD
            )

        # ---------------- ARROW MOVEMENT ----------------

        for arrow in arrows[:]:

            previous_x = arrow["x"]
            previous_y = arrow["y"]

            # Store previous positions for the glowing trail.
            arrow["trail"].append((previous_x, previous_y))

            if len(arrow["trail"]) > 12:
                arrow["trail"].pop(0)

            arrow["x"] += arrow["vx"]
            arrow["y"] += arrow["vy"]

            # Draw trail behind arrow.
            draw_arrow_trail(screen, arrow["trail"], CYAN)

            draw_arrow(
                screen,
                arrow["x"],
                arrow["y"],
                math.atan2(
                    arrow["vy"],
                    arrow["vx"]
                )
            )

            speed = math.hypot(
                arrow["vx"],
                arrow["vy"]
            )

            unit_x = arrow["vx"] / speed
            unit_y = arrow["vy"] / speed

            previous_along = (
                (target_x - previous_x) * unit_x
                + (target_y - previous_y) * unit_y
            )

            current_along = (
                (target_x - arrow["x"]) * unit_x
                + (target_y - arrow["y"]) * unit_y
            )

            if previous_along > 0 and current_along <= 0:

                perpendicular_distance = abs(
                    (target_x - arrow["x"]) * unit_y
                    - (target_y - arrow["y"]) * unit_x
                )

                if perpendicular_distance <= 65:

                    register_hit(perpendicular_distance)

                else:

                    misses += 1
                    play_sound(arrow_miss_sound)
                    print("MISSED! Total misses:", misses)

                arrows.remove(arrow)
                if arrows_left > 0 and not arrow_ready:
                    reload_at = pygame.time.get_ticks() + 500
                continue

            if (
                arrow["x"] > WIDTH + 100
                or arrow["x"] < -100
                or arrow["y"] < -100
                or arrow["y"] > HEIGHT + 100
            ):

                misses += 1
                play_sound(arrow_miss_sound)
                arrows.remove(arrow)
                if arrows_left > 0 and not arrow_ready:
                    reload_at = pygame.time.get_ticks() + 500

        # ---------------- PARTICLE ANIMATIONS ----------------

        update_and_draw_particles(screen)

        # ---------------- GAME OVER CHECK ----------------

        if (
            time_left <= 0
            or (arrows_left <= 0 and len(arrows) == 0)
        ):

            game_over = True
            bow_loaded = False

        # ---------------- HUD ----------------

        screen.blit(
            font.render(f"SCORE: {score}", True, GOLD),
            (30, 25)
        )

        screen.blit(
            font.render(f"HITS: {hits}", True, GREEN),
            (30, 70)
        )

        screen.blit(
            font.render(f"MISSES: {misses}", True, RED),
            (30, 115)
        )

        screen.blit(
            font.render(
                f"ARROWS: {arrows_left}/{TOTAL_ARROWS}",
                True,
                WHITE
            ),
            (30, 160)
        )

        timer_color = RED if time_left <= 10 else WHITE

        screen.blit(
            font.render(
                f"TIME: {time_left}s",
                True,
                timer_color
            ),
            (30, 205)
        )

        if bow_loaded:

            status = f"CHARGING: {power_level}%"

        elif arrow_ready:

            status = "ARROW READY"

        elif reload_at is not None:

            status = "NEXT ARROW LOADING..."

        else:

            status = "MAKE A FIST TO RELOAD"

        screen.blit(
            font.render(
                status,
                True,
                GREEN if bow_loaded else WHITE
            ),
            (30, 250)
        )

        draw_power_bar(screen, power_level)

        gesture_text = small_font.render(
            f"GESTURE: {stable_gesture}",
            True,
            CYAN
        )

        screen.blit(gesture_text, (30, 330))

        if hit_message_timer > 0:

            message = big_font.render(
                hit_message,
                True,
                GOLD
            )

            screen.blit(
                message,
                (target_x - 130, target_y - 110)
            )

            hit_message_timer -= 1

        screen.blit(
            small_font.render(
                "FIST: RELOAD | PINCH: CHARGE | OPEN PALM: SHOOT | SPACE: BACKUP | Q: EXIT",
                True,
                WHITE
            ),
            (25, HEIGHT - 40)
        )

        # ---------------- GAME OVER SCREEN ----------------

        if game_over:

            overlay = pygame.Surface(
                (WIDTH, HEIGHT),
                pygame.SRCALPHA
            )

            overlay.fill((0, 0, 0, 190))
            screen.blit(overlay, (0, 0))

            title = big_font.render(
                "GAME OVER",
                True,
                GOLD
            )

            final_score = font.render(
                f"FINAL SCORE: {score}",
                True,
                WHITE
            )

            final_hits = font.render(
                f"HITS: {hits}",
                True,
                GREEN
            )

            final_misses = font.render(
                f"MISSES: {misses}",
                True,
                RED
            )

            restart_text = font.render(
                "PRESS R TO PLAY AGAIN",
                True,
                CYAN
            )

            exit_text = small_font.render(
                "PRESS Q TO EXIT",
                True,
                WHITE
            )

            screen.blit(
                title,
                title.get_rect(center=(WIDTH // 2, 220))
            )

            screen.blit(
                final_score,
                final_score.get_rect(center=(WIDTH // 2, 310))
            )

            screen.blit(
                final_hits,
                final_hits.get_rect(center=(WIDTH // 2, 365))
            )

            screen.blit(
                final_misses,
                final_misses.get_rect(center=(WIDTH // 2, 415))
            )

            screen.blit(
                restart_text,
                restart_text.get_rect(center=(WIDTH // 2, 500))
            )

            screen.blit(
                exit_text,
                exit_text.get_rect(center=(WIDTH // 2, 550))
            )

        if game_over and not high_score_saved:
            if score > high_score:
                high_score = score
                save_high_score(high_score)
                print("NEW HIGH SCORE:", high_score)
            high_score_saved = True

        if game_over:
            # Keep the menu button visible for the entire game-over screen.
            main_menu_rect = pygame.Rect(WIDTH // 2 - 150, 590, 300, 55)
            draw_menu_button("MAIN MENU", main_menu_rect, pygame.mouse.get_pos())

    pygame.display.flip()
    clock.tick(30)


# ---------------- CLEANUP ----------------

camera.release()
hands.close()
pygame.quit()

print("--------------------------------")
print("HAND-ARCHER CLOSED!")
print("FINAL SCORE:", score)
print("HITS:", hits)
print("MISSES:", misses)
print("--------------------------------")

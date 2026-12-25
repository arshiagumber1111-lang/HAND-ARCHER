import cv2
import mp_solutions_compat
import mediapipe as mp
import pygame
import os
import sys
import math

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

PINCH_THRESHOLD = 0.075  # normalized landmark distance; works across camera sizes
STABLE_FRAMES = 2

gesture_candidate = "NONE"
gesture_frames = 0
stable_gesture = "NONE"

bow_loaded = False
pull_amount = 0
pinch_start_x = None
aim_angle = 0

# ---------------- GAME DATA ----------------

arrows = []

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
            surface, color,
            (target_x, target_y), radius
        )

    pygame.draw.circle(
        surface, GOLD,
        (target_x, target_y), 65, 3
    )


# ---------------- SHOOT ARROW ----------------

def shoot_arrow(angle):

    global arrows_left

    if game_over or arrows_left <= 0:
        return

    arrows.append({
        "x": float(bow_x + 60),
        "y": float(bow_y),
        "vx": math.cos(angle) * 18,
        "vy": math.sin(angle) * 18
    })

    arrows_left -= 1

    print("ARROW FIRED!")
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
    hit_message_timer = 60

    print(hit_message)
    print("CURRENT SCORE:", score)


# ---------------- RESTART GAME ----------------

def restart_game():

    global arrows, score, hits, misses
    global arrows_left, game_start_time, game_over
    global bow_loaded, pull_amount, pinch_start_x, hit_message, hit_message_timer
    global gesture_candidate, gesture_frames, stable_gesture

    arrows = []

    score = 0
    hits = 0
    misses = 0

    arrows_left = TOTAL_ARROWS

    game_start_time = pygame.time.get_ticks()
    game_over = False

    bow_loaded = False
    pull_amount = 0
    pinch_start_x = None

    hit_message = ""
    hit_message_timer = 0

    gesture_candidate = "NONE"
    gesture_frames = 0
    stable_gesture = "NONE"

    print("NEW GAME STARTED!")


# ---------------- GAME START ----------------

print("--------------------------------")
print("HAND-ARCHER STARTED")
print("PINCH = Pull bow")
print("OPEN PALM = Shoot")
print("SPACE = Keyboard backup shooting")
print("R = Restart after game over")
print("Q = Exit")
print("--------------------------------")


# ---------------- MAIN LOOP ----------------

while running:

    # Timer

    elapsed_seconds = (
        pygame.time.get_ticks() - game_start_time
    ) // 1000

    time_left = max(0, GAME_TIME - elapsed_seconds)

    # ---------------- EVENTS ----------------

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            running = False

        if event.type == pygame.KEYDOWN:

            if event.key == pygame.K_q:
                running = False

            if event.key == pygame.K_r and game_over:
                restart_game()

            if event.key == pygame.K_SPACE and not game_over:
                shoot_arrow(aim_angle)

    # ---------------- CAMERA ----------------

    success, frame = camera.read()

    if not success:
        continue

    frame = cv2.flip(frame, 1)

    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = hands.process(rgb_frame)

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

        thumb_x = int(thumb.x * WIDTH)
        thumb_y = int(thumb.y * HEIGHT)

        distance = math.hypot(index.x - thumb.x, index.y - thumb.y)

        open_palm = (
            landmarks[8].y < landmarks[6].y
            and landmarks[12].y < landmarks[10].y
            and landmarks[16].y < landmarks[14].y
            and landmarks[20].y < landmarks[18].y
        )

        if distance < PINCH_THRESHOLD:
            raw_gesture = "PINCH"

        elif open_palm:
            raw_gesture = "OPEN"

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

        # Pinch pulls the bowstring. Moving the pinched fingers left
        # increases the draw distance, so the string and arrow visibly move.
        if stable_gesture == "PINCH":
            if not bow_loaded:
                pinch_start_x = finger_x
                pull_amount = 35  # visible draw as soon as pinch is detected

            bow_loaded = True

            if pinch_start_x is not None:
                pull_amount = max(35, min(120, 35 + pinch_start_x - finger_x))

        # Open palm releases the arrow.
        elif stable_gesture == "OPEN" and bow_loaded:
            shoot_arrow(aim_angle)
            bow_loaded = False
            pull_amount = 0
            pinch_start_x = None

            stable_gesture = "NONE"
            gesture_candidate = "NONE"
            gesture_frames = 0

        # If the hand leaves the pinch pose, return the string to rest.
        elif stable_gesture == "NONE" and not bow_loaded:
            pull_amount = 0

    # ---------------- DRAW GAME ----------------

    draw_target(screen)
    draw_bow(screen, pull_amount)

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

        arrow["x"] += arrow["vx"]
        arrow["y"] += arrow["vy"]

        draw_arrow(
            screen,
            arrow["x"],
            arrow["y"],
            math.atan2(arrow["vy"], arrow["vx"])
        )

        speed = math.hypot(arrow["vx"], arrow["vy"])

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
                print("MISSED! Total misses:", misses)

            arrows.remove(arrow)
            continue

        if (
            arrow["x"] > WIDTH + 100
            or arrow["x"] < -100
            or arrow["y"] < -100
            or arrow["y"] > HEIGHT + 100
        ):
            misses += 1
            arrows.remove(arrow)

    # ---------------- GAME OVER CHECK ----------------

    if time_left <= 0 or (arrows_left <= 0 and len(arrows) == 0):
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
        font.render(f"ARROWS: {arrows_left}/{TOTAL_ARROWS}", True, WHITE),
        (30, 160)
    )

    timer_color = RED if time_left <= 10 else WHITE

    screen.blit(
        font.render(f"TIME: {time_left}s", True, timer_color),
        (30, 205)
    )

    status = f"BOW PULLED: {pull_amount}px" if bow_loaded else "READY TO SHOOT"

    screen.blit(
        font.render(status, True, GREEN if bow_loaded else WHITE),
        (30, 250)
    )

    if hit_message_timer > 0:

        message = big_font.render(hit_message, True, GOLD)

        screen.blit(
            message,
            (target_x - 130, target_y - 110)
        )

        hit_message_timer -= 1

    screen.blit(
        small_font.render(
            "PINCH: PULL | OPEN PALM: SHOOT | SPACE: BACKUP | Q: EXIT",
            True,
            WHITE
        ),
        (25, HEIGHT - 40)
    )

    # ---------------- GAME OVER SCREEN ----------------

    if game_over:

        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 190))
        screen.blit(overlay, (0, 0))

        title = big_font.render("GAME OVER", True, GOLD)
        final_score = font.render(f"FINAL SCORE: {score}", True, WHITE)
        final_hits = font.render(f"HITS: {hits}", True, GREEN)
        final_misses = font.render(f"MISSES: {misses}", True, RED)
        restart_text = font.render("PRESS R TO PLAY AGAIN", True, CYAN)
        exit_text = small_font.render("PRESS Q TO EXIT", True, WHITE)

        screen.blit(title, title.get_rect(center=(WIDTH // 2, 220)))
        screen.blit(final_score, final_score.get_rect(center=(WIDTH // 2, 310)))
        screen.blit(final_hits, final_hits.get_rect(center=(WIDTH // 2, 365)))
        screen.blit(final_misses, final_misses.get_rect(center=(WIDTH // 2, 415)))
        screen.blit(restart_text, restart_text.get_rect(center=(WIDTH // 2, 500)))
        screen.blit(exit_text, exit_text.get_rect(center=(WIDTH // 2, 550)))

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







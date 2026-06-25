import pygame
import math
import random

# Initialize Pygame
pygame.init()

# Get screen dimensions
info = pygame.display.Info()
WIDTH, HEIGHT = info.current_w, info.current_h

# Create window
screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("Reptile Interactive Cursor")

# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

# Clock for controlling frame rate
clock = pygame.time.Clock()


class Segment:
    def __init__(self, parent, size, angle, range_val, stiffness):
        self.is_segment = True
        self.parent = parent
        if hasattr(parent, 'children'):
            parent.children.append(self)
        self.children = []
        self.size = size
        self.rel_angle = angle
        self.def_angle = angle
        self.abs_angle = parent.abs_angle + angle
        self.range = range_val
        self.stiffness = stiffness
        self.x = 0
        self.y = 0
        self.update_relative(False, True)

    def update_relative(self, iterate, flex):
        # Normalize angle
        self.rel_angle = self.rel_angle - 2 * math.pi * math.floor(
            (self.rel_angle - self.def_angle) / (2 * math.pi) + 0.5
        )

        if flex:
            self.rel_angle = min(
                self.def_angle + self.range / 2,
                max(
                    self.def_angle - self.range / 2,
                    (self.rel_angle - self.def_angle) / self.stiffness + self.def_angle
                )
            )

        self.abs_angle = self.parent.abs_angle + self.rel_angle
        self.x = self.parent.x + math.cos(self.abs_angle) * self.size
        self.y = self.parent.y + math.sin(self.abs_angle) * self.size

        if iterate:
            for child in self.children:
                child.update_relative(iterate, flex)

    def draw(self, surface, iterate):
        pygame.draw.line(surface, WHITE, (self.parent.x, self.parent.y), (self.x, self.y), 1)
        if iterate:
            for child in self.children:
                child.draw(surface, True)

    def follow(self, iterate):
        x = self.parent.x
        y = self.parent.y
        dist = math.sqrt((self.x - x) ** 2 + (self.y - y) ** 2)
        if dist > 0:
            self.x = x + self.size * (self.x - x) / dist
            self.y = y + self.size * (self.y - y) / dist
        self.abs_angle = math.atan2(self.y - y, self.x - x)
        self.rel_angle = self.abs_angle - self.parent.abs_angle
        self.update_relative(False, True)

        if iterate:
            for child in self.children:
                child.follow(True)


class LimbSystem:
    def __init__(self, end, length, speed, creature):
        self.end = end
        self.length = max(1, length)
        self.creature = creature
        self.speed = speed
        creature.systems.append(self)
        self.nodes = []

        node = end
        for i in range(length):
            self.nodes.insert(0, node)
            node = node.parent
            if not hasattr(node, 'is_segment') or not node.is_segment:
                self.length = i + 1
                break

        self.hip = self.nodes[0].parent

    def move_to(self, x, y):
        self.nodes[0].update_relative(True, True)
        dist = math.sqrt((x - self.end.x) ** 2 + (y - self.end.y) ** 2)
        length = max(0, dist - self.speed)

        for i in range(len(self.nodes) - 1, -1, -1):
            node = self.nodes[i]
            ang = math.atan2(node.y - y, node.x - x)
            node.x = x + length * math.cos(ang)
            node.y = y + length * math.sin(ang)
            x = node.x
            y = node.y
            length = node.size

        for i, node in enumerate(self.nodes):
            node.abs_angle = math.atan2(node.y - node.parent.y, node.x - node.parent.x)
            node.rel_angle = node.abs_angle - node.parent.abs_angle
            for child_node in node.children:
                if child_node not in self.nodes:
                    child_node.update_relative(True, False)

    def update(self, x, y):
        self.move_to(x, y)


class LegSystem(LimbSystem):
    def __init__(self, end, length, speed, creature):
        super().__init__(end, length, speed, creature)
        self.goal_x = end.x
        self.goal_y = end.y
        self.step = 0  # 0: stand still, 1: move forward
        self.forwardness = 0

        # For foot goal placement
        self.reach = 0.9 * math.sqrt(
            (self.end.x - self.hip.x) ** 2 + (self.end.y - self.hip.y) ** 2
        )
        rel_angle = self.creature.abs_angle - math.atan2(
            self.end.y - self.hip.y, self.end.x - self.hip.x
        )
        rel_angle -= 2 * math.pi * math.floor(rel_angle / (2 * math.pi) + 0.5)
        self.swing = -rel_angle + (1 if rel_angle < 0 else -1) * math.pi / 2
        self.swing_offset = self.creature.abs_angle - self.hip.abs_angle

    def update(self, x, y):
        self.move_to(self.goal_x, self.goal_y)

        if self.step == 0:
            dist = math.sqrt(
                (self.end.x - self.goal_x) ** 2 + (self.end.y - self.goal_y) ** 2
            )
            if dist > 1:
                self.step = 1
                self.goal_x = (
                    self.hip.x +
                    self.reach * math.cos(self.swing + self.hip.abs_angle + self.swing_offset) +
                    (2 * random.random() - 1) * self.reach / 2
                )
                self.goal_y = (
                    self.hip.y +
                    self.reach * math.sin(self.swing + self.hip.abs_angle + self.swing_offset) +
                    (2 * random.random() - 1) * self.reach / 2
                )
        elif self.step == 1:
            theta = (
                math.atan2(self.end.y - self.hip.y, self.end.x - self.hip.x) -
                self.hip.abs_angle
            )
            dist = math.sqrt(
                (self.end.x - self.hip.x) ** 2 + (self.end.y - self.hip.y) ** 2
            )
            forwardness2 = dist * math.cos(theta)
            d_f = self.forwardness - forwardness2
            self.forwardness = forwardness2
            if d_f * d_f < 1:
                self.step = 0
                self.goal_x = self.hip.x + (self.end.x - self.hip.x)
                self.goal_y = self.hip.y + (self.end.y - self.hip.y)


class Creature:
    def __init__(self, x, y, angle, f_accel, f_fric, f_res, f_thresh,
                 r_accel, r_fric, r_res, r_thresh):
        self.x = x
        self.y = y
        self.abs_angle = angle
        self.f_speed = 0
        self.f_accel = f_accel
        self.f_fric = f_fric
        self.f_res = f_res
        self.f_thresh = f_thresh
        self.r_speed = 0
        self.r_accel = r_accel
        self.r_fric = r_fric
        self.r_res = r_res
        self.r_thresh = r_thresh
        self.children = []
        self.systems = []
        self.speed = 0

    def follow(self, x, y, surface):
        dist = math.sqrt((self.x - x) ** 2 + (self.y - y) ** 2)
        angle = math.atan2(y - self.y, x - self.x)

        # Update forward
        accel = self.f_accel
        if len(self.systems) > 0:
            standing = sum(1 for s in self.systems if s.step == 0)
            accel *= standing / len(self.systems)

        if dist > self.f_thresh:
            self.f_speed += accel
        self.f_speed *= 1 - self.f_res
        self.speed = max(0, self.f_speed - self.f_fric)

        # Update rotation
        dif = self.abs_angle - angle
        dif -= 2 * math.pi * math.floor(dif / (2 * math.pi) + 0.5)
        if abs(dif) > self.r_thresh and dist > self.f_thresh:
            self.r_speed -= self.r_accel * (1 if dif > 0 else -1)
        self.r_speed *= 1 - self.r_res
        if abs(self.r_speed) > self.r_fric:
            self.r_speed -= self.r_fric * (1 if self.r_speed > 0 else -1)
        else:
            self.r_speed = 0

        # Update position
        self.abs_angle += self.r_speed
        self.abs_angle -= 2 * math.pi * math.floor(self.abs_angle / (2 * math.pi) + 0.5)
        self.x += self.speed * math.cos(self.abs_angle)
        self.y += self.speed * math.sin(self.abs_angle)

        self.abs_angle += math.pi
        for child in self.children:
            child.follow(True)
        for system in self.systems:
            system.update(x, y)
        self.abs_angle -= math.pi

        self.draw(surface, True)

    def draw(self, surface, iterate):
        r = 4
        # Draw arc (body)
        start_angle = math.pi / 4 + self.abs_angle
        end_angle = 7 * math.pi / 4 + self.abs_angle

        # Draw arc using points
        points = []
        for i in range(20):
            a = start_angle + (end_angle - start_angle) * i / 19
            px = self.x + r * math.cos(a)
            py = self.y + r * math.sin(a)
            points.append((px, py))

        if len(points) > 1:
            pygame.draw.lines(surface, WHITE, False, points, 1)

        # Draw nose
        p1 = (
            self.x + r * math.cos(7 * math.pi / 4 + self.abs_angle),
            self.y + r * math.sin(7 * math.pi / 4 + self.abs_angle)
        )
        p2 = (
            self.x + r * math.cos(self.abs_angle) * math.sqrt(2),
            self.y + r * math.sin(self.abs_angle) * math.sqrt(2)
        )
        p3 = (
            self.x + r * math.cos(math.pi / 4 + self.abs_angle),
            self.y + r * math.sin(math.pi / 4 + self.abs_angle)
        )
        pygame.draw.line(surface, WHITE, p1, p2, 1)
        pygame.draw.line(surface, WHITE, p2, p3, 1)

        if iterate:
            for child in self.children:
                child.draw(surface, True)


def setup_lizard(size, legs, tail):
    s = size
    critter = Creature(
        WIDTH / 2, HEIGHT / 2, 0,
        s * 10, s * 2, 0.5, 16,
        0.5, 0.085, 0.5, 0.3
    )

    spinal = critter

    # Neck
    for i in range(6):
        spinal = Segment(spinal, s * 4, 0, math.pi * 2 / 3, 1.1)
        for ii in [-1, 1]:
            node = Segment(spinal, s * 3, ii, 0.1, 2)
            for iii in range(3):
                node = Segment(node, s * 0.1, -ii * 0.1, 0.1, 2)

    # Torso and legs
    for i in range(legs):
        if i > 0:
            # Vertebrae and ribs
            for ii in range(6):
                spinal = Segment(spinal, s * 4, 0, 1.571, 1.5)
                for iii in [-1, 1]:
                    node = Segment(spinal, s * 3, iii * 1.571, 0.1, 1.5)
                    for iv in range(3):
                        node = Segment(node, s * 3, -iii * 0.3, 0.1, 2)

        # Legs and shoulders
        for ii in [-1, 1]:
            node = Segment(spinal, s * 12, ii * 0.785, 0, 8)  # Hip
            node = Segment(node, s * 16, -ii * 0.785, 6.28, 1)  # Humerus
            node = Segment(node, s * 16, ii * 1.571, math.pi, 2)  # Forearm
            # Fingers
            for iii in range(4):
                Segment(node, s * 4, (iii / 3 - 0.5) * 1.571, 0.1, 4)
            LegSystem(node, 3, s * 12, critter)

    # Tail
    for i in range(tail):
        spinal = Segment(spinal, s * 4, 0, math.pi * 2 / 3, 1.1)
        for ii in [-1, 1]:
            node = Segment(spinal, s * 3, ii, 0.1, 2)
            for iii in range(3):
                node = Segment(node, s * 3 * (tail - i) / tail, -ii * 0.1, 0.1, 2)

    return critter


def main():
    global WIDTH, HEIGHT, screen

    # Create creature with random leg count
    leg_num = random.randint(1, 12)
    critter = setup_lizard(
        8 / math.sqrt(leg_num),
        leg_num,
        random.randint(4, 4 + leg_num * 8)
    )

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_SPACE:
                    # Regenerate creature on space
                    leg_num = random.randint(1, 12)
                    critter = setup_lizard(
                        8 / math.sqrt(leg_num),
                        leg_num,
                        random.randint(4, 4 + leg_num * 8)
                    )
            elif event.type == pygame.VIDEORESIZE:
                WIDTH, HEIGHT = event.w, event.h
                screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)

        # Get mouse position
        mouse_x, mouse_y = pygame.mouse.get_pos()

        # Clear screen
        screen.fill(BLACK)

        # Update and draw creature
        critter.follow(mouse_x, mouse_y, screen)

        # Update display
        pygame.display.flip()

        # Cap at 30 FPS (similar to original 33ms interval)
        clock.tick(30)

    pygame.quit()


if __name__ == "__main__":
    main()

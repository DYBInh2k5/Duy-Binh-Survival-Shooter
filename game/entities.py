from __future__ import annotations

import math
import random
from typing import ClassVar

import pygame
import pygame.sprite

from game.settings import (
    CYAN,
    DASH_COOLDOWN_MS,
    DASH_DURATION_MS,
    DASH_SPEED,
    GREEN,
    HEIGHT,
    ORANGE,
    PLAYER_IFRAME_MS,
    PLAYER_MAX_HP,
    PLAYER_SIZE,
    PLAYER_SPEED,
    RED,
    WEAPONS,
    WHITE,
    WIDTH,
    ZOMBIE_TYPES,
    resource_path,
)


def load_sprite(rel_path: str, size: tuple[int, int], fallback_color: tuple[int, int, int]) -> pygame.Surface:
    try:
        img = pygame.image.load(resource_path(rel_path)).convert_alpha()
        return pygame.transform.smoothscale(img, size)
    except Exception:
        surf = pygame.Surface(size, pygame.SRCALPHA)
        pygame.draw.circle(surf, fallback_color, (size[0] // 2, size[1] // 2), min(size) // 2 - 2)
        pygame.draw.circle(surf, WHITE, (size[0] // 2, size[1] // 2), min(size) // 2 - 2, 2)
        return surf


class Player(pygame.sprite.Sprite):
    def __init__(self) -> None:
        super().__init__()
        self.base_image = load_sprite("Assets/player.png", (PLAYER_SIZE, PLAYER_SIZE), GREEN)
        self.image = self.base_image.copy()
        self.pos = pygame.math.Vector2(WIDTH / 2, HEIGHT / 2)
        self.rect = self.image.get_rect(center=(int(self.pos.x), int(self.pos.y)))
        self.hitbox = pygame.Rect(0, 0, PLAYER_SIZE - 14, PLAYER_SIZE - 14)
        self.hitbox.center = self.rect.center

        self.hp = PLAYER_MAX_HP
        self.max_hp = PLAYER_MAX_HP
        self.weapon = "pistol"
        self.weapon_timer_ms = 0

        self.last_shot_ms = 0
        self.hurt_until_ms = 0
        self.dashing_until_ms = 0
        self.dash_ready_ms = 0
        self.dash_dir = pygame.math.Vector2(1, 0)
        self.angle = 0.0

    def update_state(self, dt: float, now_ms: int, mouse_pos: tuple[int, int]) -> None:
        keys = pygame.key.get_pressed()
        move = pygame.math.Vector2(0, 0)
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            move.x -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            move.x += 1
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            move.y -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            move.y += 1

        if move.length_squared() > 0:
            move = move.normalize()

        if now_ms < self.dashing_until_ms:
            self.pos += self.dash_dir * DASH_SPEED * dt
        else:
            self.pos += move * PLAYER_SPEED * dt

        half = PLAYER_SIZE / 2
        self.pos.x = max(half, min(WIDTH - half, self.pos.x))
        self.pos.y = max(half, min(HEIGHT - half, self.pos.y))

        # Expire temporary weapon upgrades
        if self.weapon != "pistol" and now_ms > self.weapon_timer_ms:
            self.weapon = "pistol"

        # Aim toward mouse
        aim = pygame.math.Vector2(mouse_pos) - self.pos
        if aim.length_squared() > 0:
            self.angle = math.degrees(math.atan2(-aim.y, aim.x))

        self.image = pygame.transform.rotate(self.base_image, self.angle)
        if now_ms < self.hurt_until_ms and (now_ms // 80) % 2 == 0:
            self.image = self.image.copy()
            self.image.set_alpha(120)

        self.rect = self.image.get_rect(center=(int(self.pos.x), int(self.pos.y)))
        self.hitbox.center = self.rect.center

    def try_dash(self, now_ms: int) -> bool:
        if now_ms < self.dash_ready_ms:
            return False
        keys = pygame.key.get_pressed()
        move = pygame.math.Vector2(0, 0)
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            move.x -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            move.x += 1
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            move.y -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            move.y += 1
        if move.length_squared() > 0:
            self.dash_dir = move.normalize()
        else:
            rad = math.radians(-self.angle)
            self.dash_dir = pygame.math.Vector2(math.cos(rad), math.sin(rad))
        self.dashing_until_ms = now_ms + DASH_DURATION_MS
        self.dash_ready_ms = now_ms + DASH_COOLDOWN_MS
        self.hurt_until_ms = max(self.hurt_until_ms, now_ms + DASH_DURATION_MS)
        return True

    def take_damage(self, amount: int, now_ms: int) -> bool:
        if now_ms < self.hurt_until_ms:
            return False
        self.hp = max(0, self.hp - amount)
        self.hurt_until_ms = now_ms + PLAYER_IFRAME_MS
        return True

    def equip_weapon(self, weapon_key: str, now_ms: int, duration_ms: int = 12000) -> None:
        self.weapon = weapon_key
        self.weapon_timer_ms = now_ms + duration_ms


class Zombie(pygame.sprite.Sprite):
    _cached_images: ClassVar[dict[str, pygame.Surface]] = {}

    def __init__(self, kind: str, wave: int) -> None:
        super().__init__()
        cfg = ZOMBIE_TYPES[kind]
        self.kind = kind
        size = int(cfg["size"])
        if kind not in Zombie._cached_images:
            base = load_sprite("Assets/zombie.png", (size, size), cfg["color"])
            if kind == "runner":
                tinted = base.copy()
                tinted.fill((255, 190, 120, 255), special_flags=pygame.BLEND_RGBA_MULT)
                base = tinted
            elif kind == "tank":
                tinted = base.copy()
                tinted.fill((210, 140, 255, 255), special_flags=pygame.BLEND_RGBA_MULT)
                base = tinted
            Zombie._cached_images[kind] = base

        self.base_image = Zombie._cached_images[kind]
        self.image = self.base_image.copy()

        # Spawn just outside screen edges
        side = random.choice(["left", "right", "top", "bottom"])
        margin = 36
        if side == "left":
            x, y = -margin, random.randint(0, HEIGHT)
        elif side == "right":
            x, y = WIDTH + margin, random.randint(0, HEIGHT)
        elif side == "top":
            x, y = random.randint(0, WIDTH), -margin
        else:
            x, y = random.randint(0, WIDTH), HEIGHT + margin

        self.pos = pygame.math.Vector2(x, y)
        self.rect = self.image.get_rect(center=(int(x), int(y)))
        self.hitbox = pygame.Rect(0, 0, size - 10, size - 10)
        self.hitbox.center = self.rect.center

        wave_hp_bonus = (wave - 1) // 3
        self.max_hp = int(cfg["hp"]) + (wave_hp_bonus if kind != "runner" else 0)
        self.hp = self.max_hp
        self.base_speed = float(cfg["speed"]) * (1.0 + min(0.5, (wave - 1) * 0.04))
        self.damage = int(cfg["damage"])
        self.score_value = int(cfg["score"])
        self.hit_flash_ms = 0

    def update_zombie(self, dt: float, target_pos: pygame.math.Vector2, speed_mult: float, now_ms: int) -> None:
        direction = target_pos - self.pos
        if direction.length_squared() > 0:
            direction = direction.normalize()
        self.pos += direction * self.base_speed * speed_mult * dt

        angle = math.degrees(math.atan2(-direction.y, direction.x))
        self.image = pygame.transform.rotate(self.base_image, angle)
        if now_ms < self.hit_flash_ms:
            flash = self.image.copy()
            flash.fill((255, 255, 255, 180), special_flags=pygame.BLEND_RGBA_ADD)
            self.image = flash

        self.rect = self.image.get_rect(center=(int(self.pos.x), int(self.pos.y)))
        self.hitbox.center = self.rect.center

    def hit(self, damage: int, now_ms: int) -> bool:
        self.hp -= damage
        self.hit_flash_ms = now_ms + 90
        return self.hp <= 0


class Bullet(pygame.sprite.Sprite):
    def __init__(self, pos: tuple[float, float], direction: pygame.math.Vector2, weapon_key: str) -> None:
        super().__init__()
        cfg = WEAPONS[weapon_key]
        r = int(cfg["radius"])
        self.image = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(self.image, cfg["color"], (r + 1, r + 1), r)
        pygame.draw.circle(self.image, WHITE, (r + 1, r + 1), max(1, r - 2))

        self.pos = pygame.math.Vector2(pos)
        self.rect = self.image.get_rect(center=(int(self.pos.x), int(self.pos.y)))
        self.speed = float(cfg["bullet_speed"])
        self.damage = int(cfg["damage"])
        self.direction = direction.normalize() if direction.length_squared() > 0 else pygame.math.Vector2(1, 0)

    def update(self, dt: float = 1 / 60) -> None:
        self.pos += self.direction * self.speed * dt
        self.rect.center = (int(self.pos.x), int(self.pos.y))
        if self.pos.x < -30 or self.pos.x > WIDTH + 30 or self.pos.y < -30 or self.pos.y > HEIGHT + 30:
            self.kill()


class Pickup(pygame.sprite.Sprite):
    LABELS: ClassVar[dict[str, tuple[str, tuple[int, int, int]]]] = {
        "medkit": ("+HP", GREEN),
        "bomb": ("BOMB", RED),
        "rapid": ("SMG", CYAN),
        "shotgun": ("SHOTGUN", ORANGE),
    }

    def __init__(self, pos: tuple[float, float], kind: str, now_ms: int) -> None:
        super().__init__()
        self.kind = kind
        self.expires_ms = now_ms + 11000
        label, color = self.LABELS[kind]

        self.image = pygame.Surface((30, 30), pygame.SRCALPHA)
        pygame.draw.rect(self.image, (20, 24, 32), (0, 0, 30, 30), border_radius=7)
        pygame.draw.rect(self.image, color, (0, 0, 30, 30), width=2, border_radius=7)
        font = pygame.font.Font(None, 16)
        txt = font.render(label[:4], True, color)
        self.image.blit(txt, txt.get_rect(center=(15, 15)))
        self.rect = self.image.get_rect(center=(int(pos[0]), int(pos[1])))


class Particle:
    def __init__(
        self,
        pos: tuple[float, float],
        vel: pygame.math.Vector2,
        color: tuple[int, int, int],
        radius: float,
        lifetime: float,
    ) -> None:
        self.pos = pygame.math.Vector2(pos)
        self.vel = vel
        self.color = color
        self.radius = radius
        self.lifetime = lifetime
        self.max_lifetime = lifetime

    def update(self, dt: float) -> bool:
        self.pos += self.vel * dt
        self.vel *= 0.92
        self.lifetime -= dt
        return self.lifetime > 0

    def draw(self, surf: pygame.Surface, offset: tuple[int, int]) -> None:
        alpha_ratio = max(0.0, self.lifetime / self.max_lifetime)
        r = max(1, int(self.radius * alpha_ratio))
        pygame.draw.circle(surf, self.color, (int(self.pos.x) + offset[0], int(self.pos.y) + offset[1]), r)


class FloatingText:
    def __init__(self, pos: tuple[float, float], text: str, color: tuple[int, int, int]) -> None:
        self.pos = pygame.math.Vector2(pos)
        self.text = text
        self.color = color
        self.lifetime = 0.75

    def update(self, dt: float) -> bool:
        self.pos.y -= 36 * dt
        self.lifetime -= dt
        return self.lifetime > 0

    def draw(self, surf: pygame.Surface, font: pygame.font.Font, offset: tuple[int, int]) -> None:
        rendered = font.render(self.text, True, self.color)
        surf.blit(rendered, rendered.get_rect(center=(int(self.pos.x) + offset[0], int(self.pos.y) + offset[1])))

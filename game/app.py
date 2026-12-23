from __future__ import annotations

import asyncio
import json
import math
import random
from pathlib import Path

import pygame

from game.audio import SoundManager
from game.entities import Bullet, FloatingText, Particle, Pickup, Player, Zombie
from game.settings import (
    BG_DARK,
    BOMB_COOLDOWN_MS,
    BOMB_INITIAL,
    CYAN,
    DARK_GRAY,
    DARK_RED,
    FPS,
    GRAY,
    GREEN,
    GRID_COLOR,
    HEIGHT,
    IS_WEB,
    ORANGE,
    RED,
    SLOW_COOLDOWN_MS,
    SLOW_DURATION_MS,
    SLOW_FACTOR,
    TITLE,
    WEAPONS,
    WHITE,
    WIDTH,
    YELLOW,
    resource_path,
)


class Game:
    def __init__(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()
        self.sound = SoundManager()

        self.font_xs = pygame.font.Font(None, 20)
        self.font_sm = pygame.font.Font(None, 26)
        self.font_md = pygame.font.Font(None, 36)
        self.font_lg = pygame.font.Font(None, 64)

        self.background = self._load_background()
        self.high_score = self._load_high_score()

        self.state = "MENU"  # MENU, PLAYING, PAUSED, GAME_OVER
        self.running = True
        self.shake_until_ms = 0
        self.shake_intensity = 0
        self.bomb_flash_until_ms = 0

        self.reset_run()

    def _load_background(self) -> pygame.Surface:
        try:
            img = pygame.image.load(resource_path("Assets/map.png")).convert()
            bg = pygame.transform.smoothscale(img, (WIDTH, HEIGHT))
            # Slight dark tint so bullets and UI pop clearly
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((10, 14, 20, 75))
            bg.blit(overlay, (0, 0))
            return bg
        except Exception:
            surf = pygame.Surface((WIDTH, HEIGHT))
            surf.fill(BG_DARK)
            for x in range(0, WIDTH, 48):
                pygame.draw.line(surf, GRID_COLOR, (x, 0), (x, HEIGHT))
            for y in range(0, HEIGHT, 48):
                pygame.draw.line(surf, GRID_COLOR, (0, y), (WIDTH, y))
            return surf

    def _load_high_score(self) -> int:
        if IS_WEB:
            try:
                import platform

                val = platform.window.localStorage.getItem("db_shooter_highscore")
                return int(val) if val else 0
            except Exception:
                return 0
        try:
            p = Path("highscore.json")
            if p.exists():
                data = json.loads(p.read_text(encoding="utf-8"))
                return int(data.get("high_score", 0))
        except Exception:
            pass
        return 0

    def _save_high_score(self) -> None:
        if IS_WEB:
            try:
                import platform

                platform.window.localStorage.setItem("db_shooter_highscore", str(self.high_score))
            except Exception:
                pass
            return
        try:
            Path("highscore.json").write_text(
                json.dumps({"high_score": self.high_score}),
                encoding="utf-8",
            )
        except Exception:
            pass

    def reset_run(self) -> None:
        self.player = Player()
        self.bullets: pygame.sprite.Group = pygame.sprite.Group()
        self.zombies: pygame.sprite.Group = pygame.sprite.Group()
        self.pickups: pygame.sprite.Group = pygame.sprite.Group()
        self.particles: list[Particle] = []
        self.floating_texts: list[FloatingText] = []

        self.score = 0
        self.kills = 0
        self.wave = 1
        self.wave_kills_target = 10
        self.wave_kills = 0

        self.bombs = BOMB_INITIAL
        self.bomb_ready_ms = 0
        self.slow_until_ms = 0
        self.slow_ready_ms = 0
        self.last_spawn_ms = pygame.time.get_ticks()
        self.mouse_held = False

    def trigger_shake(self, intensity: int, duration_ms: int, now_ms: int) -> None:
        self.shake_intensity = max(self.shake_intensity, intensity)
        self.shake_until_ms = max(self.shake_until_ms, now_ms + duration_ms)

    def spawn_particles(
        self,
        pos: tuple[float, float],
        color: tuple[int, int, int],
        count: int = 8,
        speed: float = 160.0,
    ) -> None:
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(speed * 0.3, speed)
            vel = pygame.math.Vector2(math.cos(ang) * spd, math.sin(ang) * spd)
            self.particles.append(
                Particle(pos, vel, color, random.uniform(2.5, 5.0), random.uniform(0.22, 0.45))
            )

    def shoot(self, now_ms: int) -> None:
        cfg = WEAPONS[self.player.weapon]
        if now_ms - self.player.last_shot_ms < cfg["cooldown_ms"]:
            return
        self.player.last_shot_ms = now_ms

        mx, my = pygame.mouse.get_pos()
        base_dir = pygame.math.Vector2(mx - self.player.pos.x, my - self.player.pos.y)
        if base_dir.length_squared() == 0:
            base_dir = pygame.math.Vector2(1, 0)
        else:
            base_dir = base_dir.normalize()

        pellets = int(cfg["pellets"])
        spread = float(cfg["spread_deg"])
        for _ in range(pellets):
            offset_deg = random.uniform(-spread / 2, spread / 2)
            bullet_dir = base_dir.rotate(offset_deg)
            muzzle = self.player.pos + bullet_dir * 22
            self.bullets.add(Bullet((muzzle.x, muzzle.y), bullet_dir, self.player.weapon))

        self.sound.play("shotgun" if self.player.weapon == "shotgun" else "shoot")

    def use_bomb(self, now_ms: int) -> None:
        if self.bombs <= 0 or now_ms < self.bomb_ready_ms:
            return
        self.bombs -= 1
        self.bomb_ready_ms = now_ms + BOMB_COOLDOWN_MS
        self.bomb_flash_until_ms = now_ms + 180
        self.trigger_shake(10, 280, now_ms)
        self.sound.play("bomb")

        killed = 0
        for z in list(self.zombies):
            self.spawn_particles((z.pos.x, z.pos.y), ORANGE, count=10, speed=220.0)
            self.score += z.score_value
            killed += 1
            z.kill()
        if killed > 0:
            self.kills += killed
            self.wave_kills += killed
            self.floating_texts.append(
                FloatingText((self.player.pos.x, self.player.pos.y - 36), f"BOOM! +{killed}", ORANGE)
            )
            self._check_wave_advance()

    def use_slow(self, now_ms: int) -> None:
        if now_ms < self.slow_ready_ms:
            return
        self.slow_until_ms = now_ms + SLOW_DURATION_MS
        self.slow_ready_ms = now_ms + SLOW_COOLDOWN_MS
        self.sound.play("slow")
        self.floating_texts.append(
            FloatingText((self.player.pos.x, self.player.pos.y - 36), "SLOW MOTION!", CYAN)
        )

    def _check_wave_advance(self) -> None:
        while self.wave_kills >= self.wave_kills_target:
            self.wave_kills -= self.wave_kills_target
            self.wave += 1
            self.wave_kills_target = int(10 + (self.wave - 1) * 5)
            self.floating_texts.append(
                FloatingText((WIDTH / 2, HEIGHT / 2 - 80), f"WAVE {self.wave}!", YELLOW)
            )

    def _spawn_zombie(self, now_ms: int) -> None:
        interval_ms = max(260, 1250 - (self.wave - 1) * 85)
        if now_ms - self.last_spawn_ms < interval_ms:
            return
        self.last_spawn_ms = now_ms

        roll = random.random()
        if self.wave >= 3 and roll < min(0.22, 0.08 + (self.wave - 3) * 0.02):
            kind = "tank"
        elif self.wave >= 2 and roll < 0.45:
            kind = "runner"
        else:
            kind = "normal"
        self.zombies.add(Zombie(kind, self.wave))

    def _maybe_drop_pickup(self, pos: tuple[float, float], now_ms: int) -> None:
        if random.random() > 0.16:
            return
        kind = random.choices(
            ["medkit", "rapid", "shotgun", "bomb"],
            weights=[0.38, 0.28, 0.22, 0.12],
            k=1,
        )[0]
        self.pickups.add(Pickup(pos, kind, now_ms))

    def handle_events(self, now_ms: int) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_m:
                    self.sound.toggle_mute()

                if self.state == "MENU":
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self.reset_run()
                        self.state = "PLAYING"
                elif self.state == "PLAYING":
                    if event.key in (pygame.K_ESCAPE, pygame.K_p):
                        self.state = "PAUSED"
                        self.mouse_held = False
                    elif event.key == pygame.K_b:
                        self.use_bomb(now_ms)
                    elif event.key == pygame.K_s and not (pygame.key.get_pressed()[pygame.K_w] or pygame.key.get_pressed()[pygame.K_a] or pygame.key.get_pressed()[pygame.K_d]):
                        # Q or E also triggers slow so S doesn't conflict with WASD down movement
                        pass
                    elif event.key in (pygame.K_q, pygame.K_e):
                        self.use_slow(now_ms)
                    elif event.key == pygame.K_LSHIFT and self.player.try_dash(now_ms):
                        self.spawn_particles((self.player.pos.x, self.player.pos.y), CYAN, count=8, speed=140.0)
                elif self.state == "PAUSED":
                    if event.key in (pygame.K_ESCAPE, pygame.K_p, pygame.K_RETURN):
                        self.state = "PLAYING"
                    elif event.key == pygame.K_r:
                        self.reset_run()
                        self.state = "PLAYING"
                elif self.state == "GAME_OVER" and event.key in (pygame.K_r, pygame.K_RETURN, pygame.K_SPACE):
                    self.reset_run()
                    self.state = "PLAYING"

            if self.state == "PLAYING":
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.mouse_held = True
                    self.shoot(now_ms)
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    self.mouse_held = False

    def update_playing(self, dt: float, now_ms: int) -> None:
        mouse_pos = pygame.mouse.get_pos()
        self.player.update_state(dt, now_ms, mouse_pos)

        keys = pygame.key.get_pressed()
        if self.mouse_held or keys[pygame.K_SPACE]:
            self.shoot(now_ms)

        self._spawn_zombie(now_ms)
        self.bullets.update(dt)

        speed_mult = SLOW_FACTOR if now_ms < self.slow_until_ms else 1.0
        for z in self.zombies:
            z.update_zombie(dt, self.player.pos, speed_mult, now_ms)

        # Bullet vs Zombie collisions
        for bullet in list(self.bullets):
            for z in list(self.zombies):
                if z.hitbox.colliderect(bullet.rect):
                    bullet.kill()
                    self.spawn_particles((bullet.pos.x, bullet.pos.y), YELLOW, count=4, speed=110.0)
                    if z.hit(bullet.damage, now_ms):
                        self.spawn_particles((z.pos.x, z.pos.y), RED, count=10, speed=180.0)
                        self.score += z.score_value
                        self.kills += 1
                        self.wave_kills += 1
                        self.floating_texts.append(
                            FloatingText((z.pos.x, z.pos.y - 16), f"+{z.score_value}", YELLOW)
                        )
                        self._maybe_drop_pickup((z.pos.x, z.pos.y), now_ms)
                        z.kill()
                        self._check_wave_advance()
                    else:
                        self.sound.play("hit")
                    break

        # Zombie vs Player collisions
        for z in self.zombies:
            if z.hitbox.colliderect(self.player.hitbox) and self.player.take_damage(z.damage, now_ms):
                self.sound.play("hurt")
                self.trigger_shake(7, 180, now_ms)
                self.spawn_particles((self.player.pos.x, self.player.pos.y), RED, count=12, speed=190.0)
                if self.player.hp <= 0:
                    if self.score > self.high_score:
                        self.high_score = self.score
                        self._save_high_score()
                    self.sound.play("gameover")
                    self.state = "GAME_OVER"
                    self.mouse_held = False
                    return

        # Pickups
        for p in list(self.pickups):
            if now_ms > p.expires_ms:
                p.kill()
                continue
            if p.rect.colliderect(self.player.hitbox):
                self.sound.play("pickup")
                if p.kind == "medkit":
                    self.player.hp = min(self.player.max_hp, self.player.hp + 30)
                    self.floating_texts.append(FloatingText((p.rect.centerx, p.rect.centery), "+30 HP", GREEN))
                elif p.kind == "bomb":
                    self.bombs += 1
                    self.floating_texts.append(FloatingText((p.rect.centerx, p.rect.centery), "+1 BOMB", RED))
                elif p.kind in ("rapid", "shotgun"):
                    self.player.equip_weapon(p.kind, now_ms)
                    wname = WEAPONS[p.kind]["name"]
                    self.floating_texts.append(FloatingText((p.rect.centerx, p.rect.centery), wname, CYAN))
                p.kill()

        self.particles = [pt for pt in self.particles if pt.update(dt)]
        self.floating_texts = [ft for ft in self.floating_texts if ft.update(dt)]

    def _draw_hud(self, now_ms: int) -> None:
        # Top bar panel
        panel = pygame.Surface((WIDTH, 60), pygame.SRCALPHA)
        panel.fill((12, 16, 24, 195))
        self.screen.blit(panel, (0, 0))

        # HP Bar
        hp_ratio = self.player.hp / self.player.max_hp
        pygame.draw.rect(self.screen, DARK_RED, (16, 14, 190, 18), border_radius=6)
        if hp_ratio > 0:
            bar_color = GREEN if hp_ratio > 0.4 else (ORANGE if hp_ratio > 0.2 else RED)
            pygame.draw.rect(self.screen, bar_color, (16, 14, int(190 * hp_ratio), 18), border_radius=6)
        pygame.draw.rect(self.screen, WHITE, (16, 14, 190, 18), width=1, border_radius=6)
        hp_txt = self.font_xs.render(f"HP {self.player.hp}/{self.player.max_hp}", True, WHITE)
        self.screen.blit(hp_txt, (22, 16))

        # Weapon indicator
        w_name = WEAPONS[self.player.weapon]["name"]
        w_txt = self.font_xs.render(f"Weapon: {w_name}", True, CYAN if self.player.weapon != "pistol" else GRAY)
        self.screen.blit(w_txt, (16, 37))

        # Center Wave & Score
        wave_txt = self.font_md.render(f"WAVE {self.wave}", True, YELLOW)
        self.screen.blit(wave_txt, wave_txt.get_rect(center=(WIDTH // 2, 20)))
        score_txt = self.font_sm.render(f"Score: {self.score}   Best: {max(self.high_score, self.score)}", True, WHITE)
        self.screen.blit(score_txt, score_txt.get_rect(center=(WIDTH // 2, 44)))

        # Right side skills
        dash_cd = max(0.0, (self.player.dash_ready_ms - now_ms) / 1000.0)
        slow_cd = max(0.0, (self.slow_ready_ms - now_ms) / 1000.0)
        dash_str = "READY" if dash_cd == 0 else f"{dash_cd:.1f}s"
        slow_str = "ACTIVE" if now_ms < self.slow_until_ms else ("READY" if slow_cd == 0 else f"{slow_cd:.1f}s")

        skills = [
            (f"[B] Bomb: {self.bombs}", ORANGE if self.bombs > 0 else GRAY),
            (f"[Q/E] Slow: {slow_str}", CYAN if slow_cd == 0 or now_ms < self.slow_until_ms else GRAY),
            (f"[Shift] Dash: {dash_str}", GREEN if dash_cd == 0 else GRAY),
        ]
        x_right = WIDTH - 16
        for i, (txt_str, col) in enumerate(skills):
            s = self.font_xs.render(txt_str, True, col)
            self.screen.blit(s, s.get_rect(topright=(x_right, 8 + i * 17)))

    def _draw_overlay(self, title: str, title_color: tuple[int, int, int], lines: list[str]) -> None:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 14, 22, 185))
        self.screen.blit(overlay, (0, 0))

        t_surf = self.font_lg.render(title, True, title_color)
        self.screen.blit(t_surf, t_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 90)))

        for i, line in enumerate(lines):
            l_surf = self.font_sm.render(line, True, WHITE)
            self.screen.blit(l_surf, l_surf.get_rect(center=(WIDTH // 2, HEIGHT // 2 - 15 + i * 32)))

    def render(self, now_ms: int) -> None:
        offset = (0, 0)
        if now_ms < self.shake_until_ms:
            offset = (
                random.randint(-self.shake_intensity, self.shake_intensity),
                random.randint(-self.shake_intensity, self.shake_intensity),
            )
        else:
            self.shake_intensity = 0

        self.screen.blit(self.background, offset)

        if now_ms < self.slow_until_ms:
            tint = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            tint.fill((20, 80, 130, 45))
            self.screen.blit(tint, (0, 0))

        for p in self.pickups:
            self.screen.blit(p.image, (p.rect.x + offset[0], p.rect.y + offset[1]))
        for b in self.bullets:
            self.screen.blit(b.image, (b.rect.x + offset[0], b.rect.y + offset[1]))
        for z in self.zombies:
            self.screen.blit(z.image, (z.rect.x + offset[0], z.rect.y + offset[1]))
            if z.hp < z.max_hp:
                bw = 30
                bx = z.rect.centerx - bw // 2 + offset[0]
                by = z.rect.top - 8 + offset[1]
                pygame.draw.rect(self.screen, DARK_GRAY, (bx, by, bw, 4))
                pygame.draw.rect(self.screen, RED, (bx, by, int(bw * (z.hp / z.max_hp)), 4))

        self.screen.blit(self.player.image, (self.player.rect.x + offset[0], self.player.rect.y + offset[1]))

        for pt in self.particles:
            pt.draw(self.screen, offset)
        for ft in self.floating_texts:
            ft.draw(self.screen, self.font_sm, offset)

        if now_ms < self.bomb_flash_until_ms:
            flash = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            flash.fill((255, 240, 200, 110))
            self.screen.blit(flash, (0, 0))

        self._draw_hud(now_ms)

        if self.state == "MENU":
            self._draw_overlay(
                "DUY BINH SURVIVAL",
                YELLOW,
                [
                    "Move: WASD / Arrows  |  Aim & Shoot: Mouse / Space",
                    "Skills: [Shift] Dash  |  [Q/E] Slow  |  [B] Bomb  |  [M] Mute",
                    f"Best Score: {self.high_score}",
                    "Press ENTER or SPACE to Start",
                ],
            )
        elif self.state == "PAUSED":
            self._draw_overlay(
                "PAUSED",
                CYAN,
                [
                    "Press ESC / P / ENTER to Resume",
                    "Press R to Restart",
                ],
            )
        elif self.state == "GAME_OVER":
            self._draw_overlay(
                "GAME OVER",
                RED,
                [
                    f"Final Score: {self.score}   |   Wave Reached: {self.wave}   |   Kills: {self.kills}",
                    f"Best Score: {self.high_score}",
                    "Press R, ENTER or SPACE to Play Again",
                ],
            )

        pygame.display.flip()

    async def run(self) -> None:
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            now_ms = pygame.time.get_ticks()

            self.handle_events(now_ms)
            if not self.running:
                break

            if self.state == "PLAYING":
                self.update_playing(dt, now_ms)

            self.render(now_ms)
            await asyncio.sleep(0)

        pygame.quit()

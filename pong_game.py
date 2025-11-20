import math
import random
import js
import asyncio
from pyodide.ffi import create_proxy

# --- Constantes ---
class GameConstants:
    WIDTH = 800
    HEIGHT = 600
    PADDLE_WIDTH = 15
    PADDLE_HEIGHT = 100
    BALL_RADIUS = 8
    PADDLE_SPEED = 7
    BALL_INITIAL_SPEED = 5
    MAX_SCORE = 5 # Reducido a 5 para probar más rápido, cámbialo si quieres

class Paddle:
    def __init__(self, x, y, is_ai=False):
        self.x = x
        self.y = y
        self.width = GameConstants.PADDLE_WIDTH
        self.height = GameConstants.PADDLE_HEIGHT
        self.dy = 0
        self.is_ai = is_ai

    def move(self):
        self.y += self.dy
        if self.y < 0: self.y = 0
        if self.y + self.height > GameConstants.HEIGHT:
            self.y = GameConstants.HEIGHT - self.height

    def update_ai(self, ball_y):
        paddle_center = self.y + self.height / 2
        if ball_y < paddle_center - 10:
            self.dy = -GameConstants.PADDLE_SPEED * 0.85
        elif ball_y > paddle_center + 10:
            self.dy = GameConstants.PADDLE_SPEED * 0.85
        else:
            self.dy = 0
        self.move()

    def draw(self, ctx):
        ctx.fillStyle = "white"
        ctx.fillRect(self.x, self.y, self.width, self.height)

class Ball:
    def __init__(self):
        self.radius = GameConstants.BALL_RADIUS
        self.x = GameConstants.WIDTH / 2
        self.y = GameConstants.HEIGHT / 2
        self.speed = GameConstants.BALL_INITIAL_SPEED
        self.dx = 0
        self.dy = 0
        self.reset()

    def reset(self, scorer=None):
        self.x = GameConstants.WIDTH / 2
        self.y = GameConstants.HEIGHT / 2
        self.speed = GameConstants.BALL_INITIAL_SPEED
        
        angle = random.uniform(-math.pi/4, math.pi/4)
        if scorer == "player": angle += math.pi
        elif scorer == "ai": pass
        else:
            if random.random() < 0.5: angle += math.pi
        
        self.dx = self.speed * math.cos(angle)
        self.dy = self.speed * math.sin(angle)
    
    def move(self):
        self.x += self.dx
        self.y += self.dy
        
        if self.y - self.radius < 0:
            self.y = self.radius
            self.dy *= -1
        if self.y + self.radius > GameConstants.HEIGHT:
            self.y = GameConstants.HEIGHT - self.radius
            self.dy *= -1

    def check_paddle_collision(self, paddle):
        if (self.dx > 0 and self.x + self.radius >= paddle.x and self.x < paddle.x + paddle.width) or \
           (self.dx < 0 and self.x - self.radius <= paddle.x + paddle.width and self.x > paddle.x):
            if self.y + self.radius > paddle.y and self.y - self.radius < paddle.y + paddle.height:
                self.dx *= -1
                relative_intersect_y = (self.y - (paddle.y + paddle.height / 2))
                normalized_intersect_y = (relative_intersect_y / (paddle.height / 2))
                bounce_angle = normalized_intersect_y * (math.pi / 4)
                self.dx = self.speed * math.cos(bounce_angle) * (-1 if self.dx < 0 else 1)
                self.dy = self.speed * math.sin(bounce_angle)
                self.speed = min(self.speed + 0.5, 12)
                return True
        return False

    def draw(self, ctx):
        ctx.fillStyle = "white"
        ctx.beginPath()
        ctx.arc(self.x, self.y, self.radius, 0, math.pi * 2)
        ctx.fill()

class Game:
    def __init__(self):
        self.canvas = js.document.getElementById("pongCanvas")
        self.ctx = self.canvas.getContext("2d")
        self.canvas.width = GameConstants.WIDTH
        self.canvas.height = GameConstants.HEIGHT
        
        # Elementos UI HTML
        self.score_el_player = js.document.getElementById("score-player")
        self.score_el_ai = js.document.getElementById("score-ai")
        self.game_over_screen = js.document.getElementById("game-over-screen")
        self.winner_text = js.document.getElementById("winner-text")
        self.restart_btn = js.document.getElementById("restart-btn")

        # Proxies para eventos
        self._restart_proxy = create_proxy(self.reset_game_click)
        self.restart_btn.addEventListener("click", self._restart_proxy)

        self.player_paddle = Paddle(GameConstants.PADDLE_WIDTH, GameConstants.HEIGHT / 2 - GameConstants.PADDLE_HEIGHT / 2)
        self.ai_paddle = Paddle(GameConstants.WIDTH - GameConstants.PADDLE_WIDTH * 2, GameConstants.HEIGHT / 2 - GameConstants.PADDLE_HEIGHT / 2, is_ai=True)
        self.ball = Ball()

        self.player_score = 0
        self.ai_score = 0
        self.game_over = False
        self.game_started = False
        
        self._keydown_proxy = create_proxy(self.handle_key_down)
        self._keyup_proxy = create_proxy(self.handle_key_up)
        js.window.addEventListener('keydown', self._keydown_proxy)
        js.window.addEventListener('keyup', self._keyup_proxy)
        
        self._animation_frame_proxy = None
        self.update_ui_score()

    def update_ui_score(self):
        # Actualiza el HTML en lugar de dibujar texto
        self.score_el_player.innerText = str(self.player_score)
        self.score_el_ai.innerText = str(self.ai_score)

    def show_game_over(self, winner):
        self.game_over = True
        self.winner_text.innerText = f"¡{winner} GANA!"
        self.game_over_screen.style.display = "flex" # Muestra el overlay

    def hide_game_over(self):
        self.game_over_screen.style.display = "none" # Oculta el overlay

    def handle_key_down(self, event):
        key = event.key
        if not self.game_started and key == " ":
            self.game_started = True
            self.start_game_loop()
        elif self.game_over and (key == "r" or key == "R"):
            self.reset_game()

        if not self.game_over and self.game_started:
            if key in ["w", "W", "ArrowUp"]: self.player_paddle.dy = -GameConstants.PADDLE_SPEED
            elif key in ["s", "S", "ArrowDown"]: self.player_paddle.dy = GameConstants.PADDLE_SPEED

    def handle_key_up(self, event):
        key = event.key
        if not self.game_over:
            if key in ["w", "W", "ArrowUp"] and self.player_paddle.dy < 0: self.player_paddle.dy = 0
            elif key in ["s", "S", "ArrowDown"] and self.player_paddle.dy > 0: self.player_paddle.dy = 0

    def update(self):
        if self.game_over or not self.game_started: return

        self.player_paddle.move()
        self.ai_paddle.update_ai(self.ball.y)
        self.ball.move()
        self.ball.check_paddle_collision(self.player_paddle)
        self.ball.check_paddle_collision(self.ai_paddle)

        if self.ball.x < 0:
            self.ai_score += 1
            self.update_ui_score()
            if self.ai_score >= GameConstants.MAX_SCORE:
                self.show_game_over("IA")
            else:
                self.ball.reset(scorer="ai")
        elif self.ball.x > GameConstants.WIDTH:
            self.player_score += 1
            self.update_ui_score()
            if self.player_score >= GameConstants.MAX_SCORE:
                self.show_game_over("JUGADOR")
            else:
                self.ball.reset(scorer="player")

    def draw(self):
        self.ctx.clearRect(0, 0, GameConstants.WIDTH, GameConstants.HEIGHT)
        # Solo dibujamos palas, pelota y linea central. NO TEXTO.
        self.ctx.fillStyle = "black"
        self.ctx.fillRect(0, 0, GameConstants.WIDTH, GameConstants.HEIGHT)
        
        self.ctx.strokeStyle = "rgba(255, 255, 255, 0.2)"
        self.ctx.setLineDash([10, 10])
        self.ctx.beginPath()
        self.ctx.moveTo(GameConstants.WIDTH / 2, 0)
        self.ctx.lineTo(GameConstants.WIDTH / 2, GameConstants.HEIGHT)
        self.ctx.stroke()
        self.ctx.setLineDash([])

        self.player_paddle.draw(self.ctx)
        self.ai_paddle.draw(self.ctx)
        self.ball.draw(self.ctx)

    def reset_game_click(self, event):
        self.reset_game()

    def reset_game(self):
        self.player_score = 0
        self.ai_score = 0
        self.update_ui_score()
        self.hide_game_over()
        self.game_over = False
        self.ball.reset()
        self.player_paddle.y = GameConstants.HEIGHT / 2 - 50
        self.ai_paddle.y = GameConstants.HEIGHT / 2 - 50
        self.game_started = True # Reiniciar inmediatamente
        self.start_game_loop()

    def game_loop(self, timestamp):
        self.update()
        self.draw()
        if not self.game_over:
            self._animation_frame_proxy = create_proxy(self.game_loop)
            js.window.requestAnimationFrame(self._animation_frame_proxy)

    def start_game_loop(self):
        if self._animation_frame_proxy:
            # Cancelar previo si existe para evitar doble loop
            pass 
        self._animation_frame_proxy = create_proxy(self.game_loop)
        js.window.requestAnimationFrame(self._animation_frame_proxy)

async def main():
    game = Game()
    game.draw() 

# No olvides que Python necesita un punto de entrada expuesto si Pyodide lo llama.

from ursina import *
from ursina.prefabs.first_person_controller import FirstPersonController
from ursina.prefabs.health_bar import HealthBar
import math
import random

app = Ursina()

# ==========================================
# 1. НАСТРОЙКИ И АССЕТЫ (Стиль Dust 2)
# ==========================================
window.title = "CS 1.6: Python Edition"
window.fps_counter.enabled = True
window.exit_button.visible = False

# Цвета для стиля Dust 2
SAND_COLOR = color.rgb(215, 195, 160)
BOX_COLOR = color.rgb(150, 130, 100)
WALL_COLOR = color.rgb(200, 180, 140)

# Шрифты
Text.default_font = 'VeraMono.ttf' 

# ==========================================
# 2. МЕХАНИКА ОРУЖИЯ (AK-47)
# ==========================================
class AK47(Entity):
    def __init__(self):
        super().__init__(parent=camera.ui)
        # self.model = 'cube'  <--- УБРАЛ ЭТУ СТРОКУ (она создавала белый квадрат в центре)
        
        # Составная модель для имитации калаша
        self.gun_body = Entity(parent=self, model='cube', scale=(0.1, 0.1, 0.6), position=(0.5, -0.4, 0.8), color=color.dark_gray)
        self.gun_mag = Entity(parent=self.gun_body, model='cube', scale=(0.8, 2, 0.5), position=(0, -1, -0.2), color=color.rgb(50, 30, 10), rotation_x=-15)
        self.gun_wood = Entity(parent=self.gun_body, model='cube', scale=(0.9, 0.6, 0.6), position=(0, 0, -0.6), color=color.rgb(100, 60, 20))
        self.gun_barrel = Entity(parent=self.gun_body, model='cube', scale=(0.4, 0.4, 0.5), position=(0, 0, 0.8), color=color.black)
        
        self.muzzle_flash = Entity(parent=self.gun_barrel, model='quad', scale=3, position=(0, 0, 1), color=color.yellow, texture='circle', enabled=False)
        
        self.damage = 28
        self.ammo = 30
        self.total_ammo = 90
        self.reloading = False
        self.cooldown = False
        
    def shoot(self):
        if self.ammo <= 0:
            if not self.reloading: self.reload()
            return
        if self.reloading or self.cooldown:
            return

        self.ammo -= 1
        self.cooldown = True
        
        # Звук (заглушка)
        if self.ammo > 0:
            Audio('assets/shoot.wav', autoplay=False) 

        # Вспышка
        self.muzzle_flash.enabled = True
        invoke(setattr, self.muzzle_flash, 'enabled', False, delay=0.05)

        # Отдача (визуальная + камера)
        camera.rotation_x -= 1.5
        camera.rotation_y += random.uniform(-0.5, 0.5)
        self.gun_body.z -= 0.1 # Оружие дергается назад
        
        # Raycast (Стрельба)
        hit_info = raycast(camera.world_position, camera.forward, distance=100)
        
        if hit_info.hit:
            self.create_bullet_hole(hit_info)
            if hasattr(hit_info.entity, 'take_damage'):
                hit_info.entity.take_damage(self.damage)
                
        ui_hud.update_ammo(self.ammo, self.total_ammo)
        invoke(setattr, self, 'cooldown', False, delay=0.1) 

    def create_bullet_hole(self, hit_info):
        hole = Entity(
            model='quad',
            texture='circle',
            color=color.black,
            scale=0.05,
            position=hit_info.world_point + hit_info.world_normal * 0.001
        )
        hole.look_at(hit_info.world_point + hit_info.world_normal)
        destroy(hole, delay=5)

    def reload(self):
        if self.reloading or self.ammo == 30: return
        self.reloading = True
        self.gun_body.animate_rotation((30, 0, -30), duration=0.5)
        invoke(self.finish_reload, delay=2.0)

    def finish_reload(self):
        needed = 30 - self.ammo
        if self.total_ammo >= needed:
            self.ammo = 30
            self.total_ammo -= needed
        else:
            self.ammo += self.total_ammo
            self.total_ammo = 0
            
        self.gun_body.rotation = (0,0,0)
        self.reloading = False
        ui_hud.update_ammo(self.ammo, self.total_ammo)

    def update(self):
        # Возврат оружия на место (Lerp)
        self.gun_body.z = lerp(self.gun_body.z, 0.8, time.dt * 10)
        
        if held_keys['w'] or held_keys['a'] or held_keys['s'] or held_keys['d']:
            self.gun_body.x = lerp(self.gun_body.x, 0.5 + math.sin(time.time() * 10) * 0.02, time.dt * 5)
            self.gun_body.y = lerp(self.gun_body.y, -0.4 + math.cos(time.time() * 20) * 0.01, time.dt * 5)
        else:
            self.gun_body.x = lerp(self.gun_body.x, 0.5, time.dt * 5)
            self.gun_body.y = lerp(self.gun_body.y, -0.4, time.dt * 5)

# ==========================================
# 3. ВРАГИ (Terrorists)
# ==========================================
class Terrorist(Entity):
    def __init__(self, position):
        super().__init__(
            model='cube', 
            color=color.rgb(180, 0, 0),
            scale=(1, 2, 1), 
            position=position,
            collider='box'
        )
        self.head = Entity(parent=self, model='cube', color=color.rgb(255, 200, 150), scale=(0.6, 0.4, 0.6), position=(0, 0.4, 0))
        self.health = 100
        self.hp_bar = HealthBar(parent=self, max_value=100, y=1.2, scale_x=1.5)

    def update(self):
        if not player: return
        dist = distance_xz(self.position, player.position)
        if dist < 30:
            self.look_at(player)
            self.rotation_x = 0
            if dist > 2:
                self.position += self.forward * time.dt * 2

    def take_damage(self, dmg):
        self.health -= dmg
        self.hp_bar.value = self.health
        self.blink(color.white)
        if self.health <= 0:
            destroy(self)
            ui_hud.show_kill_msg()

# ==========================================
# 4. ИНТЕРФЕЙС (HUD)
# ==========================================
class HUD(Entity):
    def __init__(self):
        super().__init__(parent=camera.ui)
        self.ammo_text = Text(text='30 | 90', position=(0.7, -0.4), scale=2, color=color.yellow)
        self.hp_text = Text(text='+ 100', position=(-0.7, -0.4), scale=2, color=color.yellow)
        
        self.crosshair_top = Entity(parent=camera.ui, model='quad', scale=(0.002, 0.02), position=(0, 0.02), color=color.green)
        self.crosshair_bottom = Entity(parent=camera.ui, model='quad', scale=(0.002, 0.02), position=(0, -0.02), color=color.green)
        self.crosshair_left = Entity(parent=camera.ui, model='quad', scale=(0.02, 0.002), position=(-0.02, 0), color=color.green)
        self.crosshair_right = Entity(parent=camera.ui, model='quad', scale=(0.02, 0.002), position=(0.02, 0), color=color.green)
        
        self.gap = 0.02

    def update_ammo(self, clip, reserve):
        self.ammo_text.text = f"{clip} | {reserve}"

    def update(self):
        expand = 0
        if held_keys['left mouse']: expand = 0.02
        if held_keys['w'] or held_keys['a'] or held_keys['s'] or held_keys['d']: expand += 0.01
        
        target_gap = 0.02 + expand
        self.gap = lerp(self.gap, target_gap, time.dt * 10)
        
        self.crosshair_top.y = self.gap
        self.crosshair_bottom.y = -self.gap
        self.crosshair_left.x = -self.gap
        self.crosshair_right.x = self.gap

    def show_kill_msg(self):
        t = Text(text='Enemy Down!', position=(0, 0.3), origin=(0,0), scale=2, color=color.red)
        destroy(t, delay=1)

# ==========================================
# 5. КАРТА (De_Dust2 Style)
# ==========================================
def create_wall(pos, scale):
    Entity(model='cube', position=pos, scale=scale, color=WALL_COLOR, texture='white_cube', collider='box', texture_scale=(scale[0], scale[1]))

def create_box(pos):
    Entity(model='cube', position=pos, scale=2, color=BOX_COLOR, texture='white_cube', collider='box')
    Entity(parent=scene, model='cube', position=pos, scale=(2.1, 0.1, 2.1), color=color.rgb(120, 100, 80), rotation_y=45)

def build_map():
    ground = Entity(model='plane', scale=100, color=SAND_COLOR, texture='white_cube', texture_scale=(50,50), collider='box')
    Sky(color=color.rgb(135, 206, 235))

    create_wall((10, 2, 0), (1, 4, 20))
    create_wall((-10, 2, 0), (1, 4, 20))
    create_wall((0, 2, 20), (20, 4, 1))
    create_wall((0, 2, -20), (20, 4, 1))
    
    create_box((5, 1, 10))
    create_box((-5, 1, 5))
    create_box((-6, 1, 5))
    create_box((0, 1, 15))

# ==========================================
# ЗАПУСК ИГРЫ
# ==========================================

build_map()

# Игрок
player = FirstPersonController(y=2, speed=10, jump_height=1)
player.cursor.visible = False
player.gravity = 0.5

# Оружие и UI
ak = AK47()
ui_hud = HUD()

# Спавн ботов
for i in range(3):
    x_pos = random.randint(-8, 8)
    z_pos = random.randint(5, 18)
    Terrorist(position=(x_pos, 0, z_pos))

# Логика ввода
def input(key):
    if key == 'left mouse down':
        ak.shoot()
    if key == 'r':
        ak.reload()
    if key == 'escape':
        application.quit()

# Обновление камеры (возврат отдачи)
def update():
    camera.rotation_x = lerp(camera.rotation_x, 0, time.dt * 1)

    app.run()

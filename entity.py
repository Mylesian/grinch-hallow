from pygut.base import GameElement
from pygut.collider import RectCollider
import pygut
import pygut.base
import pygame
import fsm
import random as rand
import const
from const import X,Y,WIDTH,HEIGHT

player_dim = const.PLAYER_DIMENSIONS
player_img_dim = const.PLAYER_IMG_DIMENSIONS
goblin_dim = const.GOBLIN_DIMENSIONS
goblin_img_dim = const.GOBLIN_IMG_DIMENSIONS

PREDICTION_STAY_WEIGHT = 3
MOVE_TYPES = 6

def move_type(a, b):
    # 0-5: vertical (up, level, down) * 2 + horizontal (left, right) of platform b relative to platform a
    v = 0 if b.top < a.top - 1 else 2 if b.top > a.top + 1 else 1
    return v * 2 + (b.centerx >= a.centerx)

class Entity(GameElement):
    def __init__(self, start_platform, hp, start_frame, iframe_time, hit_kb_speed, hitbox_dimensions, image_offset, speed_cap = None, falls = True):
        pos = (start_platform.centerx, start_platform.top + hitbox_dimensions[1]/2)
        
        super().__init__((pos[X] + image_offset[X], pos[Y] + image_offset[Y]), start_frame,
                         RectCollider(pos[X], pos[Y], hitbox_dimensions[WIDTH], hitbox_dimensions[HEIGHT]))
        
        self.velocity = pygame.Vector2()
        self.acceleration = pygame.Vector2(0, const.GRAVITY if falls else 0)
        self.speed_cap = speed_cap
        self.moving = False
        self.facing_right = True
        
        self.on_ground = False
        self.falls = falls
        
        self.can_attack = True
        self.attacking = False
        self.invincible = False
        
        self.current_platform: Platform = start_platform
        self.hp = hp
        self.max_hp = hp
        self.is_alive = True
        self.hit_kb_speed = hit_kb_speed

        def flip_image():
            if not self.is_alive: return
            if self.invincible:
                if self.image == self.idle_right or self.image == self.attack_right: self.image = self.hit_right
                elif self.image == self.idle_left or self.image == self.attack_left: self.image = self.hit_left
                elif self.image == self.hit_right: self.image = self.idle_right
                else: self.image = self.idle_left
                
                self.iframe_flip_timer.reset()
                return
            
            if self.image == self.hit_right: self.image = self.idle_right
            elif self.image == self.hit_left: self.image = self.idle_left
        
        def flip_iframes(): 
            self.invincible = False
            self.can_attack = True
        self.iframe_timer = pygut.Timer(iframe_time, False, flip_iframes)
        self.iframe_flip_timer = pygut.Timer(const.IFRAME_FLIP_SEC, False, flip_image)
        
        pygut.add_timer(self.iframe_timer)
        pygut.add_timer(self.iframe_flip_timer)
        
        self.attack = None

    def damage(self, dmg, src_pos):
        self.hp -= dmg
        if self.hp <= 0: 
            self.die()
            return
        
        self.invincible = True
        self.can_attack = False
        self.iframe_timer.reset()
        self.iframe_flip_timer.reset()
        
        if self.pos.x < src_pos.x: self.velocity.x = -self.hit_kb_speed
        else: self.velocity.x = self.hit_kb_speed
    
    def die(self):
        self.image = self.dead
        self.is_alive = False
        self.hp = 0
    def heal(self, dmg: int):
        self.hp += dmg
        if self.hp > self.max_hp:
            self.hp = self.max_hp
    
    def update(self, **kwargs):
        super().update(**kwargs)
        
        self.cap_speed()
        self.move_logic()
        
    def cap_speed(self):
        if self.falls:
            if self.velocity.y > const.MAX_FALL_VELOCITY:
                self.velocity.y = const.MAX_FALL_VELOCITY
            if self.velocity.y < -const.MAX_FALL_VELOCITY:
                self.velocity.y = -const.MAX_FALL_VELOCITY
        elif self.speed_cap is not None:
            if self.velocity.magnitude() > self.speed_cap:
                self.velocity.scale_to_length(self.speed_cap)
            
        if not self.moving:
            self.velocity.x *= const.DRAG

        if self.speed_cap is None: return
        
        if self.invincible and abs(self.velocity.x) > self.speed_cap:
            self.acceleration.x = 0
        
        if not self.invincible:
            if self.velocity.x > self.speed_cap:
                self.velocity.x = self.speed_cap
            if self.velocity.x < -self.speed_cap:
                self.velocity.x = -self.speed_cap
        elif self.velocity.x > self.speed_cap or self.velocity.x < -self.speed_cap:
            self.velocity.x *= const.DRAG
    
    def move_logic(self):
        self.velocity += self.acceleration
        last_pos = self.pos.copy()
        
        if self.velocity.x != 0:
            self.move((self.velocity.x, 0))
            # x collision logic
            for e in pygut.app.platforms:
                if self.collider.collides(e.collider):
                    if self.velocity.x < 0:
                        self.move((e.collider.bounds.right - self.collider.bounds.left, 0))
                    else:
                        self.move((e.collider.bounds.left - self.collider.bounds.right, 0))
                    
                    self.velocity.x = 0
                    self.acceleration.x = 0
        
        if self.velocity.y != 0:
            self.move((0, self.velocity.y))
        # y collision logic
        on_ground_set = False
        for e in pygut.app.platforms:
            if self.collider.collides(e.collider):
                if self.velocity.y < 0:
                    self.move((0, e.collider.bounds.bottom - self.collider.bounds.top))
                else:
                    self.move((0, e.collider.bounds.top - self.collider.bounds.bottom))
                    
                    self.on_ground = True
                    on_ground_set = True
                    
                    if e is not self.current_platform:
                        self.current_platform = e
                        
                self.velocity.y = 0
        
        if not on_ground_set and self.on_ground: 
            self.on_ground = False
        
        if self.attack is not None: self.attack.move(self.pos - last_pos)
    
class Player(Entity):
    def __init__(self, start_platform):
        self.idle_right = pygame.transform.scale(pygame.image.load('assets/player_idle.png').convert_alpha(), player_img_dim)
        self.idle_left = pygame.transform.flip(self.idle_right, True, False)
        
        self.attack_right = pygame.transform.scale(pygame.image.load('assets/player_attack.png').convert_alpha(), player_img_dim)
        self.attack_left = pygame.transform.flip(self.attack_right, True, False)
        
        self.hit_left = pygame.transform.scale(pygame.image.load('assets/player_hit.png').convert_alpha(), player_img_dim)
        self.hit_right = pygame.transform.flip(self.hit_left, True, False)
        
        self.dead = pygame.transform.scale(pygame.image.load('assets/player_dead.png').convert_alpha(), player_img_dim)
        
        super().__init__(start_platform, const.PLAYER_HP, self.idle_right, const.PLAYER_IFRAME_SEC, const.PLAYER_KB_SPEED, player_dim,
                         (0, (player_dim[HEIGHT]-player_img_dim[HEIGHT])/2), const.PLAYER_MAX_SPEED)
        self.current_platform = start_platform

        self.last_platform, self.last_move, self.transition_matrix = start_platform, None, [[0] * MOVE_TYPES for _ in range(MOVE_TYPES)]
        
        self.set_inputs()
        
        self.death_timer = pygut.Timer(const.PLAYER_DEATH_TIME_SEC, False, pygut.app.reset)
        pygut.add_timer(self.death_timer)
        
    def update(self, **kwargs):
        super().update(**kwargs)

        if self.current_platform is not self.last_platform: self.track_move(self.last_platform, self.current_platform)
        
        if not self.is_alive: return

        self.check_bounds()

        for e in pygut.app.enemies:
            if not self.invincible:
                if e.is_alive and self.collider.collides(e.collider):
                    self.damage(1, e.pos)            
                    break
                elif e.attack is not None and self.collider.collides(e.attack):
                    self.damage(const.GOBLIN_ATK_DMG, e.pos)
                    break
        
    def set_inputs(self):
        # movement functions called when movement buttons are pressed
        def move_left():
            if not self.is_alive: return
            
            self.acceleration.x = -const.PLAYER_ACCELERATION
            if self.facing_right: 
                self.image = self.idle_left
                self.facing_right = False
                
                if self.attack is not None and self.attack.attach_right:
                    self.attack = None
            
            self.moving = True
        def move_right():
            if not self.is_alive: return
            
            self.acceleration.x = const.PLAYER_ACCELERATION
            if not self.facing_right:
                self.image = self.idle_right
                self.facing_right = True
                
                if self.attack is not None and not self.attack.attach_right:
                    self.attack = None
            
            self.moving = True
        def movement_key_up():
            self.moving = False
            self.acceleration.x = 0
        def jump():
            if self.on_ground == True and self.is_alive and not self.current_platform.ecto:
                self.velocity.y = const.PLAYER_JUMP_SPEED
        
        # attack functions to handle animation & kb
        def attack():
            if self.can_attack and self.is_alive:
                if self.facing_right:
                    self.image = self.attack_right
                else:
                    self.image = self.attack_left
                self.attack = Attack(self, const.PLAYER_ATK_DIMENSIONS)
                self.attack_timer.reset()
                self.can_attack = False
            
        # attempt to interact with an interactable entity
        def interact():
            if self.on_ground:
                for i in pygut.app.interactables:
                    if self.collider.collides(i.collider):
                        i.trigger()
                        if self.pos.x < i.pos.x and not self.facing_right:
                            self.image = self.idle_right
                            self.facing_right = True
                        elif self.pos.x > i.pos.x and self.facing_right:
                            self.image = self.idle_left
                            self.facing_right = False
        
        self.add_action(const.PLAYER_LEFT_KEY, pygut.K_HELD, move_left)
        self.add_action(const.PLAYER_RIGHT_KEY, pygut.K_HELD, move_right)
        self.add_action(const.PLAYER_LEFT_KEY, pygut.K_RELEASED, movement_key_up)
        self.add_action(const.PLAYER_RIGHT_KEY, pygut.K_RELEASED, movement_key_up)
        
        self.add_action(const.PLAYER_JUMP_KEY, pygut.K_PRESSED, jump)
        self.add_action(const.PLAYER_ATK_KEY, pygut.K_PRESSED, attack)
        
        self.attack_timer = pygut.base.Timer(const.PLAYER_ATK_DELAY_SEC, False, self.attack_complete)
        pygut.add_timer(self.attack_timer)
        
        self.add_action(const.PLAYER_INTERACT_KEY, pygut.K_PRESSED, interact)

    def attack_complete(self):
        if not self.is_alive: return
        
        if self.facing_right:
            self.image = self.idle_right
        else:
            self.image = self.idle_left
        
        self.attack = None
        self.can_attack = True

    def die(self):
        super().die()
        self.death_timer.reset()

    def track_move(self, og_plat, new_plat):
        self.last_platform = new_plat
        if new_plat not in og_plat.touching: return
        move = move_type(og_plat, new_plat)
        if self.last_move is not None: self.transition_matrix[self.last_move][move] += 1
        self.last_move = move

    def predict_next_platforms(self):
        here, learned = self.current_platform, pygut.app.learned
        row = learned[self.last_move] if self.last_move is not None else [sum(col) for col in zip(*learned)]
        kinds = [move_type(here, p) for p in here.touching]
        weights = [row[k] / kinds.count(k) for k in kinds]
        total = sum(weights)
        conf = total / (total + PREDICTION_STAY_WEIGHT)
        return [(here, 1 - conf)] + [(p, conf * w / total) for p, w in zip(here.touching, weights) if w]
    
    def check_bounds(self):
        if pygut.app.win.get_surface().get_rect().collidepoint(self.collider.bounds.center): return
        self.damage(1, self.pos)
        if not self.is_alive: return
        floor = pygut.app.platforms[0]
        self.move((floor.centerx - self.collider.bounds.centerx, floor.top - self.collider.bounds.bottom))
        self.velocity.update(0, 0)
        self.acceleration.x = 0
        self.current_platform = self.last_platform = floor
        self.last_move = None

class Attack(RectCollider):
    def __init__(self, parent: Entity, size):
        self.parent = parent
        
        if parent.facing_right:
            x = parent.collider.bounds.right + size[WIDTH]/2
            self.attach_right = True
        else:
            x = parent.collider.bounds.left - size[WIDTH]/2
            self.attach_right = False
        
        y = parent.collider.bounds.centery
        super().__init__(x, y, size[WIDTH], size[HEIGHT])

class Enemy(Entity, fsm.Machine):
    def __init__(self, start_platform, hp, iframe_sec, kb_speed, dimensions, img_dimensions):
        pygut.add_timer(self.attack_timer)
        pygut.add_timer(self.attack_cd_timer)
        
        Entity.__init__(self, start_platform, hp, self.idle_right, iframe_sec, kb_speed,
                        dimensions, (0, (dimensions[HEIGHT]-img_dimensions[HEIGHT])/2))
        
        patrol = fsm.State('Patrol', self.check_patrol_dist, self.reset_target)
        chase = fsm.State('Chase', self.check_chase, self.reset_target)
        attack = fsm.State('Attack', self.check_attack, self.reset_target)
        states = [patrol, chase, attack]
        
        self.target: Platform = None
        self.current_target: Platform = None
        
        fsm.Machine.__init__(self, states, patrol)
        
    def check_patrol_dist(self):
        return (pygut.app.player.pos - self.pos).magnitude_squared() >= const.PLAYER_DISTANCE_THRESHOLD_SQUARED
    def check_chase(self): 
        return not self.check_patrol_dist() and not self.check_attack()
    def check_attack(self): 
        return self.current_platform == pygut.app.player.current_platform

    def update(self, **kwargs):
        player = pygut.app.player
        self.check_state()
        
        if self.is_alive:
            if not self.invincible and player.attack is not None and self.collider.collides(player.attack):
                self.damage(const.PLAYER_DMG, player.pos)
            
            if self.current_state == self.states[const.PATROL] and self.target is None:
                self.target = self.pick_patrol_target()
            elif self.current_state == self.states[const.CHASE] and self.target is None:
                self.target = player.current_platform
                self.current_target = self.next_step_towards()
            elif self.current_state == self.states[const.ATTACK]:
                if (self.pos - player.pos).magnitude_squared() <= const.GOBLIN_TARGET_DIST_SQUARED:
                    self.try_attack()
                else: 
                    self.move_towards_player()
                
                self.face_player()
            
            if self.target is not None:
                if self.current_target is None: self.current_target = self.next_step_towards()
                
                if self.current_target is not None: self.move_towards_target()
            
        Entity.update(self, **kwargs)
    
    def pick_patrol_target(self) -> Platform:
        return rand.choice(self.current_platform.touching)
    
    def reset_target(self):
        self.target = None
        self.current_target = None
    
    def next_step_towards(self):
        options = self.current_platform.touching
        if self.current_platform == self.target: return self.current_platform
        chasing = self.current_state == self.states[const.CHASE]
        if not chasing and self.target in options: return self.target
        goals = pygut.app.player.predict_next_platforms() if chasing else [(self.target, 1)]
        return min(options, key=lambda o: sum(w * fsm.calc_f(o, g) for g, w in goals)) if len(options) > 0 else pygut.app.platforms[0]
    
    def move_towards_target(self):
        if self.current_target.pos.x < self.pos.x: 
            self.velocity.x = -const.GOBLIN_PATROL_SPEED
            if self.facing_right: self.facing_right = False
        else: 
            self.velocity.x = const.GOBLIN_PATROL_SPEED
            if not self.facing_right: self.facing_right = True
        
        if self.current_target.pos.y < self.current_platform.pos.y and self.on_ground and not self.current_platform.ecto:
            self.velocity.y = const.GOBLIN_JUMP_SPEED 
            
        self.fix_facing()
    
    def move_towards_player(self):
        player = pygut.app.player
        if player.pos.x < self.pos.x: 
            self.velocity.x = -const.GOBLIN_PATROL_SPEED
            if self.facing_right: self.facing_right = False
        else: 
            self.velocity.x = const.GOBLIN_PATROL_SPEED
            if not self.facing_right: self.facing_right = True
            
        self.fix_facing()
    
    def move_logic(self):
        super().move_logic()
        if self.current_target is not None and (self.pos - self.current_target.pos).magnitude_squared() < const.GOBLIN_TARGET_DIST_SQUARED: self.reset_target()
    
    def try_attack(self):
        if self.can_attack and self.is_alive:
            if self.facing_right:
                self.image = self.attack_right
            else:
                self.image = self.attack_left
            self.attack = Attack(self, const.GOBLIN_ATK_DIMENSIONS)
            self.attack_timer.reset()
            self.can_attack = False
    def attack_complete(self):
        if not self.is_alive: return
        
        if self.facing_right:
            self.image = self.idle_right
        else:
            self.image = self.idle_left
        
        self.attack = None
        self.attack_cd_timer.reset()
    def attack_cd_complete(self):
        self.can_attack = True
    
    def fix_facing(self):
        if self.facing_right:
            if self.image == self.idle_left:
                self.image = self.idle_right
            elif self.image == self.attack_left:
                self.image = self.idle_right
                self.attack = None
        elif self.image == self.idle_right:
            self.image = self.idle_left
        elif self.image == self.attack_left:
            self.image = self.idle_left
            self.attack = None
    def face_player(self):
        if pygut.app.player.pos.x < self.pos.x: self.facing_right = False
        else: self.facing_right = True
    def die(self):
        super().die()
        pygut.app.check_stage_clear()

class Goblin(Enemy):
    def __init__(self, start_platform):
        self.type = 'Goblin'
        
        self.idle_right = pygame.transform.scale(pygame.image.load('assets/goblin_idle.png').convert_alpha(), goblin_img_dim)
        self.idle_left = pygame.transform.flip(self.idle_right, True, False)
        
        self.attack_right = pygame.transform.scale(pygame.image.load('assets/goblin_attack.png').convert_alpha(), goblin_img_dim)
        self.attack_left = pygame.transform.flip(self.attack_right, True, False)
        
        self.hit_right = pygame.transform.scale(pygame.image.load('assets/goblin_hit.png').convert_alpha(), goblin_img_dim)
        self.hit_left = pygame.transform.flip(self.hit_right, True, False)
        
        self.dead = pygame.transform.scale(pygame.image.load('assets/goblin_dead.png').convert_alpha(), goblin_img_dim)
        
        self.attack_timer = pygut.Timer(const.GOBLIN_ATK_DELAY_SEC, False, self.attack_complete)
        self.attack_cd_timer = pygut.Timer(const.GOBLIN_ATK_CD_SEC, False, self.attack_cd_complete)
        
        super().__init__(start_platform,
                         const.GOBLIN_HP,
                         const.GOBLIN_IFRAME_SEC,
                         const.GOBLIN_KB_SPEED,
                         const.GOBLIN_DIMENSIONS,
                         const.GOBLIN_IMG_DIMENSIONS)

class Platform(GameElement):
    def __init__(self, pos, w, h, ectoplasm = False):
        img = pygame.Surface((w,h))
        self.ecto = ectoplasm
        
        # temp platform colors while worldgen is being finished
        if ectoplasm:
            img.fill((0,255,0))
        else:
            img.fill((0,0,255))
        
        super().__init__(pos, img, RectCollider(pos[X], pos[Y], w, h))
        self.centerx = pos[X]
        self.top = pos[Y] - h/2
        
        self.touching = []

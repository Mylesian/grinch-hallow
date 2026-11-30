import pygame
pygame.init()

import pygut
import pygut.base
import entity
import interactable
import ui
import levelgen
import random

STAGE_CLEAR_DELAY_SEC = 1.5

class Game(pygut.Application):
    def __init__(self):
        super().__init__((400, 400), maximize=True, handle_init=False)
        
        def flip_menu():
            if self.screen == self.menu:
                self.set_screen(self.game_screen)
            else: self.set_screen(self.menu)
            
        self.menu = ui.MainMenu()
        self.controls_menu = ui.ControlsMenu()
        self.add_action(pygame.K_ESCAPE, pygut.K_PRESSED, flip_menu)
        
        self.stage = 1
        self.learned = [[0] * entity.MOVE_TYPES for _ in range(entity.MOVE_TYPES)]
        self.clear_timer = pygut.Timer(STAGE_CLEAR_DELAY_SEC, False, self.next_stage)
        pygut.add_timer(self.clear_timer)
        
        self.reset()
        
    def reset(self):
        w = self.win.get_surface().width
        h = self.win.get_surface().height
        
        self.hud = ui.HUD()
        
        world = levelgen.Level(w, h)
        self.platforms = [world.generate_floor()]
        self.platforms += world.generate_row(25)
        
        self.player = entity.Player(self.platforms[0])
        self.enemies = [entity.Goblin(random.choice(self.platforms[1:])) for _ in range(random.randint(1, 4))]
        self.interactables: list[interactable.Interactable] = [interactable.Chest(random.choice(self.platforms)) for _ in range(random.randint(1, 4))]
        
        self.game_screen = pygut.base.Screen((50,50,50), [self.player, self.hud] + self.platforms + self.enemies + self.interactables)
                
        self.set_screen(self.game_screen)


    def check_stage_clear(self):
        if self.player.is_alive and not any(e.is_alive for e in self.enemies):
            self.clear_timer.reset()

    def next_stage(self):
        if not self.player.is_alive: return
        for row, new in zip(self.learned, self.player.transition_matrix):
            row[:] = [a + b for a, b in zip(row, new)]
        
        self.stage += 1
        self.reset()
            
        
game = Game()
game.run()
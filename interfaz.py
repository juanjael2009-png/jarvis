import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GLU import *
import math
import random
import win32gui
import win32con
import win32api

class InterfazAlejandra:
    def __init__(self):
        pygame.init()
        self.pantalla_ancho = 300
        self.pantalla_alto = 300
        
        self.pantalla = pygame.display.set_mode(
            (self.pantalla_ancho, self.pantalla_alto), 
            DOUBLEBUF | OPENGL | NOFRAME
        )
        
        # Transparencia por hardware en Windows (sin bordes)
        self.hwnd = pygame.display.get_wm_info()['window']
        estilo_previo = win32gui.GetWindowLong(self.hwnd, win32con.GWL_EXSTYLE)
        win32gui.SetWindowLong(self.hwnd, win32con.GWL_EXSTYLE, estilo_previo | win32con.WS_EX_LAYERED)
        
        color_mascara = win32api.RGB(0, 0, 0) 
        win32gui.SetLayeredWindowAttributes(self.hwnd, color_mascara, 0, win32con.LWA_COLORKEY)

        self.arrastrando = False
        self.origen_x = 0
        self.origen_y = 0

        # Mapeo de estados cuánticos del orbe
        self.ESTADOS = {
            "reposo": ((0.0, 0.85, 1.0), 1.0, 0.35),      # Azul Eléctrico
            "escuchando": ((1.0, 0.0, 0.55), 1.3, 0.12),   # Neon Magenta
            "pensando": ((1.0, 0.65, 0.0), 1.1, 2.8),     # Oro Puro
            "hablando": ((0.0, 1.0, 0.3), 1.4, 0.9)       # Verde Ciber
        }
        self.estado_actual = "reposo"
        self.fase = 0.0
        self.dinamica_boca = 1.0

        glMatrixMode(GL_PROJECTION)
        gluPerspective(45, (self.pantalla_ancho / self.pantalla_alto), 0.1, 50.0)
        glMatrixMode(GL_MODELVIEW)
        glTranslatef(0.0, 0.0, -2.3)
        
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE) 
        glEnable(GL_POINT_SMOOTH)

        self.particulas = []
        for i in range(1200):
            phi = random.uniform(0, 2 * math.pi)
            costheta = random.uniform(-1, 1)
            theta = math.acos(costheta)
            radio = random.uniform(0.32, 0.52)
            
            x = radio * math.sin(theta) * math.cos(phi)
            y = radio * math.sin(theta) * math.sin(phi)
            z = radio * math.cos(theta)
            
            size = random.uniform(1.6, 3.2) 
            vel_personal = random.uniform(0.7, 1.3)
            capa = random.choice([1, 2, 3])
            
            self.particulas.append({'pos': [x, y, z], 'size': size, 'vel': vel_personal, 'capa': capa})

        self.reloj = pygame.time.Clock()

    def cambiar_estado(self, nuevo_estado):
        if nuevo_estado in self.ESTADOS:
            self.estado_actual = nuevo_estado

    def renderizar_fotograma(self):
        glClearColor(0.0, 0.0, 0.0, 0.0)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        
        color, brillo, vel_giro = self.ESTADOS[self.estado_actual]
        pulso = brillo * (0.85 + 0.15 * math.sin(self.fase * 3.5))
        
        target_boca = 1.0
        viento_estelar = 0.0
        
        if self.estado_actual == "hablando":
            target_boca = 1.0 + math.sin(self.fase * 15.0) * 0.28 
        elif self.estado_actual == "escuchando":
            viento_estelar = math.sin(self.fase * 22.0) * 0.02
            pulso += random.uniform(-0.08, 0.08)
        elif self.estado_actual == "pensando":
            viento_estelar = math.cos(self.fase * 6.0) * 0.025

        self.dinamica_boca += (target_boca - self.dinamica_boca) * 0.28

        for p in self.particulas:
            glPushMatrix()
            angulo = self.fase * vel_giro * 25.0 * p['vel']
            if p['capa'] == 1: glRotatef(angulo, 0.0, 1.0, 0.0)
            elif p['capa'] == 2: glRotatef(-angulo, 1.0, 0.0, 0.1)
            else: glRotatef(angulo * 0.6, 0.1, 0.1, 1.0)
            
            glScalef(1.0 + viento_estelar, self.dinamica_boca + viento_estelar, 1.0 + viento_estelar)
            
            coord = p['pos']
            profundidad_alfa = (coord[2] + 0.52) / 1.04
            alfa_final = pulso * (0.55 + 0.45 * profundidad_alfa)
            
            glPointSize(p['size'])
            glBegin(GL_POINTS)
            glColor4f(color[0], color[1], color[2], min(1.0, alfa_final))
            glVertex3f(coord[0], coord[1], coord[2])
            glEnd()
            glPopMatrix()

        self.fase += 0.03
        pygame.display.flip()

    def procesar_eventos_y_arrastre(self):
        for evento in pygame.event.get():
            if evento.type == pygame.QUIT:
                return False
            elif evento.type == pygame.MOUSEBUTTONDOWN:
                if evento.button == 1: 
                    mouse_x, mouse_y = pygame.mouse.get_pos()
                    distancia_al_centro = math.sqrt((mouse_x - 150)**2 + (mouse_y - 150)**2)
                    if distancia_al_centro <= 110:
                        self.arrastrando = True
                        self.origen_x = mouse_x
                        self.origen_y = mouse_y
            elif evento.type == pygame.MOUSEBUTTONUP:
                if evento.button == 1:
                    self.arrastrando = False

        if self.arrastrando:
            pos_global = win32gui.GetCursorPos()
            win32gui.SetWindowPos(
                self.hwnd, 0, 
                pos_global[0] - self.origen_x, pos_global[1] - self.origen_y, 
                0, 0, win32con.SWP_NOSIZE | win32con.SWP_NOZORDER
            )
        return True

    def ejecutar_bucle_prueba(self):
        ejecutando = True
        while ejecutando:
            ejecutando = self.procesar_eventos_y_arrastre()
            self.renderizar_fotograma()
            self.reloj.tick(60)
        pygame.quit()
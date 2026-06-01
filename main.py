import sys
import tkinter as tk
from interfaz import InterfazJarvis
from jarvis import iniciar_asistente
import threading

def arrancar_logica(app):
    # Lanza la escucha de Alejandra pasándole la interfaz gráfica
    iniciar_asistente(interfaz_grafica=app)

if __name__ == "__main__":
    # 1. Creamos la ventana principal de Tkinter que te pide el código
    root = tk.Tk()
    
    # 2. Inicializamos tu interfaz pasándole ese root que necesita
    app = InterfazJarvis(root)
    
    # 3. Lanzamos Alejandra en un hilo secundario para que no se congele la animación
    hilo_asistente = threading.Thread(target=arrancar_logica, args=(app,), daemon=True)
    hilo_asistente.start()
    
    # 4. Arrancamos el bucle visual principal usando el root
    root.mainloop()
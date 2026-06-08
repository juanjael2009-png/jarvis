import threading
from interfaz import InterfazAlejandra
import jarvis

def arrancar_ecosistema():
    # 1. Instanciar la ventana 3D del Orbe
    orbe_app = InterfazAlejandra()
    
    # 2. Enlazar la referencia gráfica para las funciones de Jarvis
    jarvis.recibir_interfaz(orbe_app)
    
    # 3. Lanzar todo el backend de Jarvis en un hilo independiente (Background Thread)
    jarvis.asistente_en_hilo(orbe_app)
    
    # 4. Correr los gráficos en el Main Thread a 60 FPS estables
    print("[ENTORNO] Desplegando interfaz gráfica transparente...")
    orbe_app.ejecutar_bucle_prueba()

if __name__ == "__main__":
    arrancar_ecosistema()
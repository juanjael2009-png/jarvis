import sys
import threading
from interfaz import InterfazAlejandra  # 🔥 Cambiado para que coincida exactamente
import jarvis

def main():
    print("-> Iniciando Sistema Gráfico del Orbe Holográfico...")
    
    # 1. Crear y levantar la ventana gráfica 3D (PyOpenGL)
    app = InterfazAlejandra()  # 🔥 Usando el nombre correcto de tu interfaz
    
    # 2. Acoplar la interfaz al script lógico para que el orbe cambie de color
    jarvis.recibir_interfaz(app)
    
    # 3. Lanzar la escucha de voz de Alejandra en un hilo secundario protegido
    jarvis.asistente_en_hilo(app)
    
    # 4. Dejar el hilo principal corriendo el bucle 3D nativo
    app.ejecutar_bucle_prueba()  # 🔥 Cambiado al nombre de bucle que tienes en tu captura

if __name__ == "__main__":
    main()
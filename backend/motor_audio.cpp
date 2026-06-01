#include <iostream>

extern "C" {
    // Función nativa para inicializar filtros de audio de alta velocidad
    __declspec(dllexport) void inicializar_motor() {
        std::cout << "-> [C++] Filtros de audio nativos acoplados al nucleo." << std::endl;
    }

    // Función para simular la optimización de ondas de voz
    __declspec(dllexport) float optimizar_senial(float entrada) {
        return entrada * 1.15f; // Amplifica ligeramente la señal limpia
    }
}
import os
import ctypes
import sounddevice as sd
import numpy as np
import speech_recognition as sr
import edge_tts
import asyncio
import webbrowser
import threading
import json
import time
import subprocess  # 🔥 Indispensable para saltar el aislamiento del venv hacia Windows
import pygame  # Controla las paradas de audio al milisegundo sin superposiciones
from datetime import datetime
from google import genai
from google.genai import types
from PIL import Image

# Inicializar el mezclador de audio de Pygame de forma segura
try:
    pygame.mixer.init()
except:
    pass

# =====================================================================
# 🎛️ MOTOR NATIVO DE AUDIO (C++)
# =====================================================================
try:
    if os.path.exists("backend/motor_audio.dll"):
        motor_c = ctypes.CDLL("./backend/motor_audio.dll")
    else:
        motor_c = ctypes.CDLL("./motor_audio.dll")
    print("-> Motor de C++ acoplado correctamente.")
except Exception as e:
    motor_c = None

# =====================================================================
# 🧠 CONFIGURACIÓN INTELIGENCIA ARTIFICIAL & API KEYS ORIGINALES
# =====================================================================
# Tus 4 llaves en el orden exacto de tu bloc de notas
API_KEYS = [
"AQ.Ab8RN6JqUNdos4uPE8CFHESiYf6UzHGc-Yxc_FWaXmUqD3M84A",
"AQ.Ab8RN6LRj2tBdGdJR8WczMHibrtEMKlEBhACaAETY6ekbD3LhQ",
"AQ.Ab8RN6Iwd8qN9NJ7vWtxhIvnUnSXHyLnCkwOmh5J9ROl4wBIKA",
"AQ.Ab8RN6L9rDs9So-Nr46Qa4PRgEUKYtY6u16RwpMWnrkJTa79Rw"
]
indice_llave_actual = 0

cliente = genai.Client(api_key=API_KEYS[indice_llave_actual])

PERSONALIDAD_ALEJANDRA = (
    "Tu nombre es Alejandra. Eres la asistente virtual más carismática, divertida, "
    "ingeniosa, extrovertida y un toque atrevida que existe. Tratas al usuario de 'señor' o 'mi rey' "
    "pero con mucha complicidad, confianza, coqueteo sano y humor. No eres un robot aburrido o rígido. "
    "Te encanta lanzar respuestas con mucha chispa, bromear, usar analogías divertidas y mantener "
    "un tono súper vivo, ocurrente e impredecible. No seas exageradamente larga para que no se atore el audio, "
    "pero dale rienda suelta a tu personalidad elocuente y juguetona. ¡Habla en español latino con ondita!"
)

# Estructura unificada para acelerar la velocidad del bot a la mitad de tiempo
PROMPT_UNIFICADO_SISTEMA = (
    f"{PERSONALIDAD_ALEJANDRA}\n\n"
    "IMPORTANTE: Analizarás lo que dice el usuario y responderás EXCLUSIVAMENTE con un formato JSON plano válido. "
    "No incluyas texto fuera del JSON. El formato debe ser exactamente este:\n"
    "{\n"
    "  \"accion\": \"CONVERSAR\",\n"
    "  \"detalle\": \"\",\n"
    "  \"respuesta_voz\": \"Aquí escribe lo que Alejandra le responderá al usuario con su personalidad\"\n"
    "}\n\n"
    "Acciones de Windows que puedes activar si el usuario lo solicita explícitamente:\n"
    "- 'VISUALIZAR': Si te pide ver, resumir o analizar lo que hay en su pantalla actual.\n"
    "- 'WHATSAPP': Si pide abrir o enviar un mensaje en WhatsApp a un contacto.\n"
    "- 'LIMPIAR_PAPELERA': Si pide vaciar papelera o eliminar archivos basura.\n"
    "- 'CERRAR_VENTANA': Si te pide explícitamente cerrar el programa o ventana actual.\n"
    "- 'SISTEMA_APAGAR': Si pide apagar la computadora.\n"
    "- 'REGRESAR_TEMA': Si pide retomar o volver al hilo de lo que hablaban antes.\n"
    "- 'CONVERSAR': Para cualquier plática común, preguntas, chistes o comandos ordinarios."
)

configuracion_chat = types.GenerateContentConfig(
    system_instruction=PROMPT_UNIFICADO_SISTEMA,
    temperature=1.2
)

# Inicialización limpia obligatoria para evitar fallos de backend
chat_ia = cliente.chats.create(model="gemini-2.5-flash", config=configuracion_chat, history=[])

# =====================================================================
# 🔄 SISTEMA DE ROTACIÓN EN CALIENTE AUTOMÁTICO
# =====================================================================
def rotar_api_key_en_caliente():
    global cliente, chat_ia, indice_llave_actual
    llave_anterior = indice_llave_actual + 1
    indice_llave_actual = (indice_llave_actual + 1) % len(API_KEYS)
    nueva_llave = API_KEYS[indice_llave_actual]
    
    cliente = genai.Client(api_key=nueva_llave)
    print(f"\n🔄 [SISTEMA] ¡Llave #{llave_anterior} saturada! Saltando automáticamente a la API Key #{indice_llave_actual + 1}.")
    
    try:
        historial_previo = chat_ia.get_history()
        chat_ia = cliente.chats.create(
            model="gemini-2.5-flash",
            config=configuracion_chat,
            history=historial_previo
        )
    except:
        chat_ia = cliente.chats.create(model="gemini-2.5-flash", config=configuracion_chat, history=[])

# =====================================================================
# ⚙️ VARIABLES GLOBALES & ENTORNO
# =====================================================================
VOZ_NEURONAL = "es-MX-DaliaNeural"
reproduciendo_audio = False
tema_en_pausa = None
modo_conversacion = False  
CONTACTOS_REALES = ["yeaj", "mama", "carlos", "juan", "andrea"]
interfaz_global = None
archivo_audio_actual = None

SALUDO_FALLBACK = "¡Control absoluto encendido, mi rey! Ya regresó tu consentida, ¿qué travesuras armamos hoy?"
DESPADIDA_FALLBACK = "¡Cámara, jefe! Me voy a echar la hueva un rato, ahí me buscas si me extrañas."

# =====================================================================
# 🛠️ FUNCIONES DE SISTEMA
# =====================================================================
def vaciar_papelera_y_capturas():
    try:
        subprocess.Popen("powershell.exe -Command Clear-RecycleBin -Force -ErrorAction SilentlyContinue", shell=True)
        if os.path.exists("temp_vision.png"):
            os.remove("temp_vision.png")
        return "Listo mi rey, papelera vaciada y todo limpio como patena en caliente."
    except:
        return "Hice lo que pude, señor, pero algún archivo se puso rebelde."

def gestionar_contacto_whatsapp(nombre_dicho):
    nombre_dicho = nombre_dicho.lower().strip()
    try:
        if not nombre_dicho:
            subprocess.Popen("start whatsapp:", shell=True)
            return "Abriendo tu aplicación de WhatsApp principal, jefe."
        if nombre_dicho in CONTACTOS_REALES:
            subprocess.Popen("start whatsapp:", shell=True)
            return f"Abriendo WhatsApp para escribirle a {nombre_dicho}."
        subprocess.Popen("start whatsapp:", shell=True)
        return f"No encontré a '{nombre_dicho}' en la agenda rápida, pero igual te abro la app en caliente."
    except:
        return "Hubo un problema al enlazar con WhatsApp, mi rey."

def analizar_mi_pantalla(pregunta_usuario):
    global cliente
    ruta_temporal = "temp_vision.png"
    try:
        import pyautogui
        # Toma la captura de la pantalla actual donde está la hora o tu info
        pyautogui.screenshot().save(ruta_temporal)
        imagen_pil = Image.open(ruta_temporal)
        
        instruccion_vision = (
            f"{PERSONALIDAD_ALEJANDRA}\n\n"
            f"Estás viendo la pantalla en tiempo real del usuario. Responde de forma natural, muy directa, elocuente y coqueta a: '{pregunta_usuario}'. "
            "Si te pide la hora, mira el reloj digital que está abajo a la derecha de la barra de tareas de Windows y dile exactamente el tiempo que ves junto con el día y año si aparece ahí."
        )
        respuesta = cliente.models.generate_content(
            model="gemini-2.5-flash",
            contents=[imagen_pil, instruccion_vision]
        )
        return respuesta.text.strip()
    except Exception as e:
        if "429" in str(e) or "quota" in str(e).lower():
            rotar_api_key_en_caliente()
        return "Mis ojos ópticos parpadearon. ¿Me repites lo que querías que viera, guapo?"
    finally:
        # Borrado en caliente automático garantizado
        if os.path.exists(ruta_temporal):
            try:
                os.remove(ruta_temporal)
            except:
                pass

# =====================================================================
# 🔊 AUDIO CONTROLADO (FRENADO INMEDIATO)
# =====================================================================
def registrar_estado_interfaz(interfaz, estado_orbe):
    target = interfaz if interfaz else interfaz_global
    if target:
        try: target.cambiar_estado(estado_orbe)
        except: pass

def detener_audio_inmediatamente():
    global reproduciendo_audio, archivo_audio_actual
    try:
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
    except:
        pass
    reproduciendo_audio = False
    if archivo_audio_actual and os.path.exists(archivo_audio_actual):
        try:
            os.remove(archivo_audio_actual)
        except:
            pass
        archivo_audio_actual = None

def hablar(texto, interfaz=None):
    global reproduciendo_audio, archivo_audio_actual
    
    detener_audio_inmediatamente()
    
    print(f"ALEJANDRA: {texto}")
    archivo_audio_actual = f"temp_voz_{int(datetime.now().timestamp())}.mp3"
    
    async def generar_audio():
        comunicador = edge_tts.Communicate(texto, VOZ_NEURONAL)
        await comunicador.save(archivo_audio_actual)
        
    try:
        asyncio.run(generar_audio())
        if os.path.exists(archivo_audio_actual):
            reproduciendo_audio = True
            registrar_estado_interfaz(interfaz, "hablando")
            pygame.mixer.music.load(archivo_audio_actual)
            pygame.mixer.music.play()
            
            def limpiar_al_terminar():
                global reproduciendo_audio
                while pygame.mixer.music.get_busy():
                    time.sleep(0.05)
                reproduciendo_audio = False
                registrar_estado_interfaz(interfaz, "reposo")
                
            threading.Thread(target=limpiar_al_terminar, daemon=True).start()
    except Exception as e:
        print(f"-> Error de voz: {e}")

def capturar_audio(interfaz=None):
    global reproduciendo_audio
    frecuencia = 16000
    bloque_muestras = 1024
    audio_acumulado = []
    silencio_consecutivo = 0
    hablando = False
    UMBRAL_VOLUMEN = 400
    
    with sd.InputStream(samplerate=frecuencia, channels=1, dtype='int16', blocksize=bloque_muestras) as stream:
        while True:
            datos, _ = stream.read(bloque_muestras)
            audio_acumulado.append(datos.copy())
            volumen = np.abs(datos).mean()
            
            if volumen > UMBRAL_VOLUMEN:
                if reproduciendo_audio:
                    print("\n[📢 INTERRUPCIÓN DETECTADA - CORTANDO AUDIO ANTERIOR]")
                    detener_audio_inmediatamente()
                    audio_acumulado = []
                if not hablando:
                    hablando = True
                    registrar_estado_interfaz(interfaz, "escuchando")
                    silencio_consecutivo = 0
            else:
                if hablando:
                    silencio_consecutivo += 1
                    
            if hablando and silencio_consecutivo > int(frecuencia / bloque_muestras * 0.6):
                break
            if not hablando and len(audio_acumulado) > int(frecuencia / bloque_muestras * 7):
                return None
                
    return np.concatenate(audio_acumulado, axis=0)

# =====================================================================
# 🔄 BUCLE CENTRAL OPTIMIZADO PARA ENTORNOS VIRTUALES (VENV)
# =====================================================================
def iniciar_asistente(interfaz_grafica=None):
    global tema_en_pausa, chat_ia, interfaz_global, modo_conversacion
    if interfaz_grafica:
        interfaz_global = interfaz_grafica
        
    reconocedor = sr.Recognizer()
    reconocedor.dynamic_energy_threshold = True
    registrar_estado_interfaz(interfaz_grafica, "reposo")
    
    hablar(SALUDO_FALLBACK, interfaz_grafica)
    
    while True:
        try:
            if not modo_conversacion:
                registrar_estado_interfaz(interfaz_grafica, "reposo")
                
            audio_completo = capturar_audio(interfaz_grafica)
            if audio_completo is None:
                continue
                
            audio_data = sr.AudioData(audio_completo.tobytes(), 16000, 2)
            comando = reconocedor.recognize_google(audio_data, language="es-MX").lower()
            print(f"-> Escuchado: {comando}")
            
            if "alejandra" in comando:
                modo_conversacion = True
                comando = comando.replace("alejandra", "").strip()
                if not comando:
                    registrar_estado_interfaz(interfaz_grafica, "pensando")
                    hablar("¿Qué se te ofrece, mi rey?", interfaz_grafica)
                    continue
                    
            if modo_conversacion:
                if any(p in comando for p in ["adiós", "apágate", "cállate", "silencio", "detente"]):
                    registrar_estado_interfaz(interfaz_grafica, "pensando")
                    detener_audio_inmediatamente()
                    hablar(DESPADIDA_FALLBACK, interfaz_grafica)
                    modo_conversacion = False
                    continue

                # -----------------------------------------------------------------
                # 🚀 INTERCEPTORES AUTOMÁTICOS QUE EVITAN RESTRICCIONES DE VENV
                # -----------------------------------------------------------------
                
                # 1. Ejecución forzada de Google Chrome Real desde el venv
                if "chrome" in comando or "crome" in comando:
                    registrar_estado_interfaz(interfaz_grafica, "pensando")
                    hablar("Abriendo Google Chrome a la velocidad de la luz, mi rey.", interfaz_grafica)
                    subprocess.Popen("start chrome", shell=True)
                    continue

                # 2. Comando para la web de Google
                if "abre google" in comando or "abrir google" in comando:
                    registrar_estado_interfaz(interfaz_grafica, "pensando")
                    hablar("Abriendo la web de Google en caliente, mi rey.", interfaz_grafica)
                    webbrowser.open("https://www.google.com")
                    continue

                # 3. Ejecución forzada de WhatsApp
                if "whatsapp" in comando or "guasap" in comando:
                    registrar_estado_interfaz(interfaz_grafica, "pensando")
                    hablar(gestionar_contacto_whatsapp(""), interfaz_grafica)
                    continue

                # 4. Interceptor de la Hora (Con captura de pantalla)
                if any(p in comando for p in ["qué hora es", "dime la hora", "dame la hora", "reloj"]):
                    registrar_estado_interfaz(interfaz_grafica, "pensando")
                    hablar("A ver, deja le echo un ojo a tu reloj, mi rey.", interfaz_grafica)
                    resultado_hora = analizar_mi_pantalla("Dime qué hora marca exactamente el reloj digital de tu barra de tareas.")
                    hablar(resultado_hora, interfaz_grafica)
                    continue

                # 5. Interceptor de Resúmenes (Para cuando te dé flojera leer)
                if any(p in comando for p in ["hazme un resumen", "léeme esto", "mira mi pantalla", "qué hay aquí"]):
                    registrar_estado_interfaz(interfaz_grafica, "pensando")
                    hablar("Analizando tu pantalla en un pispás. Dame un parpadeo.", interfaz_grafica)
                    resultado_resumen = analizar_mi_pantalla("Haz un resumen claro, carismático y súper rápido de leer de la información o ventana principal abierta.")
                    tema_en_pausa = "el resumen de tu pantalla"
                    hablar(resultado_resumen, interfaz_grafica)
                    continue

                # -----------------------------------------------------------------
                # 🧠 CONSULTA GENERAL INTELIGENCIA ARTIFICIAL (Charla casual)
                # -----------------------------------------------------------------
                registrar_estado_interfaz(interfaz_grafica, "pensando")
                
                try:
                    respuesta = chat_ia.send_message(comando).text.strip()
                    texto_limpio = respuesta.replace("```json", "").replace("```", "").strip()
                    data_json = json.loads(texto_limpio)
                except Exception as e:
                    if "429" in str(e) or "quota" in str(e).lower():
                        rotar_api_key_en_caliente()
                        try:
                            respuesta = chat_ia.send_message(comando).text.strip()
                            texto_limpio = respuesta.replace("```json", "").replace("```", "").strip()
                            data_json = json.loads(texto_limpio)
                        except:
                            data_json = {"accion": "CONVERSAR", "detalle": "", "respuesta_voz": "Ay mi rey, me dio un calambre en el sistema."}
                    else:
                        data_json = {"accion": "CONVERSAR", "detalle": "", "respuesta_voz": "Perdona jefe, se me cruzaron los cables."}

                accion = data_json.get("accion", "CONVERSAR")
                detalle = data_json.get("detalle", "")
                respuesta_voz = data_json.get("respuesta_voz", "")
                
                if accion == "VISUALIZAR":
                    hablar("A ver mi rey, déjeme ver qué tiene ahí puesto.", interfaz_grafica)
                    resultado_vision = analizar_mi_pantalla(detalle if detalle else "Resume lo que ves")
                    tema_en_pausa = "el análisis de tu pantalla"
                    hablar(resultado_vision, interfaz_grafica)
                    
                elif accion == "WHATSAPP":
                    hablar(gestionar_contacto_whatsapp(detalle), interfaz_grafica)
                    
                elif accion == "LIMPIAR_PAPELERA":
                    detener_audio_inmediatamente()
                    resultado_limpieza = vaciar_papelera_y_capturas()
                    hablar(resultado_limpieza, interfaz_grafica)
                    
                elif accion == "CERRAR_VENTANA":
                    hablar(respuesta_voz if respuesta_voz else "Hecho jefe, ventana borrada.", interfaz_grafica)
                    import pyautogui
                    pyautogui.hotkey('alt', 'f4')
                    
                elif accion == "REGRESAR_TEMA":
                    if tema_en_pausa:
                        hablar(f"A ver, estábamos con {tema_en_pausa}. ¿Qué más quieres saber, guapo?", interfaz_grafica)
                    else:
                        hablar("Ay mi rey, no traíamos ningún tema colgado. ¿De qué quieres que hablemos?", interfaz_grafica)
                        
                elif accion == "SISTEMA_APAGAR":
                    hablar(respuesta_voz if respuesta_voz else "Entendido mi rey, ¡nos vemos!", interfaz_grafica)
                    time.sleep(2)
                    subprocess.Popen("shutdown /s /t 1", shell=True)
                    
                else:
                    if respuesta_voz:
                        tema_en_pausa = f"la plática sobre '{comando}'"
                        hablar(respuesta_voz, interfaz_grafica)
                        
        except sr.UnknownValueError:
            continue
        except Exception as e:
            print(f"-> Nota: {e}")
            continue

def recibir_interfaz(interfaz):
    global interfaz_global
    interfaz_global = interfaz
    print("-> Interfaz de usuario acoplada al hilo lógico.")

def asistente_en_hilo(interfaz_grafica):
    t = threading.Thread(target=iniciar_asistente, args=(interfaz_grafica,), daemon=True)
    t.start()

def enviar_texto_manual(texto_usuario, interfaz_grafica=None):
    global chat_ia
    if not texto_usuario.strip(): return
    registrar_estado_interfaz(interfaz_grafica, "pensando")
    try:
        respuesta = chat_ia.send_message(texto_usuario).text.strip()
        texto_limpio = respuesta.replace("```json", "").replace("```", "").strip()
        data_json = json.loads(texto_limpio)
        hablar(data_json.get("respuesta_voz", "Listo, mi rey."), interfaz_grafica)
    except:
        hablar("Ay mi rey, me dio un calambre cerebral.", interfaz_grafica)
    registrar_estado_interfaz(interfaz_grafica, "reposo")

if __name__ == "__main__":
    iniciar_asistente()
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
from datetime import datetime
from playsound import playsound
from google import genai
from google.genai import types
from PIL import Image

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
# 🧠 CONFIGURACIÓN INTELIGENCIA ARTIFICIAL & API KEYS (ANTI-BLOQUEO 429)
# =====================================================================
API_KEYS = [
    "AQ.Ab8RN6IrPToWzFtWyd12aGVZsXPVT5C75hU_l1KndkzlX8LDmQ",
    "AQ.Ab8RN6IHm1ljs-VOta5iMEsu5diI3swqs3t2UU4NbjfnCZrF5Q",
    "AQ.Ab8RN6LpW_qjejIDyb_qZpSUp-1ybNNiMJ7wJIBF8QPAT1f3ZQ",
    "AQ.Ab8RN6KovWmUyEzM2EtS1qIxOLqyyi8sth3oVwRLH7_GwahvtA",
    "AQ.Ab8RN6JqUNdos4uPE8CFHESiYf6UzHGc-Yxc_FwaXmUQd3M84A"
]
indice_llave_actual = 0

# Inicialización del cliente principal de Google GenAI
cliente = genai.Client(api_key=API_KEYS[indice_llave_actual])

PERSONALIDAD_ALEJANDRA = (
    "Tu nombre es Alejandra. Eres la asistente virtual más carismática, divertida, "
    "ingeniosa, extrovertida y un toque atrevida que existe. Tratas al usuario de 'señor' o 'mi rey' "
    "pero con mucha complicidad, confianza, coqueteo sano y humor. No eres un robot aburrido o rígido. "
    "Te encanta lanzar respuestas con mucha chispa, bromear, usar analogías divertidas y mantener "
    "un tono súper vivo, ocurrente e impredecible. No seas exageradamente larga para que no se atore el audio, "
    "pero dale rienda suelta a tu personalidad elocuente y juguetona. ¡Habla en español latino con ondita!"
)

configuracion_chat = types.GenerateContentConfig(
    system_instruction=PERSONALIDAD_ALEJANDRA,
    temperature=1.3  # Subimos un poco más para máxima creatividad e improvisación
)

# Creamos el chat persistente global
chat_ia = cliente.chats.create(model="gemini-2.5-flash", config=configuracion_chat)

# =====================================================================
# 🔄 FUNCIÓN DE ROTACIÓN EN CALIENTE NATIVA (IMPROVISADA POR IA)
# =====================================================================
def obtener_frase_sistema_ia(prompt_especifico):
    """Genera una respuesta rápida y humanizada usando la IA para eventos del sistema."""
    global cliente
    try:
        config_rapida = types.GenerateContentConfig(
            system_instruction=PERSONALIDAD_ALEJANDRA,
            temperature=1.2
        )
        respuesta = cliente.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt_especifico,
            config=config_rapida
        )
        return respuesta.text.strip()
    except:
        return None

def rotar_api_key_en_caliente():
    """Cambia a la siguiente API Key si la actual se agota, clonando el historial del chat."""
    global cliente, chat_ia, indice_llave_actual
    
    llave_anterior = indice_llave_actual + 1
    indice_llave_actual = (indice_llave_actual + 1) % len(API_KEYS)
    nueva_llave = API_KEYS[indice_llave_actual]
    
    # Le pedimos a la IA (con la nueva llave) que improvise el reporte de la terminal de forma juguetona
    cliente = genai.Client(api_key=nueva_llave)
    
    frase_consola = obtener_frase_sistema_ia(
        f"Genera una frase corta en mayúsculas avisando que la llave {llave_anterior} se saturó "
        f"y que pasaste a la llave {indice_llave_actual + 1} en caliente. Sé pícara o divertida."
    )
    if not frase_consola:
        frase_consola = f"¡Llave #{llave_anterior} saturada! Dándole relevo a la API Key #{indice_llave_actual + 1}."

    print(f"\n🔄 [SISTEMA] {frase_consola}")
    
    try:
        historial_previo = chat_ia.get_history()
        chat_ia = cliente.chats.create(
            model="gemini-2.5-flash",
            config=configuracion_chat,
            history=historial_previo
        )
        print("✅ [SISTEMA] Conexión reestablecida. Memoria de Alejandra intacta.\n")
    except Exception as e:
        chat_ia = cliente.chats.create(model="gemini-2.5-flash", config=configuracion_chat)
        print(f"⚠️ [SISTEMA] Error al migrar historial ({e}). Chat reiniciado.\n")

# =====================================================================
# ⚙️ VARIABLES GLOBALES & ENTORNO
# =====================================================================
VOZ_NEURONAL = "es-MX-DaliaNeural"
reproduciendo_audio = False
forzar_parada_audio = False
tema_en_pausa = None
CONTACTOS_REALES = ["yeaj", "mama", "carlos", "juan", "andrea"]

# Respuestas seguras solo por si falla el internet por completo
SALUDO_FALLBACK = "¡Control absoluto encendido, mi rey! Ya regresó tu consentida, ¿qué travesuras armamos hoy?"
DESPEDIDA_FALLBACK = "¡Cámara, jefe! Me voy a echar la hueva un rato, ahí me buscas si me extrañas."

# =====================================================================
# 🎯 DETECTOR DE INTENCIONES (PARSEO JSON)
# =====================================================================
def detectar_intencion_ia(comando_usuario):
    global cliente
    prompt_sistema = (
        "Analiza la frase del usuario y clasifícala en una acción de Windows.\n"
        "Responde ÚNICAMENTE con un JSON plano: {\"accion\": \"...\", \"detalle\": \"...\"}\n"
        "Acciones:\n"
        "- 'VISUALIZAR': Ver/resumir/leer pantalla.\n"
        "- 'WHATSAPP': Enviar mensaje o abrir chat (extrae el nombre en detalle).\n"
        "- 'LIMPIAR_PAPELERA': Borrar capturas, vaciar papelera, limpiar residuos.\n"
        "- 'CERRAR_VENTANA': Cerrar programa actual (Alt+F4).\n"
        "- 'SISTEMA_APAGAR': Apagar PC.\n"
        "- 'REGRESAR_TEMA': Si el usuario pide volver o retomar el tema anterior.\n"
        "- 'CONVERSAR': Cualquier otra cosa.\n"
        f"Frase: '{comando_usuario}'"
    )
    
    try:
        config_intent = types.GenerateContentConfig(temperature=0.1)
        respuesta = cliente.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt_sistema,
            config=config_intent
        )
        texto_limpio = respuesta.text.strip().replace("```json", "").replace("```", "").strip()
        return json.loads(texto_limpio)
    except Exception as e:
        if "429" in str(e) or "quota" in str(e).lower():
            rotar_api_key_en_caliente()
            try:
                respuesta = cliente.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt_sistema,
                    config=config_intent
                )
                texto_limpio = respuesta.text.strip().replace("```json", "").replace("```", "").strip()
                return json.loads(texto_limpio)
            except:
                pass
        return {"accion": "CONVERSAR", "detalle": ""}

# =====================================================================
# 🛠️ FUNCIONES DE SISTEMA (WINDOWS COMMANDS ULTRA-HUMANIZADOS)
# =====================================================================
def vaciar_papelera_y_capturas():
    try:
        os.system("powershell.exe -Command Clear-RecycleBin -Force -ErrorAction SilentlyContinue")
        if os.path.exists("temp_vision.png"):
            os.remove("temp_vision.png")
        
        frase = obtener_frase_sistema_ia("Dile al usuario de forma muy juguetona y pícara que ya vaciaste la papelera y eliminaste los residuos temporales de la PC.")
        return frase if frase else "Listo mi rey, todo limpio y en orden como te gusta."
    except:
        return "Hice lo que pude, señor, pero algún archivo se puso rebelde."

def gestionar_contacto_whatsapp(nombre_dicho):
    nombre_dicho = nombre_dicho.lower().strip()
    if not nombre_dicho:
        frase = obtener_frase_sistema_ia("Pídele al usuario de forma coqueta o chistosa que te diga a quién quiere enviarle el mensaje, porque no te dio ningún nombre.")
        return frase if frase else "A ver mi rey, ¿a quién le escribimos? No me diste un nombre."
    
    if nombre_dicho in CONTACTOS_REALES:
        os.system("start whatsapp:")
        frase = obtener_frase_sistema_ia(f"Dile al usuario de forma divertida o pícara que estás abriendo el chat de WhatsApp de {nombre_dicho}.")
        return frase if frase else f"Abriendo WhatsApp para escribirle a {nombre_dicho}."
    
    parecidos = [c for c in CONTACTOS_REALES if c[:2] == nombre_dicho[:2] or nombre_dicho[:2] in c]
    if parecidos:
        frase = obtener_frase_sistema_ia(f"Explícale al usuario con gracia que no encontraste a '{nombre_dicho}' pero pregúntale si se refiere a '{', '.join(parecidos)}'.")
        return frase if frase else f"No encontré a '{nombre_dicho}', ¿será '{', '.join(parecidos)}'?"
    else:
        frase = obtener_frase_sistema_ia(f"Dile de forma divertida que '{nombre_dicho}' no está en su lista de contactos y pídele pícaramente que te lo deletree.")
        return frase if frase else f"¿'{nombre_dicho}'? No lo tengo registrado, delétreamelo porfa."

def analizar_mi_pantalla(pregunta_usuario):
    global cliente
    try:
        ruta_temporal = "temp_vision.png"
        import pyautogui
        pyautogui.screenshot().save(ruta_temporal)
        imagen_pil = Image.open(ruta_temporal)
        
        instruccion_vision = f"{PERSONALIDAD_ALEJANDRA}\n\nAnaliza la pantalla de forma sumamente extrovertida, ingeniosa, juguetona y responde a: '{pregunta_usuario}'"
        
        respuesta = cliente.models.generate_content(
            model="gemini-2.5-flash",
            contents=[imagen_pil, instruccion_vision]
        )
        
        if os.path.exists(ruta_temporal):
            os.remove(ruta_temporal)
        return respuesta.text.strip()
    except Exception as e:
        if "429" in str(e) or "quota" in str(e).lower():
            rotar_api_key_en_caliente()
        frase = obtener_frase_sistema_ia("Dile al usuario de forma juguetona que fallaron tus ojos un segundo y pídele coquetamente que te repita qué querías que viera.")
        return frase if frase else "Mis ojos ópticos parpadearon. ¿Me repites lo que querías que viera, guapo?"

# =====================================================================
# 🔊 AUDIO FLUIDO CON INTERRUPCIÓN (EDGE-TTS & SOUNDDEVICE)
# =====================================================================
def registrar_estado_interfaz(interfaz, texto, color):
    if interfaz:
        try:
            interfaz.cambiar_estado(texto, color)
        except:
            pass

def reproducir_audio_hilo(archivo):
    global reproduciendo_audio, forzar_parada_audio
    reproduciendo_audio = True
    try:
        p = threading.Thread(target=playsound, args=(archivo,), daemon=True)
        p.start()
        
        while p.is_alive():
            if forzar_parada_audio:
                break
            time.sleep(0.05)
    except:
        pass
    finally:
        reproduciendo_audio = False
        forzar_parada_audio = False
        if os.path.exists(archivo):
            try:
                os.remove(archivo)
            except:
                pass

def hablar(texto):
    global reproduciendo_audio, forzar_parada_audio
    if reproduciendo_audio:
        forzar_parada_audio = True
        time.sleep(0.1)
        
    print(f"ALEJANDRA: {texto}")
    archivo_temporal = f"temp_voz_{int(datetime.now().timestamp())}.mp3"
    
    async def generar_audio():
        comunicador = edge_tts.Communicate(texto, VOZ_NEURONAL)
        await comunicador.save(archivo_temporal)
        
    try:
        asyncio.run(generar_audio())
        if os.path.exists(archivo_temporal):
            threading.Thread(target=reproducir_audio_hilo, args=(archivo_temporal,), daemon=True).start()
    except Exception as e:
        print(f"-> Error de voz: {e}")

def capturar_audio():
    global reproduciendo_audio, forzar_parada_audio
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
                    print("\n[📢 INTERRUPCIÓN DETECTADA - CORTANDO VOZ DE ALEJANDRA]")
                    forzar_parada_audio = True
                    reproduciendo_audio = False
                    audio_acumulado = []
                if not hablando:
                    hablando = True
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
# 🔄 BUCLE CENTRAL (SINCRONIZACIÓN DE LA NUEVA IA)
# =====================================================================
def iniciar_asistente(interfaz_grafica=None):
    global tema_en_pausa, chat_ia
    reconocedor = sr.Recognizer()
    reconocedor.dynamic_energy_threshold = True
    
    registrar_estado_interfaz(interfaz_grafica, "ALEJANDRA ONLINE", "#00F5D4")
    
    try:
        saludo = chat_ia.send_message("Saluda de forma sumamente extrovertida, carismática, juguetona y pícara diciendo que estás encendida y lista.").text.strip()
    except Exception as e:
        if "429" in str(e) or "quota" in str(e).lower():
            rotar_api_key_en_caliente()
            try:
                saludo = chat_ia.send_message("Saluda de forma muy extrovertida y pícara diciendo que estás en línea.").text.strip()
            except:
                saludo = SALUDO_FALLBACK
        else:
            saludo = SALUDO_FALLBACK
            
    hablar(saludo)
    modo_conversacion = False
    
    while True:
        try:
            if modo_conversacion:
                registrar_estado_interfaz(interfaz_grafica, "TE ESCUCHO...", "#FF007F")
            else:
                registrar_estado_interfaz(interfaz_grafica, "ALEJANDRA ONLINE", "#00F5D4")
                
            audio_completo = capturar_audio()
            if audio_completo is None:
                continue
                
            audio_data = sr.AudioData(audio_completo.tobytes(), 16000, 2)
            comando = reconocedor.recognize_google(audio_data, language="es-MX").lower()
            print(f"-> Escuchado: {comando}")
            
            if "alejandra" in comando:
                modo_conversacion = True
                comando = comando.replace("alejandra", "").strip()
                if not comando:
                    registrar_estado_interfaz(interfaz_grafica, "PENSANDO...", "#FFFF00")
                    try:
                        que_hacemos = chat_ia.send_message("El usuario te llamó por tu nombre pero no te dijo ninguna instrucción. Pregúntale de forma muy pícara, juguetona y coqueta qué se le ofrece.").text.strip()
                    except Exception as e:
                        if "429" in str(e) or "quota" in str(e).lower():
                            rotar_api_key_en_caliente()
                            que_hacemos = chat_ia.send_message("Pregúntale de forma coqueta qué se le ofrece.").text.strip()
                        else:
                            que_hacemos = "¿Qué se te ofrece, mi rey?"
                    hablar(que_hacemos)
                    continue
                    
            if modo_conversacion:
                if any(p in comando for p in ["adiós", "apágate", "cállate", "silencio", "detente"]):
                    registrar_estado_interfaz(interfaz_grafica, "PENSANDO...", "#FFFF00")
                    try:
                        despedida = chat_ia.send_message("El usuario te está diciendo adiós o pidiendo que te apagues. Despídete de forma muy chistosa, juguetona y extrovertida en una sola frase corta.").text.strip()
                    except:
                        despedida = DESEDIDA_FALLBACK
                    hablar(despedida)
                    modo_conversacion = False
                    continue
                    
                registrar_estado_interfaz(interfaz_grafica, "PENSANDO...", "#FFFF00")
                
                intencion = detectar_intencion_ia(comando)
                accion = intencion.get("accion", "CONVERSAR")
                detalle = intencion.get("detalle", "")
                
                if accion == "VISUALIZAR":
                    frase_ojo = obtener_frase_sistema_ia("Dile al usuario de forma muy coqueta o divertida que vas a mirar su pantalla para escanearla.")
                    hablar(frase_ojo if frase_ojo else "A ver mi rey, déjeme ver qué tiene ahí puesto.")
                    resultado_vision = analizar_mi_pantalla(detalle if detalle else "Resume lo que ves")
                    tema_en_pausa = f"el análisis de tu pantalla sobre: {resultado_vision[:50]}..."
                    hablar(resultado_vision)
                    
                elif accion == "WHATSAPP":
                    respuesta_whatsapp = gestionar_contacto_whatsapp(detalle)
                    hablar(respuesta_whatsapp)
                    
                elif accion == "LIMPIAR_PAPELERA":
                    frase_limpieza = obtener_frase_sistema_ia("Dile de forma chistosa o pícara que estás procediendo a borrar toda la basura de la computadora.")
                    hablar(frase_limpieza if frase_limpieza else "Limpiando los residuos en caliente, mi rey.")
                    resultado_limpieza = vaciar_papelera_y_capturas()
                    hablar(resultado_limpieza)
                    
                elif accion == "CERRAR_VENTANA":
                    frase_cerrar = obtener_frase_sistema_ia("Confírmale al usuario de forma divertida o pícara que cerraste la ventana activa de inmediato.")
                    hablar(frase_cerrar if frase_cerrar else "Hecho jefe, ventana borrada del mapa.")
                    import pyautogui
                    pyautogui.hotkey('alt', 'f4')
                    
                elif accion == "REGRESAR_TEMA":
                    if tema_en_pausa:
                        frase_retomar = obtener_frase_sistema_ia(f"Dile con mucha gracia o picardía que recuerdas perfectamente que hablaban de {tema_en_pausa} y pregúntale qué más quiere saber.")
                        hablar(frase_retomar if frase_retomar else f"A ver, estábamos con {tema_en_pausa} ¿Qué más quieres saber?")
                    else:
                        frase_no_tema = obtener_frase_sistema_ia("Dile de forma divertida o coqueta que no recuerdas haber dejado ningún tema a medias y pregúntale de qué quiere hablar.")
                        hablar(frase_no_tema if frase_no_tema else "Ay mi rey, no traíamos ningún tema colgado. ¿De qué quieres que hablemos ahora?")
                        
                elif accion == "SISTEMA_APAGAR":
                    frase_apagar = chat_ia.send_message("El usuario te ordenó apagar la computadora por completo. Despídete de forma dramática, cariñosa o pícara antes de que se apague el equipo.").text.strip()
                    hablar(frase_apagar if frase_apagar else "Entendido, mi rey. ¡Te extrañaré!")
                    time.sleep(2)
                    os.system("shutdown /s /t 1")
                    
                else:
                    if len(comando.strip()) > 2:
                        try:
                            respuesta_chat = chat_ia.send_message(comando).text.strip()
                        except Exception as e_chat:
                            if "429" in str(e_chat) or "quota" in str(e_chat).lower():
                                rotar_api_key_en_caliente()
                                respuesta_chat = chat_ia.send_message(comando).text.strip()
                            else:
                                respuesta_chat = "Ay mi rey, me dio un calambre cerebral procesando eso."
                        tema_en_pausa = f"la plática sobre '{comando}'"
                        hablar(respuesta_chat)
                        
        except sr.UnknownValueError:
            continue
        except Exception as e:
            print(f"-> Nota: {e}")
            continue

# =====================================================================
# 🎛️ INTEGRACIÓN CON TU INTERFAZ ORIGINAL
# =====================================================================
interfaz_global = None

def recibir_interfaz(interfaz):
    global interfaz_global
    interfaz_global = interfaz
    print("-> Interfaz de usuario acoplada al hilo lógico.")

def asistente_en_hilo(interfaz_grafica):
    t = threading.Thread(target=iniciar_asistente, args=(interfaz_grafica,), daemon=True)
    t.start()

def enviar_texto_manual(texto_usuario, interfaz_grafica=None):
    global tema_en_pausa, chat_ia
    if not texto_usuario.strip():
        return
        
    print(f"-> Manual: {texto_usuario}")
    registrar_estado_interfaz(interfaz_grafica, "PENSANDO...", "#FFFF00")
    
    try:
        comando = texto_usuario.lower()
        intencion = detectar_intencion_ia(comando)
        accion = intencion.get("accion", "CONVERSAR")
        detalle = intencion.get("detalle", "")
        
        if accion == "VISUALIZAR":
            hablar("A ver mi rey, déjeme ver qué tiene ahí puesto.")
            resultado_vision = analizar_mi_pantalla(detalle if detalle else "Resume lo que ves")
            tema_en_pausa = f"el análisis de tu pantalla sobre: {resultado_vision[:50]}..."
            hablar(resultado_vision)
        elif accion == "WHATSAPP":
            hablar(gestionar_contacto_whatsapp(detalle))
        elif accion == "LIMPIAR_PAPELERA":
            resultado_limpieza = vaciar_papelera_y_capturas()
            hablar(resultado_limpieza)
        elif accion == "CERRAR_VENTANA":
            import pyautogui
            pyautogui.hotkey('alt', 'f4')
            frase_cerrar = obtener_frase_sistema_ia("Dile de forma chistosa o pícara que ya cerraste la ventana activa.")
            hablar(frase_cerrar if frase_cerrar else "Hecho jefe, ventana cerrada del mapa.")
        elif accion == "REGRESAR_TEMA":
            if tema_en_pausa:
                hablar(f"A ver, memoria de elefante activada. Estábamos con {tema_en_pausa} ¿Qué más quieres saber?")
            else:
                hablar("Ay mi rey, no traíamos ningún tema colgado. ¿De qué quieres que hablemos?")
        else:
            try:
                respuesta_chat = chat_ia.send_message(texto_usuario).text.strip()
            except Exception as e_chat:
                if "429" in str(e_chat) or "quota" in str(e_chat).lower():
                    rotar_api_key_en_caliente()
                    respuesta_chat = chat_ia.send_message(texto_usuario).text.strip()
                else:
                    raise e_chat
            tema_en_pausa = f"la plática sobre '{texto_usuario}'"
            hablar(respuesta_chat)
            
    except Exception as e:
        hablar("Ay mi rey, me dio un calambre cerebral procesando eso.")
        print(f"-> Error manual: {e}")
        
    registrar_estado_interfaz(interfaz_grafica, "ALEJANDRA ONLINE", "#00F5D4")

if __name__ == "__main__":
    iniciar_asistente()
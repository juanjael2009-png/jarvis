import tkinter as tk

class InterfazJarvis: # Dejamos el nombre técnico de la clase para que main.py lo encuentre sin problemas
    def __init__(self, root):
        self.root = root
        # --- CAMBIO DE TÍTULO PRINCIPAL ---
        self.root.title("A.L.E.J.A.N.D.R.A. - Sistema de Asistencia")
        self.root.geometry("450x400")
        self.root.configure(bg="#0B0F19")
        self.root.resizable(False, False)
        
        # El contenedor del anillo del reactor
        self.canvas = tk.Canvas(self.root, width=400, height=250, bg="#0B0F19", highlightthickness=0)
        self.canvas.pack(pady=20)
        
        # Dibujo del núcleo del reactor (Círculos concéntricos)
        self.anillo_externo = self.canvas.create_oval(110, 35, 290, 215, outline="#00F5D4", width=6)
        self.anillo_interno = self.canvas.create_oval(140, 65, 260, 185, outline="#00F5D4", width=3)
        self.nucleo = self.canvas.create_oval(170, 95, 230, 155, fill="#00F5D4", outline="")
        
        # Etiqueta de estado en la parte inferior de la ventana
        self.label_estado = tk.Label(
            self.root, 
            text="ALEJANDRA ONLINE", 
            font=("Courier New", 14, "bold"), 
            bg="#0B0F19", 
            fg="#00F5D4"
        )
        self.label_estado.pack(pady=10)

    def cambiar_estado(self, texto, color):
        """Cambia el texto y el color del reactor de forma dinámica"""
        self.label_estado.config(text=texto, fg=color)
        self.canvas.itemconfig(self.anillo_externo, outline=color)
        self.canvas.itemconfig(self.anillo_interno, outline=color)
        # Si está procesando o desconectando, dejamos el punto central brillante
        if fill_color := self.canvas.itemcget(self.nucleo, "fill"):
            self.canvas.itemconfig(self.nucleo, fill=color if fill_color else "")
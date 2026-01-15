import tkinter as tk
from tkinter import ttk, messagebox
from math import ceil
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import numpy as np
import json
import os


# ============================================================
# CONFIGURACIÓN - MANEJO DE ARCHIVO JSON
# ============================================================
CONFIG_FILE = "sunsolutions_config.json"

DEFAULT_CONFIG = {
    "precios": {
        "panel": 2000,
        "estructura_single_row": 1000,
        "estructura_multirow": 2000,
        "instalacion_single_row": 8600,
        "instalacion_multirow": 9300,
        "bateria_normal": 15000,
        "bateria_inteligente": 35000
    },
    "inversores": {
        "rango_1": {"limite_kw": 3, "precio": 7000},
        "rango_2": {"limite_kw": 6, "precio": 10500},
        "rango_3": {"limite_kw": 10, "precio": 15000},
        "rango_4": {"limite_kw": 999, "precio": 25000}
    },
    "tarifas_cfe": {
        "basico_limite": 75,
        "basico_precio": 1.103,
        "intermedio_limite": 100,
        "intermedio_precio": 1.340,
        "excedente_precio": 3.917,
        "alto_consumo_limite": 1700,
        "alto_consumo_precio": 5.787,
        "alto_consumo_cargo_fijo": 282
    },
    "parametros_sistema": {
        "eficiencia": 0.85,
        "horas_luz_promedio": 5,
        "inflacion_anual": 0.045,
        "degradacion_panel": 0.006,
        "degradacion_bateria_normal": 0.025,
        "degradacion_bateria_inteligente": 0.015,
        "ahorro_sistema_base": 0.65,
        "ahorro_con_baterias": 0.88,
        "ahorro_bateria_inteligente": 0.95
    },
    "validacion": {
        "consumo_min": 25,
        "consumo_max": 10000,
        "capacidad_panel_min": 400,
        "capacidad_panel_max": 630
    }
}


def cargar_configuracion():
    """Carga la configuración desde el archivo JSON o crea uno con valores por defecto"""
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                config = json.load(f)
                for key in DEFAULT_CONFIG:
                    if key not in config:
                        config[key] = DEFAULT_CONFIG[key]
                return config
        else:
            guardar_configuracion(DEFAULT_CONFIG)
            return DEFAULT_CONFIG.copy()
    except Exception as e:
        messagebox.showwarning("Advertencia", 
            f"Error al cargar configuración: {e}\nUsando valores por defecto.")
        return DEFAULT_CONFIG.copy()


def guardar_configuracion(config):
    """Guarda la configuración en el archivo JSON"""
    try:
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=4, ensure_ascii=False)
        return True
    except Exception as e:
        messagebox.showerror("Error", f"No se pudo guardar la configuración: {e}")
        return False


CONFIG = cargar_configuracion()


# ============================================================
# FUNCIONES DE VALIDACIÓN
# ============================================================
def validar_consumo(valor, nombre_campo="Consumo"):
    """Valida que el consumo esté en el rango permitido"""
    try:
        num = float(valor)
        min_val = CONFIG["validacion"]["consumo_min"]
        max_val = CONFIG["validacion"]["consumo_max"]
        
        if num < min_val or num > max_val:
            return False, f"{nombre_campo} debe estar entre {min_val} y {max_val} kWh"
        return True, num
    except ValueError:
        return False, f"{nombre_campo} debe ser un número válido"


def validar_capacidad_panel(valor):
    """Valida que la capacidad del panel esté en el rango permitido"""
    try:
        num = float(valor)
        min_val = CONFIG["validacion"]["capacidad_panel_min"]
        max_val = CONFIG["validacion"]["capacidad_panel_max"]
        
        if num < min_val or num > max_val:
            return False, f"Capacidad debe estar entre {min_val} y {max_val} watts"
        return True, num
    except ValueError:
        return False, "Capacidad debe ser un número válido"


def validar_campo_numerico(valor, nombre_campo, minimo=0, maximo=float('inf')):
    """Validación genérica para campos numéricos"""
    if valor.strip() == "":
        return False, f"{nombre_campo} es requerido"
    try:
        num = float(valor)
        if num < minimo:
            return False, f"{nombre_campo} debe ser mayor o igual a {minimo}"
        if num > maximo:
            return False, f"{nombre_campo} debe ser menor o igual a {maximo}"
        return True, num
    except ValueError:
        return False, f"{nombre_campo} debe ser un número válido"


# ============================================================
# FUNCIONES DE CÁLCULO DE COSTOS CFE
# ============================================================
def calcular_costo_bimestre(consumo):
    """Calcula el costo de un solo bimestre según la tarifa progresiva"""
    tarifas = CONFIG["tarifas_cfe"]
    total_kwh = consumo
    costo_total = 0

    if total_kwh > tarifas["alto_consumo_limite"]:
        costo_total = tarifas["alto_consumo_cargo_fijo"] + \
                      (total_kwh - tarifas["alto_consumo_limite"]) * tarifas["alto_consumo_precio"]
        restante = tarifas["alto_consumo_limite"]
    else:
        restante = total_kwh

    if restante >= tarifas["basico_limite"]:
        costo_total += tarifas["basico_limite"] * tarifas["basico_precio"]
        restante -= tarifas["basico_limite"]
    else:
        costo_total += restante * tarifas["basico_precio"]
        restante = 0

    if restante >= tarifas["intermedio_limite"]:
        costo_total += tarifas["intermedio_limite"] * tarifas["intermedio_precio"]
        restante -= tarifas["intermedio_limite"]
    else:
        costo_total += restante * tarifas["intermedio_precio"]
        restante = 0

    if restante > 0:
        costo_total += restante * tarifas["excedente_precio"]

    return round(costo_total, 2)


def costoanual(anual):
    """Calcula el costo para cada bimestre de una lista de consumos anuales"""
    if len(anual) != 6:
        raise ValueError("La lista debe contener exactamente 6 bimestres.")
    return [calcular_costo_bimestre(consumo) for consumo in anual]


# ============================================================
# FUNCIÓN DE CÁLCULO DE PANEL
# ============================================================
def calcular_paneles(consumos, capacidad_watts):
    """Calcula la cantidad de paneles necesarios en base a los consumos"""
    params = CONFIG["parametros_sistema"]
    consumo_anual = sum(consumos)
    dias = 365
    generacion_panel = (capacidad_watts / 1000) * params["eficiencia"] * \
                       params["horas_luz_promedio"] * dias
    paneles = consumo_anual / generacion_panel
    return ceil(paneles), consumo_anual, generacion_panel


# ============================================================
# FUNCIÓN DE CÁLCULO DE COSTOS
# ============================================================
def calcular_costos_sistema(paneles, tipo_estructura, consumo_anual_kwh):
    """Calcula los costos de un sistema fotovoltaico"""
    precios = CONFIG["precios"]
    inversores = CONFIG["inversores"]
    
    kwh_promedio = consumo_anual_kwh / 365 / CONFIG["parametros_sistema"]["horas_luz_promedio"]
    
    if kwh_promedio < inversores["rango_1"]["limite_kw"]:
        precio_inversor = inversores["rango_1"]["precio"]
    elif kwh_promedio < inversores["rango_2"]["limite_kw"]:
        precio_inversor = inversores["rango_2"]["precio"]
    elif kwh_promedio < inversores["rango_3"]["limite_kw"]:
        precio_inversor = inversores["rango_3"]["precio"]
    else:
        precio_inversor = inversores["rango_4"]["precio"]
    
    if tipo_estructura == "multirow":
        precio_estructura = precios["estructura_multirow"]
        precio_instalacion = precios["instalacion_multirow"]
    else:
        precio_estructura = precios["estructura_single_row"]
        precio_instalacion = precios["instalacion_single_row"]
    
    costo_paneles = paneles * precios["panel"]
    costo_estructura = paneles * precio_estructura
    costo_instalacion = paneles * precio_instalacion
    costo_inversor = precio_inversor
    
    costo_total_proveedor = costo_paneles + costo_estructura + costo_inversor
    precio_total_cliente = costo_instalacion
    
    return {
        "costo_paneles": costo_paneles,
        "costo_estructura": costo_estructura,
        "costo_inversor": costo_inversor,
        "costo_instalacion": costo_instalacion,
        "costo_total_proveedor": costo_total_proveedor,
        "precio_total_cliente": precio_total_cliente,
        "margen": precio_total_cliente - costo_total_proveedor
    }


def calcular_sistema_con_baterias(costos_base, num_baterias):
    """Calcula costos agregando baterías al sistema"""
    precio_bateria = CONFIG["precios"]["bateria_normal"]
    costo_baterias = num_baterias * precio_bateria
    
    return {
        **costos_base,
        "costo_baterias": costo_baterias,
        "costo_total_proveedor": costos_base["costo_total_proveedor"] + costo_baterias,
        "precio_total_cliente": costos_base["precio_total_cliente"] + costo_baterias
    }


def calcular_sistema_bateria_inteligente(costos_base):
    """Calcula costos con batería inteligente"""
    precio_bateria_inteligente = CONFIG["precios"]["bateria_inteligente"]
    return {
        **costos_base,
        "costo_bateria_inteligente": precio_bateria_inteligente,
        "costo_total_proveedor": costos_base["costo_total_proveedor"] + precio_bateria_inteligente,
        "precio_total_cliente": costos_base["precio_total_cliente"] + precio_bateria_inteligente
    }


# ============================================================
# APLICACIÓN PRINCIPAL
# ============================================================
class OraliaApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sun Solutions - Comparativa de Sistemas Fotovoltaicos")
        
        try:
            self.attributes("-fullscreen", True)
        except:
            self.state("zoomed")
        
        self.bind("<Escape>", lambda e: self.quit())
        
        self.opciones = {
            "Cuenta con historial": "PantallaHistorial"
        }
        
        self.datos_usuario = {}
        
        container = tk.Frame(self)
        container.pack(fill="both", expand=True)
        
        self.frames = {}
        
        for Pantalla in (PantallaPrincipal, PantallaHistorial,
                         PantallaSinHistorial, PantallaResultado,
                         PantallaAnalisisCostos, PantallaAnalisisFinanciero,
                         PantallaConfiguracion):
            nombre = Pantalla.__name__
            frame = Pantalla(parent=container, controller=self)
            frame.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.frames[nombre] = frame
        
        self.show_frame("PantallaPrincipal")
    
    def show_frame(self, nombre):
        frame = self.frames[nombre]
        frame.tkraise()
    
    def recargar_configuracion(self):
        """Recarga la configuración global"""
        global CONFIG
        CONFIG = cargar_configuracion()


# ============================================================
# PANTALLA PRINCIPAL
# ============================================================
class PantallaPrincipal(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        
        frame = tk.Frame(self)
        frame.place(relx=0.5, rely=0.5, anchor="center")
        
        title = tk.Label(frame, text="Sun Solutions",
                         font=("Helvetica", 32, "bold"), fg="#f39c12")
        title.pack(pady=10)
        
        subtitle = tk.Label(frame,
                           text="Comparativa de Sistemas Fotovoltaicos y sus Rendimientos",
                           font=("Helvetica", 18))
        subtitle.pack(pady=10)
        
        tk.Label(frame, text="Seleccione una opción:",
                 font=("Helvetica", 14)).pack(pady=15)
        
        self.seleccion = tk.StringVar()
        combo = ttk.Combobox(frame, textvariable=self.seleccion,
                             state="readonly", width=40, font=("Helvetica", 12))
        combo["values"] = list(controller.opciones.keys())
        combo.current(0)
        combo.pack(pady=10)
        
        btn_frame = tk.Frame(frame)
        btn_frame.pack(pady=20)
        
        tk.Button(btn_frame, text="Continuar", width=20, height=2,
                  bg="#27ae60", fg="white", font=("Helvetica", 12, "bold"),
                  command=self.buscar).pack(side="left", padx=10)
        
        tk.Button(btn_frame, text="Configuración", width=20, height=2,
                  bg="#3498db", fg="white", font=("Helvetica", 12, "bold"),
                  command=lambda: controller.show_frame("PantallaConfiguracion")).pack(side="left", padx=10)
        
        tk.Button(frame, text="Salir", width=20, height=2, bg="#c0392b",
                  fg="white", font=("Helvetica", 12),
                  command=controller.quit).pack(pady=20)
    
    def buscar(self):
        seleccion = self.seleccion.get()
        destino = self.controller.opciones.get(seleccion)
        if destino:
            self.controller.show_frame(destino)


# ============================================================
# PANTALLA DE CONFIGURACIÓN
# ============================================================
class PantallaConfiguracion(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        
        canvas = tk.Canvas(self)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        self.scrollable_frame = tk.Frame(canvas)
        
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        title = tk.Label(self.scrollable_frame, 
                        text="Configuración del Sistema",
                        font=("Helvetica", 24, "bold"))
        title.pack(pady=20)
        
        main_frame = tk.Frame(self.scrollable_frame)
        main_frame.pack(pady=10, padx=50)
        
        self.entries = {}
        
        self.crear_seccion(main_frame, "Precios de Componentes", [
            ("panel", "Precio Panel Solar ($):", "precios"),
            ("estructura_single_row", "Estructura Single Row ($):", "precios"),
            ("estructura_multirow", "Estructura Multirow ($):", "precios"),
            ("instalacion_single_row", "Instalación Single Row ($):", "precios"),
            ("instalacion_multirow", "Instalación Multirow ($):", "precios"),
            ("bateria_normal", "Batería Normal ($):", "precios"),
            ("bateria_inteligente", "Batería Inteligente ($):", "precios"),
        ])
        
        tk.Label(main_frame, text="Precios de Inversores",
                font=("Helvetica", 16, "bold"), fg="#2c3e50").pack(pady=(20, 10), anchor="w")
        
        inversor_frame = tk.Frame(main_frame, relief="groove", borderwidth=2)
        inversor_frame.pack(fill="x", pady=5)
        
        for i, rango in enumerate(["rango_1", "rango_2", "rango_3", "rango_4"]):
            row = tk.Frame(inversor_frame)
            row.pack(fill="x", pady=5, padx=10)
            
            tk.Label(row, text=f"Rango {i+1} - Límite kW:", 
                    font=("Helvetica", 11), width=20, anchor="w").pack(side="left")
            
            entry_limite = tk.Entry(row, width=10, font=("Helvetica", 11))
            entry_limite.pack(side="left", padx=5)
            self.entries[f"inversor_{rango}_limite"] = entry_limite
            
            tk.Label(row, text="Precio ($):", 
                    font=("Helvetica", 11)).pack(side="left", padx=(20, 5))
            
            entry_precio = tk.Entry(row, width=15, font=("Helvetica", 11))
            entry_precio.pack(side="left", padx=5)
            self.entries[f"inversor_{rango}_precio"] = entry_precio
        
        self.crear_seccion(main_frame, "Tarifas CFE", [
            ("basico_limite", "Límite Básico (kWh):", "tarifas_cfe"),
            ("basico_precio", "Precio Básico ($/kWh):", "tarifas_cfe"),
            ("intermedio_limite", "Límite Intermedio (kWh):", "tarifas_cfe"),
            ("intermedio_precio", "Precio Intermedio ($/kWh):", "tarifas_cfe"),
            ("excedente_precio", "Precio Excedente ($/kWh):", "tarifas_cfe"),
            ("alto_consumo_limite", "Límite Alto Consumo (kWh):", "tarifas_cfe"),
            ("alto_consumo_precio", "Precio Alto Consumo ($/kWh):", "tarifas_cfe"),
            ("alto_consumo_cargo_fijo", "Cargo Fijo Alto Consumo ($):", "tarifas_cfe"),
        ])
        
        self.crear_seccion(main_frame, "Parámetros del Sistema", [
            ("eficiencia", "Eficiencia del Sistema (0-1):", "parametros_sistema"),
            ("horas_luz_promedio", "Horas de Luz Promedio:", "parametros_sistema"),
            ("inflacion_anual", "Inflación Anual (0-1):", "parametros_sistema"),
            ("degradacion_panel", "Degradación Panel Anual (0-1):", "parametros_sistema"),
            ("degradacion_bateria_normal", "Degradación Batería Normal (0-1):", "parametros_sistema"),
            ("degradacion_bateria_inteligente", "Degradación Batería Inteligente (0-1):", "parametros_sistema"),
        ])
        
        self.crear_seccion(main_frame, "Rangos de Validación", [
            ("consumo_min", "Consumo Mínimo (kWh):", "validacion"),
            ("consumo_max", "Consumo Máximo (kWh):", "validacion"),
            ("capacidad_panel_min", "Capacidad Panel Mín (W):", "validacion"),
            ("capacidad_panel_max", "Capacidad Panel Máx (W):", "validacion"),
        ])
        
        btn_frame = tk.Frame(self.scrollable_frame)
        btn_frame.pack(pady=30)
        
        tk.Button(btn_frame, text="Guardar Configuración", width=25, height=2,
                  bg="#27ae60", fg="white", font=("Helvetica", 12, "bold"),
                  command=self.guardar).pack(side="left", padx=10)
        
        tk.Button(btn_frame, text="Restaurar Valores por Defecto", width=25, height=2,
                  bg="#e67e22", fg="white", font=("Helvetica", 12, "bold"),
                  command=self.restaurar_defecto).pack(side="left", padx=10)
        
        tk.Button(btn_frame, text="Volver", width=20, height=2,
                  bg="#7f8c8d", fg="white", font=("Helvetica", 12),
                  command=lambda: controller.show_frame("PantallaPrincipal")).pack(side="left", padx=10)
    
    def crear_seccion(self, parent, titulo, campos):
        """Crea una sección de configuración con sus campos"""
        tk.Label(parent, text=titulo,
                font=("Helvetica", 16, "bold"), fg="#2c3e50").pack(pady=(20, 10), anchor="w")
        
        section_frame = tk.Frame(parent, relief="groove", borderwidth=2)
        section_frame.pack(fill="x", pady=5)
        
        for key, label, categoria in campos:
            row = tk.Frame(section_frame)
            row.pack(fill="x", pady=5, padx=10)
            
            tk.Label(row, text=label, font=("Helvetica", 11), 
                    width=35, anchor="w").pack(side="left")
            
            entry = tk.Entry(row, width=20, font=("Helvetica", 11))
            entry.pack(side="left", padx=10)
            
            self.entries[f"{categoria}_{key}"] = entry
    
    def tkraise(self):
        """Al mostrar la pantalla, cargar valores actuales"""
        self.cargar_valores()
        super().tkraise()
    
    def cargar_valores(self):
        """Carga los valores actuales de la configuración en los campos"""
        global CONFIG
        CONFIG = cargar_configuracion()
        
        for key in CONFIG["precios"]:
            entry_key = f"precios_{key}"
            if entry_key in self.entries:
                self.entries[entry_key].delete(0, tk.END)
                self.entries[entry_key].insert(0, str(CONFIG["precios"][key]))
        
        for rango in ["rango_1", "rango_2", "rango_3", "rango_4"]:
            self.entries[f"inversor_{rango}_limite"].delete(0, tk.END)
            self.entries[f"inversor_{rango}_limite"].insert(0, str(CONFIG["inversores"][rango]["limite_kw"]))
            self.entries[f"inversor_{rango}_precio"].delete(0, tk.END)
            self.entries[f"inversor_{rango}_precio"].insert(0, str(CONFIG["inversores"][rango]["precio"]))
        
        for key in CONFIG["tarifas_cfe"]:
            entry_key = f"tarifas_cfe_{key}"
            if entry_key in self.entries:
                self.entries[entry_key].delete(0, tk.END)
                self.entries[entry_key].insert(0, str(CONFIG["tarifas_cfe"][key]))
        
        for key in CONFIG["parametros_sistema"]:
            entry_key = f"parametros_sistema_{key}"
            if entry_key in self.entries:
                self.entries[entry_key].delete(0, tk.END)
                self.entries[entry_key].insert(0, str(CONFIG["parametros_sistema"][key]))
        
        for key in CONFIG["validacion"]:
            entry_key = f"validacion_{key}"
            if entry_key in self.entries:
                self.entries[entry_key].delete(0, tk.END)
                self.entries[entry_key].insert(0, str(CONFIG["validacion"][key]))
    
    def guardar(self):
        """Valida y guarda la configuración"""
        global CONFIG
        
        try:
            nueva_config = {
                "precios": {},
                "inversores": {},
                "tarifas_cfe": {},
                "parametros_sistema": {},
                "validacion": {}
            }
            
            for key in ["panel", "estructura_single_row", "estructura_multirow",
                       "instalacion_single_row", "instalacion_multirow",
                       "bateria_normal", "bateria_inteligente"]:
                valor = self.entries[f"precios_{key}"].get()
                valido, resultado = validar_campo_numerico(valor, f"Precio {key}", 0)
                if not valido:
                    messagebox.showerror("Error de Validación", resultado)
                    return
                nueva_config["precios"][key] = resultado
            
            for rango in ["rango_1", "rango_2", "rango_3", "rango_4"]:
                limite = self.entries[f"inversor_{rango}_limite"].get()
                precio = self.entries[f"inversor_{rango}_precio"].get()
                
                valido, resultado = validar_campo_numerico(limite, f"Límite {rango}", 0)
                if not valido:
                    messagebox.showerror("Error de Validación", resultado)
                    return
                limite_val = resultado
                
                valido, resultado = validar_campo_numerico(precio, f"Precio {rango}", 0)
                if not valido:
                    messagebox.showerror("Error de Validación", resultado)
                    return
                precio_val = resultado
                
                nueva_config["inversores"][rango] = {
                    "limite_kw": limite_val,
                    "precio": precio_val
                }
            
            for key in ["basico_limite", "basico_precio", "intermedio_limite",
                       "intermedio_precio", "excedente_precio", "alto_consumo_limite",
                       "alto_consumo_precio", "alto_consumo_cargo_fijo"]:
                valor = self.entries[f"tarifas_cfe_{key}"].get()
                valido, resultado = validar_campo_numerico(valor, f"Tarifa {key}", 0)
                if not valido:
                    messagebox.showerror("Error de Validación", resultado)
                    return
                nueva_config["tarifas_cfe"][key] = resultado
            
            params_validar = [
                ("eficiencia", 0, 1),
                ("horas_luz_promedio", 1, 24),
                ("inflacion_anual", 0, 1),
                ("degradacion_panel", 0, 1),
                ("degradacion_bateria_normal", 0, 1),
                ("degradacion_bateria_inteligente", 0, 1),
            ]
            
            for key, minimo, maximo in params_validar:
                entry_key = f"parametros_sistema_{key}"
                if entry_key in self.entries:
                    valor = self.entries[entry_key].get()
                    valido, resultado = validar_campo_numerico(valor, f"Parámetro {key}", minimo, maximo)
                    if not valido:
                        messagebox.showerror("Error de Validación", resultado)
                        return
                    nueva_config["parametros_sistema"][key] = resultado
            
            nueva_config["parametros_sistema"]["ahorro_sistema_base"] = CONFIG["parametros_sistema"]["ahorro_sistema_base"]
            nueva_config["parametros_sistema"]["ahorro_con_baterias"] = CONFIG["parametros_sistema"]["ahorro_con_baterias"]
            nueva_config["parametros_sistema"]["ahorro_bateria_inteligente"] = CONFIG["parametros_sistema"]["ahorro_bateria_inteligente"]
            
            for key in ["consumo_min", "consumo_max", "capacidad_panel_min", "capacidad_panel_max"]:
                valor = self.entries[f"validacion_{key}"].get()
                valido, resultado = validar_campo_numerico(valor, f"Validación {key}", 0)
                if not valido:
                    messagebox.showerror("Error de Validación", resultado)
                    return
                nueva_config["validacion"][key] = resultado
            
            if nueva_config["validacion"]["consumo_min"] >= nueva_config["validacion"]["consumo_max"]:
                messagebox.showerror("Error", "Consumo mínimo debe ser menor que consumo máximo")
                return
            
            if nueva_config["validacion"]["capacidad_panel_min"] >= nueva_config["validacion"]["capacidad_panel_max"]:
                messagebox.showerror("Error", "Capacidad mínima debe ser menor que capacidad máxima")
                return
            
            if guardar_configuracion(nueva_config):
                CONFIG = nueva_config
                self.controller.recargar_configuracion()
                messagebox.showinfo("Éxito", "Configuración guardada correctamente")
            
        except Exception as e:
            messagebox.showerror("Error", f"Error al guardar: {str(e)}")
    
    def restaurar_defecto(self):
        """Restaura los valores por defecto"""
        if messagebox.askyesno("Confirmar", "¿Está seguro de restaurar los valores por defecto?"):
            global CONFIG
            CONFIG = DEFAULT_CONFIG.copy()
            guardar_configuracion(CONFIG)
            self.cargar_valores()
            messagebox.showinfo("Éxito", "Valores restaurados a los valores por defecto")


# ============================================================
# PANTALLA CON HISTORIAL
# ============================================================
class PantallaHistorial(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        
        frame = tk.Frame(self)
        frame.place(relx=0.5, rely=0.5, anchor="center")
        
        tk.Label(frame, text="Comparativa de sistemas en base al historial",
                 font=("Helvetica", 18, "bold")).pack(pady=15)
        
        self.instruccion_label = tk.Label(frame, 
                 text=f"Ingrese sus últimos 6 bimestres de consumo (kWh):",
                 font=("Helvetica", 14))
        self.instruccion_label.pack(pady=5)
        
        self.rango_label = tk.Label(frame, 
                 text=f"Rango válido: {CONFIG['validacion']['consumo_min']} - {CONFIG['validacion']['consumo_max']} kWh",
                 font=("Helvetica", 11), fg="#7f8c8d")
        self.rango_label.pack(pady=2)
        
        bimestres_frame = tk.Frame(frame)
        bimestres_frame.pack(pady=10)
        
        self.bimestres = []
        self.bimestre_labels = []
        
        for i in range(6):
            row = tk.Frame(bimestres_frame)
            row.pack(fill="x", pady=3)
            
            lbl = tk.Label(row, text=f"Bimestre {i + 1}:", font=("Helvetica", 12), width=12, anchor="e")
            lbl.pack(side="left", padx=5)
            
            entry = tk.Entry(row, width=20, font=("Helvetica", 12))
            entry.pack(side="left", padx=5)
            
            error_lbl = tk.Label(row, text="", font=("Helvetica", 10), fg="red", width=30, anchor="w")
            error_lbl.pack(side="left", padx=5)
            
            self.bimestres.append(entry)
            self.bimestre_labels.append(error_lbl)
            
            entry.bind("<FocusOut>", lambda e, idx=i: self.validar_bimestre(idx))
        
        municipios = [
            "Abasolo", "Agualeguas", "Los Aldamas", "Allende", "Anáhuac",
            "Apodaca", "Aramberri", "Bustamante", "Cadereyta Jiménez", "Carmen",
            "Cerralvo", "Ciénega de Flores", "China", "Dr. Arroyo", "Dr. Coss",
            "El Carmen", "García", "General Bravo", "General Escobedo",
            "General Terán", "General Treviño", "General Zaragoza",
            "General Zuazua", "Guadalupe", "Higueras", "Hualahuises", "Iturbide",
            "Juárez", "Linares", "Melchor Ocampo", "Mier y Noriega", "Mina",
            "Montemorelos", "Monterrey", "Pesquería", "Parás", "Rayones",
            "Sabinas Hidalgo", "Salinas Victoria", "San Nicolás de los Garza",
            "San Pedro Garza García", "Santa Catarina", "Santiago",
            "Villa de García", "Villaldama", "Galeana", "Los Ramones", "El Salto"
        ]
        
        tk.Label(frame, text="Seleccione su municipio:",
                 font=("Helvetica", 14)).pack(pady=10)
        
        self.municipio = tk.StringVar()
        combo_mun = ttk.Combobox(frame, textvariable=self.municipio,
                                 state="readonly", width=40, font=("Helvetica", 11))
        combo_mun["values"] = municipios
        combo_mun.current(0)
        combo_mun.pack(pady=10)
        
        capacidad_frame = tk.Frame(frame)
        capacidad_frame.pack(pady=10)
        
        tk.Label(capacidad_frame, text="Capacidad de paneles (watts):",
                 font=("Helvetica", 12)).pack(side="left", padx=5)
        
        self.capacidad_paneles = tk.Entry(capacidad_frame, width=15, font=("Helvetica", 12))
        self.capacidad_paneles.pack(side="left", padx=5)
        
        self.capacidad_error = tk.Label(capacidad_frame, text="", font=("Helvetica", 10), fg="red")
        self.capacidad_error.pack(side="left", padx=5)
        
        self.capacidad_rango = tk.Label(frame, 
                 text=f"Rango válido: {CONFIG['validacion']['capacidad_panel_min']} - {CONFIG['validacion']['capacidad_panel_max']} W",
                 font=("Helvetica", 11), fg="#7f8c8d")
        self.capacidad_rango.pack(pady=2)
        
        self.capacidad_paneles.bind("<FocusOut>", self.validar_capacidad)
        
        btn_frame = tk.Frame(frame)
        btn_frame.pack(pady=20)
        
        tk.Button(btn_frame, text="Calcular", width=20, height=2, 
                  bg="#27ae60", fg="white", font=("Helvetica", 12, "bold"),
                  command=self.guardar_y_continuar).pack(side="left", padx=10)
        
        tk.Button(btn_frame, text="Volver", width=20, height=2,
                  bg="#7f8c8d", fg="white", font=("Helvetica", 12),
                  command=lambda: controller.show_frame("PantallaPrincipal")).pack(side="left", padx=10)
    
    def tkraise(self):
        self.rango_label.config(
            text=f"Rango válido: {CONFIG['validacion']['consumo_min']} - {CONFIG['validacion']['consumo_max']} kWh"
        )
        self.capacidad_rango.config(
            text=f"Rango válido: {CONFIG['validacion']['capacidad_panel_min']} - {CONFIG['validacion']['capacidad_panel_max']} W"
        )
        super().tkraise()
    
    def validar_bimestre(self, idx):
        valor = self.bimestres[idx].get().strip()
        
        if valor == "":
            self.bimestre_labels[idx].config(text="Campo requerido", fg="red")
            self.bimestres[idx].config(bg="#ffcccc")
            return False
        
        valido, resultado = validar_consumo(valor, f"Bimestre {idx + 1}")
        
        if valido:
            self.bimestre_labels[idx].config(text="✓", fg="green")
            self.bimestres[idx].config(bg="#ccffcc")
            return True
        else:
            self.bimestre_labels[idx].config(text=resultado, fg="red")
            self.bimestres[idx].config(bg="#ffcccc")
            return False
    
    def validar_capacidad(self, event=None):
        valor = self.capacidad_paneles.get().strip()
        
        if valor == "":
            self.capacidad_error.config(text="Campo requerido")
            self.capacidad_paneles.config(bg="#ffcccc")
            return False
        
        valido, resultado = validar_capacidad_panel(valor)
        
        if valido:
            self.capacidad_error.config(text="✓", fg="green")
            self.capacidad_paneles.config(bg="#ccffcc")
            return True
        else:
            self.capacidad_error.config(text=resultado, fg="red")
            self.capacidad_paneles.config(bg="#ffcccc")
            return False
    
    def guardar_y_continuar(self):
        errores = []
        consumos_validados = []
        
        for i in range(6):
            valor = self.bimestres[i].get().strip()
            
            if valor == "":
                errores.append(f"Bimestre {i + 1}: Campo requerido")
                self.bimestre_labels[i].config(text="Campo requerido", fg="red")
                self.bimestres[i].config(bg="#ffcccc")
                continue
            
            valido, resultado = validar_consumo(valor, f"Bimestre {i + 1}")
            
            if valido:
                consumos_validados.append(resultado)
                self.bimestre_labels[i].config(text="✓", fg="green")
                self.bimestres[i].config(bg="#ccffcc")
            else:
                errores.append(resultado)
                self.bimestre_labels[i].config(text=resultado, fg="red")
                self.bimestres[i].config(bg="#ffcccc")
        
        capacidad_valor = self.capacidad_paneles.get().strip()
        capacidad = 0
        
        if capacidad_valor == "":
            errores.append("Capacidad de panel: Campo requerido")
            self.capacidad_error.config(text="Campo requerido", fg="red")
            self.capacidad_paneles.config(bg="#ffcccc")
        else:
            valido, resultado = validar_capacidad_panel(capacidad_valor)
            
            if valido:
                capacidad = resultado
                self.capacidad_error.config(text="✓", fg="green")
                self.capacidad_paneles.config(bg="#ccffcc")
            else:
                errores.append(resultado)
                self.capacidad_error.config(text=resultado, fg="red")
                self.capacidad_paneles.config(bg="#ffcccc")
        
        if errores:
            messagebox.showerror("Errores de Validación", 
                "Por favor corrija los siguientes errores:\n\n" + "\n".join(errores))
            return
        
        try:
            paneles, consumo_total, generacion_panel = calcular_paneles(
                consumos_validados, capacidad
            )
            
            municipio = self.municipio.get()
            
            self.controller.datos_usuario = {
                "consumos": [str(int(c)) for c in consumos_validados],
                "consumos_num": consumos_validados,
                "municipio": municipio,
                "capacidad_panel": capacidad,
                "paneles_necesarios": paneles,
                "consumo_anual": consumo_total,
                "generacion_panel": generacion_panel,
            }
            
            self.controller.show_frame("PantallaResultado")
            
        except Exception as e:
            messagebox.showerror("Error de Cálculo", f"Error al calcular: {str(e)}")


# ============================================================
# PANTALLA SIN HISTORIAL
# ============================================================
class PantallaSinHistorial(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        
        frame = tk.Frame(self)
        frame.place(relx=0.5, rely=0.5, anchor="center")
        
        tk.Label(frame, text="Cálculo sin historial de consumo",
                 font=("Helvetica", 22, "bold")).pack(pady=20)
        
        tk.Label(frame, text="Esta función está en desarrollo.",
                 font=("Helvetica", 14), fg="#7f8c8d").pack(pady=10)
        
        tk.Label(frame, text="Por favor, utilice la opción 'Cuenta con historial'\npara realizar el cálculo.",
                 font=("Helvetica", 12), justify="center").pack(pady=20)
        
        tk.Button(frame, text="Volver", width=20, height=2,
                  bg="#7f8c8d", fg="white", font=("Helvetica", 12),
                  command=lambda: controller.show_frame("PantallaPrincipal")).pack(pady=20)


# ============================================================
# PANTALLA RESULTADO
# ============================================================
class PantallaResultado(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        
        main_frame = tk.Frame(self)
        main_frame.place(relx=0.5, rely=0.5, anchor="center")
        
        title = tk.Label(main_frame, text="Resultados del Cálculo",
                         font=("Helvetica", 26, "bold"), fg="#2c3e50")
        title.pack(pady=20)
        
        self.info_frame = tk.Frame(main_frame, relief="groove", borderwidth=2, bg="#ecf0f1")
        self.info_frame.pack(pady=10, padx=20, ipadx=20, ipady=15)
        
        self.info_consumo = tk.Label(self.info_frame, text="", 
                                     font=("Helvetica", 14), bg="#ecf0f1")
        self.info_consumo.pack(pady=5)
        
        self.info_generacion = tk.Label(self.info_frame, text="", 
                                        font=("Helvetica", 14), bg="#ecf0f1")
        self.info_generacion.pack(pady=5)
        
        self.info_paneles = tk.Label(self.info_frame, text="", 
                                     font=("Helvetica", 16, "bold"), bg="#ecf0f1", fg="#27ae60")
        self.info_paneles.pack(pady=5)
        
        diseno_frame = tk.Frame(main_frame)
        diseno_frame.pack(pady=20)
        
        tk.Label(diseno_frame, text="Seleccione tipo de diseño:",
                 font=("Helvetica", 14)).pack(pady=5)
        
        self.tipo_diseno = tk.StringVar()
        self.combo_diseno = ttk.Combobox(
            diseno_frame, state="readonly", textvariable=self.tipo_diseno,
            values=[
                "Seleccione una opción...",
                "Dos líneas de diferentes valores",
                "Multirow",
                "Múltiples multirow",
                "Solución parcial",
                "No es posible"
            ],
            width=40, font=("Helvetica", 11)
        )
        self.combo_diseno.current(0)
        self.combo_diseno.pack(pady=10)
        self.combo_diseno.bind("<<ComboboxSelected>>", self.mostrar_inputs)
        
        self.dynamic_frame = tk.Frame(main_frame)
        self.dynamic_frame.pack(pady=10)
        
        btn_frame = tk.Frame(main_frame)
        btn_frame.pack(pady=20)
        
        tk.Button(btn_frame, text="Analizar Costos y Amortización",
                  command=self.ir_a_analisis_costos,
                  width=30, height=2, bg="#3498db", fg="white",
                  font=("Helvetica", 12, "bold")).pack(side="left", padx=10)
        
        tk.Button(btn_frame, text="Análisis Financiero (25 años)",
                  command=self.ir_a_analisis_financiero,
                  width=30, height=2, bg="#e74c3c", fg="white",
                  font=("Helvetica", 12, "bold")).pack(side="left", padx=10)
        
        tk.Button(main_frame, text="Volver al inicio",
                  command=lambda: controller.show_frame("PantallaPrincipal"),
                  width=20, height=2, bg="#7f8c8d", fg="white",
                  font=("Helvetica", 11)).pack(pady=10)
    
    def tkraise(self):
        datos = self.controller.datos_usuario
        
        if datos:
            self.info_consumo.config(
                text=f"Consumo anual total: {datos['consumo_anual']:,.0f} kWh"
            )
            self.info_generacion.config(
                text=f"Generación anual por panel: {datos['generacion_panel']:,.2f} kWh"
            )
            self.info_paneles.config(
                text=f"Paneles necesarios: {datos['paneles_necesarios']}"
            )
        
        super().tkraise()
    
    def mostrar_inputs(self, event=None):
        for widget in self.dynamic_frame.winfo_children():
            widget.destroy()
        
        opcion = self.tipo_diseno.get()
        
        if opcion in ["Seleccione una opción...", "No es posible"]:
            return
        
        if opcion == "Dos líneas de diferentes valores":
            row1 = tk.Frame(self.dynamic_frame)
            row1.pack(pady=5)
            tk.Label(row1, text="Paneles en línea 1:", 
                    font=("Helvetica", 11)).pack(side="left", padx=5)
            self.linea1 = tk.Entry(row1, width=15, font=("Helvetica", 11))
            self.linea1.pack(side="left", padx=5)
            
            row2 = tk.Frame(self.dynamic_frame)
            row2.pack(pady=5)
            tk.Label(row2, text="Paneles en línea 2:", 
                    font=("Helvetica", 11)).pack(side="left", padx=5)
            self.linea3 = tk.Entry(row2, width=15, font=("Helvetica", 11))
            self.linea3.pack(side="left", padx=5)
        
        elif opcion == "Multirow":
            row = tk.Frame(self.dynamic_frame)
            row.pack(pady=5)
            tk.Label(row, text="Paneles por row:", 
                    font=("Helvetica", 11)).pack(side="left", padx=5)
            self.row_count = tk.Entry(row, width=15, font=("Helvetica", 11))
            self.row_count.pack(side="left", padx=5)
        
        elif opcion == "Múltiples multirow":
            row = tk.Frame(self.dynamic_frame)
            row.pack(pady=5)
            tk.Label(row, text="Cantidad de filas a configurar:", 
                    font=("Helvetica", 11)).pack(side="left", padx=5)
            self.rows_number_entry = tk.Entry(row, width=15, font=("Helvetica", 11))
            self.rows_number_entry.pack(side="left", padx=5)
            
            tk.Button(self.dynamic_frame, text="Generar campos",
                      command=self.generar_filas_multirow,
                      bg="#3498db", fg="white").pack(pady=10)
            
            self.filas_frame = tk.Frame(self.dynamic_frame)
            self.filas_frame.pack()
        
        elif opcion == "Solución parcial":
            row = tk.Frame(self.dynamic_frame)
            row.pack(pady=5)
            tk.Label(row, text="Paneles a colocar:", 
                    font=("Helvetica", 11)).pack(side="left", padx=5)
            self.parcial_entry = tk.Entry(row, width=15, font=("Helvetica", 11))
            self.parcial_entry.pack(side="left", padx=5)
    
    def generar_filas_multirow(self):
        for w in self.filas_frame.winfo_children():
            w.destroy()
        
        try:
            total_rows = int(self.rows_number_entry.get())
            if total_rows <= 0 or total_rows > 20:
                messagebox.showerror("Error", "Ingrese un número entre 1 y 20")
                return
        except ValueError:
            messagebox.showerror("Error", "Ingrese un número válido")
            return
        
        self.multirow_entries = []
        
        for i in range(total_rows):
            row = tk.Frame(self.filas_frame)
            row.pack(pady=3)
            tk.Label(row, text=f"Paneles en row {i+1}:", 
                    font=("Helvetica", 10)).pack(side="left", padx=5)
            entry = tk.Entry(row, width=10, font=("Helvetica", 10))
            entry.pack(side="left", padx=5)
            self.multirow_entries.append(entry)
    
    def validar_diseno(self):
        opcion = self.tipo_diseno.get()
        
        if opcion == "Seleccione una opción...":
            messagebox.showerror("Error", "Por favor seleccione un tipo de diseño")
            return False
        
        return True
    
    def ir_a_analisis_costos(self):
        if not self.validar_diseno():
            return
        
        tipo_diseno = self.tipo_diseno.get()
        
        if tipo_diseno in ["Multirow", "Múltiples multirow"]:
            tipo_estructura = "multirow"
        else:
            tipo_estructura = "single_row"
        
        self.controller.datos_usuario["tipo_estructura"] = tipo_estructura
        self.controller.datos_usuario["tipo_diseno"] = tipo_diseno
        self.controller.show_frame("PantallaAnalisisCostos")
    
    def ir_a_analisis_financiero(self):
        if not self.validar_diseno():
            return
        
        tipo_diseno = self.tipo_diseno.get()
        
        if tipo_diseno in ["Multirow", "Múltiples multirow"]:
            tipo_estructura = "multirow"
        else:
            tipo_estructura = "single_row"
        
        self.controller.datos_usuario["tipo_estructura"] = tipo_estructura
        self.controller.datos_usuario["tipo_diseno"] = tipo_diseno
        self.controller.show_frame("PantallaAnalisisFinanciero")


# ============================================================
# PANTALLA ANÁLISIS DE COSTOS
# ============================================================
class PantallaAnalisisCostos(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        
        canvas = tk.Canvas(self)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        self.scrollable_frame = tk.Frame(canvas)
        
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        title = tk.Label(self.scrollable_frame, 
                        text="Análisis de Costos y Amortización",
                        font=("Helvetica", 24, "bold"), fg="#2c3e50")
        title.pack(pady=20)
        
        self.sistemas_frame = tk.Frame(self.scrollable_frame)
        self.sistemas_frame.pack(pady=10, padx=20, fill="both", expand=True)
        
        btn_frame = tk.Frame(self.scrollable_frame)
        btn_frame.pack(pady=20)
        
        tk.Button(btn_frame, text="Volver a Resultados",
                  command=lambda: controller.show_frame("PantallaResultado"),
                  width=20, height=2, bg="#7f8c8d", fg="white",
                  font=("Helvetica", 11)).pack(side="left", padx=10)
        
        tk.Button(btn_frame, text="Ir a Análisis Financiero",
                  command=lambda: controller.show_frame("PantallaAnalisisFinanciero"),
                  width=25, height=2, bg="#e74c3c", fg="white",
                  font=("Helvetica", 11, "bold")).pack(side="left", padx=10)
    
    def tkraise(self):
        for widget in self.sistemas_frame.winfo_children():
            widget.destroy()
        
        datos = self.controller.datos_usuario
        
        if not datos:
            tk.Label(self.sistemas_frame, text="No hay datos disponibles",
                    font=("Helvetica", 14)).pack()
            super().tkraise()
            return
        
        paneles = datos["paneles_necesarios"]
        tipo_estructura = datos.get("tipo_estructura", "single_row")
        consumo_anual = datos["consumo_anual"]
        generacion_panel = datos["generacion_panel"]
        
        costos_base = calcular_costos_sistema(paneles, tipo_estructura, consumo_anual)
        
        sistema1 = costos_base
        num_baterias = max(1, int(consumo_anual / 5000))
        sistema2 = calcular_sistema_con_baterias(costos_base, num_baterias)
        sistema3 = calcular_sistema_bateria_inteligente(costos_base)
        
        sistemas = [
            ("Sistema Base\n(Sin almacenamiento)", sistema1, "#3498db", 0),
            (f"Sistema con Baterías\n({num_baterias} baterías)", sistema2, "#2ecc71", 1),
            ("Sistema con\nBatería Inteligente", sistema3, "#9b59b6", 2)
        ]
        
        for i, (nombre, sistema, color, tipo_idx) in enumerate(sistemas):
            self.crear_columna_sistema(nombre, sistema, color, i, tipo_idx,
                                       generacion_panel * paneles, consumo_anual)
        
        super().tkraise()
    
    def crear_columna_sistema(self, nombre, sistema, color, columna, tipo_sistema,
                               generacion_anual, consumo_anual):
        frame = tk.Frame(self.sistemas_frame, relief="solid", borderwidth=2, bg="white")
        frame.grid(row=0, column=columna, padx=10, pady=10, sticky="nsew")
        
        self.sistemas_frame.grid_columnconfigure(columna, weight=1)
        
        tk.Label(frame, text=nombre, font=("Helvetica", 14, "bold"),
                 bg=color, fg="white", pady=10).pack(fill="x")
        
        info_frame = tk.Frame(frame, bg="white")
        info_frame.pack(pady=15, padx=10, fill="x")
        
        costos_info = [
            ("Costo Proveedor:", f"${sistema['costo_total_proveedor']:,.0f}"),
            ("Precio Cliente:", f"${sistema['precio_total_cliente']:,.0f}"),
            ("Margen:", f"${sistema['margen']:,.0f}"),
        ]
        
        for label, valor in costos_info:
            row = tk.Frame(info_frame, bg="white")
            row.pack(fill="x", pady=3)
            tk.Label(row, text=label, font=("Helvetica", 11, "bold"),
                    bg="white", anchor="w").pack(side="left")
            tk.Label(row, text=valor, font=("Helvetica", 11),
                    bg="white", anchor="e").pack(side="right")
        
        self.crear_grafica_amortizacion(frame, sistema, color, tipo_sistema)
    
    def crear_grafica_amortizacion(self, parent, sistema, color, tipo_sistema):
        datos = self.controller.datos_usuario
        params = CONFIG["parametros_sistema"]
        
        consumos_num = datos.get("consumos_num", [])
        if not consumos_num:
            consumos = [int(c) for c in datos["consumos"] if c.strip() != ""]
        else:
            consumos = consumos_num
        
        costos_bimestrales = costoanual(consumos)
        costo_anual_actual = sum(costos_bimestrales)
        
        if tipo_sistema == 0:
            ahorro_porcentaje = params["ahorro_sistema_base"]
            degradacion_panel = params["degradacion_panel"]
            degradacion_bateria = 0.0
        elif tipo_sistema == 1:
            ahorro_porcentaje = params["ahorro_con_baterias"]
            degradacion_panel = params["degradacion_panel"]
            degradacion_bateria = params["degradacion_bateria_normal"]
        else:
            ahorro_porcentaje = params["ahorro_bateria_inteligente"]
            degradacion_panel = params["degradacion_panel"]
            degradacion_bateria = params["degradacion_bateria_inteligente"]
        
        inversion_inicial = sistema['precio_total_cliente']
        inflacion = params["inflacion_anual"]
        anos_proyeccion = 15
        
        anos = np.arange(0, anos_proyeccion + 1)
        ahorro_acumulado = np.zeros(anos_proyeccion + 1)
        
        for ano in range(1, anos_proyeccion + 1):
            costo_luz_ano = costo_anual_actual * ((1 + inflacion) ** ano)
            
            degradacion_total = 1 - (degradacion_panel * ano)
            if degradacion_bateria > 0:
                degradacion_total *= (1 - (degradacion_bateria * ano))
            
            ahorro_efectivo_porcentaje = ahorro_porcentaje * degradacion_total
            ahorro_ano = costo_luz_ano * ahorro_efectivo_porcentaje
            
            ahorro_acumulado[ano] = ahorro_acumulado[ano-1] + ahorro_ano
        
        ahorro_neto = ahorro_acumulado - inversion_inicial
        
        ano_amortizacion = None
        for ano in range(1, anos_proyeccion + 1):
            if ahorro_neto[ano] >= 0:
                if ahorro_neto[ano] != ahorro_neto[ano-1]:
                    ano_amortizacion = ano - 1 + (inversion_inicial - ahorro_acumulado[ano-1]) / \
                                       (ahorro_acumulado[ano] - ahorro_acumulado[ano-1])
                else:
                    ano_amortizacion = ano
                break
        
        fig = Figure(figsize=(4, 3), dpi=80)
        ax = fig.add_subplot(111)
        
        ax.axhline(y=0, color='black', linestyle='-', linewidth=1.5)
        ax.plot(anos, ahorro_neto, color=color, linewidth=2.5, label='Ahorro neto')
        
        if ano_amortizacion and ano_amortizacion <= anos_proyeccion:
            ax.axvline(x=ano_amortizacion, color=color, linestyle='--', linewidth=2, alpha=0.7)
            ax.plot(ano_amortizacion, 0, 'o', color=color, markersize=10, 
                   markeredgecolor='black', markeredgewidth=2, zorder=5)
            ax.text(ano_amortizacion, 0, f'  {ano_amortizacion:.1f} años',
                   fontsize=9, color=color, fontweight='bold',
                   verticalalignment='bottom', horizontalalignment='left')
        
        ax.fill_between(anos, ahorro_neto, 0, where=(ahorro_neto < 0), 
                        color='red', alpha=0.1)
        ax.fill_between(anos, ahorro_neto, 0, where=(ahorro_neto >= 0), 
                        color='green', alpha=0.1)
        
        ax.set_xlabel('Años', fontsize=9)
        ax.set_ylabel('Ahorro Neto ($)', fontsize=9)
        ax.set_title('Amortización', fontsize=10, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.tick_params(labelsize=8)
        
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x/1000:.0f}k'))
        
        fig.tight_layout()
        
        canvas = FigureCanvasTkAgg(fig, parent)
        canvas.draw()
        canvas.get_tk_widget().pack(pady=10, padx=10)
        
        if ano_amortizacion and ano_amortizacion <= anos_proyeccion:
            texto = f"Amortización: {ano_amortizacion:.1f} años\nROI 15 años: ${ahorro_neto[-1]:,.0f}"
        else:
            texto = "Amortización: >15 años"
        
        tk.Label(parent, text=texto, font=("Helvetica", 10, "bold"), 
                bg="white", fg=color).pack(pady=10)


# ============================================================
# PANTALLA ANÁLISIS FINANCIERO DETALLADO
# ============================================================
class PantallaAnalisisFinanciero(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        
        canvas = tk.Canvas(self)
        scrollbar = ttk.Scrollbar(self, orient="vertical", command=canvas.yview)
        self.scrollable_frame = tk.Frame(canvas)
        
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        def _on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        title = tk.Label(self.scrollable_frame, 
                        text="Análisis Financiero Detallado - Proyección 25 años",
                        font=("Helvetica", 24, "bold"), fg="#2c3e50")
        title.pack(pady=20)
        
        self.info_frame = tk.Frame(self.scrollable_frame)
        self.info_frame.pack(pady=10, padx=20, fill="x")
        
        self.graficas_frame = tk.Frame(self.scrollable_frame)
        self.graficas_frame.pack(pady=10, padx=20, fill="both", expand=True)
        
        tk.Button(self.scrollable_frame, text="Volver a Resultados",
                  command=lambda: controller.show_frame("PantallaResultado"),
                  width=20, height=2, bg="#7f8c8d", fg="white",
                  font=("Helvetica", 11)).pack(pady=20)
    
    def tkraise(self):
        for widget in self.info_frame.winfo_children():
            widget.destroy()
        for widget in self.graficas_frame.winfo_children():
            widget.destroy()
        
        datos = self.controller.datos_usuario
        
        if not datos:
            tk.Label(self.graficas_frame, text="No hay datos disponibles",
                    font=("Helvetica", 14)).pack()
            super().tkraise()
            return
        
        params = CONFIG["parametros_sistema"]
        
        consumos_num = datos.get("consumos_num", [])
        if not consumos_num:
            consumos = [int(c) for c in datos["consumos"] if c.strip() != ""]
        else:
            consumos = consumos_num
        
        costos_bimestrales = costoanual(consumos)
        costo_anual_actual = sum(costos_bimestrales)
        
        paneles = datos["paneles_necesarios"]
        tipo_estructura = datos.get("tipo_estructura", "single_row")
        consumo_anual_kwh = datos["consumo_anual"]
        
        costos_base = calcular_costos_sistema(paneles, tipo_estructura, consumo_anual_kwh)
        num_baterias = max(1, int(consumo_anual_kwh / 5000))
        
        sistema1 = costos_base
        sistema2 = calcular_sistema_con_baterias(costos_base, num_baterias)
        sistema3 = calcular_sistema_bateria_inteligente(costos_base)
        
        sistemas_info = [
            {
                "nombre": "Sistema Base (Sin almacenamiento)",
                "costos": sistema1,
                "color": "#3498db",
                "ahorro_porcentaje": params["ahorro_sistema_base"],
                "degradacion_panel": params["degradacion_panel"],
                "degradacion_bateria": 0.0
            },
            {
                "nombre": f"Sistema con Baterías ({num_baterias} baterías)",
                "costos": sistema2,
                "color": "#2ecc71",
                "ahorro_porcentaje": params["ahorro_con_baterias"],
                "degradacion_panel": params["degradacion_panel"],
                "degradacion_bateria": params["degradacion_bateria_normal"]
            },
            {
                "nombre": "Sistema con Batería Inteligente",
                "costos": sistema3,
                "color": "#9b59b6",
                "ahorro_porcentaje": params["ahorro_bateria_inteligente"],
                "degradacion_panel": params["degradacion_panel"],
                "degradacion_bateria": params["degradacion_bateria_inteligente"]
            }
        ]
        
        self.mostrar_info_general(costo_anual_actual)
        self.crear_grafica_retorno_inversion(sistemas_info, costo_anual_actual)
        self.crear_grafica_ahorro_25_anos(sistemas_info, costo_anual_actual)
        self.crear_grafica_comparativa_anual(sistemas_info, costo_anual_actual)
        
        super().tkraise()
    
    def mostrar_info_general(self, costo_anual_actual):
        params = CONFIG["parametros_sistema"]
        inflacion_pct = params["inflacion_anual"] * 100
        
        info_text = f"Costo Anual Actual (sin paneles): ${costo_anual_actual:,.2f}  |  "
        info_text += f"Inflación tarifas: {inflacion_pct:.1f}% anual  |  "
        info_text += f"Horizonte: 25 años"
        
        tk.Label(self.info_frame, text=info_text,
                font=("Helvetica", 13), justify="center",
                bg="#ecf0f1", padx=20, pady=15).pack(fill="x")
    
    def calcular_proyeccion_25_anos(self, sistema_info, costo_anual_actual):
        anos = 25
        inflacion = CONFIG["parametros_sistema"]["inflacion_anual"]
        
        inversion_inicial = sistema_info["costos"]["precio_total_cliente"]
        ahorro_porcentaje = sistema_info["ahorro_porcentaje"]
        deg_panel = sistema_info["degradacion_panel"]
        deg_bateria = sistema_info["degradacion_bateria"]
        
        anos_array = np.arange(0, anos + 1)
        costo_acumulado_sin_paneles = np.zeros(anos + 1)
        costo_acumulado_con_paneles = np.zeros(anos + 1)
        ahorro_acumulado = np.zeros(anos + 1)
        
        costo_acumulado_con_paneles[0] = inversion_inicial
        
        for ano in range(1, anos + 1):
            costo_luz_ano = costo_anual_actual * ((1 + inflacion) ** ano)
            costo_acumulado_sin_paneles[ano] = costo_acumulado_sin_paneles[ano-1] + costo_luz_ano
            
            degradacion_total = 1 - (deg_panel * ano)
            if deg_bateria > 0:
                degradacion_total *= (1 - (deg_bateria * ano))
            
            ahorro_efectivo = ahorro_porcentaje * degradacion_total
            costo_luz_con_paneles = costo_luz_ano * (1 - ahorro_efectivo)
            
            costo_acumulado_con_paneles[ano] = costo_acumulado_con_paneles[ano-1] + costo_luz_con_paneles
            ahorro_acumulado[ano] = costo_acumulado_sin_paneles[ano] - costo_acumulado_con_paneles[ano]
        
        ano_amortizacion = None
        for ano in range(1, anos + 1):
            if ahorro_acumulado[ano] >= 0:
                ano_amortizacion = ano
                break
        
        return {
            "anos": anos_array,
            "costo_sin_paneles": costo_acumulado_sin_paneles,
            "costo_con_paneles": costo_acumulado_con_paneles,
            "ahorro_acumulado": ahorro_acumulado,
            "ano_amortizacion": ano_amortizacion,
            "ahorro_total_25anos": ahorro_acumulado[-1],
            "roi_porcentaje": (ahorro_acumulado[-1] / inversion_inicial) * 100 if inversion_inicial > 0 else 0
        }
    
    def crear_grafica_retorno_inversion(self, sistemas_info, costo_anual_actual):
        fig = Figure(figsize=(12, 5), dpi=100)
        ax = fig.add_subplot(111)
        
        for sistema in sistemas_info:
            proyeccion = self.calcular_proyeccion_25_anos(sistema, costo_anual_actual)
            
            ax.plot(proyeccion["anos"], proyeccion["ahorro_acumulado"],
                   label=sistema["nombre"], color=sistema["color"], linewidth=2.5)
            
            if proyeccion["ano_amortizacion"]:
                ax.axvline(x=proyeccion["ano_amortizacion"], 
                          color=sistema["color"], linestyle='--', alpha=0.5)
                ax.text(proyeccion["ano_amortizacion"], 0, 
                       f'{proyeccion["ano_amortizacion"]} años',
                       rotation=90, verticalalignment='bottom',
                       fontsize=9, color=sistema["color"])
        
        ax.axhline(y=0, color='black', linestyle='-', linewidth=1)
        ax.set_xlabel('Años', fontsize=12, fontweight='bold')
        ax.set_ylabel('Ahorro Acumulado ($)', fontsize=12, fontweight='bold')
        ax.set_title('Retorno de Inversión - Comparativa de Sistemas', 
                    fontsize=14, fontweight='bold')
        ax.legend(fontsize=10, loc='upper left')
        ax.grid(True, alpha=0.3)
        ax.tick_params(labelsize=10)
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x:,.0f}'))
        
        fig.tight_layout()
        
        canvas = FigureCanvasTkAgg(fig, self.graficas_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(pady=10, padx=10, fill="both", expand=True)
    
    def crear_grafica_ahorro_25_anos(self, sistemas_info, costo_anual_actual):
        fig = Figure(figsize=(12, 5), dpi=100)
        ax = fig.add_subplot(111)
        
        # Dibujar línea "Sin paneles" solo UNA vez
        proyeccion_base = self.calcular_proyeccion_25_anos(sistemas_info[0], costo_anual_actual)
        ax.plot(proyeccion_base["anos"], proyeccion_base["costo_sin_paneles"],
               label='Sin paneles solares', color='red', linewidth=2.5, linestyle='--')
        
        for sistema in sistemas_info:
            proyeccion = self.calcular_proyeccion_25_anos(sistema, costo_anual_actual)
            ax.plot(proyeccion["anos"], proyeccion["costo_con_paneles"],
                   label=sistema["nombre"], color=sistema["color"], linewidth=2.5)
        
        ax.set_xlabel('Años', fontsize=12, fontweight='bold')
        ax.set_ylabel('Costo Acumulado ($)', fontsize=12, fontweight='bold')
        ax.set_title('Proyección de Costos Acumulados a 25 años', 
                    fontsize=14, fontweight='bold')
        ax.legend(fontsize=10, loc='upper left')
        ax.grid(True, alpha=0.3)
        ax.tick_params(labelsize=10)
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x:,.0f}'))
        
        fig.tight_layout()
        
        canvas = FigureCanvasTkAgg(fig, self.graficas_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(pady=10, padx=10, fill="both", expand=True)
    
    def crear_grafica_comparativa_anual(self, sistemas_info, costo_anual_actual):
        fig = Figure(figsize=(12, 5), dpi=100)
        ax = fig.add_subplot(111)
        
        anos_mostrar = [1, 5, 10, 15, 20, 25]
        inflacion = CONFIG["parametros_sistema"]["inflacion_anual"]
        
        costos_sin_paneles = [costo_anual_actual * ((1 + inflacion) ** ano) 
                             for ano in anos_mostrar]
        
        x = np.arange(len(anos_mostrar))
        width = 0.2
        
        ax.bar(x - width*1.5, costos_sin_paneles, width, 
              label='Sin paneles', color='red', alpha=0.7)
        
        for i, sistema in enumerate(sistemas_info):
            proyeccion = self.calcular_proyeccion_25_anos(sistema, costo_anual_actual)
            
            costos_anuales = []
            for ano in anos_mostrar:
                if ano == 0:
                    costo = proyeccion["costo_con_paneles"][ano]
                else:
                    costo = proyeccion["costo_con_paneles"][ano] - proyeccion["costo_con_paneles"][ano-1]
                costos_anuales.append(max(0, costo))
            
            ax.bar(x + width*(i - 0.5), costos_anuales, width,
                  label=sistema["nombre"], color=sistema["color"], alpha=0.7)
        
        ax.set_xlabel('Año', fontsize=12, fontweight='bold')
        ax.set_ylabel('Costo Anual ($)', fontsize=12, fontweight='bold')
        ax.set_title('Comparativa de Costo Anual: Con vs Sin Paneles', 
                    fontsize=14, fontweight='bold')
        ax.set_xticks(x)
        ax.set_xticklabels([f'Año {a}' for a in anos_mostrar])
        ax.legend(fontsize=9, loc='upper left')
        ax.grid(True, alpha=0.3, axis='y')
        ax.tick_params(labelsize=10)
        ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, p: f'${x:,.0f}'))
        
        fig.tight_layout()
        
        canvas = FigureCanvasTkAgg(fig, self.graficas_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(pady=10, padx=10, fill="both", expand=True)


# ============================================================
# EJECUCIÓN
# ============================================================
if __name__ == "__main__":
    app = OraliaApp()
    app.mainloop()
"""Interfaz gráfica (Tkinter) de Banco Olivo.

Está escrita con el mismo estilo que los ejercicios de clase: una clase con la ventana,
widgets de tk/ttk y un método por cada acción. Esta capa no tiene reglas bancarias ni
SQL: todo se lo pide a ServicioBancario.

Diseño: fondo hueso, tarjetas blancas con borde fino y sombra suave, botones planos que
cambian de color al pasar el mouse, y paneles que solo aparecen cuando se necesitan
(nueva cuenta, depósito y retiro).
"""
import logging
import tkinter as tk
from datetime import datetime
from tkinter import ttk, messagebox

from modelosSB import Dinero, ErrorBancario, TipoMovimiento

# ---------------------------------------------------------------- colores
HUESO = "#F3EEE3"
SUPERFICIE = "#FBF9F4"
BLANCO = "#FFFFFF"
BORDE = "#E3DAC9"
SOMBRA = "#DDD3BF"
ARENA = "#EAE2D2"
ARENA_HOVER = "#DED3BD"

TEXTO = "#3B2D24"
TEXTO_SUAVE = "#8C7B6B"

CAFE = "#6B4F3A"
CAFE_HOVER = "#7F6049"
AZUL = "#3F6C8C"
AZUL_HOVER = "#517F9F"
AZUL_SUAVE = "#DCE7EE"
OLIVO = "#7F8F4E"
OLIVO_HOVER = "#92A25E"
OLIVO_OSCURO = "#66743D"
TERRACOTA = "#9A5236"

EXITO_FONDO = "#E4E9D0"
EXITO_TEXTO = "#4F5B2C"

DESACTIVADO_FONDO = "#E9E2D3"
DESACTIVADO_TEXTO = "#AA9D8C"

FUENTE = "Segoe UI"


class BancoApp:

    def __init__(self, ventana, servicio):
        self.ventana = ventana
        self.servicio = servicio
        self.numero_actual = None          # número de la cuenta seleccionada
        self.tipo_operacion = None         # DEPOSITO, RETIRO o None si el panel está oculto
        self.form_nueva_visible = False
        self.cargando_lista = False
        self.saldo_mostrado = 0
        self.timer_saldo = None
        self.timer_mensaje = None

        self.ventana.title("Banco Olivo")
        self.ventana.config(bg=HUESO)
        self.ajustar_tamano()
        self.configurar_estilos()

        self.var_titular = tk.StringVar()
        self.var_busqueda = tk.StringVar()
        self.var_importe = tk.StringVar()

        self.crear_encabezado()
        self.crear_cuerpo()

        self.var_busqueda.trace_add("write", lambda *args: self.mostrar_cuentas())
        self.ventana.bind("<Escape>", lambda evento: self.cancelar_todo())
        self.mostrar_cuentas()
        self.mostrar_cuenta(None)

    # ------------------------------------------------------- tamaño y estilos
    def ajustar_tamano(self):
        """La ventana nunca es más grande que la pantalla, así el historial siempre se ve."""
        ancho_pantalla = self.ventana.winfo_screenwidth()
        alto_pantalla = self.ventana.winfo_screenheight()
        ancho = min(1100, ancho_pantalla - 60)
        alto = min(740, alto_pantalla - 120)
        x = (ancho_pantalla - ancho) // 2
        y = max((alto_pantalla - alto) // 3, 0)
        self.ventana.geometry(f"{ancho}x{alto}+{x}+{y}")
        self.ventana.minsize(min(880, ancho), min(560, alto))

    def configurar_estilos(self):
        estilo = ttk.Style()
        estilo.theme_use("clam")
        estilo.configure(
            "Tabla.Treeview",
            background=SUPERFICIE,
            fieldbackground=SUPERFICIE,
            foreground=TEXTO,
            rowheight=32,
            borderwidth=0,
            font=(FUENTE, 10))
        estilo.layout("Tabla.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        estilo.map(
            "Tabla.Treeview",
            background=[("selected", AZUL_SUAVE)],
            foreground=[("selected", TEXTO)])
        estilo.configure(
            "Tabla.Treeview.Heading",
            background=SUPERFICIE,
            foreground=TEXTO_SUAVE,
            font=(FUENTE, 9, "bold"),
            relief="flat",
            borderwidth=0,
            padding=(8, 6))
        estilo.map("Tabla.Treeview.Heading", background=[("active", SUPERFICIE)])
        estilo.configure(
            "Tabla.Vertical.TScrollbar",
            background=ARENA_HOVER,
            troughcolor=SUPERFICIE,
            bordercolor=SUPERFICIE,
            arrowcolor=TEXTO_SUAVE,
            relief="flat")

    # ------------------------------------------------------ piezas reutilizables
    def crear_tarjeta(self, padre):
        """Tarjeta blanca con borde fino y una sombra suave abajo. Devuelve (contenedor, interior)."""
        contenedor = tk.Frame(padre, bg=SOMBRA)
        interior = tk.Frame(
            contenedor,
            bg=SUPERFICIE,
            highlightthickness=1,
            highlightbackground=BORDE)
        interior.pack(fill="both", expand=True, pady=(0, 2))
        return contenedor, interior

    def crear_boton(self, padre, texto, comando, color, color_hover, fondo_padre=SUPERFICIE,
                    tamano=10, padx=18, pady=8):
        """Botón plano que cambia de color al pasar el mouse."""
        boton = tk.Button(
            padre,
            text=texto,
            command=comando,
            font=(FUENTE, tamano, "bold"),
            bg=color,
            fg=BLANCO if color != ARENA else TEXTO,
            activebackground=color_hover,
            activeforeground=BLANCO if color != ARENA else TEXTO,
            disabledforeground=DESACTIVADO_TEXTO,
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=padx,
            pady=pady,
            cursor="hand2")
        boton.color_normal = color
        boton.color_hover = color_hover
        boton.bind("<Enter>", lambda evento: self.pasar_mouse(boton, True))
        boton.bind("<Leave>", lambda evento: self.pasar_mouse(boton, False))
        return boton

    def pasar_mouse(self, boton, encima):
        if str(boton["state"]) == "disabled":
            return
        boton.config(bg=boton.color_hover if encima else boton.color_normal)

    def activar_boton(self, boton, activo):
        if activo:
            boton.config(state="normal", bg=boton.color_normal, cursor="hand2")
        else:
            boton.config(state="disabled", bg=DESACTIVADO_FONDO, cursor="arrow")

    def crear_entrada(self, padre, variable, tamano=11, ancho=None, fondo=SUPERFICIE):
        """Campo de texto con borde fino que se vuelve azul al escribir en él."""
        marco = tk.Frame(padre, bg=fondo)
        entrada = tk.Entry(
            marco,
            textvariable=variable,
            font=(FUENTE, tamano),
            bg=BLANCO,
            fg=TEXTO,
            insertbackground=TEXTO,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDE,
            highlightcolor=AZUL,
            selectbackground=AZUL_SUAVE,
            selectforeground=TEXTO)
        if ancho:
            entrada.config(width=ancho)
        entrada.pack(fill="x", ipady=7)
        return marco, entrada

    def crear_tabla(self, padre, columnas, altura):
        """Treeview con barra de desplazamiento. Devuelve (marco, tabla)."""
        marco = tk.Frame(padre, bg=SUPERFICIE)
        tabla = ttk.Treeview(
            marco,
            columns=columnas,
            show="headings",
            selectmode="browse",
            style="Tabla.Treeview",
            height=altura)
        barra = ttk.Scrollbar(
            marco,
            orient="vertical",
            command=tabla.yview,
            style="Tabla.Vertical.TScrollbar")
        tabla.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        tabla.pack(side="left", fill="both", expand=True)
        return marco, tabla

    # ----------------------------------------------------------- construcción
    def crear_encabezado(self):
        frame_titulo = tk.Frame(self.ventana, bg=HUESO)
        frame_titulo.pack(fill="x", padx=28, pady=(20, 14))

        tk.Label(
            frame_titulo,
            text="Banco Olivo",
            font=(FUENTE, 20, "bold"),
            bg=HUESO,
            fg=TEXTO
        ).pack(side="left")

        tk.Label(
            frame_titulo,
            text="Sistema bancario · datos ficticios",
            font=(FUENTE, 10),
            bg=HUESO,
            fg=TEXTO_SUAVE
        ).pack(side="right")

    def crear_cuerpo(self):
        frame_cuerpo = tk.Frame(self.ventana, bg=HUESO)
        frame_cuerpo.pack(fill="both", expand=True, padx=28, pady=(0, 24))
        frame_cuerpo.columnconfigure(0, weight=0, minsize=330)
        frame_cuerpo.columnconfigure(1, weight=1)
        frame_cuerpo.rowconfigure(0, weight=1)

        self.frame_lateral = tk.Frame(frame_cuerpo, bg=HUESO)
        self.frame_lateral.grid(row=0, column=0, sticky="nsew", padx=(0, 22))
        self.frame_principal = tk.Frame(frame_cuerpo, bg=HUESO)
        self.frame_principal.grid(row=0, column=1, sticky="nsew")

        self.crear_lateral()
        self.crear_principal()

    def crear_lateral(self):
        self.frame_lateral.columnconfigure(0, weight=1)
        self.frame_lateral.rowconfigure(3, weight=1)

        # Título y botón "+ Nueva"
        frame_cabecera = tk.Frame(self.frame_lateral, bg=HUESO)
        frame_cabecera.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        tk.Label(
            frame_cabecera,
            text="Cuentas",
            font=(FUENTE, 15, "bold"),
            bg=HUESO,
            fg=TEXTO
        ).pack(side="left")
        self.crear_boton(
            frame_cabecera, "+ Nueva", self.alternar_nueva_cuenta, AZUL, AZUL_HOVER,
            fondo_padre=HUESO, padx=14, pady=5
        ).pack(side="right")

        # Formulario de nueva cuenta (oculto hasta pulsar "+ Nueva")
        self.tarjeta_nueva, interior = self.crear_tarjeta(self.frame_lateral)
        self.tarjeta_nueva.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        frame_form = tk.Frame(interior, bg=SUPERFICIE)
        frame_form.pack(fill="x", padx=16, pady=14)
        tk.Label(
            frame_form,
            text="Nombre completo del titular",
            font=(FUENTE, 9, "bold"),
            bg=SUPERFICIE,
            fg=TEXTO_SUAVE
        ).pack(anchor="w")
        marco, self.txt_titular = self.crear_entrada(frame_form, self.var_titular)
        marco.pack(fill="x", pady=(6, 12))
        self.txt_titular.bind("<Return>", lambda evento: self.crear_cuenta())
        frame_botones = tk.Frame(frame_form, bg=SUPERFICIE)
        frame_botones.pack(fill="x")
        self.crear_boton(
            frame_botones, "Crear cuenta", self.crear_cuenta, AZUL, AZUL_HOVER
        ).pack(side="left")
        self.crear_boton(
            frame_botones, "Cancelar", self.alternar_nueva_cuenta, ARENA, ARENA_HOVER
        ).pack(side="left", padx=(8, 0))
        self.tarjeta_nueva.grid_remove()

        # Búsqueda en vivo por número o por nombre
        frame_busqueda = tk.Frame(self.frame_lateral, bg=HUESO)
        frame_busqueda.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        tk.Label(
            frame_busqueda,
            text="Buscar por número o nombre",
            font=(FUENTE, 9, "bold"),
            bg=HUESO,
            fg=TEXTO_SUAVE
        ).pack(anchor="w", pady=(0, 5))
        marco, self.txt_busqueda = self.crear_entrada(
            frame_busqueda, self.var_busqueda, fondo=HUESO)
        marco.pack(fill="x")
        self.txt_busqueda.bind("<Return>", lambda evento: self.buscar_numero_exacto())

        # Lista de cuentas
        contenedor, interior = self.crear_tarjeta(self.frame_lateral)
        contenedor.grid(row=3, column=0, sticky="nsew")
        marco_tabla, self.tabla_cuentas = self.crear_tabla(interior, ("titular", "numero"), 8)
        marco_tabla.pack(fill="both", expand=True, padx=10, pady=10)
        self.tabla_cuentas.heading("titular", text="TITULAR", anchor="w")
        self.tabla_cuentas.heading("numero", text="NÚMERO", anchor="w")
        self.tabla_cuentas.column("titular", width=150, anchor="w")
        self.tabla_cuentas.column("numero", width=105, anchor="w", stretch=False)
        self.tabla_cuentas.bind("<<TreeviewSelect>>", self.seleccionar_cuenta)
        self.lbl_vacio_cuentas = tk.Label(
            marco_tabla,
            text="",
            font=(FUENTE, 10),
            bg=SUPERFICIE,
            fg=TEXTO_SUAVE,
            justify="center")

    def crear_principal(self):
        self.frame_principal.columnconfigure(0, weight=1)
        # El historial es la fila que crece y siempre conserva un mínimo de espacio
        self.frame_principal.rowconfigure(3, weight=1, minsize=220)

        # Saldo de la cuenta
        contenedor, interior = self.crear_tarjeta(self.frame_principal)
        contenedor.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        frame_saldo = tk.Frame(interior, bg=SUPERFICIE)
        frame_saldo.pack(fill="x", padx=22, pady=18)
        frame_saldo.columnconfigure(0, weight=1)

        tk.Label(
            frame_saldo,
            text="SALDO DISPONIBLE",
            font=(FUENTE, 9, "bold"),
            bg=SUPERFICIE,
            fg=TEXTO_SUAVE
        ).grid(row=0, column=0, sticky="w")
        self.lbl_saldo = tk.Label(
            frame_saldo,
            text="—",
            font=(FUENTE, 32, "bold"),
            bg=SUPERFICIE,
            fg=TEXTO)
        self.lbl_saldo.grid(row=1, column=0, sticky="w", pady=(2, 4))
        self.lbl_titular = tk.Label(
            frame_saldo,
            text="",
            font=(FUENTE, 13, "bold"),
            bg=SUPERFICIE,
            fg=TEXTO)
        self.lbl_titular.grid(row=2, column=0, sticky="w")
        self.lbl_detalle = tk.Label(
            frame_saldo,
            text="",
            font=(FUENTE, 10),
            bg=SUPERFICIE,
            fg=TEXTO_SUAVE)
        self.lbl_detalle.grid(row=3, column=0, sticky="w")

        frame_acciones = tk.Frame(frame_saldo, bg=SUPERFICIE)
        frame_acciones.grid(row=0, column=1, rowspan=4, sticky="e", padx=(16, 0))
        self.btn_depositar = self.crear_boton(
            frame_acciones, "Depositar",
            lambda: self.abrir_operacion(TipoMovimiento.DEPOSITO),
            OLIVO, OLIVO_HOVER, tamano=11, padx=22, pady=10)
        self.btn_depositar.pack(side="left")
        self.btn_retirar = self.crear_boton(
            frame_acciones, "Retirar",
            lambda: self.abrir_operacion(TipoMovimiento.RETIRO),
            CAFE, CAFE_HOVER, tamano=11, padx=22, pady=10)
        self.btn_retirar.pack(side="left", padx=(10, 0))

        # Panel de depósito o retiro (oculto hasta pulsar uno de los dos botones)
        self.tarjeta_operacion, interior = self.crear_tarjeta(self.frame_principal)
        self.tarjeta_operacion.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        frame_op = tk.Frame(interior, bg=SUPERFICIE)
        frame_op.pack(fill="x", padx=22, pady=16)
        frame_op.columnconfigure(1, weight=1)
        self.lbl_operacion = tk.Label(
            frame_op,
            text="",
            font=(FUENTE, 12, "bold"),
            bg=SUPERFICIE,
            fg=TEXTO)
        self.lbl_operacion.grid(row=0, column=0, columnspan=4, sticky="w")
        tk.Label(
            frame_op,
            text="Importe, hasta dos decimales (ejemplo: 1,000.50)",
            font=(FUENTE, 9),
            bg=SUPERFICIE,
            fg=TEXTO_SUAVE
        ).grid(row=1, column=0, columnspan=4, sticky="w", pady=(0, 8))
        tk.Label(
            frame_op,
            text="$",
            font=(FUENTE, 16, "bold"),
            bg=SUPERFICIE,
            fg=TEXTO_SUAVE
        ).grid(row=2, column=0, padx=(0, 8))
        marco, self.txt_importe = self.crear_entrada(frame_op, self.var_importe, tamano=13)
        marco.grid(row=2, column=1, sticky="ew")
        self.txt_importe.bind("<Return>", lambda evento: self.confirmar_operacion())
        self.btn_confirmar = self.crear_boton(
            frame_op, "Confirmar", self.confirmar_operacion, AZUL, AZUL_HOVER,
            tamano=11, padx=22, pady=10)
        self.btn_confirmar.grid(row=2, column=2, padx=(10, 0))
        self.crear_boton(
            frame_op, "Cancelar", self.cancelar_operacion, ARENA, ARENA_HOVER,
            tamano=11, padx=18, pady=10
        ).grid(row=2, column=3, padx=(8, 0))
        self.tarjeta_operacion.grid_remove()

        # Mensaje de confirmación
        self.lbl_mensaje = tk.Label(
            self.frame_principal,
            text="",
            font=(FUENTE, 10, "bold"),
            bg=HUESO,
            fg=TEXTO,
            anchor="w",
            justify="left",
            wraplength=640,
            padx=14,
            pady=8,
            height=2)
        self.lbl_mensaje.grid(row=2, column=0, sticky="ew", pady=(0, 6))

        # Historial de movimientos
        contenedor, interior = self.crear_tarjeta(self.frame_principal)
        contenedor.grid(row=3, column=0, sticky="nsew")
        tk.Label(
            interior,
            text="Movimientos",
            font=(FUENTE, 13, "bold"),
            bg=SUPERFICIE,
            fg=TEXTO,
            anchor="w"
        ).pack(fill="x", padx=16, pady=(14, 6))
        marco_tabla, self.tabla_movimientos = self.crear_tabla(
            interior, ("fecha", "tipo", "importe", "saldo"), 6)
        marco_tabla.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        columnas = (
            ("fecha", "FECHA Y HORA", 150, "w"),
            ("tipo", "OPERACIÓN", 110, "w"),
            ("importe", "IMPORTE", 130, "e"),
            ("saldo", "SALDO RESULTANTE", 150, "e"))
        for clave, titulo, ancho, ancla in columnas:
            self.tabla_movimientos.heading(clave, text=titulo, anchor=ancla)
            self.tabla_movimientos.column(
                clave, width=ancho, anchor=ancla, stretch=(clave == "saldo"))
        self.tabla_movimientos.tag_configure("deposito", foreground=OLIVO_OSCURO)
        self.tabla_movimientos.tag_configure("retiro", foreground=TERRACOTA)
        self.lbl_vacio_movimientos = tk.Label(
            marco_tabla,
            text="",
            font=(FUENTE, 11),
            bg=SUPERFICIE,
            fg=TEXTO_SUAVE,
            justify="center")

    # --------------------------------------------------------------- acciones
    def intentar(self, accion):
        """Ejecuta algo del servicio. Si falla, avisa con un cuadro de mensaje."""
        try:
            return True, accion()
        except ErrorBancario as error:
            messagebox.showwarning("Operación no realizada", str(error))
        except Exception:
            logging.exception("Error inesperado en la interfaz")
            messagebox.showerror(
                "Error",
                "Ocurrió un error inesperado. El detalle quedó guardado en banco.log")
        return False, None

    def alternar_nueva_cuenta(self):
        self.form_nueva_visible = not self.form_nueva_visible
        if self.form_nueva_visible:
            self.tarjeta_nueva.grid()
            self.ventana.after(60, self.txt_titular.focus_set)
        else:
            self.tarjeta_nueva.grid_remove()
            self.var_titular.set("")

    def crear_cuenta(self):
        ok, cuenta = self.intentar(lambda: self.servicio.abrir_cuenta(self.var_titular.get()))
        if not ok:
            return
        self.alternar_nueva_cuenta()
        self.var_busqueda.set("")
        self.mostrar_cuentas()
        self.seleccionar_en_lista(cuenta.numero)
        self.mostrar_cuenta(cuenta.numero)
        self.mostrar_mensaje(
            f"Cuenta {cuenta.numero} abierta para {cuenta.titular}. "
            f"Saldo inicial: {cuenta.saldo}.")

    def buscar_numero_exacto(self):
        """Con Enter: si lo escrito es un número de cuenta, la abre o avisa que no existe."""
        texto = self.var_busqueda.get().strip()
        if not texto.isdigit():
            return
        ok, cuenta = self.intentar(lambda: self.servicio.buscar_cuenta(texto))
        if not ok:
            return
        self.seleccionar_en_lista(cuenta.numero)
        self.mostrar_cuenta(cuenta.numero)
        self.mostrar_mensaje(f"Cuenta {cuenta.numero} encontrada: {cuenta.titular}.")

    def seleccionar_cuenta(self, evento=None):
        if self.cargando_lista:
            return
        seleccion = self.tabla_cuentas.selection()
        if seleccion and seleccion[0] != self.numero_actual:
            self.cancelar_operacion()
            self.mostrar_cuenta(seleccion[0])

    def abrir_operacion(self, tipo):
        if self.numero_actual is None:
            messagebox.showwarning("Aviso", "Primero abre o selecciona una cuenta.")
            return
        self.tipo_operacion = tipo
        if tipo == TipoMovimiento.DEPOSITO:
            self.lbl_operacion.config(text="Nuevo depósito")
            self.btn_confirmar.config(text="Confirmar depósito")
        else:
            self.lbl_operacion.config(text="Nuevo retiro")
            self.btn_confirmar.config(text="Confirmar retiro")
        self.var_importe.set("")
        self.tarjeta_operacion.grid()
        self.ventana.after(60, self.txt_importe.focus_set)

    def cancelar_operacion(self):
        self.tipo_operacion = None
        self.var_importe.set("")
        self.tarjeta_operacion.grid_remove()

    def cancelar_todo(self):
        if self.tipo_operacion is not None:
            self.cancelar_operacion()
        if self.form_nueva_visible:
            self.alternar_nueva_cuenta()

    def confirmar_operacion(self):
        tipo = self.tipo_operacion
        numero = self.numero_actual
        importe = self.var_importe.get()
        if tipo is None or numero is None:
            return
        if tipo == TipoMovimiento.DEPOSITO:
            ok, movimiento = self.intentar(lambda: self.servicio.depositar(numero, importe))
        else:
            ok, movimiento = self.intentar(lambda: self.servicio.retirar(numero, importe))
        if not ok:
            self.txt_importe.focus_set()   # el importe se queda escrito para corregirlo
            return
        self.cancelar_operacion()
        self.mostrar_cuenta(numero, animar_saldo=True)
        self.mostrar_mensaje(
            f"{tipo.etiqueta} de {movimiento.importe} registrado. "
            f"Nuevo saldo: {movimiento.saldo_resultante}.")

    # ------------------------------------------------------------ mostrar datos
    def mostrar_cuentas(self):
        ok, cuentas = self.intentar(lambda: self.servicio.filtrar_cuentas(self.var_busqueda.get()))
        if not ok:
            return
        self.cargando_lista = True
        for fila in self.tabla_cuentas.get_children():
            self.tabla_cuentas.delete(fila)
        for cuenta in cuentas:
            self.tabla_cuentas.insert(
                "", tk.END, iid=cuenta.numero, values=(cuenta.titular, cuenta.numero))
        if self.numero_actual and self.tabla_cuentas.exists(self.numero_actual):
            self.tabla_cuentas.selection_set(self.numero_actual)
        self.cargando_lista = False

        if cuentas:
            self.lbl_vacio_cuentas.place_forget()
        else:
            if self.var_busqueda.get().strip():
                texto = "Ninguna cuenta coincide\ncon la búsqueda."
            else:
                texto = "Aún no hay cuentas.\nPulsa «+ Nueva» para crear la primera."
            self.lbl_vacio_cuentas.config(text=texto)
            self.lbl_vacio_cuentas.place(relx=0.5, rely=0.45, anchor="center")

    def seleccionar_en_lista(self, numero):
        if self.tabla_cuentas.exists(numero):
            self.cargando_lista = True
            self.tabla_cuentas.selection_set(numero)
            self.tabla_cuentas.see(numero)
            self.cargando_lista = False

    def mostrar_cuenta(self, numero, animar_saldo=False):
        """Muestra saldo e historial de la cuenta (o el estado vacío si numero es None)."""
        if numero is None:
            self.mostrar_estado_vacio()
            return
        ok, cuenta = self.intentar(lambda: self.servicio.buscar_cuenta(numero))
        if not ok:
            self.mostrar_estado_vacio()
            return
        ok, movimientos = self.intentar(lambda: self.servicio.historial(numero))
        if not ok:
            return

        self.numero_actual = numero
        self.lbl_titular.config(text=cuenta.titular)
        self.lbl_detalle.config(
            text=f"Cuenta {cuenta.numero}  ·  abierta el {self.formato_fecha(cuenta.fecha_apertura)}")
        self.activar_boton(self.btn_depositar, True)
        self.activar_boton(self.btn_retirar, True)
        if animar_saldo:
            self.animar_saldo(self.saldo_mostrado, cuenta.saldo.centavos)
        else:
            self.fijar_saldo(cuenta.saldo.centavos)
        self.mostrar_movimientos(movimientos)

    def mostrar_movimientos(self, movimientos):
        for fila in self.tabla_movimientos.get_children():
            self.tabla_movimientos.delete(fila)
        for mov in movimientos:
            es_deposito = mov.tipo == TipoMovimiento.DEPOSITO
            signo = "+" if es_deposito else "−"
            self.tabla_movimientos.insert(
                "",
                tk.END,
                values=(
                    self.formato_fecha(mov.fecha),
                    mov.tipo.etiqueta,
                    f"{signo}{mov.importe}",
                    str(mov.saldo_resultante)),
                tags=("deposito" if es_deposito else "retiro",))
        if movimientos:
            self.lbl_vacio_movimientos.place_forget()
        else:
            self.lbl_vacio_movimientos.config(
                text="Esta cuenta aún no tiene movimientos.\nHaz un depósito para empezar.")
            self.lbl_vacio_movimientos.place(relx=0.5, rely=0.5, anchor="center")

    def mostrar_estado_vacio(self):
        self.numero_actual = None
        self.cancelar_operacion()
        self.fijar_saldo(0)
        self.lbl_saldo.config(text="—")
        self.lbl_titular.config(text="Selecciona o crea una cuenta para comenzar")
        self.lbl_detalle.config(text="")
        self.activar_boton(self.btn_depositar, False)
        self.activar_boton(self.btn_retirar, False)
        for fila in self.tabla_movimientos.get_children():
            self.tabla_movimientos.delete(fila)
        self.lbl_vacio_movimientos.config(text="Los movimientos de la cuenta\naparecerán aquí.")
        self.lbl_vacio_movimientos.place(relx=0.5, rely=0.5, anchor="center")

    # -------------------------------------------------------- saldo y mensajes
    def fijar_saldo(self, centavos):
        if self.timer_saldo is not None:
            self.ventana.after_cancel(self.timer_saldo)
            self.timer_saldo = None
        self.saldo_mostrado = centavos
        self.lbl_saldo.config(text=str(Dinero(centavos)))

    def animar_saldo(self, desde, hasta):
        """El saldo cambia de forma suave en lugar de saltar al valor nuevo."""
        if self.timer_saldo is not None:
            self.ventana.after_cancel(self.timer_saldo)
            self.timer_saldo = None
        pasos = 12

        def avanzar(i):
            avance = 1 - (1 - i / pasos) ** 3
            self.saldo_mostrado = int(round(desde + (hasta - desde) * avance))
            self.lbl_saldo.config(text=str(Dinero(self.saldo_mostrado)))
            if i < pasos:
                self.timer_saldo = self.ventana.after(18, avanzar, i + 1)
            else:
                self.timer_saldo = None

        avanzar(1)

    def mostrar_mensaje(self, texto):
        self.lbl_mensaje.config(text="✔  " + texto, bg=EXITO_FONDO, fg=EXITO_TEXTO)
        if self.timer_mensaje is not None:
            self.ventana.after_cancel(self.timer_mensaje)
        self.timer_mensaje = self.ventana.after(8000, self.limpiar_mensaje)

    def limpiar_mensaje(self):
        self.timer_mensaje = None
        self.lbl_mensaje.config(text="", bg=HUESO)

    def formato_fecha(self, texto):
        try:
            return datetime.strptime(texto, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
        except ValueError:
            return texto

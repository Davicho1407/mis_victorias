"""Estado compartido por todas las pantallas de la app.

Cada pantalla recibe el mismo ``Contexto``: ahí están la página, los
repositorios, el usuario activo, la pantalla actual y el aviso que se muestra
arriba. ``main.py`` asigna ``render`` cuando ya existe la función que dibuja la
app; las pantallas llaman siempre a ``renderizar()`` para redibujar.
"""

from logica import fecha_hoy

# Pantallas 0-4 tienen pestaña en la barra; Semana se abre desde Hábitos o Victorias.
(PANTALLA_INICIO, PANTALLA_AGENDA, PANTALLA_HABITOS,
 PANTALLA_VICTORIAS, PANTALLA_APRENDER, PANTALLA_SEMANA) = range(6)


class Contexto:
    def __init__(self, page, repo, repo_tareas, repo_eventos, repo_aprendizaje):
        self.page = page
        self.repo = repo
        self.repo_tareas = repo_tareas
        self.repo_eventos = repo_eventos
        self.repo_aprendizaje = repo_aprendizaje
        self.preferencias = None  # almacén del dispositivo (main.py lo asigna)
        self.usuario_id = None
        self.pantalla = PANTALLA_INICIO
        self.pestana_semana = PANTALLA_HABITOS  # pestaña que se ilumina mientras se ve Semana
        self.aviso = ""
        self.aviso_error = False
        self.render = lambda: None
        self.al_cambiar_datos = lambda: None  # main.py lo conecta con la campana
        self.reiniciar_progreso()

    def renderizar(self):
        self.render()

    def notificar(self, texto, error=False):
        self.aviso, self.aviso_error = texto, error
        if texto and not error:
            self.al_cambiar_datos()  # un aviso de éxito significa que se guardó algo

    def reiniciar_progreso(self):
        self.celebracion = None   # (tipo, racha) pendiente de mostrar tras dibujar
        self._progreso = {}       # tipo -> (fecha, hechos) visto la última vez
        self._celebrado = set()   # (fecha, tipo) ya celebrados

    def registrar_progreso(self, tipo, hechos, total, racha=0):
        """Las pantallas informan su avance; si acaba de completarse el día, se
        celebra una vez (no al abrir la app con todo ya hecho, ni dos veces)."""
        hoy = self.hoy()
        previo = self._progreso.get(tipo)
        self._progreso[tipo] = (hoy, hechos)
        recien_completo = (total > 0 and hechos >= total and previo is not None
                           and previo[0] == hoy and previo[1] < total)
        if recien_completo and (hoy, tipo) not in self._celebrado:
            self._celebrado.add((hoy, tipo))
            self.celebracion = (tipo, racha)

    def hoy(self):
        return fecha_hoy().isoformat()

    def ir_a(self, pantalla, pestana=None):
        """Cambia de pantalla, limpia el aviso y redibuja."""
        self.pantalla = pantalla
        if pestana is not None:
            self.pestana_semana = pestana
        self.notificar("")
        self.renderizar()

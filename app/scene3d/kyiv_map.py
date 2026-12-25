import logging

from OpenGL.GL import (
    GL_BLEND,
    GL_COMPILE,
    GL_DEPTH_TEST,
    GL_LIGHTING,
    GL_LINE_LOOP,
    GL_ONE_MINUS_SRC_ALPHA,
    GL_QUADS,
    GL_SRC_ALPHA,
    GL_TEXTURE_2D,
    glBegin,
    glBlendFunc,
    glCallList,
    glColor3f,
    glColor4f,
    glDeleteLists,
    glDisable,
    glEnable,
    glEnd,
    glEndList,
    glGenLists,
    glLineWidth,
    glNewList,
    glTexCoord2f,
    glVertex3f,
)
from OpenGL.GLU import (
    GLU_TESS_BEGIN,
    GLU_TESS_COMBINE,
    GLU_TESS_END,
    GLU_TESS_VERTEX,
    gluDeleteTess,
    gluNewTess,
    gluTessBeginContour,
    gluTessBeginPolygon,
    gluTessCallback,
    gluTessEndContour,
    gluTessEndPolygon,
    gluTessVertex,
)
from PyQt6.QtGui import QImage
from PyQt6.QtOpenGL import QOpenGLTexture

from core.kyiv_map import KyivMap

logger = logging.getLogger(__name__)


class KyivMapLayer(KyivMap):
    """
    Карта Києва, яка вміє себе малювати: картинка, контури районів і їхні мінімальні висоти.
    Об'єми висот довго рахувати (тесселяція GLU), тому вони лежать у display lists.
    """

    def __init__(self, texture_path: str):
        super().__init__()
        self.texture_path = texture_path
        self.image = None  # прочитана картинка; None після того, як вона потрапила у відеокарту
        self.texture = None
        self.district_dl = []
        self.drawn_altitudes = None  # для яких висот зібрано district_dl

        self.district_colors = [
            (1, 0, 0),
            (0, 1, 0),
            (0, 0, 1),
            (1, 1, 0),
            (1, 0, 1),
            (0, 1, 1),
            (0.8, 0.4, 0),
            (0.5, 0, 0.5),
            (0.3, 0.7, 0.3),
            (0.9, 0.5, 0.2),
        ]

    # ---------------------------
    # ТЕКСТУРА
    # ---------------------------
    def load_texture_qt(self):
        image = self.image or QImage(self.texture_path)
        self.image = None  # картинка вже у відеокарті, у пам'яті вона займає близько 100 МБ
        if image.isNull():
            return

        self.texture = QOpenGLTexture(QOpenGLTexture.Target.Target2D)
        self.texture.setData(image.mirrored(True, True))
        self.texture.setMinificationFilter(QOpenGLTexture.Filter.Linear)
        self.texture.setMagnificationFilter(QOpenGLTexture.Filter.Linear)
        self.texture.setWrapMode(QOpenGLTexture.WrapMode.ClampToEdge)
        logger.info("Карту завантажено")

    # ---------------------------
    # КАРТА: ТЕКСТУРА Й МЕЖІ
    # ---------------------------
    def draw(self):
        if not self.texture:
            return

        glDisable(GL_LIGHTING)
        glEnable(GL_TEXTURE_2D)
        self.texture.bind()
        glColor3f(1.0, 1.0, 1.0)  # на цей колір множиться картинка: інакше на неї лягав би колір останнього об'єкта

        x, z = self.half_size
        glBegin(GL_QUADS)
        glTexCoord2f(0, 0)
        glVertex3f(-x, 0, -z)
        glTexCoord2f(1, 0)
        glVertex3f(x, 0, -z)
        glTexCoord2f(1, 1)
        glVertex3f(x, 0, z)
        glTexCoord2f(0, 1)
        glVertex3f(-x, 0, z)
        glEnd()

        self.texture.release()
        glDisable(GL_TEXTURE_2D)
        glEnable(GL_LIGHTING)

        self._draw_district_borders()

    def _draw_district_borders(self):
        glDisable(GL_LIGHTING)
        glDisable(GL_DEPTH_TEST)  # лінії лежать на самій карті, інакше здалеку вони мерехтять
        glLineWidth(3.0)

        for i, dist in enumerate(self.districts):
            glColor3f(*self.district_colors[i % len(self.district_colors)])
            for poly in dist.polygons:
                glBegin(GL_LINE_LOOP)
                for x, z in poly:
                    glVertex3f(x, 0.1, z)
                glEnd()

        glLineWidth(1.0)
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_LIGHTING)

    # ---------------------------
    # ТЕСЕЛЯЦІЯ (GLU)
    # ---------------------------
    def _glu_tess_begin(self, mode):
        # mode — GL_TRIANGLES або подібний
        glBegin(mode)

    def _glu_tess_end(self):
        glEnd()

    def _glu_tess_vertex(self, vertex_data):
        # vertex_data — той самий кортеж, який передали в gluTessVertex
        glVertex3f(vertex_data[0], vertex_data[1], vertex_data[2])

    def _glu_tess_combine(self, coords, vertex_data, weight):
        # coords — три числа, повертаємо їх як нову вершину
        return (coords[0], coords[1], coords[2])

    def tessellate_polygon(self, poly, y):
        """
        Виконує тесселяцію одного контуру (poly) на висоті y.
        poly: list of (x,z)
        y: height (float)
        """
        tess = gluNewTess()

        gluTessCallback(tess, GLU_TESS_BEGIN, self._glu_tess_begin)
        gluTessCallback(tess, GLU_TESS_END, self._glu_tess_end)
        gluTessCallback(tess, GLU_TESS_VERTEX, self._glu_tess_vertex)
        gluTessCallback(tess, GLU_TESS_COMBINE, self._glu_tess_combine)

        gluTessBeginPolygon(tess, None)
        gluTessBeginContour(tess)

        for x, z in poly:
            v = (x, y, z)
            # PyOpenGL поверне цей кортеж у _glu_tess_vertex
            gluTessVertex(tess, v, v)

        gluTessEndContour(tess)
        gluTessEndPolygon(tess)

        gluDeleteTess(tess)

    # ---------------------------
    # ПРИЗМА РАЙОНУ (для списків OpenGL)
    # ---------------------------
    def _draw_extruded_polygon_immediate(self, poly, height):
        """
        Малює екструдований полігон у immediate mode.
        Використовується при побудові display list.
        """
        # Верх
        self.tessellate_polygon(poly, height)

        # Низ
        self.tessellate_polygon(poly, 0.0)

        # Стіни
        glBegin(GL_QUADS)
        n = len(poly)
        for i in range(n):
            x1, z1 = poly[i]
            x2, z2 = poly[(i + 1) % n]

            glVertex3f(x1, 0.0, z1)
            glVertex3f(x2, 0.0, z2)
            glVertex3f(x2, height, z2)
            glVertex3f(x1, height, z1)
        glEnd()

    # ---------------------------
    # СПИСКИ OPENGL
    # ---------------------------
    def delete_display_lists(self):
        """Видалити поточні GL списки (якщо були)."""
        for dl in self.district_dl:
            if dl:
                glDeleteLists(dl, 1)
        self.district_dl = []

    def build_altitude_display_lists(self):
        """
        Побудова/перебудова display lists для всіх районів.
        """
        # видаляємо старі
        self.delete_display_lists()

        self.district_dl = []
        for i, dist in enumerate(self.districts):
            h = dist.min_altitude
            if h <= 0 or not dist.polygons:
                self.district_dl.append(None)
                continue

            dl = glGenLists(1)
            glNewList(dl, GL_COMPILE)

            # Задаємо колір тут (включено alpha)
            r, g, b = self.district_colors[i % len(self.district_colors)]
            glColor4f(r, g, b, 0.3)

            # Для кожного полігона району малюємо екструзію
            for poly in dist.polygons:
                self._draw_extruded_polygon_immediate(poly, h)

            glEndList()
            self.district_dl.append(dl)

        self.drawn_altitudes = self.min_altitudes()

    # ---------------------------
    # МАЛЮВАННЯ ПРИЗМ
    # ---------------------------
    def draw_min_altitude_boxes(self):
        """
        Основна функція рендеру — використовує display lists.
        """
        if self.drawn_altitudes != self.min_altitudes():
            self.build_altitude_display_lists()

        glDisable(GL_LIGHTING)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

        # Викликаємо списки
        for dl in self.district_dl:
            if dl:
                glCallList(dl)

        glDisable(GL_BLEND)
        glEnable(GL_LIGHTING)

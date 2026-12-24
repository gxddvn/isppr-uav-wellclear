import json
import logging
import os

from OpenGL.GL import (
    GL_BLEND,
    GL_COMPILE,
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

from app import texts
from app.errors import FILE_ERRORS, describe
from core import config

logger = logging.getLogger(__name__)


def load_map_bounds(path: str):
    """Межі карти (захід, південь, схід, північ), записані генератором поруч із картинкою."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return tuple(float(data[side]) for side in ("west", "south", "east", "north"))


class KyivMapLayer:
    """
    Оптимізований шар карти Києва:
    - Текстура карти
    - Райони з GeoJSON
    - Точне екструдування полігонів (GLU tessellation)
    - Кешування геометрії у Display Lists для продуктивності
    """

    def __init__(self, texture_path: str, geojson_path: str, bounds_path: str):
        self.texture_path = texture_path
        self.geojson_path = geojson_path

        self.scale = config.MAP_HALF_SIZE

        self.texture = None
        self.districts = []

        self.district_dl = []
        self.dl_valid = False

        self.load_errors = []
        self.image = QImage(texture_path)
        if self.image.isNull():
            self.load_errors.append(describe(texts.MAP_IMAGE_FAILED, self._image_error()))
        try:
            self.west, self.south, self.east, self.north = load_map_bounds(bounds_path)
            self._load_geojson()
        except FILE_ERRORS as e:
            self.load_errors.append(describe(texts.DISTRICTS_FAILED, e))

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

    def _image_error(self) -> Exception:
        if os.path.exists(self.texture_path):
            return ValueError(self.texture_path)
        return FileNotFoundError(self.texture_path)

    # ---------------------------
    # РАЙОНИ (GEOJSON)
    # ---------------------------
    def _load_geojson(self):
        with open(self.geojson_path, encoding="utf-8") as f:
            data = json.load(f)

        districts = []
        for feature in data["features"]:
            name = feature["properties"].get("name", "unknown")
            min_alt = feature["properties"].get("min_altitude", 0)
            geom = feature["geometry"]
            polys = []

            if geom["type"] == "Polygon":
                for ring in geom["coordinates"]:
                    polys.append(self._convert_polygon(ring))

            elif geom["type"] == "MultiPolygon":
                for mp in geom["coordinates"]:
                    for ring in mp:
                        polys.append(self._convert_polygon(ring))

            districts.append({"name": name, "min_altitude": float(min_alt), "polygons": polys})

        self.districts = districts
        self.invalidate_display_lists()
        logger.info("Районів завантажено: %d", len(self.districts))

    # ---------------------------
    # ПЕРЕВЕДЕННЯ КООРДИНАТ
    # ---------------------------
    def _convert_polygon(self, poly):
        out = []
        for lon, lat in poly:
            nx = (lon - self.west) / (self.east - self.west)
            nz = (lat - self.south) / (self.north - self.south)

            x = (nx - 0.5) * self.scale * 2
            z = (nz - 0.5) * self.scale * 2
            out.append((x, z))
        return out

    # ---------------------------
    # КАРТА: ТЕКСТУРА Й МЕЖІ
    # ---------------------------
    def draw(self):
        if not self.texture:
            return

        glDisable(GL_LIGHTING)
        glEnable(GL_TEXTURE_2D)
        self.texture.bind()

        glBegin(GL_QUADS)
        glTexCoord2f(0, 0)
        glVertex3f(-self.scale, 0, -self.scale)
        glTexCoord2f(1, 0)
        glVertex3f(self.scale, 0, -self.scale)
        glTexCoord2f(1, 1)
        glVertex3f(self.scale, 0, self.scale)
        glTexCoord2f(0, 1)
        glVertex3f(-self.scale, 0, self.scale)
        glEnd()

        self.texture.release()
        glDisable(GL_TEXTURE_2D)
        glEnable(GL_LIGHTING)

        self._draw_district_borders()

    def _draw_district_borders(self):
        glDisable(GL_LIGHTING)
        glLineWidth(3.0)

        for i, dist in enumerate(self.districts):
            glColor3f(*self.district_colors[i % len(self.district_colors)])
            for poly in dist["polygons"]:
                mirrored = self.mirror_polygon_x(poly)
                glBegin(GL_LINE_LOOP)
                for x, z in mirrored:
                    glVertex3f(x, 0.1, z)
                glEnd()

        glLineWidth(1.0)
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
    def invalidate_display_lists(self):
        """Позначити, що DL не валідні та потрібно пересоздати."""
        self.dl_valid = False

    def delete_display_lists(self):
        """Видалити поточні GL списки (якщо були)."""
        for dl in self.district_dl:
            if dl:
                glDeleteLists(dl, 1)
        self.district_dl = []
        self.dl_valid = False

    def build_altitude_display_lists(self):
        """
        Побудова/перебудова display lists для всіх районів.
        Викликати, коли змінено min_altitude або після завантаження GeoJSON.
        """
        # видаляємо старі
        self.delete_display_lists()

        self.district_dl = []
        for i, dist in enumerate(self.districts):
            h = float(dist.get("min_altitude", 0.0))
            if h <= 0 or not dist["polygons"]:
                self.district_dl.append(None)
                continue

            dl = glGenLists(1)
            glNewList(dl, GL_COMPILE)

            # Задаємо колір тут (включено alpha)
            r, g, b = self.district_colors[i % len(self.district_colors)]
            glColor4f(r, g, b, 0.3)

            # Для кожного полігона району малюємо екструзію
            for poly in dist["polygons"]:
                mirrored = self.mirror_polygon_x(poly)
                self._draw_extruded_polygon_immediate(mirrored, h)

            glEndList()
            self.district_dl.append(dl)

        self.dl_valid = True

    # ---------------------------
    # МАЛЮВАННЯ ПРИЗМ
    # ---------------------------
    def draw_min_altitude_boxes(self):
        """
        Основна функція рендеру — використовує display lists.
        """
        # Перевірити чи потрібно пересоздати DL
        if not self.dl_valid:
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

    # ---------------------------
    # ДОПОМІЖНЕ
    # ---------------------------
    def mirror_polygon_x(self, poly, center_x=0.0):
        return [(2 * center_x - x, z) for x, z in poly]

    # ---------------------------
    # МІНІМАЛЬНІ ВИСОТИ
    # ---------------------------
    def set_min_altitude_for_district_by_name(self, name: str, min_alt: float):
        for d in self.districts:
            if d["name"] == name:
                d["min_altitude"] = float(min_alt)
                self.invalidate_display_lists()
                return True
        return False

    def get_min_altitude(self, x, z):
        d = self.find_district(x, z)
        if d:
            return float(d.get("min_altitude", 0.0))
        return 0.0

    def export_min_altitudes(self, path: str):
        out = {d["name"]: d.get("min_altitude", 0) for d in self.districts}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)

    def import_min_altitudes(self, path: str):
        """Бере висоти з файлу. Якщо файл не підходить, кидає одну з FILE_ERRORS і нічого не міняє."""
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        altitudes = {d["name"]: float(data[d["name"]]) for d in self.districts if d["name"] in data}
        if not altitudes:
            raise ValueError("жодного знайомого району")
        for d in self.districts:
            d["min_altitude"] = altitudes.get(d["name"], d["min_altitude"])
        self.invalidate_display_lists()

    # ---------------------------
    # ПОШУК РАЙОНУ
    # ---------------------------
    def point_in_polygon(self, x, z, poly):
        inside = False
        n = len(poly)
        px, pz = x, z

        for i in range(n):
            x1, z1 = poly[i]
            x2, z2 = poly[(i + 1) % n]

            if ((z1 > pz) != (z2 > pz)) and (px < (x2 - x1) * (pz - z1) / (z2 - z1 + 1e-9) + x1):
                inside = not inside
        return inside

    def find_district(self, x, z):
        for dist in self.districts:
            for poly in dist["polygons"]:
                if self.point_in_polygon(x, z, poly):
                    return dist
        return None

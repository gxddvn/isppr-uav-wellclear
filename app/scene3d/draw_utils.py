import math

import numpy as np
from OpenGL.GL import (
    GL_ALWAYS,
    GL_AMBIENT_AND_DIFFUSE,
    GL_BLEND,
    GL_COLOR_ARRAY,
    GL_COLOR_MATERIAL,
    GL_COMPILE,
    GL_DEPTH_TEST,
    GL_EMISSION,
    GL_FALSE,
    GL_FILL,
    GL_FLOAT,
    GL_FRONT_AND_BACK,
    GL_KEEP,
    GL_LIGHTING,
    GL_LINE,
    GL_LINES,
    GL_NORMAL_ARRAY,
    GL_NOTEQUAL,
    GL_ONE_MINUS_SRC_ALPHA,
    GL_REPLACE,
    GL_SRC_ALPHA,
    GL_STENCIL_BUFFER_BIT,
    GL_STENCIL_TEST,
    GL_TRIANGLE_STRIP,
    GL_TRIANGLES,
    GL_TRUE,
    GL_UNSIGNED_INT,
    GL_VERTEX_ARRAY,
    glBegin,
    glBlendFunc,
    glClear,
    glColor3f,
    glColor4f,
    glColorMask,
    glColorPointer,
    glDepthMask,
    glDisable,
    glDisableClientState,
    glDrawElements,
    glEnable,
    glEnableClientState,
    glEnd,
    glEndList,
    glGenLists,
    glLineWidth,
    glMaterialfv,
    glNewList,
    glNormalPointer,
    glPolygonMode,
    glPopMatrix,
    glPushMatrix,
    glStencilFunc,
    glStencilOp,
    glTranslatef,
    glVertex3f,
    glVertexPointer,
)

from .model_loader import Model3D


def draw_grid(step=500):
    glDisable(GL_LIGHTING)
    glColor3f(0.3, 0.3, 0.3)

    size = 500
    glBegin(GL_LINES)
    for i in range(-size, size + 1, step):
        x = float(i)
        glVertex3f(x, 0, -size)
        glVertex3f(x, 0, size)
        glVertex3f(-size, 0, x)
        glVertex3f(size, 0, x)
    glEnd()
    glEnable(GL_LIGHTING)


def draw_outline(draw_shape, color=(0.0, 0.3, 1.0), width=6.0):
    """
    Обводка навколо того, що малює draw_shape. Видно її й тоді, коли об'єкт щось закриває.

    Спершу запам'ятовуємо, які точки екрана займає об'єкт (stencil), а потім малюємо його самими лініями
    всюди, крім цих точок: лишається смужка навколо. Колір дає власне світіння, бо свої кольори об'єкт задає сам.
    """
    glDisable(GL_DEPTH_TEST)
    glDisable(GL_COLOR_MATERIAL)
    glMaterialfv(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE, [0.0, 0.0, 0.0, 1.0])
    glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [*color, 1.0])

    glEnable(GL_STENCIL_TEST)
    glClear(GL_STENCIL_BUFFER_BIT)
    glStencilFunc(GL_ALWAYS, 1, 1)
    glStencilOp(GL_KEEP, GL_KEEP, GL_REPLACE)
    glColorMask(GL_FALSE, GL_FALSE, GL_FALSE, GL_FALSE)
    draw_shape()

    glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE)
    glStencilFunc(GL_NOTEQUAL, 1, 1)
    glStencilOp(GL_KEEP, GL_KEEP, GL_KEEP)
    glPolygonMode(GL_FRONT_AND_BACK, GL_LINE)
    glLineWidth(width)
    draw_shape()

    glLineWidth(1.0)
    glPolygonMode(GL_FRONT_AND_BACK, GL_FILL)
    glDisable(GL_STENCIL_TEST)
    glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, [0.0, 0.0, 0.0, 1.0])
    glEnable(GL_COLOR_MATERIAL)
    glEnable(GL_DEPTH_TEST)


def draw_axis_gizmo(length=50.0):
    glDisable(GL_LIGHTING)
    glLineWidth(2.0)
    glBegin(GL_LINES)

    glColor3f(1.0, 0.0, 0.0)
    glVertex3f(0, 0, 0)
    glVertex3f(length, 0, 0)

    glColor3f(0.0, 1.0, 0.0)
    glVertex3f(0, 0, 0)
    glVertex3f(0, length, 0)

    glColor3f(0.0, 0.0, 1.0)
    glVertex3f(0, 0, 0)
    glVertex3f(0, 0, length)
    glEnd()
    glLineWidth(1.0)
    glEnable(GL_LIGHTING)


def draw_trajectory(pos, course, color=(1.0, 1.0, 1.0), length=50.0, width=3.0):
    """Лінія від апарата в той бік, куди він летить."""
    x, y, z = pos
    course = math.radians(course)

    glDisable(GL_LIGHTING)  # лінія не має поверхні, на світлі її колір залежав би від намальованого перед нею
    glColor3f(*color)
    glLineWidth(width)
    glBegin(GL_LINES)
    glVertex3f(x, y, z)
    glVertex3f(x + math.sin(course) * length, y, z + math.cos(course) * length)
    glEnd()
    glLineWidth(1.0)
    glEnable(GL_LIGHTING)


def create_display_list(model: Model3D):
    """Модель, підготовлена для відеокарти: далі її малює одна команда."""
    arrays = {
        GL_VERTEX_ARRAY: (glVertexPointer, model.vertices),
        GL_NORMAL_ARRAY: (glNormalPointer, model.normals),
        GL_COLOR_ARRAY: (glColorPointer, model.colors),
    }
    for kind, (set_pointer, rows) in arrays.items():
        glEnableClientState(kind)
        size = () if kind == GL_NORMAL_ARRAY else (3,)  # нормаль завжди з трьох чисел
        set_pointer(*size, GL_FLOAT, 0, np.ascontiguousarray(rows, dtype=np.float32))

    list_id = glGenLists(1)
    glNewList(list_id, GL_COMPILE)
    glDrawElements(GL_TRIANGLES, model.faces.size, GL_UNSIGNED_INT, np.ascontiguousarray(model.faces, dtype=np.uint32))
    glEndList()

    for kind in arrays:
        glDisableClientState(kind)
    return list_id


def draw_ring(position, outer_radius=100.0, inner_radius=None, color=(0.2, 0.8, 0.2), alpha=0.3, segments=64):
    if inner_radius is None:
        inner_radius = outer_radius * 0.85

    glPushMatrix()
    glTranslatef(*position)

    glDisable(GL_LIGHTING)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glColor4f(*color, alpha)
    glDepthMask(GL_FALSE)  # крізь кільце видно те, що під ним

    glBegin(GL_TRIANGLE_STRIP)
    for i in range(segments + 1):
        angle = 2 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        glVertex3f(inner_radius * cos_a, 0.03, inner_radius * sin_a)
        glVertex3f(outer_radius * cos_a, 0.03, outer_radius * sin_a)
    glEnd()

    glDepthMask(GL_TRUE)
    glDisable(GL_BLEND)
    glEnable(GL_LIGHTING)
    glPopMatrix()

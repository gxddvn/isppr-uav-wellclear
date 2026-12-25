import math

from OpenGL.GL import (
    GL_MODELVIEW,
    GL_PROJECTION,
    glFrustum,
    glLoadIdentity,
    glMatrixMode,
    glMultMatrixf,
    glTranslatef,
)

from core import config


def apply_camera(scene):
    """Дивиться на scene.camera_target з відстані, яку обрав користувач."""
    ex = scene.camera_distance * math.cos(math.radians(scene.camera_pitch)) * math.sin(math.radians(scene.camera_yaw))
    ey = scene.camera_distance * math.sin(math.radians(scene.camera_pitch))
    ez = scene.camera_distance * math.cos(math.radians(scene.camera_pitch)) * math.cos(math.radians(scene.camera_yaw))
    x, y, z = scene.camera_target
    glLoadIdentity()
    _glu_look_at(x + ex, y + ey, z + ez, x, y, z, 0, 1, 0)


def set_projection(w, h, distance):
    """distance — від камери до цілі, метри. Ближня межа росте разом із нею, інакше глибині бракує точності."""
    aspect = w / max(h, 1)
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    _glu_perspective(45.0, aspect, max(1.0, distance / 100), distance + config.CAMERA_VIEW_BEYOND)
    glMatrixMode(GL_MODELVIEW)


def _glu_perspective(fovY, aspect, zNear, zFar):
    fH = math.tan(fovY / 360.0 * math.pi) * zNear
    fW = fH * aspect
    glFrustum(-fW, fW, -fH, fH, zNear, zFar)


def _glu_look_at(eyeX, eyeY, eyeZ, centerX, centerY, centerZ, upX, upY, upZ):
    f = [centerX - eyeX, centerY - eyeY, centerZ - eyeZ]
    flen = math.sqrt(sum(i * i for i in f))
    f = [i / flen for i in f]
    up = [upX, upY, upZ]
    up_len = math.sqrt(sum(i * i for i in up))
    up = [i / up_len for i in up]
    s = [f[1] * up[2] - f[2] * up[1], f[2] * up[0] - f[0] * up[2], f[0] * up[1] - f[1] * up[0]]
    s_len = math.sqrt(sum(i * i for i in s))
    s = [i / s_len for i in s]
    u = [s[1] * f[2] - s[2] * f[1], s[2] * f[0] - s[0] * f[2], s[0] * f[1] - s[1] * f[0]]
    # OpenGL читає матрицю стовпцями: кожен рядок тут — стовпець. Навпаки камера повернулася б у протилежний бік
    glMultMatrixf([s[0], u[0], -f[0], 0, s[1], u[1], -f[1], 0, s[2], u[2], -f[2], 0, 0, 0, 0, 1])
    glTranslatef(-eyeX, -eyeY, -eyeZ)

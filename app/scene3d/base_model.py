from OpenGL.GL import glCallList, glPopMatrix, glPushMatrix, glRotatef, glScalef, glTranslatef

from core import config

from .draw_utils import draw_axis_gizmo, draw_outline, draw_trajectory


class BaseModel3D:
    def __init__(
        self,
        name,
        mesh,
        position=(0.0, 0.0, 0.0),
        rotation=(0, 0, 0),
        speed=0.0,
        altitude=config.DEFAULT_ALTITUDE,
        scale=1.0,
        move_vector=(0, 0, 1),
    ):
        self.name = name
        self.mesh = mesh
        # власні копії: сцена міняє їх на місці
        self.position = list(position)
        self.rotation = list(rotation)
        self.speed = speed
        self.altitude = altitude
        self.scale = scale
        self.display_list = None

        self.move_vector = list(move_vector)

    def draw(self, selected=False):
        """Малювання моделі та її обгортки, якщо selected=True"""
        glPushMatrix()
        glTranslatef(*self.position)
        glRotatef(self.rotation[1], 0, 1, 0)
        glScalef(self.scale, self.scale, self.scale)

        if self.mesh and self.display_list:
            glCallList(self.display_list)

        if selected:
            draw_outline(self.display_list)
            draw_axis_gizmo()

        glPopMatrix()

    def draw_trajectory(self):
        draw_trajectory(self.position, self.rotation[1], (0.2, 1.0, 0.2), forward_vector=self.move_vector, width=4.0)

from OpenGL.GL import glCallList, glPopMatrix, glPushMatrix, glRotatef, glScalef, glTranslatef

from .base_model import BaseModel3D
from .draw_utils import draw_axis_gizmo, draw_outline, draw_ring


class UAV(BaseModel3D):
    def __init__(
        self,
        name,
        mesh,
        position=[0.0, 0.0, 0.0],
        rotation=[0, 0, 0],
        speed=0.0,
        altitude=0.0,
        scale=0.2,
        move_vector=(0, 0, 1),
    ):
        super().__init__(name, mesh, position, rotation, speed, altitude, scale, move_vector)
        self.safe_zones = {
            "red": 150,
            "yellow": 450,
            "green": 1450,
        }

    def draw(self, selected=False):
        glPushMatrix()
        glTranslatef(*self.position)
        glRotatef(self.rotation[1], 0, 1, 0)
        glScalef(self.scale, self.scale, self.scale)

        if self.display_list:
            glCallList(self.display_list)

        visual_scale = self.scale + 0.5
        colors = {"green": (0, 1, 0), "yellow": (1, 1, 0), "red": (1, 0, 0)}
        prev_radius = 0
        for name, radius in self.safe_zones.items():
            draw_ring(
                position=(0, 0, 0),
                inner_radius=prev_radius * visual_scale,
                outer_radius=radius * visual_scale,
                color=colors[name],
                alpha=0.25,
            )
            prev_radius = radius

        if selected:
            draw_outline(self.display_list)
            draw_axis_gizmo()

        glPopMatrix()

from OpenGL.GL import glCallList, glPopMatrix, glPushMatrix, glRotatef, glScalef, glTranslatef

from .draw_utils import draw_axis_gizmo, draw_outline, draw_trajectory


class BaseModel3D:
    """Домішка до класів із core/objects.py: додає об'єкту 3D-модель і вміння намалювати себе."""

    mesh = None
    display_list = None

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

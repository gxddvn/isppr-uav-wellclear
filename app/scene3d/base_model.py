from OpenGL.GL import glCallList, glPopMatrix, glPushMatrix, glRotatef, glScalef, glTranslatef

from .draw_utils import draw_axis_gizmo, draw_outline, draw_trajectory


class BaseModel3D:
    """Домішка до класів із core/objects.py: додає об'єкту 3D-модель і вміння намалювати себе."""

    mesh = None
    display_list = None
    scale = 1.0  # масштаб 3D-моделі
    model_yaw = 0.0  # на скільки градусів ніс 3D-моделі у файлі відвернуто від напряму вперед

    def draw(self, selected=False, enlarge=1.0):
        """enlarge — у скільки разів збільшити модель, щоб її було видно здалеку. На розрахунки не впливає."""
        glPushMatrix()
        glTranslatef(*self.position)
        glRotatef(self.course, 0, 1, 0)

        glPushMatrix()
        glRotatef(self.model_yaw, 0, 1, 0)
        glScalef(*[self.scale * enlarge] * 3)
        if self.display_list:
            glCallList(self.display_list)
        if selected:
            draw_outline(self.display_list)
            draw_axis_gizmo()
        glPopMatrix()

        self.draw_surroundings()
        glPopMatrix()

    def draw_surroundings(self):
        """Те, що навколо моделі, у справжньому розмірі."""

    def draw_trajectory(self, enlarge=1.0):
        draw_trajectory(self.position, self.course, (0.2, 1.0, 0.2), length=50.0 * enlarge, width=4.0)

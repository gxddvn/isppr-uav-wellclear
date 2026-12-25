from OpenGL.GL import glCallList, glPopMatrix, glPushMatrix, glRotatef, glScalef, glTranslatef

from .draw_utils import draw_axis_gizmo, draw_outline, draw_trajectory


class BaseModel3D:
    """Домішка до класів із core/objects.py: додає об'єкту 3D-модель і вміння намалювати себе."""

    display_list = None  # 3D-модель, підготовлена для відеокарти
    scale = 1.0  # масштаб 3D-моделі
    has_axes = True  # чи показувати осі, коли об'єкт вибрано
    model_yaw = 0.0  # на скільки градусів ніс 3D-моделі у файлі відвернуто від напряму вперед

    def draw(self, enlarge=1.0):
        """enlarge — у скільки разів збільшити модель, щоб її було видно здалеку. На розрахунки не впливає."""
        glPushMatrix()
        self._place(enlarge)
        if self.display_list:
            glCallList(self.display_list)
        glPopMatrix()

    def _place(self, enlarge):
        glTranslatef(*self.position)
        glRotatef(self.course + self.model_yaw, 0, 1, 0)
        glScalef(*[self.scale * enlarge] * 3)

    def draw_outline(self, enlarge=1.0):
        """Показує, що об'єкт вибрано."""
        draw_outline(lambda: self.draw(enlarge))
        if self.has_axes:
            glPushMatrix()
            self._place(enlarge)
            draw_axis_gizmo()
            glPopMatrix()

    def draw_surroundings(self, level=None):
        """
        Напівпрозоре навколо моделі, у справжньому розмірі. Сцена малює це після всіх моделей.
        level — рівень тривоги цього об'єкта; None, коли польоту немає.
        """

    def draw_trajectory(self, enlarge=1.0):
        draw_trajectory(self.position, self.course, (0.2, 1.0, 0.2), length=50.0 * enlarge, width=4.0)

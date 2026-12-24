from OpenGL.GL import glColor3f, glPopMatrix, glPushMatrix, glRotatef, glTranslatef
from OpenGL.GLU import gluCylinder, gluDeleteQuadric, gluDisk, gluNewQuadric, gluSphere

from core.objects import Cylinder, Sphere

from .base_model import BaseModel3D


class CylinderModel(BaseModel3D, Cylinder):
    color = (1.0, 1.0, 0.0)

    def draw(self, selected=False, enlarge=1.0):
        glPushMatrix()
        glTranslatef(*self.position)

        if selected:
            glColor3f(1.0, 0.6, 0.0)
        else:
            glColor3f(*self.color)

        glRotatef(-90, 1, 0, 0)

        quad = gluNewQuadric()
        gluCylinder(quad, self.radius, self.radius, self.height, 32, 1)

        glPushMatrix()
        glTranslatef(0, 0, self.height)
        gluDisk(quad, 0, self.radius, 32, 1)
        glPopMatrix()

        gluDisk(quad, 0, self.radius, 32, 1)

        gluDeleteQuadric(quad)
        glPopMatrix()


class SphereModel(BaseModel3D, Sphere):
    color = (0.6, 0.0, 0.8)

    def draw(self, selected=False, enlarge=1.0):
        glPushMatrix()
        x, base, z = self.position
        glTranslatef(x, base + self.diameter / 2, z)
        glColor3f(*self.color)
        quad = gluNewQuadric()
        gluSphere(quad, self.diameter / 2, 32, 32)
        gluDeleteQuadric(quad)
        glPopMatrix()

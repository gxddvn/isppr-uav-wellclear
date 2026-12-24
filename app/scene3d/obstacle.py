from core.objects import Obstacle

from .base_model import BaseModel3D


class PlaneModel(BaseModel3D, Obstacle):
    """Літак. Малюється так само, як будь-яка 3D-модель."""

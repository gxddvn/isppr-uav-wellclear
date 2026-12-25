from core import config
from core.objects import UAV

from .base_model import BaseModel3D
from .draw_utils import draw_ring

ZONE_COLORS = {"green": (0, 1, 0), "yellow": (1, 1, 0), "red": (1, 0, 0)}


class UAVModel(BaseModel3D, UAV):
    scale = config.AIRCRAFT_SCALE

    def draw_surroundings(self):
        """Кільця зон. Радіуси ті самі, що в розрахунку ризику: літак перетнув кільце — рівень тривоги змінився."""
        inner = 0.0
        for name, radius in self.safe_zones.items():
            draw_ring(self.position, inner_radius=inner, outer_radius=radius, color=ZONE_COLORS[name], alpha=0.25)
            inner = radius

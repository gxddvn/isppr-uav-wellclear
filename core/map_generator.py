"""
Готує карту Києва для сцени: картинку доріг, її межі й райони.

Програмі цей модуль не потрібен: вона читає готові файли з app/assets/maps.
Запускати руками з кореня репозиторію, коли карту треба оновити:

    pip install -r requirements-map.txt
    python -m core.map_generator
"""

import json
import logging
from os import PathLike

import matplotlib.pyplot as plt
import osmnx as ox
from PIL import Image

from core.paths import MAPS_DIR

logger = logging.getLogger(__name__)


def generate_kyiv_map_png(output_path: str | PathLike[str] = "kyiv_map.png") -> tuple[float, float, float, float]:
    """
    Завантажує граф доріг Києва, малює його в PNG і конвертує в RGB для OpenGL.
    Повертає межі картинки (west, south, east, north). Вони ширші за межі доріг: osmnx лишає навколо поля.
    """

    G = ox.graph_from_place("Kyiv, Ukraine", network_type="drive")

    fig, ax = ox.plot_graph(
        G, bgcolor="white", node_size=0, edge_color="black", edge_linewidth=0.5, dpi=800, show=False, close=False
    )
    temp_path = "temp_kyiv_map.png"
    fig.savefig(temp_path, dpi=800, bbox_inches="tight", pad_inches=0)
    (west, east), (south, north) = ax.get_xlim(), ax.get_ylim()
    plt.close(fig)

    im = Image.open(temp_path).convert("RGB")
    im.save(output_path)

    return (west, south, east, north)


def load_kyiv_districts(output_path: str | PathLike[str]):  # type: ignore[no-untyped-def]  # GeoDataFrame з osmnx
    """
    Завантажує 10 адміністративних районів Києва з OSM,
    залишає тільки name (українською, якщо доступне), admin_level і geometry
    та записує їх у GeoJSON.
    """
    city_gdf = ox.geocode_to_gdf("Kyiv, Ukraine")
    kyiv_polygon = city_gdf.geometry.iloc[0]

    tags = {"boundary": "administrative", "admin_level": "6"}
    gdf = ox.features_from_polygon(kyiv_polygon, tags=tags)

    gdf = gdf[gdf.geometry.within(kyiv_polygon)]

    gdf["name"] = gdf.get("name:uk", gdf.get("name"))

    district_names = [
        "Голосіївський район",
        "Солом’янський район",
        "Святошинський район",
        "Дарницький район",
        "Дніпровський район",
        "Деснянський район",
        "Оболонський район",
        "Подільський район",
        "Печерський район",
        "Шевченківський район",
    ]
    gdf = gdf[gdf["name"].isin(district_names)]

    gdf = gdf[["name", "admin_level", "geometry"]].drop_duplicates(subset="name").reset_index(drop=True)

    if len(gdf) != 10:
        logger.warning("Знайдено районів: %d, очікувано 10", len(gdf))

    gdf.to_file(output_path, driver="GeoJSON")

    return gdf


def main() -> None:
    west, south, east, north = generate_kyiv_map_png(MAPS_DIR / "kyiv_map.png")
    bounds = {"west": float(west), "south": float(south), "east": float(east), "north": float(north)}
    with open(MAPS_DIR / "kyiv_map_bounds.json", "w", encoding="utf-8") as f:
        json.dump(bounds, f, indent=2)
        f.write("\n")

    districts = load_kyiv_districts(MAPS_DIR / "kyiv_districts_clean.geojson")
    logger.info("Карту оновлено: %s, районів: %d", MAPS_DIR, len(districts))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main()

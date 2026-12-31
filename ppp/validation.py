"""
Validación de la transformación ITRF → POSGAR07 sobre una Estación Permanente (EP).

Las EP son los únicos puntos con entrada (solución semanal iws) y resultado
(coordenadas POSGAR07 oficiales) conocidos. Se transforma la solución semanal de
una EP SIN usarla en el cálculo y se compara con su coordenada oficial.

Excluirla es indispensable: si participara, estaría a distancia ~0 de sí misma,
el IDW le daría todo el peso y el resultado sería exacto por construcción.
"""

from transform import (
    _arc_lat_cm_per_sec,
    _arc_lon_cm_per_sec,
    transform_itrf_to_posgar07,
)


def station_weeks(ep: str, iws: dict) -> list[int]:
    """Semanas GPS con solución para la EP, de la más reciente a la más antigua."""
    return sorted((wk for wk, sol in iws.items() if ep in sol), reverse=True)


def _diff_cm(coord: dict, official: dict) -> dict:
    """Diferencia coord − oficial en cm, por componente, horizontal (2D) y 3D."""
    lat = (coord["lat"] - official["lat"]) * 3600 * _arc_lat_cm_per_sec(official["lat"])
    lon = (coord["lon"] - official["lon"]) * 3600 * _arc_lon_cm_per_sec(official["lat"])
    alt = None
    if coord.get("alt") is not None and official.get("alt") is not None:
        alt = (coord["alt"] - official["alt"]) * 100
    return {
        "lat": lat,
        "lon": lon,
        "alt": alt,
        "h2d": (lat**2 + lon**2) ** 0.5,
        "v3d": None if alt is None else (lat**2 + lon**2 + alt**2) ** 0.5,
    }


def validate_station(ep: str, wk: int, iws: dict, ramsac: dict) -> dict:
    """
    Transforma la solución semanal de `ep` excluyéndola del cálculo.

    Raises:
        KeyError si la EP no tiene coordenada oficial o solución en esa semana.
        RuntimeError si no hay suficientes EP vecinas para interpolar.
    """
    if ep not in ramsac:
        raise KeyError(f"La EP {ep} no tiene coordenadas POSGAR07 oficiales.")
    if ep not in iws.get(wk, {}):
        raise KeyError(f"La EP {ep} no tiene solución en la semana GPS {wk}.")

    source, official = iws[wk][ep], ramsac[ep]
    # Copia sin la EP: los dicts de get_geodata() son compartidos y no se mutan.
    others = {name: coord for name, coord in ramsac.items() if name != ep}
    res = transform_itrf_to_posgar07(
        source["lat"], source["lon"], wk, iws, others, hgt=source.get("alt")
    )
    result = {"lat": res.lat, "lon": res.lon, "alt": res.alt}
    return {
        "ep": ep,
        "wk": wk,
        "input": source,
        "result": result,
        "official": official,
        "diff_cm": _diff_cm(result, official),
        "untransformed_diff_cm": _diff_cm(source, official),
        # -1 en transform.py significa "no calculado"
        "cv_error_cm": res.cv_error_cm if res.cv_error_cm >= 0 else None,
        "cv_error_alt_cm": res.cv_error_alt_cm,
        "n_used": res.n_used,
        "p_used": res.p_used,
        "n_ep_cv": res.n_ep_cv,
        "radius_km": res.radius_km,
        "ep_nearest": res.ep_nearest,
    }

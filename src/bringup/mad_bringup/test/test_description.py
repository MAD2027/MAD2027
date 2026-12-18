import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from mad_bringup.description import BODY_LINK, vehicle_urdf
from mad_bringup.vehicle import load_vehicle

VEHICLE_DIR = str(Path(__file__).resolve().parent.parent / "config" / "vehicle")


@pytest.mark.parametrize("name", ["scale5", "xe26"])
def test_urdf_is_valid_xml(name):
    vehicle = load_vehicle(name, VEHICLE_DIR)
    root = ET.fromstring(vehicle_urdf(vehicle).encode())
    assert root.tag == "robot" and root.get("name") == name
    assert {link.get("name") for link in root.iter("link")} == {"base_link", BODY_LINK}
    box = root.find(f"./link[@name='{BODY_LINK}']/visual/geometry/box")
    length, _width, height = (float(v) for v in box.get("size").split())
    assert length == pytest.approx(vehicle.body["length"], abs=1e-3)
    origin = root.find(f"./link[@name='{BODY_LINK}']/visual/origin")
    x, _, z = (float(v) for v in origin.get("xyz").split())
    # 상자 뒤끝이 뒷차축 뒤 rear_overhang 에 온다
    assert x - length / 2 == pytest.approx(-vehicle.body["rear_overhang"], abs=1e-3)
    assert z == pytest.approx(height / 2, abs=1e-3)

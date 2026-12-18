"""차량 제원(config/vehicle/<차량>.yaml)으로 뷰어용 차량 모델(URDF)을 만든다. ROS 의존성 없음.

차체는 상자 하나다 (41번 계획서 4.6절 0단계 "빈 뷰어에 차량 모델과 TF 표시").
URDF 는 base_link → vehicle_body 만 담는다. 센서 프레임(camera_link 등)은 static_tf/<차량>.yaml 이 따로 발행한다.
"""

from __future__ import annotations

from mad_bringup.vehicle import Vehicle

BODY_LINK = "vehicle_body"


def vehicle_urdf(vehicle: Vehicle) -> str:
    b = vehicle.body
    # base_link = 뒷차축 중앙을 지면에 내린 점. 상자 중심은 앞으로 (길이/2 - 뒤 오버행), 위로 높이/2
    cx = b["length"] / 2.0 - b["rear_overhang"]
    cz = b["height"] / 2.0
    size = f'{b["length"]:.3f} {b["width"]:.3f} {b["height"]:.3f}'
    return f"""<?xml version="1.0"?>
<robot name="{vehicle.name}">
  <material name="body"><color rgba="0.85 0.65 0.15 0.6"/></material>
  <link name="base_link"/>
  <link name="{BODY_LINK}">
    <visual>
      <origin xyz="{cx:.3f} 0 {cz:.3f}" rpy="0 0 0"/>
      <geometry><box size="{size}"/></geometry>
      <material name="body"/>
    </visual>
  </link>
  <joint name="base_to_body" type="fixed">
    <parent link="base_link"/>
    <child link="{BODY_LINK}"/>
  </joint>
</robot>
"""

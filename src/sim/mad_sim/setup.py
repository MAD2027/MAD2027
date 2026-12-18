from glob import glob

from setuptools import find_packages, setup

package_name = "mad_sim"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", glob("launch/*.launch.py")),
        ("share/" + package_name + "/config", glob("config/*.yaml")),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="maintainers",
    maintainer_email="maintainers@example.com",
    description="시뮬레이터 연동",
    license="Apache-2.0",
    tests_require=["pytest"],
    entry_points={"console_scripts": ["sim_bridge = mad_sim.sim_bridge:main"]},
)

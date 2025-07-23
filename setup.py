from setuptools import setup

setup(
    package_data={
        "unidriver_py": ["libunidriver.so", "libunidriver.dll"]
    },
    include_package_data=True
)


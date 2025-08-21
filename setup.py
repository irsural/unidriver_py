from setuptools import find_packages, setup
from setuptools.dist import Distribution

class BinaryDistribution(Distribution):
    def has_ext_modules(self):
        return True

setup(
    name="unidriver_py",
    packages=find_packages(),
    package_data={
        'unidriver_py': ['libunidriver.so', 'libunidriver.dll', 'py.typed'],
    },
    include_package_data=True,
    zip_safe=False,
    distclass=BinaryDistribution,
)
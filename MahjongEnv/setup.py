# setup.py
from setuptools import setup, Extension, find_packages
from Cython.Build import cythonize
import os
import sysconfig
import sys
import numpy

here = os.path.abspath(os.path.dirname(__file__))

# try to locate python library file (windows)
libdir = sysconfig.get_config_var("LIBDIR") or os.path.join(os.path.dirname(sys.executable), "libs")
ldlib = sysconfig.get_config_var("LDLIBRARY") or sysconfig.get_config_var("LIBRARY") or ""
# LD_LIBRARY may be like 'python313.dll' or 'python313.lib' or 'python313t.lib'
# we want the base name without extension
libname = None
if ldlib:
    # remove suffix .lib/.dll if present
    libbase = os.path.splitext(ldlib)[0]
    # on windows linker expects name without extension, e.g., 'python313'
    libname = libbase
else:
    # fallback: derive from sys.version
    ver = "{}{}".format(sys.version_info.major, sys.version_info.minor)
    libname = f"python{ver}"

# ensure directory exists
library_dirs = [libdir] if os.path.isdir(libdir) else []
numpy_include_dir = numpy.get_include()

ext_modules = [
    Extension(
        "mahjong_env.core.engine_wrapper",
        sources=[
            "mahjong_env/core/engine_wrapper.pyx",
            "mahjong_env/core/engine.c",
        ],
        include_dirs=[os.path.join(here, "mahjong_env", "core"), numpy_include_dir],
        extra_compile_args=["/O2"] if sys.platform.startswith("win") else ["-O3"],
        library_dirs=library_dirs,
        libraries=[libname] if libname else [],
    )
]

setup(
    name="mahjong_env",
    version="0.1.0",
    packages=find_packages(),
    ext_modules=cythonize(ext_modules, compiler_directives={"language_level": "3"}),
    zip_safe=False,
)

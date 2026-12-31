"""Keep packaged runtime records separate from installed program files.

An unpacked source tree retains its existing application-relative records.
The Arch package and wheel share the same device locks and logs.
No existing records are moved or removed.
"""

from pathlib import Path

from . import __version__


BASE = Path(__file__).resolve().parents[1]
PACKAGE_ROOT = Path("/opt/samsung-t7-ssd-linux")
PACKAGE_DATA_ROOT = Path("/var/opt/samsung-t7-ssd-linux")

# Check the adjacent wheel metadata, never a distribution elsewhere on sys.path.
WHEEL_METADATA = f"samsung_t7_ssd_linux-{__version__}.dist-info/METADATA"


def data_root():
    """Return the runtime-record root for this exact application location."""
    if BASE == PACKAGE_ROOT or (BASE / WHEEL_METADATA).is_file():
        return PACKAGE_DATA_ROOT
    return BASE

"""Installs missing packages into the same Python that is running the app."""
import importlib
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path


def ensure(modules, requirements):
    if all(find_spec(name) for name in modules):
        return
    print("First run: installing what RateShift needs. This needs internet...", flush=True)
    path = Path(__file__).resolve().parent / requirements
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(path)])
    except (subprocess.CalledProcessError, OSError):
        print("\nThe install failed. Copy the messages above and send them for help.")
        try:
            input("Press Enter to close.")
        except EOFError:
            pass
        sys.exit(1)
    importlib.invalidate_caches()
    import site
    user_site = site.getusersitepackages()     # pip may install here without admin rights
    if site.ENABLE_USER_SITE and user_site not in sys.path:
        site.addsitedir(user_site)

"""Settings loader for RevEng AI."""

import os


env = os.environ.get("DJANGO_ENV", "development")

if env in {"production", "staging"}:
    from .production import *  # noqa: F401, F403
elif env == "test":
    from .test import *  # noqa: F401, F403
else:
    from .development import *  # noqa: F401, F403

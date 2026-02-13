#!/usr/bin/env python
"""Django management script for RevEng AI."""

import os
import sys


if __name__ == "__main__":
    from django.core.management import execute_from_command_line

    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "reveng_ai.settings")
    execute_from_command_line(sys.argv)

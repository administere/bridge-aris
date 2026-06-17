#!/usr/bin/env python3
"""Shared logging utilities for the Bridge Skill pipeline."""

import sys
import time
from datetime import datetime


class Logger:
    """Simple hierarchical logger with timing support."""

    def __init__(self, name="bridge-skill", level="INFO"):
        self.name = name
        self._level = level
        self._indent = 0
        self._timers = {}

    def info(self, msg):
        print(f"[{self.name}] {'  ' * self._indent}{msg}")

    def success(self, msg):
        print(f"[{self.name}] ✅ {'  ' * self._indent}{msg}")

    def warn(self, msg):
        print(f"[{self.name}] ⚠️  {'  ' * self._indent}{msg}", file=sys.stderr)

    def error(self, msg):
        print(f"[{self.name}] ❌ {'  ' * self._indent}{msg}", file=sys.stderr)

    def step(self, current, total, msg):
        """Print a step indicator like [3/6]."""
        print(f"[{self.name}] [{current}/{total}] {'  ' * self._indent}{msg}")

    def section(self, title):
        """Print a section header."""
        print(f"\n[{self.name}] {'─' * 50}")
        print(f"[{self.name}]   {title}")
        print(f"[{self.name}] {'─' * 50}")

    def timer_start(self, name):
        self._timers[name] = time.time()

    def timer_end(self, name):
        elapsed = time.time() - self._timers.pop(name, 0)
        self.info(f"{name}: {elapsed:.1f}s")
        return elapsed

    def push(self):
        """Increase indentation."""
        self._indent += 1

    def pop(self):
        """Decrease indentation."""
        self._indent = max(0, self._indent - 1)


# Default logger instance
log = Logger()

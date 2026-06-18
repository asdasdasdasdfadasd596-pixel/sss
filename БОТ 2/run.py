#!/usr/bin/env python3
"""Точка входа для хостинга. Запуск: python run.py"""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.main import main

if __name__ == "__main__":
    asyncio.run(main())

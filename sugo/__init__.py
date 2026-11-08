"""Debian Súgó."""
import logging

logging.getLogger("sugo").addHandler(logging.NullHandler())   # beállított naplózás nélkül ne írjon sehova

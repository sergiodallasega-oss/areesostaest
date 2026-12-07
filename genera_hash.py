"""Genera l'hash di un PIN a 4 cifre da incollare nella colonna Password_hash del foglio Utenti.

Uso:  python genera_hash.py
"""
from getpass import getpass

from auth import crea_hash, pin_valido

pin = getpass("PIN a 4 cifre: ").strip()
conferma = getpass("Ripeti il PIN: ").strip()
if pin != conferma:
    raise SystemExit("I due PIN non coincidono.")
if not pin_valido(pin):
    raise SystemExit("Il PIN deve contenere esattamente 4 cifre (es. 0412).")
print("\nIncolla questo valore in Password_hash:\n")
print(crea_hash(pin))

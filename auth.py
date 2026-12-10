"""PIN a 4 cifre con hash PBKDF2: nel foglio 'Utenti' non si salva mai il PIN in chiaro."""
import hashlib
import hmac
import re
import secrets

ITERAZIONI = 200_000
PIN_REGEX = re.compile(r"^\d{4}$")


def pin_valido(pin: str) -> bool:
    return isinstance(pin, str) and bool(PIN_REGEX.fullmatch(pin.strip()))


def _calcola(pin: str, sale_hex: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256", pin.strip().encode("utf-8"), bytes.fromhex(sale_hex), ITERAZIONI
    ).hex()


def crea_hash(pin: str) -> str:
    """Restituisce 'sale$hash' per un PIN a 4 cifre."""
    if not pin_valido(pin):
        raise ValueError("Il PIN deve essere composto esattamente da 4 cifre numeriche.")
    pin_pulito = pin.strip()
    sale = secrets.token_hex(16)
    return f"{sale}${_calcola(pin_pulito, sale)}"


def verifica(pin: str, memorizzato: str) -> bool:
    if not pin_valido(pin) or not isinstance(memorizzato, str):
        return False
    valore = memorizzato.strip()
    if "$" not in valore:
        return False
    try:
        sale, atteso = valore.split("$", 1)
        if not sale or not atteso:
            return False
        calcolato = _calcola(pin.strip(), sale)
    except ValueError:
        return False
    return hmac.compare_digest(calcolato, atteso)

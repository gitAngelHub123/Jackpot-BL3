# Jackpot (Borderlands 3)
# Las tragamonedas solo dan los mejores premios:
#   Vault Line (eridio): arma, escudo y mod de granada legendarios (33 % cada uno)
#   Loot Boxer: arma legendaria y arma E-tech (50 % / 50 %)
#   Hi Jinx: escudo legendario y mod de granada legendario (50 % / 50 %)
#   Claptrap: mod de clase legendario (100 %)
# Cómo: cambia los pesos (Weight) de las filas de las tablas de premios de cada máquina.
# Al desactivar el mod vuelven las probabilidades originales.
# MIT License (c) 2026 Angel - ver LICENSE
import ctypes
import time
from pathlib import Path
from typing import Any

import unrealsdk
from mods_base import build_mod, hook
from unrealsdk.hooks import Type

REGISTRO = Path(__file__).parent / "registro.txt"
RUTA = "/Game/InteractiveObjects/SlotMachine/_Shared/_Design/"
MAQUINAS = {
    "VaultLine": {"Gun_Legendary", "Shield_Legendary", "GrenadeMod_Legendary"},
    "LootBoxer": {"Gun_Legendary", "Gun_ETech"},
    "HiJinx": {"Shield_Legendary", "GrenadeMod_Legendary"},
    "ClapTrap": {"ClassMod_Legendary"},
}

_originales: dict[str, dict[str, float]] = {}   # máquina -> fila -> peso original
_ultimo = [0.0]


def log(t: str) -> None:
    try:
        with open(REGISTRO, "a", encoding="utf-8") as f:
            f.write(t + "\n")
    except Exception:
        pass


def _pesos(maquina: str):
    """Devuelve [(nombre de fila, c_float del peso)] de la tabla, o None si no está cargada."""
    try:
        t = unrealsdk.find_object("DataTable", f"{RUTA}Table_SlotMachinePrizes_{maquina}.Table_SlotMachinePrizes_{maquina}")
        st = t.RowStruct
        lib = unrealsdk.find_object("Class", "/Script/Engine.DataTableFunctionLibrary").ClassDefaultObject
        filas = [str(f) for f in lib.GetDataTableRowNames(t, [])[1]]
    except Exception:
        return None
    off = None
    for p in st._properties():
        if p.Name.startswith("Weight"):
            off = p.Offset_Internal
    if off is None:
        return None
    # UDataTable: RowMap (TMap<FName, uint8*>) justo después de RowStruct.
    base = t._get_address()
    datos = ctypes.c_uint64.from_address(base + 0x30).value
    num = ctypes.c_int32.from_address(base + 0x38).value
    if not datos or num != len(filas):
        log(f"{maquina}: tabla con forma inesperada ({num} vs {len(filas)}), no se toca")
        return None
    res = []
    for i, nombre in enumerate(filas):
        fila = ctypes.c_uint64.from_address(datos + i * 24 + 8).value
        res.append((nombre, ctypes.c_float.from_address(fila + off)))
    return res


def _aplicar() -> None:
    for maquina, dejar in MAQUINAS.items():
        pesos = _pesos(maquina)
        if pesos is None:
            continue
        if maquina not in _originales:
            _originales[maquina] = {n: w.value for n, w in pesos}
            log(f"{maquina}: originales {_originales[maquina]}")
        for nombre, w in pesos:
            nuevo = 1.0 if nombre in dejar else 0.0
            if w.value != nuevo:
                w.value = nuevo


def _restaurar() -> None:
    for maquina, orig in _originales.items():
        pesos = _pesos(maquina)
        for nombre, w in pesos or []:
            if nombre in orig:
                w.value = orig[nombre]
    log("Probabilidades originales restauradas")


@hook("/Script/Engine.Actor:ReceiveTick", Type.POST)
def _tick(obj: Any, _a: Any, _r: Any, _f: Any) -> None:
    if "BPCont_Player" not in obj.Class.Name:
        return
    ahora = time.monotonic()
    if ahora - _ultimo[0] < 2.0:
        return
    _ultimo[0] = ahora
    try:
        _aplicar()
    except Exception as e:
        log("error " + repr(e))


try:
    if REGISTRO.exists() and REGISTRO.stat().st_size > 200_000:
        REGISTRO.write_text("", encoding="utf-8")
except Exception:
    pass
log("=== Jackpot BL3 1.0.0 cargado")
build_mod(on_disable=_restaurar)

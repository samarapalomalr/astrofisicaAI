"""Calculadora de astrofísica estelar usada como ferramenta pelo agente."""
from __future__ import annotations

import math

LOGG_SUN = 4.438        # log g do Sol (cgs)
MBOL_SUN = 4.74         # magnitude bolométrica absoluta do Sol (IAU 2015)
PC_TO_LY = 3.261563777

OPERATIONS = {
    "raio": "raio em raios solares a partir da massa (massas solares) e de log g: R = √(M · 10^(log g☉ − log g))",
    "logg": "log g a partir da massa (M☉) e do raio (R☉)",
    "distancia": "distância em parsecs e anos-luz a partir da paralaxe em milissegundos de arco",
    "magnitude_absoluta": "magnitude absoluta a partir da aparente e da distância em parsecs",
    "luminosidade": "luminosidade em L☉ a partir da magnitude bolométrica absoluta",
}


def calcular(operacao: str, massa: float | None = None, logg: float | None = None, raio: float | None = None,
             paralaxe_mas: float | None = None, magnitude: float | None = None, distancia_pc: float | None = None,
             mbol: float | None = None) -> dict:
    if operacao == "raio":
        r = math.sqrt(massa * 10 ** (LOGG_SUN - logg))
        return dict(resultado=round(r, 3), unidade="R☉", formula="R/R☉ = √[(M/M☉) · 10^(4,438 − log g)]")
    if operacao == "logg":
        g = LOGG_SUN + math.log10(massa) - 2 * math.log10(raio)
        return dict(resultado=round(g, 3), unidade="dex (cgs)", formula="log g = 4,438 + log M − 2 log R")
    if operacao == "distancia":
        d = 1000.0 / paralaxe_mas
        return dict(resultado=round(d, 2), unidade="pc", anos_luz=round(d * PC_TO_LY, 1), formula="d = 1000 / ϖ(mas)")
    if operacao == "magnitude_absoluta":
        M = magnitude - 5 * math.log10(distancia_pc / 10)
        return dict(resultado=round(M, 3), unidade="mag", formula="M = m − 5 log₁₀(d / 10 pc)")
    if operacao == "luminosidade":
        L = 10 ** (-0.4 * (mbol - MBOL_SUN))
        return dict(resultado=round(L, 3), unidade="L☉", formula="L/L☉ = 10^(−0,4 (Mbol − 4,74))")
    raise ValueError(f"operação desconhecida: {operacao}")

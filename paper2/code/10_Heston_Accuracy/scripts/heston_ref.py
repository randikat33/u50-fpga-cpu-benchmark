#!/usr/bin/env python3
"""heston_ref.py - reference prices of European calls under Heston, two independent semi-closed forms:
  A  Heston (1993) two-probability form with the "little trap" characteristic function (Albrecher et al. 2007)
  B  Lewis (2001) single integral, C = S0 - sqrt(S0 K) e^{-rT/2} / pi * int_0^inf Re[e^{iuk} phi(u - i/2)] / (u^2 + 1/4) du,
     k = ln(S0/K) + rT, phi the characteristic function of ln(S_T/S0) - rT
Both integrals by adaptive quadrature (scipy.integrate.quad) on [0, inf). Usage:
  python3 heston_ref.py --check                  reproduce the paper's Cases I, II, III and P1
  python3 heston_ref.py T v0 kappa theta eps rho r   prices at K = 70, 100, 140 by both forms and their difference
"""
import sys, cmath, math
from scipy.integrate import quad

def cf_trap(u, T, v0, kappa, theta, eps, rho, r, S0):
    """E[exp(i u ln S_T)], little-trap form"""
    i = 1j
    d = cmath.sqrt((rho * eps * i * u - kappa) ** 2 + eps * eps * (i * u + u * u))
    g2 = (kappa - rho * eps * i * u - d) / (kappa - rho * eps * i * u + d)
    e = cmath.exp(-d * T)
    C = r * i * u * T + kappa * theta / eps ** 2 * ((kappa - rho * eps * i * u - d) * T - 2 * cmath.log((1 - g2 * e) / (1 - g2)))
    D = (kappa - rho * eps * i * u - d) / eps ** 2 * (1 - e) / (1 - g2 * e)
    return cmath.exp(C + D * v0 + i * u * math.log(S0))

def price_A(K, T, v0, kappa, theta, eps, rho, r, S0=100.0):
    lk = math.log(K)
    f = lambda u: cf_trap(u, T, v0, kappa, theta, eps, rho, r, S0)
    fmi = f(-1j)                                   # E[S_T] = S0 e^{rT}
    P1 = 0.5 + 1 / math.pi * quad(lambda u: (cmath.exp(-1j * u * lk) * f(u - 1j) / (1j * u * fmi)).real, 0, math.inf, limit=2000, epsabs=1e-13, epsrel=1e-12)[0]
    P2 = 0.5 + 1 / math.pi * quad(lambda u: (cmath.exp(-1j * u * lk) * f(u) / (1j * u)).real, 0, math.inf, limit=2000, epsabs=1e-13, epsrel=1e-12)[0]
    return S0 * P1 - K * math.exp(-r * T) * P2

def price_B(K, T, v0, kappa, theta, eps, rho, r, S0=100.0):
    k = math.log(S0 / K) + r * T
    phi = lambda z: cf_trap(z, T, v0, kappa, theta, eps, rho, r, S0) * cmath.exp(-1j * z * (math.log(S0) + r * T))
    I = quad(lambda u: (cmath.exp(1j * u * k) * phi(u - 0.5j)).real / (u * u + 0.25), 0, math.inf, limit=2000, epsabs=1e-13, epsrel=1e-12)[0]
    return S0 - math.sqrt(S0 * K) * math.exp(-r * T / 2) / math.pi * I

def prices(T, v0, kappa, theta, eps, rho, r):
    out = []
    for K in (70, 100, 140):
        a, b = price_A(K, T, v0, kappa, theta, eps, rho, r), price_B(K, T, v0, kappa, theta, eps, rho, r)
        out.append((a, b))
    return out

PAPER = {"I": ((10, 0.04, 0.5, 0.04, 1.0, -0.9, 0.0), (35.849770, 13.084670, 0.295774)),
         "II": ((15, 0.04, 0.3, 0.04, 0.9, -0.5, 0.0), (37.169665, 16.649223, 5.138190)),
         "III": ((5, 0.09, 1.0, 0.09, 1.0, -0.3, 0.0), (38.772044, 21.795288, 9.983068)),
         "P1": ((1, 0.04, 1.5, 0.04, 0.3, -0.6, 0.01), (31.260968, 8.095646, 0.141170))}

if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        for c, (p, ref) in PAPER.items():
            ps = prices(*p)
            print(c, " ".join(f"{a:.6f}/{b:.6f} (ref {r_:.6f}, |A-B| {abs(a-b):.1e}, |A-ref| {abs(a-r_):.1e})" for (a, b), r_ in zip(ps, ref)))
    else:
        p = [float(x) for x in sys.argv[1:8]]
        for K, (a, b) in zip((70, 100, 140), prices(*p)):
            print(f"K={K}: A {a:.8f}  B {b:.8f}  |A-B| {abs(a - b):.1e}")

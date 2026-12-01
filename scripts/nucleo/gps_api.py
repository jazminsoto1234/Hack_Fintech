"""Descarga controlada del recorrido GPS (API Millennium Tracker) y resumen diario sin coordenadas.

GET /api/integrations/v1/code/{code} con caché local y límite compartido de 240 peticiones/minuto.
Cada unidad se guarda como resúmenes diarios (Ley 29733: sin coordenadas crudas):
  - data/gps_daily/{code}.csv   (métricas diarias en America/Lima)
  - data/gps_events/{code}.csv  (conteos diarios de eventos, UTC -> America/Lima)
"""

from __future__ import annotations

import gzip
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import requests
from dotenv import load_dotenv

from nucleo import rutas

CACHE_DIR = rutas.GPS_CACHE
DAILY_DIR = rutas.GPS_DIARIO
EVENTS_DIR = rutas.GPS_EVENTOS

FROM_STR = "2026-08-31T00:00:00-05:00"
TO_STR = "2026-11-01T23:59:59-05:00"

load_dotenv(rutas.ENV)
API_BASE = os.environ.get("MILLENNIUM_API_BASE_URL", "https://millenniumtracker.com/api/integrations/v1").rstrip("/")
API_KEY = os.environ.get("MILLENNIUM_API_KEY", "")

_thread_local = threading.local()


class RateLimiter:
    """Limita la tasa global de inicios de petición entre hilos y respeta 429 Retry-After."""

    def __init__(self, min_interval: float = 0.75) -> None:
        self.min_interval = min_interval
        self.lock = threading.Lock()
        self.next_allowed = 0.0

    def wait_slot(self) -> None:
        with self.lock:
            now = time.monotonic()
            sleep_for = max(0.0, self.next_allowed - now)
            self.next_allowed = max(now, self.next_allowed) + self.min_interval
        if sleep_for > 0:
            time.sleep(sleep_for)

    def penalize(self, seconds: float) -> None:
        with self.lock:
            self.next_allowed = max(self.next_allowed, time.monotonic() + seconds)


def _session() -> requests.Session:
    if not hasattr(_thread_local, "session"):
        s = requests.Session()
        s.headers.update({"X-API-Key": API_KEY, "Accept": "application/json"})
        _thread_local.session = s
    return _thread_local.session


def _parse_float(val: object) -> float:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return np.nan
    m = re.search(r"-?\d+(?:\.\d+)?", str(val))
    return float(m.group(0)) if m else np.nan


def _parse_hms_sec(val: object) -> float:
    if not val:
        return 0.0
    parts = str(val).strip().split(":")
    if len(parts) != 3:
        return 0.0
    try:
        return float(int(parts[0]) * 3600 + int(parts[1]) * 60 + int(parts[2]))
    except ValueError:
        return 0.0


def _franja(hora: int) -> str:
    if 6 <= hora < 14:
        return "manana"
    if 14 <= hora < 22:
        return "tarde"
    return "noche"


def resumir_payload_a_csv(code: str, payloads: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Extrae tabla diaria deduplicada y conteo diario de eventos desde uno o más payloads JSON."""
    daily: dict[str, dict] = {}
    seen_pos_ids: set[str] = set()
    ev_list: list[dict] = []

    def get_day(fecha: str) -> dict:
        if fecha not in daily:
            daily[fecha] = {
                "codigo_unidad": code,
                "fecha": fecha,
                "km_drive": 0.0,
                "km_manana": 0.0,
                "km_tarde": 0.0,
                "km_noche": 0.0,
                "drive_sec": 0.0,
                "stop_sec": 0.0,
                "stop_corto_sec": 0.0,
                "n_viajes": 0,
                "vel_max": 0.0,
                "n_pos": 0,
                "horas_set": set(),
                "bat_vals": [],
                "sig_vals": [],
                "pos_spd_gt0": 0,
                "sum_spd_gt0": 0.0,
                "pos_bloqueo_on": 0,
            }
        return daily[fecha]

    for data in payloads:
        for it in ((data.get("historial") or {}).get("items") or []):
            st = it.get("status")
            if st == "event":
                continue
            fmt = ((it.get("start") or {}).get("time") or {}).get("formatted", "")
            if not fmt:
                continue
            try:
                dt_st = pd.to_datetime(fmt, format="%d-%m-%Y %H:%M:%S")
            except ValueError:
                continue
            f_it = dt_st.strftime("%Y-%m-%d")
            fr_it = _franja(dt_st.hour)
            stats_map = {s["key"]: s["value"] for s in (it.get("stats") or []) if "key" in s}
            rec = get_day(f_it)

            if st == "drive":
                dist = _parse_float(stats_map.get("distance"))
                dur = _parse_hms_sec(stats_map.get("duration"))
                smax = _parse_float(stats_map.get("speed_max"))
                if pd.notna(dist):
                    rec["km_drive"] += dist
                    rec[f"km_{fr_it}"] += dist
                rec["drive_sec"] += dur
                rec["n_viajes"] += 1
                if pd.notna(smax):
                    rec["vel_max"] = max(rec["vel_max"], smax)
            elif st == "stop":
                dur = _parse_hms_sec(stats_map.get("duration"))
                rec["stop_sec"] += dur
                if dur <= 7200:
                    rec["stop_corto_sec"] += dur

            for p in (it.get("positions") or []):
                pid = p.get("id")
                if pid is not None:
                    ps = str(pid)
                    if ps in seen_pos_ids:
                        continue
                    seen_pos_ids.add(ps)
                t_str = p.get("t")
                if not t_str or len(t_str) < 13:
                    continue
                try:
                    hora_p = int(t_str[11:13])
                except ValueError:
                    continue
                dp = get_day(t_str[:10])
                dp["n_pos"] += 1
                dp["horas_set"].add(hora_p)

                spd = _parse_float(p.get("s"))
                if pd.notna(spd) and spd > 0:
                    dp["pos_spd_gt0"] += 1
                    dp["sum_spd_gt0"] += spd

                sens = p.get("sensores")
                if isinstance(sens, dict) and sens:
                    if sens.get("Bloqueo") == "ON":
                        dp["pos_bloqueo_on"] += 1
                    bat = _parse_float(sens.get("Batería Ext"))
                    if pd.notna(bat):
                        dp["bat_vals"].append(bat)
                    sig = _parse_float(sens.get("Potencia Señal"))
                    if pd.notna(sig):
                        dp["sig_vals"].append(sig)

        ev_list.extend((data.get("eventos") or {}).get("items") or [])

    rows_d = []
    for fecha, rec in sorted(daily.items()):
        rows_d.append({
            "codigo_unidad": code,
            "fecha": fecha,
            "km_drive": round(rec["km_drive"], 3),
            "km_manana": round(rec["km_manana"], 3),
            "km_tarde": round(rec["km_tarde"], 3),
            "km_noche": round(rec["km_noche"], 3),
            "drive_horas": round(rec["drive_sec"] / 3600.0, 4),
            "stop_horas": round(rec["stop_sec"] / 3600.0, 4),
            "stop_corto_horas": round(rec["stop_corto_sec"] / 3600.0, 4),
            "n_viajes": rec["n_viajes"],
            "vel_max": rec["vel_max"],
            "n_pos": rec["n_pos"],
            "horas_con_senal": len(rec["horas_set"]),
            "bat_ext_min": min(rec["bat_vals"]) if rec["bat_vals"] else np.nan,
            "senal_mean": round(float(np.mean(rec["sig_vals"])), 2) if rec["sig_vals"] else np.nan,
            "vel_media_mov": round(rec["sum_spd_gt0"] / rec["pos_spd_gt0"], 2) if rec["pos_spd_gt0"] > 0 else np.nan,
            "pos_bloqueo_on": rec["pos_bloqueo_on"],
        })
    df_d = pd.DataFrame(rows_d)

    if ev_list:
        ev_df = pd.DataFrame(ev_list)
        if "id" in ev_df.columns:
            ev_df = ev_df.drop_duplicates(subset=["id"])
        t_utc = pd.to_datetime(ev_df["time"], format="%Y-%m-%d %H:%M:%S", errors="coerce")
        t_lima = t_utc - pd.Timedelta(hours=5)
        ev_df["fecha"] = t_lima.dt.strftime("%Y-%m-%d")
        ev_df = ev_df[ev_df["fecha"].notna()]
        ev_df["type"] = ev_df["type"].fillna("unknown").astype(str).str.strip()
        ev_df["msg_clean"] = ev_df["message"].fillna("").astype(str).str.strip()
        ev_df["cat"] = np.where(ev_df["type"] == "custom", "custom:" + ev_df["msg_clean"], ev_df["type"])
        df_e = ev_df.groupby(["fecha", "cat"]).size().reset_index(name="conteo")
        df_e.insert(0, "codigo_unidad", code)
    else:
        df_e = pd.DataFrame(columns=["codigo_unidad", "fecha", "cat", "conteo"])
    return df_d, df_e


def guardar_resumen_unidad(code: str, df_d: pd.DataFrame, df_e: pd.DataFrame) -> None:
    DAILY_DIR.mkdir(parents=True, exist_ok=True)
    EVENTS_DIR.mkdir(parents=True, exist_ok=True)
    df_d.to_csv(DAILY_DIR / f"{code}.csv", index=False, encoding="utf-8-sig")
    df_e.to_csv(EVENTS_DIR / f"{code}.csv", index=False, encoding="utf-8-sig")


def importar_cache_existente() -> int:
    if not CACHE_DIR.exists():
        return 0
    convertidos = 0
    for gz in sorted(CACHE_DIR.glob("*.json.gz")):
        code = gz.name.replace(".json.gz", "")
        if (DAILY_DIR / f"{code}.csv").exists() and (EVENTS_DIR / f"{code}.csv").exists():
            continue
        try:
            with gzip.open(gz, "rt", encoding="utf-8") as f:
                data = json.load(f)
            df_d, df_e = resumir_payload_a_csv(code, [data])
            guardar_resumen_unidad(code, df_d, df_e)
            convertidos += 1
        except Exception as exc:
            print(f"⚠ Error leyendo caché {gz.name}: {exc}")
    return convertidos


def _generar_ventanas(from_iso: str, to_iso: str, dias: int) -> list[tuple[str, str]]:
    ini = datetime.fromisoformat(from_iso)
    fin = datetime.fromisoformat(to_iso)
    out = []
    cur = ini
    while cur <= fin:
        nxt = min(cur + timedelta(days=dias) - timedelta(seconds=1), fin)
        out.append((cur.isoformat(), nxt.isoformat()))
        cur = nxt + timedelta(seconds=1)
    return out


def _get_json(url: str, params: dict, limiter: RateLimiter, timeout: int = 90) -> requests.Response:
    sess = _session()
    for intento in range(4):
        limiter.wait_slot()
        try:
            r = sess.get(url, params=params, timeout=timeout)
            if r.status_code == 429:
                wait = float(r.headers.get("Retry-After", "10")) + 0.5
                limiter.penalize(wait)
                time.sleep(wait)
                continue
            if r.status_code >= 500 and intento < 3:
                time.sleep(1.5 * (intento + 1))
                continue
            return r
        except requests.RequestException:
            if intento == 3:
                raise
            time.sleep(2 ** intento)
    raise RuntimeError(f"Error persistente en {url}")


def _descargar_ventana(code: str, f_iso: str, t_iso: str, limiter: RateLimiter) -> list[dict]:
    """Descarga una ventana de 14 días; si falla o excede tamaño/timeout, divide en 7 días."""
    url = f"{API_BASE}/code/{code}"

    def fetch_exact(a: str, b: str, timeout: int) -> dict | None:
        try:
            r = _get_json(url, {"from": a, "to": b, "limit": 2000, "page": 1}, limiter, timeout=timeout)
        except requests.RequestException:
            return None
        if r.status_code != 200:
            return None
        d = r.json()
        ev_obj = d.get("eventos") or {}
        evs = list(ev_obj.get("items") or [])
        page = 1
        while ev_obj.get("hasMore") and page < 20:
            page += 1
            rp = _get_json(url, {"from": a, "to": b, "limit": 2000, "page": page}, limiter, timeout=timeout)
            if rp.status_code != 200:
                break
            dp = rp.json()
            ev_obj = dp.get("eventos") or {}
            evs.extend(ev_obj.get("items") or [])
        if "eventos" in d and isinstance(d["eventos"], dict):
            d["eventos"]["items"] = evs
        return d

    d14 = fetch_exact(f_iso, t_iso, timeout=95)
    if d14 is not None:
        return [d14]

    # Fallback a sub-ventanas de 7 días
    sub_out = []
    for sa, sb in _generar_ventanas(f_iso, t_iso, 7):
        d7 = fetch_exact(sa, sb, timeout=95)
        if d7 is not None:
            sub_out.append(d7)
            continue
        # Unidades con muchísimos puntos: la API falla con 7 días -> trozos de 2 días
        for sa2, sb2 in _generar_ventanas(sa, sb, 2):
            d2 = fetch_exact(sa2, sb2, timeout=180)
            if d2 is None:
                raise RuntimeError(f"Falló subventana {sa2}..{sb2} para {code}")
            sub_out.append(d2)
    return sub_out


def descargar_unidad(code: str, limiter: RateLimiter) -> str:
    if (DAILY_DIR / f"{code}.csv").exists() and (EVENTS_DIR / f"{code}.csv").exists():
        return "cached"
    payloads: list[dict] = []
    for f_iso, t_iso in _generar_ventanas(FROM_STR, TO_STR, 14):
        payloads.extend(_descargar_ventana(code, f_iso, t_iso, limiter))
    df_d, df_e = resumir_payload_a_csv(code, payloads)
    guardar_resumen_unidad(code, df_d, df_e)
    return "downloaded"


def seleccionar_unidades(n_muestra: int, todos: bool) -> list[str]:
    t = pd.read_csv(rutas.TABLA, encoding="utf-8-sig")
    todas = sorted(t["codigo_unidad"].dropna().unique().tolist())
    if todos or n_muestra <= 0 or n_muestra >= len(todas):
        return todas

    ya_listas = {p.stem for p in DAILY_DIR.glob("*.csv")}
    reglas = rutas.cargar_reglas()
    ultimo_corte = sorted(reglas["cortes_entrenamiento"])[-1]
    c = t[t["fecha_corte"] == ultimo_corte].copy()
    c["al_dia"] = (c["atraso_actual"] == 0).astype(int)
    c["q_cuota"] = pd.qcut(c["nro_cuota"], 5, labels=False)
    c["estrato"] = c["y"].astype(int).astype(str) + "_" + c["al_dia"].astype(str) + "_" + c["q_cuota"].astype(str)
    c["ya"] = c["codigo_unidad"].isin(ya_listas).astype(int)

    def pick(sub: pd.DataFrame, target_n: int) -> list[str]:
        cur = sub[sub["ya"] == 1]["codigo_unidad"].tolist()[:target_n]
        need = target_n - len(cur)
        if need > 0:
            rem = sub[~sub["codigo_unidad"].isin(cur)]
            s = rem.groupby("estrato", group_keys=False).apply(
                lambda g: g.sample(min(len(g), max(1, int(round(len(g) / max(len(rem), 1) * need)))), random_state=42),
                include_groups=False,
            )
            ext = s["codigo_unidad"].drop_duplicates().tolist()
            if len(ext) < need:
                rest = [u for u in rem.sample(frac=1, random_state=42)["codigo_unidad"].tolist() if u not in ext]
                ext.extend(rest[: need - len(ext)])
            cur.extend(ext[:need])
        return cur[:target_n]

    p_list = pick(c[c["y"] == 1], n_muestra // 2)
    n_list = pick(c[c["y"] == 0], n_muestra - n_muestra // 2)
    out = []
    for i in range(max(len(p_list), len(n_list))):
        if i < len(p_list):
            out.append(p_list[i])
        if i < len(n_list):
            out.append(n_list[i])
    return out


def descargar(solo_cache: bool = False, n_muestra: int = 64, todos: bool = False, workers: int = 6,
              min_interval: float = 0.75, max_minutos: float = 9.0, desde: str = "", hasta: str = "") -> None:
    """desde/hasta: tramo de códigos de unidad (orden alfabético; desde incluido, hasta excluido)
    para repartir la descarga entre varias computadoras."""
    conv = importar_cache_existente()
    if conv:
        print(f"✔ Convertidas desde gps_cache/: {conv} unidades")
    if solo_cache:
        return
    if not API_KEY:
        raise RuntimeError("Falta MILLENNIUM_API_KEY en .env")

    objetivos = [u for u in seleccionar_unidades(n_muestra, todos)
                 if (not desde or u >= desde) and (not hasta or u < hasta)]
    pendientes = [u for u in objetivos if not ((DAILY_DIR / f"{u}.csv").exists() and (EVENTS_DIR / f"{u}.csv").exists())]
    print(f"📥 Objetivo: {len(objetivos)} unidades · Ya en disco: {len(objetivos) - len(pendientes)} · Pendientes: {len(pendientes)}")
    if not pendientes:
        return

    limiter = RateLimiter(min_interval=min_interval)
    t0 = time.monotonic()
    deadline = (t0 + max_minutos * 60.0) if max_minutos > 0 else None
    ok, err = 0, 0

    with ThreadPoolExecutor(max_workers=workers) as ex:
        idx = 0
        inflight = {}
        while idx < len(pendientes) and len(inflight) < workers:
            if deadline and time.monotonic() >= deadline:
                break
            u = pendientes[idx]
            inflight[ex.submit(descargar_unidad, u, limiter)] = u
            idx += 1

        while inflight:
            for fut in as_completed(list(inflight.keys())):
                u = inflight.pop(fut)
                try:
                    fut.result()
                    ok += 1
                except Exception as exc:
                    err += 1
                    print(f"  ⚠ {u}: {exc}")
                if (ok + err) % 5 == 0 or (idx >= len(pendientes) and not inflight):
                    print(f"  Progreso: {ok} OK, {err} err ({time.monotonic() - t0:.0f}s)", flush=True)
                if idx < len(pendientes) and (not deadline or time.monotonic() < deadline):
                    nu = pendientes[idx]
                    inflight[ex.submit(descargar_unidad, nu, limiter)] = nu
                    idx += 1
                break

    total_ready = len(list(DAILY_DIR.glob("*.csv")))
    print(f"✔ Descarga finalizada en {time.monotonic() - t0:.1f}s | Nuevas: {ok} | Errores: {err} | Total listas: {total_ready}")


def descargar_semana_nueva(workers: int = 6, min_interval: float = 0.75) -> None:
    """Cambio de regla del 30 nov: solo la semana 2-8 nov (token nuevo en .env), solo para las unidades
    de la plantilla de cuotas. Se guarda aparte (gps_daily_nov/) para que el Entregable 1 no la use."""
    global FROM_STR, TO_STR, DAILY_DIR, EVENTS_DIR, API_KEY
    FROM_STR, TO_STR = "2026-11-02T00:00:00-05:00", "2026-11-08T23:59:59-05:00"
    DAILY_DIR, EVENTS_DIR = rutas.GPS_DIARIO_NOV, rutas.GPS_EVENTOS_NOV
    API_KEY = os.environ.get("MILLENNIUM_API_KEY_NOV", "")  # token nuevo del 30 nov
    if not API_KEY:
        raise RuntimeError("Falta MILLENNIUM_API_KEY_NOV (token nuevo) en .env")

    t = pd.read_csv(rutas.TABLA, encoding="utf-8-sig")
    clientes = set(pd.read_csv(rutas.PLANTILLA_CUOTA, encoding="utf-8-sig")["codigo_cliente"])
    objetivos = sorted(t.loc[t["codigo_cliente"].isin(clientes), "codigo_unidad"].dropna().unique())
    pendientes = [u for u in objetivos if not (DAILY_DIR / f"{u}.csv").exists()]
    print(f"📥 Semana 2-8 nov: {len(objetivos)} unidades · pendientes: {len(pendientes)}")

    limiter = RateLimiter(min_interval=min_interval)
    ok, err = 0, 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futuros = {ex.submit(descargar_unidad, u, limiter): u for u in pendientes}
        for fut in as_completed(futuros):
            try:
                fut.result()
                ok += 1
            except Exception as exc:
                err += 1
                print(f"  ⚠ {futuros[fut]}: {exc}")
            if (ok + err) % 20 == 0:
                print(f"  Progreso: {ok} OK, {err} err", flush=True)
    print(f"✔ Semana nueva lista | OK: {ok} | Errores: {err}")

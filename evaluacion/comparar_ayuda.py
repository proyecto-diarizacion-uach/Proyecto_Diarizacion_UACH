"""Compara dos evaluaciones del mismo conjunto: sin ayuda y con la cantidad de voces indicada.

Lee el resumen.json de cada carpeta y escribe comparacion.csv y comparacion.html.
"""

import argparse
import csv
import html
import json
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent


def cargar(carpeta):
    return json.loads((carpeta / "resumen.json").read_text(encoding="utf-8"))


def comparar(sin, con):
    por_audio = {x["audio"]: x for x in con["audios"]}
    filas = []
    for a in sin["audios"]:
        b = por_audio[a["audio"]]
        filas.append({
            "audio": a["audio"],
            "voces_reales": a["hablantes_manual"],
            "voces_sin_ayuda": a["hablantes_sistema"],
            "voces_con_ayuda": b["hablantes_sistema"],
            "der_sin_ayuda_pct": a["der_pct"],
            "der_con_ayuda_pct": b["der_pct"],
            "mejora_puntos": round(a["der_pct"] - b["der_pct"], 2),
            "confusion_sin_ayuda_seg": a["confusion_seg"],
            "confusion_con_ayuda_seg": b["confusion_seg"],
        })
    mejoras = np.array([f["mejora_puntos"] for f in filas])
    resumen = {
        "audios": len(filas),
        "der_global_sin_ayuda_pct": sin["der_global_pct"],
        "der_global_con_ayuda_pct": con["der_global_pct"],
        "aciertos_cantidad_sin_ayuda": sin["aciertos_numero"],
        "der_mediano_sin_ayuda_pct": float(np.median([f["der_sin_ayuda_pct"] for f in filas])),
        "der_mediano_con_ayuda_pct": float(np.median([f["der_con_ayuda_pct"] for f in filas])),
        "audios_que_mejoran": int(np.sum(mejoras > 0.5)),
        "audios_iguales": int(np.sum(np.abs(mejoras) <= 0.5)),
        "audios_que_empeoran": int(np.sum(mejoras < -0.5)),
        "mejora_media_puntos": round(float(mejoras.mean()), 2),
    }
    return filas, resumen


def escribir(filas, resumen, salida):
    salida.mkdir(parents=True, exist_ok=True)
    with (salida / "comparacion.csv").open("w", encoding="utf-8-sig", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(filas[0]), lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(filas)
    (salida / "comparacion.json").write_text(
        json.dumps({"resumen": resumen, "audios": filas}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    r = resumen
    partes = [
        '<!doctype html><html lang="es"><meta charset="utf-8"><title>Sin ayuda vs. con ayuda</title>',
        '<style>body{font:17px Arial;background:#F4F3E9;color:#17372F;max-width:1100px;margin:45px auto;padding:0 25px}'
        'h1{font-size:38px}table{border-collapse:collapse;width:100%}td,th{border-bottom:1px solid #B8C8B8;padding:7px;text-align:left}'
        '.kpi{display:flex;gap:18px;margin:25px 0}.kpi div{background:#fff;border-radius:10px;padding:16px 20px;flex:1}'
        '.kpi b{display:block;font-size:30px}.mejor{color:#4E7A2A}.peor{color:#B4473A}</style>',
        '<h1>¿Cuánto ayuda indicar la cantidad de voces?</h1>',
        f'<p>{r["audios"]} llamadas de CallHome Spanish. DER con collar de 0,25 s, sin puntuar habla superpuesta. Menor es mejor.</p>',
        '<div class="kpi">',
        f'<div>DER global sin ayuda<b>{r["der_global_sin_ayuda_pct"]:.1f} %</b></div>',
        f'<div>DER global con ayuda<b>{r["der_global_con_ayuda_pct"]:.1f} %</b></div>',
        f'<div>Cantidad de voces acertada sin ayuda<b>{r["aciertos_cantidad_sin_ayuda"]} / {r["audios"]}</b></div>',
        f'<div>Mejoran / iguales / empeoran<b>{r["audios_que_mejoran"]} / {r["audios_iguales"]} / {r["audios_que_empeoran"]}</b></div>',
        '</div>',
        '<table><tr><th>Audio</th><th>Voces reales</th><th>Voces sin ayuda</th><th>DER sin ayuda</th><th>DER con ayuda</th><th>Diferencia</th></tr>',
    ]
    for f in sorted(filas, key=lambda x: -x["mejora_puntos"]):
        clase = "mejor" if f["mejora_puntos"] > 0.5 else "peor" if f["mejora_puntos"] < -0.5 else ""
        partes.append(
            f'<tr><td>{html.escape(f["audio"])}</td><td>{f["voces_reales"]}</td><td>{f["voces_sin_ayuda"]}</td>'
            f'<td>{f["der_sin_ayuda_pct"]:.1f} %</td><td>{f["der_con_ayuda_pct"]:.1f} %</td>'
            f'<td class="{clase}">{-f["mejora_puntos"]:+.1f} pts</td></tr>')
    partes.append('</table></html>')
    (salida / "comparacion.html").write_text("".join(partes), encoding="utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sin-ayuda", type=Path, default=AQUI / "resultados_callhome")
    p.add_argument("--con-ayuda", type=Path, default=AQUI / "resultados_callhome_ayuda")
    p.add_argument("--salida", type=Path, default=AQUI / "resultados_callhome_comparacion")
    args = p.parse_args()
    filas, resumen = comparar(cargar(args.sin_ayuda), cargar(args.con_ayuda))
    escribir(filas, resumen, args.salida)
    print(json.dumps(resumen, ensure_ascii=False, indent=2))

"""Descarga llamadas de CallHome Spanish y las deja listas para evaluar.py.

Fuente: https://huggingface.co/datasets/kamilakesbi/callhome_spa (copia abierta de
talkbank/callhome, configuración "spa"; licencia CC BY-NC-SA 4.0, uso no comercial).
Son llamadas telefónicas de 10 minutos a 16 kHz con turnos anotados a mano.

CallHome contiene habla superpuesta y evaluar.py espera una voz por instante: los
tramos donde hablan dos o más personas se quitan de los turnos y se guardan en
"zonas_excluidas", que el evaluador no puntúa (como md-eval sin solape).

Algunas llamadas de esta copia traen un audio más corto que su anotación (p. ej.,
6,5 de 10 minutos). Se descartan y se usan las siguientes, para que la ayuda
(cantidad de voces) y la referencia correspondan al audio real.
"""

import argparse
import io
import json
import wave
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
REPO = "https://huggingface.co/datasets/kamilakesbi/callhome_spa/resolve/main/data/"
ARCHIVOS = [f"data-{i:05d}-of-00005.parquet" for i in range(5)]
PASO = 0.01


def descargar(nombre, carpeta):
    destino = carpeta / nombre
    if destino.is_file():
        return destino
    carpeta.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(".part")
    print(f"Descargando {nombre} (~490 MB)...", flush=True)
    with urllib.request.urlopen(REPO + nombre, timeout=120) as entrada, temporal.open("wb") as salida:
        while bloque := entrada.read(1 << 20):
            salida.write(bloque)
    temporal.replace(destino)
    return destino


def separar_solapes(inicios, fines, hablantes):
    """Devuelve turnos de una sola voz y las zonas donde hay más de una."""
    duracion = max(fines)
    n = int(round(duracion / PASO)) + 1
    conteo = [0] * n
    quien = [None] * n
    for a, b, h in zip(inicios, fines, hablantes):
        for i in range(int(round(a / PASO)), int(round(b / PASO))):
            conteo[i] += 1
            quien[i] = h
    turnos, zonas = [], []
    i = 0
    while i < n:
        j = i
        if conteo[i] == 1:
            while j < n and conteo[j] == 1 and quien[j] == quien[i]:
                j += 1
            turnos.append({"inicio": round(i * PASO, 2), "fin": round(j * PASO, 2),
                           "hablante": f"Hablante {quien[i]}"})
        elif conteo[i] > 1:
            while j < n and conteo[j] > 1:
                j += 1
            zonas.append({"inicio": round(i * PASO, 2), "fin": round(j * PASO, 2)})
        else:
            while j < n and conteo[j] == 0:
                j += 1
        i = j
    return turnos, zonas


def importar(cantidad, audios_dir, parquet_dir):
    import pyarrow.parquet as pq

    audios_dir.mkdir(parents=True, exist_ok=True)
    casos, descartadas = [], []
    posicion = 0
    for nombre in ARCHIVOS:
        if len(casos) >= cantidad:
            break
        archivo = pq.ParquetFile(descargar(nombre, parquet_dir))
        for lote in archivo.iter_batches(batch_size=4):
            for fila in lote.to_pylist():
                if len(casos) >= cantidad:
                    break
                posicion += 1
                numero = posicion
                datos_wav = fila["audio"]["bytes"]
                with wave.open(io.BytesIO(datos_wav)) as w:
                    duracion_audio = w.getnframes() / w.getframerate()
                wav = audios_dir / f"callhome_spa_{numero:03d}.wav"
                if max(fila["timestamps_end"]) > duracion_audio + 1.0:
                    descartadas.append({"posicion": numero, "audio_seg": round(duracion_audio, 1),
                                        "anotacion_seg": round(max(fila["timestamps_end"]), 1)})
                    wav.unlink(missing_ok=True)
                    print(f"Descartada la posición {numero}: audio de {duracion_audio:.0f} s y "
                          f"anotación hasta {max(fila['timestamps_end']):.0f} s", flush=True)
                    continue
                if not wav.is_file():
                    wav.write_bytes(datos_wav)
                turnos, zonas = separar_solapes(fila["timestamps_start"], fila["timestamps_end"],
                                                fila["speakers"])
                casos.append({
                    "id": f"CallHome {numero:03d}",
                    "categoria": "callhome_spa",
                    "archivo": wav.name,
                    "duracion_referencia_seg": round(max(fila["timestamps_end"]), 2),
                    "turnos": turnos,
                    "zonas_excluidas": zonas,
                })
                print(f"{wav.name}: {len({t['hablante'] for t in turnos})} hablantes, "
                      f"{sum(z['fin'] - z['inicio'] for z in zonas):.0f} s solapados", flush=True)
    return {
        "origen": "CallHome Spanish (TalkBank) vía Hugging Face kamilakesbi/callhome_spa; CC BY-NC-SA 4.0.",
        "precision_anotacion": "Turnos anotados a mano por TalkBank, en centésimas de segundo. "
                               "El habla superpuesta queda en zonas_excluidas y no se puntúa.",
        "audios": casos,
        "descartadas": descartadas,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cantidad", type=int, default=50, help="Número de llamadas (máximo 140).")
    p.add_argument("--audios-dir", type=Path, default=RAIZ / "data" / "callhome_spa")
    p.add_argument("--salida", type=Path, default=Path(__file__).with_name("anotaciones_callhome.json"))
    args = p.parse_args()
    datos = importar(args.cantidad, args.audios_dir, args.audios_dir / "_parquet")
    args.salida.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(datos['audios'])} llamadas -> {args.salida}")

"""Modelo público ERes2Net de 3D-Speaker, ejecutado localmente con sherpa-onnx.

Procedencia y uso: README.md. Solo se descarga el modelo; nunca se envía audio.
"""
import hashlib
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request

import numpy as np

MODELO = "3dspeaker_speech_eres2net_sv_en_voxceleb_16k.onnx"
URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/" + MODELO
SHA256 = "c4947caf150b8502fdd75bbe4089b971ab1ec42e90ee3ba547faca2cde44d9ee"
CARPETA = Path(__file__).resolve().parents[1] / "modelos"
# Segmentación pyannote 3.0 (MIT, CNRS) convertida por sherpa-onnx: detecta
# cambios de hablante antes de agrupar. Se descarga solo si se usa.
SEGMENTACION = "pyannote_segmentation_3_0.onnx"
URL_SEGMENTACION = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-segmentation-models/"
                    "sherpa-onnx-pyannote-segmentation-3-0.tar.bz2")
SHA256_SEGMENTACION = "220ad67ca923bef2fa91f2390c786097bf305bceb5e261d4af67b38e938e1079"


def _verificar(ruta, esperado=None):
    with open(ruta, "rb") as archivo:
        return hashlib.file_digest(archivo, "sha256").hexdigest() == (esperado or SHA256)


def obtener_segmentacion():
    """Modelo de segmentación (6,9 MB comprimido); se extrae solo model.onnx."""
    ruta = CARPETA / SEGMENTACION
    if ruta.is_file():
        if not _verificar(ruta, SHA256_SEGMENTACION):
            raise ValueError(f"Modelo dañado: elimina {ruta} para descargarlo nuevamente.")
        return ruta
    CARPETA.mkdir(parents=True, exist_ok=True)
    print("Descargando modelo de segmentación (7 MB, solo la primera vez)...", file=sys.stderr)
    try:
        with tempfile.TemporaryDirectory(dir=CARPETA) as carpeta:
            comprimido = Path(carpeta) / "segmentacion.tar.bz2"
            with urllib.request.urlopen(URL_SEGMENTACION, timeout=60) as entrada, open(comprimido, "wb") as salida:
                while bloque := entrada.read(1024 * 1024):
                    salida.write(bloque)
            with tarfile.open(comprimido, "r:bz2") as tar:
                miembro = next((m for m in tar.getmembers()
                                if m.isfile() and m.name.endswith("/model.onnx")), None)
                if miembro is None:
                    raise ValueError("El archivo descargado no contiene el modelo de segmentación.")
                temporal = Path(carpeta) / "model.onnx"
                with tar.extractfile(miembro) as origen, open(temporal, "wb") as destino:
                    destino.write(origen.read())
            if not _verificar(temporal, SHA256_SEGMENTACION):
                raise ValueError("La descarga del modelo de segmentación no coincide con la versión esperada.")
            os.replace(temporal, ruta)
    except (OSError, urllib.error.URLError, tarfile.TarError) as exc:
        raise ValueError("No se pudo descargar el modelo de segmentación. Conéctate a Internet para la primera ejecución.") from exc
    return ruta


def obtener_modelo():
    ruta = CARPETA / MODELO
    if ruta.is_file():
        if not _verificar(ruta):
            raise ValueError(f"Modelo dañado: elimina {ruta} para descargarlo nuevamente.")
        return ruta
    CARPETA.mkdir(parents=True, exist_ok=True)
    print("Descargando modelo de voz gratuito (25 MB, solo la primera vez)...", file=sys.stderr)
    temporal = None
    try:
        with tempfile.NamedTemporaryFile(dir=CARPETA, suffix=".part", delete=False) as salida:
            temporal = Path(salida.name)
            with urllib.request.urlopen(URL, timeout=60) as entrada:
                while bloque := entrada.read(1024 * 1024):
                    salida.write(bloque)
        if not _verificar(temporal):
            raise ValueError("La descarga del modelo está incompleta o no coincide con la versión esperada.")
        os.replace(temporal, ruta)
    except (OSError, urllib.error.URLError) as exc:
        raise ValueError("No se pudo descargar el modelo de voz. Conéctate a Internet para la primera ejecución; no necesitas cuenta ni token.") from exc
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)
    return ruta


class EncoderERes2Net:
    def __init__(self):
        try:
            import sherpa_onnx
        except ImportError as exc:
            raise ValueError("Falta sherpa-onnx. Ejecuta: python3 -m pip install -r requerimientos.txt") from exc
        self.extractor = sherpa_onnx.SpeakerEmbeddingExtractor(
            sherpa_onnx.SpeakerEmbeddingExtractorConfig(
                model=str(obtener_modelo()), num_threads=2))

    def embed_utterance(self, wav):
        flujo = self.extractor.create_stream()
        flujo.accept_waveform(16000, np.asarray(wav, dtype=np.float32))
        flujo.input_finished()
        if not self.extractor.is_ready(flujo):
            raise ValueError("El fragmento es demasiado breve para obtener una huella vocal.")
        return np.asarray(self.extractor.compute(flujo))

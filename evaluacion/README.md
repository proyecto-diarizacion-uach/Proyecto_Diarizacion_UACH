# Evaluación por turnos

La referencia contiene 94 turnos anotados manualmente en ocho audios cortos
de `Tiempo_audios.xlsx`. Se transcribió a `anotaciones.json` sin volver a
escuchar los archivos. Los límites de la planilla están redondeados a segundos
enteros. La correspondencia de Audio 1 a Audio 8 con los archivos originales
figura en `anotaciones.json`.

## Ejecutar

Desde la carpeta `Proyecto_Diarizacion`, con el entorno `.venv` instalado:

```bash
.venv/bin/python evaluacion/evaluar.py --audios-dir "data/Audios de prueba"
```

El programa ejecuta la diarización actual y crea:

- `resultados/tabla.csv`: conteo de hablantes, diferencia de segundos y DER.
- `resultados/resumen.json`: los mismos valores y el DER global.
- `resultados/lineas_tiempo.html`: comparación visual de los ocho audios.
- `resultados/lineas_tiempo.json`: versión compacta para la presentación.
- `resultados/predicciones/`: salidas completas del sistema.

Para recalcular solo las métricas con las predicciones guardadas, añade
`--reusar`. Si cambias el sistema, ejecuta sin esa opción.

Para regenerar `anotaciones.json` a partir de la planilla original:

```bash
.venv/bin/python evaluacion/importar_anotaciones.py --planilla Tiempo_audios.xlsx --audios-dir "data/Audios de prueba"
```

## Qué mide

El programa compara a intervalos de 10 ms y empareja las etiquetas de hablante
por máximo solapamiento. Calcula DER como
`(voz omitida + falsa alarma + confusión de hablante) / voz manual`.
No aplica collar de tolerancia. Los tramos manuales se recortan a la duración
real del archivo. Esto afecta ligeramente al Audio 5, cuya anotación llega
hasta 62 s y cuyo archivo dura 61,58 s.

El DER depende de la precisión de la referencia. Dado que los límites manuales
están redondeados a segundos, conviene revisarlos con escucha y marcas más
finas antes de usar estas cifras como comparación definitiva.

## Evaluación con CallHome Spanish (50 llamadas)

CallHome Spanish (TalkBank) son llamadas telefónicas de 10 minutos con turnos
anotados a mano. Se usa la copia abierta de Hugging Face
`kamilakesbi/callhome_spa` (licencia CC BY-NC-SA 4.0: solo uso no comercial).
Hay 140 llamadas disponibles.

```bash
.venv/bin/pip install "pyarrow>=15"
.venv/bin/python evaluacion/importar_callhome.py --cantidad 50
.venv/bin/python evaluacion/evaluar.py --anotaciones evaluacion/anotaciones_callhome.json --audios-dir data/callhome_spa --salida evaluacion/resultados_callhome --collar 0.25
```

La importación descarga unos 1 GB por cada 28 llamadas y deja los WAV en
`data/callhome_spa/`, que está fuera de git. La segmentación (activa por
defecto) agrega el paso de pyannote y una segunda extracción de huellas, por lo
que cada llamada tarda varias veces más que sin ella; `--no-segmentacion`
reproduce la versión anterior.

### Resultados (sin ayuda, collar 0,25 s)

| Versión | DER | Conteo correcto | DER mediano | Confusión |
|---|---|---|---|---|
| Jerárquico (Hito 2) | 33,39 % | 21/50 | 41,2 % | 27,19 % |
| Espectral | 21,33 % | 33/50 | 14,8 % | 15,13 % |
| Espectral + regla de conteo + segmentación (actual) | **15,95 %** | **37/50** | **11,2 %** | **9,75 %** |

La voz omitida (3,13 %) y la falsa alarma (3,07 %) son iguales en las tres
versiones porque dependen del detector de voz. La regla de conteo se ajustó con
las primeras 20 llamadas; en las otras 30 el DER pasó de 21,68 % a 15,96 %, igual
que en el total, así que no depende de las llamadas usadas para ajustarla.
En las 8 grabaciones propias el DER pasó de 43,56 % a 42,96 %.

Diferencias con la evaluación anterior:

- El habla superpuesta queda en `zonas_excluidas` y no se puntúa. El sistema
  no separa voces simultáneas, y esta es la convención de md-eval sin solape.
- `--collar 0.25` deja sin puntuar 0,25 s a cada lado de cada límite manual,
  que es lo habitual en las publicaciones. Sin `--collar`, el DER es más estricto
  y no se puede comparar directamente con las cifras publicadas.

### Sin ayuda vs. con ayuda (cantidad de voces indicada)

`--con-ayuda` le indica al sistema cuántas voces tiene cada audio, como cuando
se elige el número en la página. Para comparar ambas tandas:

```bash
.venv/bin/python evaluacion/evaluar.py --anotaciones evaluacion/anotaciones_callhome.json --audios-dir data/callhome_spa --salida evaluacion/resultados_callhome_ayuda --collar 0.25 --con-ayuda
.venv/bin/python evaluacion/comparar_ayuda.py
```

El resultado queda en `evaluacion/resultados_callhome_comparacion/`
(`comparacion.html`, `.csv` y `.json`).

Informe PDF: `.venv/bin/python evaluacion/informe_ayuda.py . evaluacion/Informe_CallHome_sin_vs_con_ayuda.pdf` (requiere `reportlab` y `matplotlib`).

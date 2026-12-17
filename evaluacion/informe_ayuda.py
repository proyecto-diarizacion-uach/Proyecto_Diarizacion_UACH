"""Genera el informe PDF sin ayuda / con ayuda. Uso: python evaluacion/informe_ayuda.py <raíz del proyecto> <salida.pdf>. Requiere reportlab y matplotlib."""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

RAIZ = Path(sys.argv[1])
SALIDA = Path(sys.argv[2])
TMP = Path(__import__("tempfile").mkdtemp())
EV = RAIZ / "evaluacion"
sys.path.insert(0, str(EV))
from evaluar import etiquetas_por_marco, mascara_ignorada, medir  # noqa: E402

SIN, CON = "#C0731C", "#2A63B8"      # validado: CVD ΔE 25.6, contraste >= 3:1
TINTA, TINTA2, REJILLA = "#1E2A26", "#55625C", "#E3E6E1"
COLLAR = 0.25

# ---------------------------------------------------------------- datos
_anot = json.loads((EV / "anotaciones_callhome.json").read_text(encoding="utf-8"))
casos, descartadas = _anot["audios"], _anot.get("descartadas", [])
filas = []
tot = {k: Counter() for k in ("sin", "con")}
for c in casos:
    nombre = c["id"].lower().replace(" ", "_") + ".json"
    fila = {"id": c["id"], "numero": int(c["id"].split()[-1])}
    voz_por_h = Counter()
    for t in c["turnos"]:
        voz_por_h[t["hablante"]] += t["fin"] - t["inicio"]
    total_voz = sum(voz_por_h.values())
    fila["voces"] = len(voz_por_h)
    fila["min_share"] = 100 * min(voz_por_h.values()) / total_voz
    fila["solape_seg"] = sum(z["fin"] - z["inicio"] for z in c.get("zonas_excluidas", []))
    fila["voz_seg"] = total_voz
    for k, carpeta in (("sin", "resultados_callhome"), ("con", "resultados_callhome_ayuda")):
        r = json.loads((EV / carpeta / "predicciones" / nombre).read_text(encoding="utf-8"))
        d = r["duracion_total_archivo_seg"]
        ref, _ = etiquetas_por_marco(c["turnos"], d)
        sis, _ = etiquetas_por_marco(r["segmentos"], d)
        m, _, _ = medir(ref, sis, mascara_ignorada(c, len(ref), COLLAR))
        fila[k] = m
        for campo in ("omision_seg", "falsa_alarma_seg", "confusion_seg", "voz_manual_seg"):
            tot[k][campo] += m[campo]
    filas.append(fila)

N = len(filas)


def der(k, sub=None):
    t = Counter()
    for f in (sub if sub is not None else filas):
        for campo in ("omision_seg", "falsa_alarma_seg", "confusion_seg", "voz_manual_seg"):
            t[campo] += f[k][campo]
    return 100 * (t["omision_seg"] + t["falsa_alarma_seg"] + t["confusion_seg"]) / t["voz_manual_seg"]


def parte(k, campo):
    return 100 * tot[k][campo] / tot[k]["voz_manual_seg"]


der_sin, der_con = der("sin"), der("con")
med_sin = float(np.median([f["sin"]["der_pct"] for f in filas]))
med_con = float(np.median([f["con"]["der_pct"] for f in filas]))
acierto_sin = sum(f["sin"]["acierto_numero"] for f in filas)
acierto_con = sum(f["con"]["acierto_numero"] for f in filas)
dif = np.array([f["sin"]["der_pct"] - f["con"]["der_pct"] for f in filas])
mejoran, empeoran = int((dif > 0.5).sum()), int((dif < -0.5).sum())
iguales = N - mejoran - empeoran
solape_total = sum(f["solape_seg"] for f in filas)
voz_total = sum(f["voz_seg"] for f in filas)
acierta = [f for f in filas if f["sin"]["acierto_numero"]]
falla = [f for f in filas if not f["sin"]["acierto_numero"]]
sub_estima = sum(f["sin"]["hablantes_sistema"] < f["voces"] for f in filas)
sobre_estima = sum(f["sin"]["hablantes_sistema"] > f["voces"] for f in filas)
peores = sorted(filas, key=lambda f: f["sin"]["der_pct"] - f["con"]["der_pct"])[:empeoran]
mejores = sorted(filas, key=lambda f: f["con"]["der_pct"] - f["sin"]["der_pct"])[:5]
por_voces = sorted(Counter(f["voces"] for f in filas).items())

# --------------------------------------------------------------- gráficos
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": TINTA2,
                     "axes.labelcolor": TINTA, "xtick.color": TINTA2, "ytick.color": TINTA2,
                     "axes.spines.top": False, "axes.spines.right": False})


def guardar(fig, nombre):
    ruta = TMP / nombre
    fig.savefig(ruta, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return ruta


# 1. DER por llamada: sin vs con (dispersión con diagonal)
fig, ax = plt.subplots(figsize=(5.2, 4.4))
lim = max(max(f["sin"]["der_pct"] for f in filas), max(f["con"]["der_pct"] for f in filas)) * 1.05
ax.plot([0, lim], [0, lim], color=TINTA2, lw=1, ls="--", zorder=1)
for f in filas:
    color = CON if f["con"]["der_pct"] < f["sin"]["der_pct"] - 0.5 else SIN if f["con"]["der_pct"] > f["sin"]["der_pct"] + 0.5 else TINTA2
    ax.scatter(f["sin"]["der_pct"], f["con"]["der_pct"], s=34, color=color, edgecolor="white", lw=1.2, zorder=2)
ax.text(lim * 0.97, lim * 0.06, "Bajo la diagonal:\nla ayuda reduce el error", ha="right", va="bottom", color=TINTA, fontsize=8)
ax.text(lim * 0.04, lim * 0.95, "Sobre la diagonal:\nla ayuda empeora", ha="left", va="top", color=TINTA, fontsize=8)
ax.set_xlim(0, lim); ax.set_ylim(0, lim)
ax.set_xlabel("DER sin ayuda (%)"); ax.set_ylabel("DER con ayuda (%)")
ax.grid(color=REJILLA, lw=0.6); ax.set_axisbelow(True)
g_disp = guardar(fig, "dispersion.png")

# 2. Composición del error (barras apiladas horizontales)
fig, ax = plt.subplots(figsize=(6.4, 1.9))
comp = [("Voz omitida", "omision_seg"), ("Falsa alarma", "falsa_alarma_seg"), ("Confusión de hablante", "confusion_seg")]
tonos = {"sin": ["#E8C49A", "#D69B5C", SIN], "con": ["#AEC3E6", "#6E93D2", CON]}
for y, k, etiqueta in ((1, "sin", "Sin ayuda"), (0, "con", "Con ayuda")):
    x = 0
    for (nombre, campo), tono in zip(comp, tonos[k]):
        v = parte(k, campo)
        ax.barh(y, v, left=x, height=0.55, color=tono, edgecolor="white", lw=2)
        if v > 2.5:
            ax.text(x + v / 2, y, f"{v:.1f}", ha="center", va="center", fontsize=8,
                    color="white" if tono in (SIN, CON) else TINTA)
        x += v
    ax.text(x + 0.6, y, f"{x:.1f} %", va="center", fontsize=9, color=TINTA, fontweight="bold")
ax.set_yticks([1, 0], ["Sin ayuda", "Con ayuda"])
ax.set_xlabel("Puntos de DER (%)"); ax.set_xlim(0, max(der_sin, der_con) * 1.15)
ax.spines["left"].set_visible(False); ax.tick_params(axis="y", length=0)
g_comp = guardar(fig, "composicion.png")

# 3. DER por número real de voces
fig, ax = plt.subplots(figsize=(5.6, 3.0))
grupos = [v for v, _ in por_voces]
xs = np.arange(len(grupos))
w = 0.36
for desplaz, k, color, nombre in ((-w / 2 - 0.01, "sin", SIN, "Sin ayuda"), (w / 2 + 0.01, "con", CON, "Con ayuda")):
    vals = [der(k, [f for f in filas if f["voces"] == v]) for v in grupos]
    barras = ax.bar(xs + desplaz, vals, width=w, color=color, label=nombre, edgecolor="white", lw=1)
    for b, v in zip(barras, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.8, f"{v:.0f}", ha="center", fontsize=8, color=TINTA)
ax.set_xticks(xs, [f"{v} voces\n(n={n})" for v, n in por_voces])
ax.set_ylabel("DER global (%)")
ax.grid(axis="y", color=REJILLA, lw=0.6); ax.set_axisbelow(True)
ax.legend(frameon=False, loc="upper left")
g_voces = guardar(fig, "por_voces.png")

# --------------------------------------------------------------- matriz real vs. estimada
reales = sorted({f["voces"] for f in filas})
estimadas = sorted({f["sin"]["hablantes_sistema"] for f in filas})
matriz = [["Voces reales \\ estimadas"] + [str(e) for e in estimadas]]
for r in reales:
    matriz.append([str(r)] + [str(sum(1 for f in filas if f["voces"] == r and f["sin"]["hablantes_sistema"] == e) or "")
                              for e in estimadas])

# --------------------------------------------------------------- PDF
est = getSampleStyleSheet()
base = ParagraphStyle("base", parent=est["Normal"], fontName="Helvetica", fontSize=10, leading=14.5,
                      textColor=colors.HexColor(TINTA), alignment=TA_LEFT, spaceAfter=6)
pequeno = ParagraphStyle("peq", parent=base, fontSize=8.5, leading=11.5, textColor=colors.HexColor(TINTA2))
h1 = ParagraphStyle("h1", parent=base, fontName="Helvetica-Bold", fontSize=20, leading=24, spaceAfter=4)
h2 = ParagraphStyle("h2", parent=base, fontName="Helvetica-Bold", fontSize=13.5, leading=17, spaceBefore=12, spaceAfter=6)
cita = ParagraphStyle("cita", parent=pequeno, leftIndent=10)


def P(t, s=base):
    return Paragraph(t, s)


def tabla(datos, anchos, cabecera=True, alinear_derecha_desde=1):
    t = Table(datos, colWidths=anchos, repeatRows=1 if cabecera else 0)
    estilo = [
        ("FONT", (0, 0), (-1, -1), "Helvetica", 8.8),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor(TINTA)),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DAD3")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("ALIGN", (alinear_derecha_desde, 0), (-1, -1), "RIGHT"),
    ]
    if cabecera:
        estilo += [("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.8),
                   ("LINEBELOW", (0, 0), (-1, 0), 0.9, colors.HexColor(TINTA))]
    t.setStyle(TableStyle(estilo))
    return t


def kpi(titulo, valor, nota=""):
    return [P(f'<font size="8.5" color="{TINTA2}">{titulo}</font>', base),
            P(f'<font size="19"><b>{valor}</b></font>', base),
            P(f'<font size="8" color="{TINTA2}">{nota}</font>', base)]


def pie(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor(TINTA2))
    canvas.drawString(2 * cm, 1.2 * cm, "Proyecto Diarización UACH · Evaluación en CallHome Spanish · 17 de diciembre de 2026")
    canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"{doc.page}")
    canvas.restoreState()


f1 = lambda x: f"{x:.1f}".replace(".", ",")
doc = SimpleDocTemplate(str(SALIDA), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                        topMargin=1.8 * cm, bottomMargin=1.9 * cm,
                        title="Evaluación del diarizador: sin ayuda vs. con ayuda",
                        author="Proyecto Diarización UACH")
H = []
H.append(P("Evaluación del diarizador en 50 llamadas reales", h1))
H.append(P(f'<font color="{TINTA2}">¿Cuánto mejora el resultado si se le indica al sistema cuántas voces hay? '
           f'CallHome Spanish · 17 de diciembre de 2026</font>', base))
H.append(Spacer(1, 8))

reduccion = 100 * (der_sin - der_con) / der_sin
ayuda_mejora = der_con < der_sin
con_signo = lambda x: ("+" if x > 0 else "") + f1(x)
grupos_voces = {v: (der("sin", [f for f in filas if f["voces"] == v]), der("con", [f for f in filas if f["voces"] == v]))
                for v, _ in por_voces}
cuadro = Table([[kpi("DER global sin ayuda", f"{f1(der_sin)} %", f"mediana {f1(med_sin)} %"),
                 kpi("DER global con ayuda", f"{f1(der_con)} %", f"mediana {f1(med_con)} %"),
                 kpi("Cambio al indicar la cantidad", f"{con_signo(-reduccion)} %", f"{con_signo(der_con - der_sin)} puntos"),
                 kpi("Voces acertadas sin ayuda", f"{acierto_sin} / {N}", "cantidad exacta")]],
               colWidths=[4.25 * cm] * 4)
cuadro.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F2F4F1")),
                            ("LINEAFTER", (0, 0), (-2, -1), 4, colors.white),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("TOPPADDING", (0, 0), (-1, -1), 8), ("LEFTPADDING", (0, 0), (-1, -1), 9)]))
H.append(cuadro)
H.append(Spacer(1, 6))

H.append(P("Resumen", h2))
H.append(P(
    f"Se evaluó el diarizador del proyecto (huellas vocales ERes2Net, agrupamiento espectral con regla de conteo y "
    f"segmentación pyannote 3.0) en {N} llamadas "
    f"telefónicas de 10 minutos del corpus CallHome Spanish, comparando su salida con turnos anotados a mano. "
    f"Cada llamada se procesó dos veces: <b>sin ayuda</b>, dejando que el sistema estime cuántas personas hablan, y "
    f"<b>con ayuda</b>, indicándole la cantidad real de voces, igual que al elegir el número en la página."))
H.append(P(
    (f"Indicar la cantidad de voces baja el DER global de <b>{f1(der_sin)} %</b> a <b>{f1(der_con)} %</b>, "
     f"una reducción relativa del {f1(reduccion)} %. " if ayuda_mejora else
     f"Indicar la cantidad de voces <b>no mejora el promedio</b>: el DER global pasa de <b>{f1(der_sin)} %</b> a "
     f"<b>{f1(der_con)} %</b> ({f1(-reduccion)} % más), aunque la mediana por llamada baja de {f1(med_sin)} % a "
     f"{f1(med_con)} %. ") +
    f"La diferencia está casi toda en la <b>confusión de hablante</b> "
    f"(de {f1(parte('sin', 'confusion_seg'))} a {f1(parte('con', 'confusion_seg'))} puntos): la detección de voz "
    f"no cambia, lo que cambia es a quién se le atribuye cada tramo. "
    f"Con ayuda mejoran {mejoran} llamadas, {iguales} {'queda igual' if iguales == 1 else 'quedan iguales'} y {empeoran} empeoran."))
H.append(P(
    f"El principal punto débil del modo automático es <b>estimar la cantidad de voces</b>: acierta en {acierto_sin} de {N} "
    f"llamadas; en {sub_estima} se queda corto y en {sobre_estima} se pasa. Cuando acierta, su DER es "
    f"{f1(der('sin', acierta))} %; cuando falla, sube a {f1(der('sin', falla))} %."))

H.append(P(
    "Con el mismo método de medición, el modo automático tenía un DER de 33,4 % con el agrupamiento jerárquico del "
    f"Hito 2 y de 21,3 % con el agrupamiento espectral sin regla de conteo ni segmentación; la versión evaluada aquí "
    f"lo deja en {f1(der_sin)} %."))

H.append(P("Datos y método", h2))
H.append(P(
    f"<b>Corpus.</b> CallHome Spanish (LDC, distribuido por TalkBank): llamadas reales entre familiares y amigos, "
    f"grabadas por teléfono y anotadas a mano con precisión de centésimas de segundo. Se usaron {N} de las "
    f"140 llamadas de la copia abierta en Hugging Face (<i>kamilakesbi/callhome_spa</i>, idéntica a la configuración "
    f"«spa» de <i>talkbank/callhome</i>), a 16 kHz. Licencia CC BY-NC-SA 4.0 (uso no comercial). "
    f"Las llamadas tienen entre {min(f['voces'] for f in filas)} y {max(f['voces'] for f in filas)} voces anotadas: "
    + ", ".join(f"{n} con {v}" for v, n in por_voces) + ". "
    + (f"Se descartaron {len(descartadas)} llamadas ({', '.join(str(d['posicion']) for d in descartadas)}) porque su audio "
       f"dura unos 6,5 minutos y su anotación llega a los 10; en su lugar se usaron las siguientes del corpus." if descartadas else "")))
H.append(P(
    f"<b>Métrica.</b> Tasa de error de diarización (DER) = (voz omitida + falsa alarma + confusión de hablante) / "
    f"voz de referencia, en marcos de 10 ms y con emparejamiento óptimo de etiquetas. Se usa un collar de "
    f"{str(COLLAR).replace('.', ',')} s alrededor de cada límite manual, como en las publicaciones. El sistema no separa voces "
    f"simultáneas, así que los tramos donde hablan dos o más personas "
    f"({f1(solape_total / 60)} min, el {f1(100 * solape_total / (voz_total + solape_total))} % de la voz) se excluyen de la "
    f"puntuación, como en la convención de md-eval sin solape. Un DER más bajo es mejor."))
H.append(P(
    "<b>Ayuda.</b> En el modo con ayuda, el sistema recibe como cantidad de voces el número de hablantes distintos "
    "de la anotación manual. Es el parámetro <i>num_speakers</i> que usa la página web."))

H.append(PageBreak())
H.append(P("Resultados globales", h2))
H.append(tabla([
    ["Medida", "Sin ayuda", "Con ayuda", "Diferencia"],
    ["DER global", f"{f1(der_sin)} %", f"{f1(der_con)} %", f"{f1(der_con - der_sin)} pts"],
    ["DER mediano por llamada", f"{f1(med_sin)} %", f"{f1(med_con)} %", f"{f1(med_con - med_sin)} pts"],
    ["Voz omitida", f"{f1(parte('sin', 'omision_seg'))} %", f"{f1(parte('con', 'omision_seg'))} %",
     f"{f1(parte('con', 'omision_seg') - parte('sin', 'omision_seg'))} pts"],
    ["Falsa alarma", f"{f1(parte('sin', 'falsa_alarma_seg'))} %", f"{f1(parte('con', 'falsa_alarma_seg'))} %",
     f"{f1(parte('con', 'falsa_alarma_seg') - parte('sin', 'falsa_alarma_seg'))} pts"],
    ["Confusión de hablante", f"{f1(parte('sin', 'confusion_seg'))} %", f"{f1(parte('con', 'confusion_seg'))} %",
     f"{f1(parte('con', 'confusion_seg') - parte('sin', 'confusion_seg'))} pts"],
    ["Cantidad de voces exacta", f"{acierto_sin} / {N}", f"{acierto_con} / {N}", ""],
], [6.4 * cm, 3.4 * cm, 3.4 * cm, 3.8 * cm]))
H.append(Spacer(1, 8))
H.append(KeepTogether([P("<b>Composición del error.</b> Puntos de DER por tipo de error.", base),
                       Image(str(g_comp), width=16 * cm, height=16 * cm * 1.9 / 6.4 * 0.93)]))
H.append(P(
    f"La voz omitida y la falsa alarma dependen del detector de voz y son prácticamente iguales en ambos modos. "
    f"Toda la diferencia está en la confusión de hablante.", pequeno))

H.append(P("Llamada por llamada", h2))
H.append(KeepTogether([
    Image(str(g_disp), width=11 * cm, height=11 * cm * 4.4 / 5.2),
    P(f'Cada punto es una llamada. <font color="{CON}"><b>Azul</b></font>: mejora con ayuda ({mejoran}). '
      f'<font color="{SIN}"><b>Naranja</b></font>: empeora ({empeoran}). Gris: diferencia menor a 0,5 puntos ({iguales}).',
      pequeno)]))

H.append(PageBreak())
H.append(P("Según la cantidad real de voces", h2))
H.append(Image(str(g_voces), width=13 * cm, height=13 * cm * 3.0 / 5.6))
_baja = [v for v, (s, c) in grupos_voces.items() if c < s - 0.5]
_sube = [v for v, (s, c) in grupos_voces.items() if c > s + 0.5]
_nombres = lambda vs: ", ".join(f"{v} voces" for v in vs)
H.append(P(
    (f"La ayuda reduce el error en las llamadas de {_nombres(_baja)}" if _baja else "La ayuda no reduce el error en ningún grupo")
    + (f" y lo aumenta en las de {_nombres(_sube)}. " if _sube else ". ")
    + "Los grupos con más voces tienen muy pocas llamadas, así que esas cifras son orientativas.",
    pequeno))

H.append(P("¿Cuántas voces estima el sistema sin ayuda?", h2))
H.append(tabla(matriz, [4.6 * cm] + [1.6 * cm] * len(estimadas)))
H.append(P(
    f"Las filas son la cantidad real y las columnas la que estimó el sistema. La diagonal son los aciertos "
    f"({acierto_sin} de {N}). A la izquierda de la diagonal, subestima ({sub_estima} llamadas); a la derecha, "
    f"sobreestima ({sobre_estima}).", pequeno))

H.append(P("Cuándo la ayuda empeora", h2))
filas_peor = [["Llamada", "Voces", "Voz del hablante\nmenos activo", "DER sin", "DER con"]]
for f in peores:
    filas_peor.append([f["id"], str(f["voces"]), f"{f1(f['min_share'])} %",
                       f"{f1(f['sin']['der_pct'])} %", f"{f1(f['con']['der_pct'])} %"])
H.append(tabla(filas_peor, [3.6 * cm, 2 * cm, 4 * cm, 2.8 * cm, 2.8 * cm]))
min_peor = np.median([f["min_share"] for f in peores]) if peores else 0
min_resto = np.median([f["min_share"] for f in filas if f not in peores])
H.append(P(
    f"En las llamadas que empeoran, el hablante menos activo aporta una mediana de {f1(min_peor)} % de la voz, frente a "
    f"{f1(min_resto)} % en el resto. Cuando una voz casi no habla, el sistema no tiene suficiente audio de ella; "
    f"al obligarlo a encontrar N grupos, termina partiendo a un hablante principal en dos y "
    f"aumenta la confusión. Esto es una interpretación de los datos, no algo comprobado tramo por tramo."))

H.append(P("Limitaciones", h2))
for texto in [
    "Las llamadas son telefónicas (banda estrecha, re-muestreadas a 16 kHz). En audio de micrófono, como el de la página, el resultado puede ser distinto.",
    f"El habla superpuesta ({f1(100 * solape_total / (voz_total + solape_total))} % de la voz) no se puntúa. Con ella incluida, el DER de ambos modos subiría, porque el sistema asigna una sola voz por instante.",
    "La ayuda usa el número de hablantes de la anotación, incluidos los que hablan muy poco. Un usuario real indicaría quizás solo las voces principales.",
    f"Son {N} llamadas, en su mayoría de 2 voces. Las cifras para 4 o más voces se basan en pocos casos.",
]:
    H.append(P("• " + texto, base))

H.append(P("Conclusión", h2))
H.append(P(
    (f"Indicar la cantidad de voces reduce el error global en {f1(reduccion)} % y mejora {mejoran} de {N} llamadas. "
     if ayuda_mejora else
     f"Con la versión actual, indicar la cantidad de voces ya no mejora el promedio ({f1(der_sin)} % frente a "
     f"{f1(der_con)} %): mejora {mejoran} llamadas y empeora {empeoran}. Solo conviene cuando el sistema cuenta de menos; "
     f"si alguien habla muy poco, obligar al sistema a buscarlo parte la voz principal. ")
    + f"El modo automático acierta la cantidad en {acierto_sin} de {N} llamadas; mejorar ese conteo sigue siendo la "
    f"prioridad. Por eso la página deja Automático por defecto y ofrece la cantidad como opción."))

H.append(PageBreak())
H.append(P("Anexo: resultados por llamada", h2))
anexo = [["Llamada", "Voces", "Estimadas\nsin ayuda", "DER sin ayuda", "DER con ayuda", "Diferencia"]]
for f in filas:
    anexo.append([f["id"], str(f["voces"]), str(f["sin"]["hablantes_sistema"]),
                  f"{f1(f['sin']['der_pct'])} %", f"{f1(f['con']['der_pct'])} %",
                  f"{f1(f['con']['der_pct'] - f['sin']['der_pct'])}"])
t = tabla(anexo, [3.4 * cm, 1.7 * cm, 2.4 * cm, 3.1 * cm, 3.1 * cm, 2.6 * cm])
H.append(t)
H.append(Spacer(1, 10))
H.append(P("Fuente de los datos", h2))
H.append(P("MacWhinney, B. (2007). The TalkBank Project. En J. C. Beal, K. P. Corrigan y H. L. Moisl (Eds.), "
           "<i>Creating and Digitizing Language Corpora</i>. Palgrave-Macmillan. Corpus CallHome Spanish, "
           "TalkBank (talkbank.org). Copia usada: huggingface.co/datasets/kamilakesbi/callhome_spa, licencia CC BY-NC-SA 4.0.", cita))
H.append(P("Reproducir: ver evaluacion/README.md (importar_callhome.py, evaluar.py --collar 0.25 [--con-ayuda], comparar_ayuda.py).", cita))

doc.build(H, onFirstPage=pie, onLaterPages=pie)
print(SALIDA)
print(json.dumps({"der_sin": der_sin, "der_con": der_con, "med_sin": med_sin, "med_con": med_con,
                  "acierto_sin": acierto_sin, "mejoran": mejoran, "iguales": iguales, "empeoran": empeoran,
                  "sub": sub_estima, "sobre": sobre_estima, "conf_sin": parte("sin", "confusion_seg"),
                  "conf_con": parte("con", "confusion_seg"), "min_peor": float(min_peor), "min_resto": float(min_resto),
                  "der_acierta": der("sin", acierta), "der_falla": der("sin", falla)}, indent=1))

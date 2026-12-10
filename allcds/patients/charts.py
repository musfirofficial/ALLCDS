from io import BytesIO
from threading import Lock

import pandas as pd
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from .models import Case

COLORS = {"ALL": "#8553be", "HEM": "#198779"}
render_lock = Lock()


def draw_scores(frame):
    figure = Figure(figsize=(7, 3.1), layout="constrained")
    axes = figure.subplots()
    positions = range(len(frame))
    axes.vlines(positions, 0, frame.score, colors=frame.label.map(COLORS), alpha=.3)
    dots = axes.scatter(positions, frame.score, c=frame.label.map(COLORS), s=48, zorder=3)
    dots.set_urls([f"#cell{number:02d}" for number in frame.cell])
    axes.axhline(.5, color="#687583", linestyle="--", linewidth=1)
    axes.set_ylim(-.04, 1.04)
    axes.set_xlim(-.6, len(frame) - .4)
    axes.set_yticks([0, .25, .5, .75, 1])
    ticks = list(range(0, len(frame), max(1, (len(frame) + 7) // 8)))
    axes.set_xticks(ticks, [f"cell{frame.iloc[i].cell:02d}" for i in ticks])
    axes.set_xlabel("Cell ID")
    axes.set_ylabel("HEM score")
    axes.grid(axis="y", color="#e4e8ee")
    axes.set_axisbelow(True)
    axes.spines[:].set_visible(False)
    axes.tick_params(length=0, pad=6, colors="#445467")
    return figure


def interactive_scores(images):
    rows = [(image.cell_number, image.hem_score, image.predicted_class) for image in images
            if image.hem_score is not None and image.predicted_class in COLORS]
    if not rows:
        return ""
    frame = pd.DataFrame.from_records(rows, columns=["cell", "score", "label"])
    stream = BytesIO()
    with render_lock:
        draw_scores(frame).savefig(stream, format="svg")
    svg = stream.getvalue().decode()
    return svg[svg.index("<svg"):]


def draw_composition(frame):
    counts = frame.label.value_counts().reindex(COLORS, fill_value=0)
    figure = Figure(figsize=(3.6, 2.8), layout="constrained")
    axes = figure.subplots()
    axes.pie(counts, colors=list(COLORS.values()), startangle=90,
             counterclock=False, wedgeprops={"width": .21, "edgecolor": "white"})
    axes.text(0, .10, str(len(frame)), ha="center", va="center", fontsize=28, color="#1b293c")
    axes.text(0, -.23, "analyzed", ha="center", fontsize=10, color="#526175")
    return figure


@login_required(login_url="login")
def case_chart(request, pk, kind):
    case = get_object_or_404(Case, pk=pk, patient__created_by=request.user)
    builders = {"scores": draw_scores, "composition": draw_composition}
    if kind not in builders:
        raise Http404
    records = case.files.filter(is_image=True, predicted_class__in=COLORS, hem_score__isnull=False)
    frame = pd.DataFrame.from_records(records.order_by("pk").values_list("cell_number", "hem_score", "predicted_class"),
                                      columns=["cell", "score", "label"])
    if frame.empty:
        raise Http404
    output = BytesIO()
    with render_lock:
        figure = builders[kind](frame)
        figure.set_dpi(135)
        FigureCanvasAgg(figure).print_png(output)
    response = HttpResponse(output.getvalue(), content_type="image/png")
    response["Cache-Control"] = "private, no-store"
    return response

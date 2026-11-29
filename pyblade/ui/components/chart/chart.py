"""PyBlade UI: Chart. Bars, a line or an area, drawn as SVG by Python from your data.

    <pb-ui.chart :data="visits" kind="area" />

data is a list of {"label", "value"}. With switchable, buttons above it change
its kind, run by Python. https://ui.pyblade.com/components/chart
"""

from pyblade import LiveComponent


class Chart(LiveComponent):
    data: list = []
    kind: str = "bar"
    height: int = 220
    label: str = "Chart"
    switchable: bool = False

    def show(self, kind):
        if kind in ("bar", "line", "area"):
            self.kind = kind

    def render(self):
        values = [float(point.get("value", 0) or 0) for point in self.data]
        top = max(values + [0]) or 1
        count = max(len(values), 1)

        bars = [
            {"label": point.get("label", ""), "value": point.get("value", 0), "percent": round(value * 100 / top, 2)}
            for point, value in zip(self.data, values)
        ]
        # The line runs through the middle of each column, in a 100 by 100 box
        points = " ".join(
            f"{round((index + 0.5) * 100 / count, 3)},{round(100 - value * 100 / top, 3)}"
            for index, value in enumerate(values)
        )
        area = f"{round(50 / count, 3)},100 {points} {round(100 - 50 / count, 3)},100" if values else ""

        return self.render_template(context={"bars": bars, "points": points, "area": area})

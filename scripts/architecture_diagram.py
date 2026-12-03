"""Drawing primitives for the Figure 1 block diagram and event clock.

The authors' earlier diagram layout referenced Figures 3 and 5 of Chang et al.
(Sensors 22, 404, https://doi.org/10.3390/s22010404, CC BY 4.0).
"""
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch, PathPatch, Polygon
from matplotlib.path import Path as VectorPath

W, H = 7.30 * 25.4, 6.43 * 25.4
INK = "#171717"


class Sheet:
    """Coordinates in millimetres, measured from the upper left of the figure."""

    def __init__(self):
        self.fig = plt.figure(figsize=(W / 25.4, H / 25.4), dpi=144)
        self.ax = self.fig.add_axes([0, 0, 1, 1], xlim=(0, W), ylim=(H, 0), aspect="equal")
        self.ax.set_axis_off()
        self.labels = []
        self.inside = []

    def label(self, x, y, s, size=8.3, *, ha="center", bold=False, italic=False,
              sans=False, color=INK, url=None):
        t = self.ax.text(x, y, s, ha=ha, va="center", fontsize=size, color=color,
                         family="sans-serif" if sans else "serif",
                         weight="bold" if bold else "normal",
                         style="italic" if italic else "normal", linespacing=1.08,
                         zorder=5, url=url)
        self.labels.append(t)
        return t

    def box(self, x, y, w, h, s=None, size=8.5, *, guard=False, bold=False, radius=1.8):
        patch = FancyBboxPatch((x-w/2, y-h/2), w, h,
                               boxstyle=f"round,pad=0,rounding_size={radius}",
                               lw=.63 if guard else .76, ls=(0, (2.6, 2.1)) if guard else "-",
                               facecolor="white", edgecolor=INK, zorder=3)
        self.ax.add_patch(patch)
        if s is not None:
            t = self.label(x, y, s, size, bold=bold, sans=guard)
            self.inside.append((t, x, y, w, h))

    def wire(self, points, *, arrow=True, width=.70, color=INK, ls="-", z=2, head=1.8, bend=0):
        vertices = np.asarray(points, dtype=float)
        if bend and len(vertices) > 2:
            outline, codes = [vertices[0]], [VectorPath.MOVETO]
            for start, corner, end in zip(vertices, vertices[1:], vertices[2:]):
                vin, vout = corner-start, end-corner
                d1, d2 = np.linalg.norm(vin), np.linalg.norm(vout)
                r = min(bend, d1/2, d2/2)
                outline.extend([corner-vin*r/d1, corner, corner+vout*r/d2])
                codes.extend([VectorPath.LINETO, VectorPath.CURVE3, VectorPath.CURVE3])
            outline.append(vertices[-1])
            codes.append(VectorPath.LINETO)
            self.ax.add_patch(PathPatch(VectorPath(outline,codes),fill=False,lw=width,
                                        edgecolor=color,ls=ls,zorder=z))
        else:
            self.ax.plot(*vertices.T, lw=width, color=color, ls=ls, zorder=z)
        if arrow:
            v = vertices[-1] - vertices[-2]
            v = v / np.linalg.norm(v)
            base = vertices[-1] - head*v
            n = .40*head*np.array([-v[1], v[0]])
            self.ax.add_patch(Polygon([vertices[-1], base+n, base-n], closed=True,
                                      lw=0, facecolor=color, zorder=z+0.05))

    def dot(self, x, y, size=2.8):
        self.ax.plot(x, y, marker="o", ms=size, mfc=INK, mec=INK, mew=.60,
                     clip_on=False, zorder=4)

    def validate(self):
        self.fig.canvas.draw()
        renderer = self.fig.canvas.get_renderer()
        bounds = self.fig.bbox
        for t in self.labels:
            b = t.get_window_extent(renderer)
            if not (bounds.x0+1 <= b.x0 and b.x1 <= bounds.x1-1 and
                    bounds.y0+1 <= b.y0 and b.y1 <= bounds.y1-1):
                raise ValueError(f"Text outside artwork: {t.get_text()}")
        for t, x, y, w, h in self.inside:
            b = t.get_window_extent(renderer)
            left, bottom = self.ax.transData.transform((x-w/2+.50, y+h/2-.30))
            right, top = self.ax.transData.transform((x+w/2-.50, y-h/2+.30))
            if min(b.x0-left, right-b.x1, b.y0-bottom, top-b.y1) < -.25:
                raise ValueError(f"Text outside block: {t.get_text()}")

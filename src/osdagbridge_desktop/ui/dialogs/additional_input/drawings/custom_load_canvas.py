import sys
import math

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsItem,
    QGraphicsView,
    QGraphicsScene,
    QGraphicsRectItem,
    QGraphicsTextItem,
    QGraphicsPolygonItem,
)
from PySide6.QtGui import (
    QPen,
    QBrush,
    QColor,
    QFont,
    QPolygonF,
    QPainterPath,
    QPainter,
    QPixmap,
)
from PySide6.QtWidgets import (
    QGraphicsView,
    QGraphicsScene,
    QGraphicsPolygonItem,
    QGraphicsRectItem,
    QGraphicsLineItem,
    QGraphicsSimpleTextItem,
)
from PySide6.QtGui import QPen, QBrush, QColor, QPolygonF, QPainter, QFont
from PySide6.QtCore import Qt, QPointF, QRectF

_PALETTE = {
    "background": "#f5f7f9",
    "deck": "#afafaf",
    "deck_border": "#3c3c3c",
    "support": "#969696",
    "load": "#D32F2F",
    "text": "#1a1a1a",
    "text_title": "#1e293b",
    "grid": "#d2d7dc",
    "white": "#ffffff",
}

_W = 1000.0
_H = 400.0
_DECK_THICK = 40.0
_MARGIN = 150.0
_GRID_Y_OFFSET = 60.0
_DIM_Y_OFFSET = 120.0
_TITLE_Y = 50.0
_ARROW_LEN = 80.0
_ARROW_HEAD_W = 12.0
_ARROW_HEAD_H = 18.0
_ARROW_STROKE = 6.0
_GIRDER_WIDTH_FRAC = 0.04
_GIRDER_HEIGHT_FRAC = 1.5
_GIRDER_POSITIONS = [0.2, 0.5, 0.8]
_GIRDER_LABELS = ["G1", "G2", "G3"]
_SUPPORT_W = 40.0
_SUPPORT_H = 40.0
_LINE_ARROW_DIST = 60.0


class _HoverLabelsMixin:
    def set_hover_labels(self, labels):
        self._hover_labels = labels
        bounds = self.sceneBoundingRect()
        for label in labels:
            bounds = bounds.united(label.sceneBoundingRect())
            label.setVisible(False)
        self._hover_bounds = self.mapRectFromScene(bounds)
        self.setAcceptHoverEvents(True)

    def shape(self):
        shape = super().shape()
        hover_bounds = getattr(self, "_hover_bounds", None)
        if hover_bounds is not None:
            path = QPainterPath()
            path.addRect(hover_bounds)
            shape = shape.united(path)
        return shape

    def hoverEnterEvent(self, event):
        for label in self._hover_labels:
            label.setVisible(True)
        event.accept()

    def hoverLeaveEvent(self, event):
        for label in self._hover_labels:
            label.setVisible(False)
        event.accept()


class _HoverableRectItem(_HoverLabelsMixin, QGraphicsRectItem):
    pass


class _HoverableLineItem(_HoverLabelsMixin, QGraphicsLineItem):
    pass


class _HoverablePolygonItem(_HoverLabelsMixin, QGraphicsPolygonItem):
    pass


class BridgePlanCanvas(QGraphicsView):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setObjectName("custom_load_canvas")
        self.scene = QGraphicsScene(self)
        self.setScene(self.scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setBackgroundBrush(QColor("#ffffff"))

        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setWindowTitle("Custom Load - Bridge CAD")

        self.geometry = {
            "span_length": 23.5,
            "top_footpath_width": 1.5,
            "carriageway_width": 6.5,
            "bottom_footpath_width": 1.5,
            "number_of_panels": 10,
            "footpath_mode": "NONE",
            "number_of_girders": 4,
            "girder_spacing": 2.25,
            "median_enabled": False,
            "median_width": 0.0,
            "median_height": 0.0,
            "skew_angle": 0.0,
            "median_type": "",
            "crash_barrier_type": "",
            "crash_barrier_height": 0.0,
            "crash_barrier_width": 0.0,
            "railing_type": "",
            "railing_height": 0.0,
            "railing_width": 0.0,
        }
        self.detail_visibility = {
            "girder_lines": False,
            "cross_bracing": False,
            "end_diaphragms": False,
            "legend": False,
            "x_z_axis": False,
        }
        self.custom_load_items = []

        self.draw_bridge_deck()

    # --------------------------------------------------
    # Helper functions
    # --------------------------------------------------

    def add_text(self, x, y, text, size=12, bold=False):
        item = QGraphicsTextItem(str(text))
        font = QFont("Arial", size)
        font.setBold(bold)
        item.setFont(font)
        item.setDefaultTextColor(QColor("#20252b"))
        item.setPos(x, y)
        self.scene.addItem(item)
        return item

    def add_line(self, x1, y1, x2, y2, color="#65717d", width=2, z_value=0):
        pen = QPen(QColor(color), width)
        pen.setCosmetic(True)
        item = _HoverableLineItem(x1, y1, x2, y2)
        item.setPen(pen)
        self.scene.addItem(item)
        item.setZValue(z_value)
        return item

    def add_rect(self, x, y, width, height, fill, outline="#65717d", z_value=0):
        pen = QPen(QColor(outline), 1.5)
        pen.setCosmetic(True)
        item = _HoverableRectItem(QRectF(x, y, width, height))
        item.setPen(pen)
        item.setBrush(QBrush(QColor(fill)))
        item.setZValue(z_value)
        self.scene.addItem(item)
        return item

    def add_polygon(self, points, fill, outline="#65717d", z_value=0):
        pen = QPen(QColor(outline), 1.5)
        item = QGraphicsPolygonItem(QPolygonF(points))
        item.setPen(pen)
        item.setBrush(QBrush(QColor(fill)))
        item.setZValue(z_value)
        self.scene.addItem(item)
        return item

    def add_arrowhead(self, x, y, direction, color="#303943", size=10):
        half_size = size / 2
        if direction == "left":
            points = [QPointF(x, y), QPointF(x + size, y - half_size), QPointF(x + size, y + half_size)]
        elif direction == "right":
            points = [QPointF(x, y), QPointF(x - size, y - half_size), QPointF(x - size, y + half_size)]
        elif direction == "up":
            points = [QPointF(x, y), QPointF(x - half_size, y + size), QPointF(x + half_size, y + size)]
        else:
            points = [QPointF(x, y), QPointF(x - half_size, y - size), QPointF(x + half_size, y - size)]

        item = QGraphicsPolygonItem(QPolygonF(points))
        item.setPen(QPen(QColor(color), 1))
        item.setBrush(QBrush(QColor(color)))
        self.scene.addItem(item)
        return item

    def add_cad_legend(
        self, x, y,
        crash_barrier_type="",
        crash_barrier_width=0.0,
        crash_barrier_height=0.0,
        railing_type="",
        railing_width=0.0,
        railing_height=0.0,
        show_railing=False,
    ):
        """Draw a CAD legend for enabled crash barrier and railing."""

        show_crash_barrier = crash_barrier_width > 0
        show_railing = show_railing and railing_width > 0

        if not show_crash_barrier and not show_railing:
            return

        legend_width = 460
        title_height = 28
        row_height = 60

        number_of_items = int(show_crash_barrier) + int(show_railing)
        legend_height = title_height + (number_of_items * row_height) + 10

        legend_box = QGraphicsRectItem(
            QRectF(x, y, legend_width, legend_height)
        )
        legend_box.setPen(QPen(QColor("#65717d"), 1))
        legend_box.setBrush(QBrush(QColor("#ffffff")))
        legend_box.setZValue(10)
        self.scene.addItem(legend_box)

        legend_title = self.add_text(x + 10, y + 4, "LEGEND", 11, True)
        legend_title.setZValue(12)

        current_y = y + title_height

        # Crash Barrier legend item
        if show_crash_barrier:

            crash_barrier_swatch = QGraphicsRectItem(
                QRectF(x + 10, current_y + 8, 28, 10)
            )
            crash_barrier_swatch.setPen(
                QPen(QColor("#b0b0b0"), 0.8)
            )
            crash_barrier_swatch.setBrush(
                QBrush(QColor("#b0b0b0"))
            )
            crash_barrier_swatch.setZValue(11)
            self.scene.addItem(crash_barrier_swatch)

            crash_barrier_label = self.add_text(
                x + 48, current_y, "Crash Barrier", 11, True
            )
            crash_barrier_label.setZValue(12)

            crash_barrier_details = self.add_text(
                x + 48, current_y + 17,
                f"Type: {crash_barrier_type or 'N/A'} | "
                f"W: {crash_barrier_width:.2f} m | "
                f"H: {crash_barrier_height:.2f} m",
                10
            )
            crash_barrier_details.setTextWidth(legend_width - 60)
            crash_barrier_details.setZValue(12)

            current_y += row_height

        # Railing legend item - only when footpath and railing are enabled
        if show_railing:

            railing_swatch = QGraphicsRectItem(
                QRectF(x + 10, current_y + 8, 28, 10)
            )
            railing_swatch.setPen(
                QPen(QColor("#aeb4ba"), 0.8)
            )
            railing_swatch.setBrush(
                QBrush(QColor("#d4d4d4"))
            )
            railing_swatch.setZValue(11)
            self.scene.addItem(railing_swatch)

            railing_label = self.add_text(
                x + 48, current_y, "Railing", 11, True
            )
            railing_label.setZValue(12)

            railing_details = self.add_text(
                x + 48, current_y + 17,
                f"Type: {railing_type or 'N/A'} | "
                f"W: {railing_width:.2f} m | "
                f"H: {railing_height:.2f} m",
                10
            )
            railing_details.setTextWidth(legend_width - 60)
            railing_details.setZValue(12)
    # --------------------------------------------------
    # Skew transformation (plan view)
    # --------------------------------------------------

    def _skew_x(self, x, y, y_ref, skew_angle):
        """Shift x according to transverse y-offset and bridge skew angle."""
        return x + (y - y_ref) * math.tan(math.radians(skew_angle))

    def add_skewed_band(self, x0, y_top, span, band_height, fill,
                        outline="transparent", z_value=0, y_ref=None):
        """Draw a longitudinal strip whose transverse end edges are skewed."""
        angle = float(self.geometry.get("skew_angle", 0.0))
        if y_ref is None:
            y_ref = y_top
        x_top_left = self._skew_x(x0, y_top, y_ref, angle)
        x_top_right = x_top_left + span
        x_bottom_left = self._skew_x(x0, y_top + band_height, y_ref, angle)
        x_bottom_right = x_bottom_left + span

        return self.add_polygon(
            [
                QPointF(x_top_left, y_top),
                QPointF(x_top_right, y_top),
                QPointF(x_bottom_right, y_top + band_height),
                QPointF(x_bottom_left, y_top + band_height),
            ],
            fill,
            outline,
            z_value,
        )

    def add_skewed_transverse(self, x, y_top, y_bottom, color, width=2, z_value=0):
        """Draw transverse member at one panel station with skew."""
        angle = float(self.geometry.get("skew_angle", 0.0))
        x_top = self._skew_x(x, y_top, y_top, angle)
        x_bottom = self._skew_x(x, y_bottom, y_top, angle)
        return self.add_line(x_top, y_top, x_bottom, y_bottom, color, width, z_value)

    def add_crash_barrier_pair(
        self, x0, span, center_y, drawing_width, y_ref, skew_angle,line_color="#65717d", fill_color="#b0b0b0",
    ):
        """Draw a two-line longitudinal band (crash barrier or railing)."""
        if drawing_width <= 0:
            return

        line_1_y = center_y - drawing_width / 2
        line_2_y = center_y + drawing_width / 2
        barrier_color = line_color

        # Light-grey infill between the two longitudinal lines.
        # The polygon follows the bridge skew at both ends.
        x1_left = self._skew_x(x0, line_1_y, y_ref, skew_angle)
        x1_right = self._skew_x(x0 + span, line_1_y, y_ref, skew_angle)
        x2_left = self._skew_x(x0, line_2_y, y_ref, skew_angle)
        x2_right = self._skew_x(x0 + span, line_2_y, y_ref, skew_angle)

        self.add_polygon(
            [
                QPointF(x1_left, line_1_y),
                QPointF(x1_right, line_1_y),
                QPointF(x2_right, line_2_y),
                QPointF(x2_left, line_2_y),
            ],
            fill_color,
            fill_color,
            z_value=2.8,
        )

        self.add_line(
            self._skew_x(x0, line_1_y, y_ref, skew_angle),
            line_1_y,
            self._skew_x(x0 + span, line_1_y, y_ref, skew_angle),
            line_1_y,
            barrier_color,
            2,
            z_value=3,
        )
        self.add_line(
            self._skew_x(x0, line_2_y, y_ref, skew_angle),
            line_2_y,
            self._skew_x(x0 + span, line_2_y, y_ref, skew_angle),
            line_2_y,
            barrier_color,
            2,
            z_value=3,
        )

    # --------------------------------------------------
    # Update bridge geometry
    # --------------------------------------------------

    def update_geometry(
        self,
        span_length=None,
        top_footpath_width=None,
        carriageway_width=None,
        bottom_footpath_width=None,
        number_of_panels=None,
        footpath_mode=None,
        number_of_girders=None,
        girder_spacing=None,
        median_enabled=None,
        median_width=None,
        median_height=None,
        skew_angle=None,
        median_type=None,
        crash_barrier_type=None,
        crash_barrier_height=None,
        crash_barrier_width=None,
        **additional_geometry,
    ):
        updates = {
            "span_length": span_length,
            "top_footpath_width": top_footpath_width,
            "carriageway_width": carriageway_width,
            "bottom_footpath_width": bottom_footpath_width,
            "number_of_panels": number_of_panels,
            "number_of_girders": number_of_girders,
            "girder_spacing": girder_spacing,
            "median_width": median_width,
            "median_height": median_height,
            "skew_angle": skew_angle,
            "crash_barrier_height": crash_barrier_height,
            "crash_barrier_width": crash_barrier_width,
        }

        integer_keys = ("number_of_panels", "number_of_girders")
        zero_allowed_keys = (
            "top_footpath_width",
            "bottom_footpath_width",
            "median_width",
            "median_height",
            "crash_barrier_height",
            "crash_barrier_width",
        )
        signed_keys = ("skew_angle",)

        for key, value in updates.items():
            if value is None:
                continue

            if key in integer_keys:
                if isinstance(value, bool):
                    raise ValueError(f"{key} must be a positive integer.")
                try:
                    integer_value = int(value)
                    numeric_value = float(value)
                except (TypeError, ValueError, OverflowError):
                    raise ValueError(f"{key} must be a positive integer.")
                if integer_value != numeric_value or integer_value < 1:
                    raise ValueError(f"{key} must be a positive integer.")
                self.geometry[key] = integer_value
                continue

            try:
                numeric_value = float(value)
            except (TypeError, ValueError, OverflowError):
                raise ValueError(f"{key} must be a valid number.")

            if not math.isfinite(numeric_value):
                raise ValueError(f"{key} must be a finite number.")

            if key not in signed_keys and numeric_value < 0:
                raise ValueError(f"{key} must be a valid non-negative number.")

            if key not in zero_allowed_keys and key not in signed_keys and numeric_value <= 0:
                raise ValueError(f"{key} must be greater than zero.")

            self.geometry[key] = numeric_value

        if footpath_mode is not None:
            if not isinstance(footpath_mode, str):
                raise ValueError("Footpath mode must be NONE, SINGLE or BOTH.")
            footpath_mode = footpath_mode.upper().strip()
            if footpath_mode not in ("NONE", "SINGLE", "BOTH"):
                raise ValueError("Footpath mode must be NONE, SINGLE or BOTH.")
            self.geometry["footpath_mode"] = footpath_mode

        if median_enabled is not None:
            if isinstance(median_enabled, str):
                median_enabled = median_enabled.strip().lower() in ("yes", "true", "1")
            self.geometry["median_enabled"] = bool(median_enabled)

        if median_type is not None:
            self.geometry["median_type"] = str(median_type)

        if crash_barrier_type is not None:
            self.geometry["crash_barrier_type"] = str(crash_barrier_type)

        for key, value in additional_geometry.items():
            if value is not None:
                self.geometry[key] = value

        self.draw_bridge_deck()

    def set_detail_visibility(self, detail, visible):
        self.detail_visibility[detail] = visible
        self.draw_bridge_deck(fit_view=False)

    def set_custom_load_items(self, load_items):
        self.custom_load_items = load_items
        transform = self.transform()
        horizontal_scroll = self.horizontalScrollBar().value()
        vertical_scroll = self.verticalScrollBar().value()
        self.draw_bridge_deck(fit_view=False)
        self.setTransform(transform)
        self.horizontalScrollBar().setValue(horizontal_scroll)
        self.verticalScrollBar().setValue(vertical_scroll)

    # --------------------------------------------------
    # Draw bridge deck
    # --------------------------------------------------

    def draw_bridge_deck(self, fit_view=True):
        self.scene.clear()

        x0 = 100
        y0 = 60

        span_length = self.geometry["span_length"]
        top_footpath_width = self.geometry["top_footpath_width"]
        carriageway_width = self.geometry["carriageway_width"]
        bottom_footpath_width = self.geometry["bottom_footpath_width"]
        number_of_panels = self.geometry["number_of_panels"]
        number_of_girders = self.geometry["number_of_girders"]
        girder_spacing = self.geometry["girder_spacing"]
        footpath_mode = self.geometry["footpath_mode"]
        median_enabled = self.geometry["median_enabled"]
        median_width = self.geometry["median_width"]
        skew_angle = float(self.geometry.get("skew_angle", 0.0))

        if footpath_mode == "NONE":
            effective_top_width = 0
            effective_bottom_width = 0
        elif footpath_mode == "SINGLE":
            effective_top_width = top_footpath_width
            effective_bottom_width = 0
        else:
            effective_top_width = top_footpath_width
            effective_bottom_width = bottom_footpath_width

        total_model_width = effective_top_width + carriageway_width + effective_bottom_width
        if total_model_width <= 0:
            raise ValueError("Overall bridge width must be greater than zero.")

        span = 900
        total_width = 240

        top_footpath_height = (effective_top_width / total_model_width) * total_width
        carriageway_height = (carriageway_width / total_model_width) * total_width
        bottom_footpath_height = (effective_bottom_width / total_model_width) * total_width

        top_footpath_y = y0
        carriageway_y = top_footpath_y + top_footpath_height
        bottom_footpath_y = carriageway_y + carriageway_height

        bridge_bottom = y0 + total_width

        footpath_color = "#e8e8e8"
        carriageway_color = "#f5f5f5"
        structural_color = "#77838f"
        girder_color = "#263746"

        # Deck and longitudinal strips use a polygon with skewed transverse ends.
        self.add_skewed_band(x0, y0, span, total_width, "#ffffff", structural_color, 0)

        if effective_top_width > 0:
            self.add_skewed_band(
                x0, top_footpath_y, span, top_footpath_height,
                footpath_color, "transparent", 0, y_ref=y0
            )

        self.add_skewed_band(
            x0, carriageway_y, span, carriageway_height,
            carriageway_color, "transparent", 0, y_ref=y0
        )

        if effective_bottom_width > 0:
            self.add_skewed_band(
                x0, bottom_footpath_y, span, bottom_footpath_height,
                footpath_color, "transparent", 0, y_ref=y0
            )

        # Median and crash barriers.
        # Median case: draw the barrier in the median.
        # Footpath case: draw it on the carriageway-facing (inner) edge
        # of each existing footpath.
        # No-footpath/no-median case: draw barriers at BOTH outer edges
        # of the carriageway, as confirmed by the bridge design instruction.
        crash_barrier_width = float(
            self.geometry.get("crash_barrier_width", 0.0)
        )
        crash_barrier_height = float(
            self.geometry.get("crash_barrier_height", 0.0)
        )
        crash_barrier_type = str(
            self.geometry.get("crash_barrier_type", "")
        )

        barrier_spacing_drawing = (
            (crash_barrier_width / total_model_width) * total_width
            if crash_barrier_width > 0 else 0.0
        )
        if median_enabled and median_width > 0:
            median_height_drawing = (median_width / total_model_width) * total_width
            median_y = carriageway_y + (carriageway_height - median_height_drawing) / 2

            # Draw a light concrete-grey median, then overlay a subtle
            # diagonal hatch. Both polygons use the same skewed outline so
            # the texture stays clipped to the median band.
            median_top_left = self._skew_x(x0, median_y, y0, skew_angle)
            median_top_right = median_top_left + span
            median_bottom_left = self._skew_x(
                x0, median_y + median_height_drawing, y0, skew_angle
            )
            median_bottom_right = median_bottom_left + span
            median_points = QPolygonF([
                QPointF(median_top_left, median_y),
                QPointF(median_top_right, median_y),
                QPointF(median_bottom_right, median_y + median_height_drawing),
                QPointF(median_bottom_left, median_y + median_height_drawing),
            ])

            median_item = QGraphicsPolygonItem(median_points)
            median_item.setPen(QPen(QColor("#a0a0a0"), 1))
            median_item.setBrush(QBrush(QColor("#d1d1d1")))
            median_item.setZValue(0.2)
            median_item.setToolTip("Median")
            self.scene.addItem(median_item)

            # Subtle aggregate-like concrete texture (small grey speckles),
            # tiled inside the skewed median polygon without changing its outline.
            texture_tile = QPixmap(24, 16)
            texture_tile.fill(QColor("#d1d1d1"))
            texture_painter = QPainter(texture_tile)
            texture_painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            speckles = [
                (2, 3, 1, "#a9a9a9"), (7, 1, 1, "#b8b8b8"),
                (13, 5, 2, "#b0b0b0"), (20, 2, 1, "#9f9f9f"),
                (4, 11, 2, "#b5b5b5"), (10, 9, 1, "#a4a4a4"),
                (17, 13, 1, "#b0b0b0"), (22, 8, 2, "#bcbcbc"),
                (14, 14, 1, "#a8a8a8"), (1, 7, 1, "#c0c0c0"),
            ]
            for sx, sy, radius, speckle_color in speckles:
                texture_painter.setPen(Qt.PenStyle.NoPen)
                texture_painter.setBrush(QBrush(QColor(speckle_color)))
                texture_painter.drawEllipse(QPointF(sx, sy), radius, radius)
            texture_painter.end()

            median_texture = QGraphicsPolygonItem(median_points)
            median_texture.setPen(QPen(Qt.PenStyle.NoPen))
            median_texture.setBrush(QBrush(texture_tile))
            median_texture.setZValue(0.25)
            median_texture.setToolTip("Median")
            self.scene.addItem(median_texture)

            if barrier_spacing_drawing > 0:
                top_barrier_center = carriageway_y + barrier_spacing_drawing / 2

                bottom_barrier_center = (
                    carriageway_y + carriageway_height
                    - barrier_spacing_drawing / 2
                )

                self.add_crash_barrier_pair(
                    x0, span, top_barrier_center, barrier_spacing_drawing,
                    y0, skew_angle
                )

                self.add_crash_barrier_pair(
                    x0, span, bottom_barrier_center, barrier_spacing_drawing,
                    y0, skew_angle
                )

        # Footpath-side barriers sit at the inner edge of the footpath.
        # The two-line representation is offset into the footpath, not
        # across the carriageway/footpath boundary.
        elif barrier_spacing_drawing > 0 and footpath_mode != "NONE":
            if effective_top_width > 0:
                top_barrier_center = carriageway_y - barrier_spacing_drawing / 2

                self.add_crash_barrier_pair(
                    x0, span, top_barrier_center, barrier_spacing_drawing,
                    y0, skew_angle
                )

            if effective_bottom_width > 0:
                bottom_barrier_center = bottom_footpath_y + barrier_spacing_drawing / 2

                self.add_crash_barrier_pair(
                    x0, span, bottom_barrier_center, barrier_spacing_drawing,
                    y0, skew_angle
                )
        # No footpath and no median: crash barriers at both outer edges
        # of the carriageway.
        elif (
            barrier_spacing_drawing > 0
            and footpath_mode == "NONE"
            and not median_enabled
        ):
            top_edge_center = carriageway_y + barrier_spacing_drawing / 2
            bottom_edge_center = bottom_footpath_y - barrier_spacing_drawing / 2

            self.add_crash_barrier_pair(
                x0, span, top_edge_center, barrier_spacing_drawing,
                y0, skew_angle
            )
            self.add_crash_barrier_pair(
                x0, span, bottom_edge_center, barrier_spacing_drawing,
                y0, skew_angle
            )

        # Railing is installed only when a footpath exists. It sits at the
        # OUTER edge of each footpath, opposite the crash barrier at the inner
        # (carriageway-facing) edge. Width controls the visible two-line band;
        # height is shown in the annotation because this is a plan view.
        railing_width = float(self.geometry.get("railing_width", 0.0) or 0.0)
        railing_height = float(self.geometry.get("railing_height", 0.0) or 0.0)
        railing_type = str(self.geometry.get("railing_type", ""))

        railing_spacing_drawing = (
            (railing_width / total_model_width) * total_width
            if railing_width > 0 else 0.0
        )
        railing_label = (
            f"Railing ({railing_type}): "
            f"W {railing_width:.2f} m, H {railing_height:.2f} m"
        )

        if railing_spacing_drawing > 0 and footpath_mode != "NONE":
                if effective_top_width > 0:
                    top_railing_center = top_footpath_y + railing_spacing_drawing / 2

                    self.add_crash_barrier_pair(
                        x0, span, top_railing_center, railing_spacing_drawing,
                        y0, skew_angle,
                        line_color="#aeb4ba",
                        fill_color="#d4d4d4"
                    )

                if effective_bottom_width > 0:
                    bottom_outer_edge = bottom_footpath_y + bottom_footpath_height
                    bottom_railing_center = bottom_outer_edge - railing_spacing_drawing / 2

                    self.add_crash_barrier_pair(
                        x0, span, bottom_railing_center, railing_spacing_drawing,
                        y0, skew_angle,
                        line_color="#aeb4ba",
                        fill_color="#d4d4d4"
                    )
        # CAD Legend
        # Railing is shown only when a footpath exists and railing is enabled.
        railing_enabled_for_legend = (
            footpath_mode != "NONE"
            and railing_width > 0
        )

        if self.detail_visibility["legend"] and (
            crash_barrier_width > 0 or railing_enabled_for_legend
        ):
            self.add_cad_legend(
                x0 + span * 0.60,
                bridge_bottom + 105,
                crash_barrier_type,
                crash_barrier_width,
                crash_barrier_height,
                railing_type,
                railing_width,
                railing_height,
                show_railing=railing_enabled_for_legend,
            )
        # Dynamic longitudinal girders. These remain parallel to the bridge axis.
        girder_spacing_drawing = (girder_spacing / total_model_width) * total_width
        total_girder_distance = (number_of_girders - 1) * girder_spacing_drawing
        if total_girder_distance > total_width:
            warning = self.add_text(
                x0, bridge_bottom + 35,
                "Warning: Girder spacing reduced in preview to fit the deck.",
                10, True,
            )
            warning.setDefaultTextColor(QColor("#c62828"))

            # Fit the girder layout inside the drawing width
            # so the remaining CAD annotations can be drawn.
            girder_spacing_drawing = (
                total_width / (number_of_girders - 1)
            )

            total_girder_distance = total_width

        first_girder_y = y0 + (total_width - total_girder_distance) / 2

        girder_positions = [
            first_girder_y + i * girder_spacing_drawing
            for i in range(number_of_girders)
        ]
        if self.detail_visibility["girder_lines"]:
            for girder_y in girder_positions:
                # Longitudinal girders are drawn straight in the bridge axis direction.
                self.add_line(
                    self._skew_x(x0, girder_y, y0, skew_angle),
                    girder_y,
                    self._skew_x(x0 + span, girder_y, y0, skew_angle),
                    girder_y,
                    girder_color,
                    4,
                    z_value=0.5,
                )

        panel_spacing = span / number_of_panels

        if self.detail_visibility["cross_bracing"] and len(girder_positions) > 1:
            for section in range(1, number_of_panels):
                x = x0 + section * panel_spacing
                for upper_y, lower_y in zip(girder_positions, girder_positions[1:]):
                    self.add_skewed_transverse(
                        x, upper_y, lower_y, "#ebeccd", 3, z_value=1.5
                    )

        if self.detail_visibility["end_diaphragms"] and len(girder_positions) > 1:
            for x in (x0, x0 + span):
                for upper_y, lower_y in zip(girder_positions, girder_positions[1:]):
                    upper_x = self._skew_x(x, upper_y, y0, skew_angle)
                    lower_x = self._skew_x(x, lower_y, y0, skew_angle)
                    dx = lower_x - upper_x
                    dy = lower_y - upper_y
                    length = math.hypot(dx, dy)
                    offset_x = -dy / length * 2
                    offset_y = dx / length * 2
                    for direction in (-1, 1):
                        self.add_line(
                            upper_x + direction * offset_x,
                            upper_y + direction * offset_y,
                            lower_x + direction * offset_x,
                            lower_y + direction * offset_y,
                            "#868664",
                            3,
                            z_value=1.5,
                        )

        # Panel station markings at skewed deck bottom edge.
        for i in range(number_of_panels + 1):
            x = x0 + i * span / number_of_panels
            station = round(i * span_length / number_of_panels)
            x_bottom = self._skew_x(x, bridge_bottom, y0, skew_angle)

            self.add_line(
                x_bottom,
                bridge_bottom,
                self._skew_x(x, bridge_bottom + 6, y0, skew_angle),
                bridge_bottom + 6,
                "#303943",
                1,
            )

            if i != 0:
                station_label = self.add_text(0, 0, f"{station:,}", 8)
                station_label.setPos(
                    x_bottom - station_label.boundingRect().width() / 2,
                    bridge_bottom + 8,
                )

        # Outer deck outline is a polygon (not a rectangle).
        x_top_left = self._skew_x(x0, y0, y0, skew_angle)
        x_top_right = x_top_left + span
        x_bottom_left = self._skew_x(x0, bridge_bottom, y0, skew_angle)
        x_bottom_right = x_bottom_left + span

        deck_outline = self.add_polygon(
            [
                QPointF(x_top_left, y0),
                QPointF(x_top_right, y0),
                QPointF(x_bottom_right, bridge_bottom),
                QPointF(x_bottom_left, bridge_bottom),
            ],
            "transparent",
            "#596573",
            2,
        )
        load_clip_boundary = QGraphicsPolygonItem(deck_outline.polygon())
        load_clip_boundary.setPen(QPen(Qt.PenStyle.NoPen))
        load_clip_boundary.setBrush(QBrush(Qt.BrushStyle.NoBrush))
        load_clip_boundary.setZValue(2)
        load_clip_boundary.setFlag(
            QGraphicsItem.GraphicsItemFlag.ItemClipsChildrenToShape
        )
        self.scene.addItem(load_clip_boundary)

        # Span dimension (kept horizontal, as a drawing annotation).
        dimension_y = bridge_bottom + 48
        self.add_line(x0, dimension_y, x0 + span, dimension_y, "#303943", 1.5)
        self.add_line(x0, dimension_y - 12, x0, dimension_y + 12, "#303943", 1)
        self.add_line(x0 + span, dimension_y - 12, x0 + span, dimension_y + 12, "#303943", 1)
        self.add_arrowhead(x0, dimension_y, "left")
        self.add_arrowhead(x0 + span, dimension_y, "right")

        span_label = self.add_text(
            0, dimension_y + 8,
            f"Span Length of Girder: {span_length:,.2f} m",
            13,
        )
        span_label.setPos(
            x0 + span / 2 - span_label.boundingRect().width() / 2,
            dimension_y + 8,
        )

        # Section width dimensions and labels are retained in the original style.
        dimension_x = x0 + span + 35
        extension_end = dimension_x + 8
        label_x = dimension_x + 18
        sections = []

        if effective_top_width > 0:
            sections.append(("Footpath", effective_top_width, top_footpath_y, carriageway_y))

        sections.append(("Carriageway", carriageway_width, carriageway_y, bottom_footpath_y))

        if effective_bottom_width > 0:
            sections.append(("Footpath", effective_bottom_width, bottom_footpath_y, bridge_bottom))

        for name, actual_width, y1, y2 in sections:
            section_y1, section_y2 = y1, y2
            section_width = actual_width
            if name == "Carriageway" and barrier_spacing_drawing > 0:
                section_y1 += barrier_spacing_drawing
                section_y2 -= barrier_spacing_drawing
                section_width -= 2 * crash_barrier_width
            elif name == "Footpath":
                barrier_inset = (
                    barrier_spacing_drawing
                    if not (median_enabled and median_width > 0) else 0
                )
                if y1 == top_footpath_y:
                    section_y1 += railing_spacing_drawing
                    section_y2 -= barrier_inset
                else:
                    section_y1 += barrier_inset
                    section_y2 -= railing_spacing_drawing
                section_width -= railing_width
                if barrier_inset > 0:
                    section_width -= crash_barrier_width
            x_end_y1 = self._skew_x(x0 + span, section_y1, y0, skew_angle)
            x_end_y2 = self._skew_x(x0 + span, section_y2, y0, skew_angle)
            section_dimension_x = dimension_x + 16 if name == "Carriageway" else dimension_x

            self.add_line(x_end_y1, section_y1, extension_end, section_y1, "#596573", 1)
            self.add_line(x_end_y2, section_y2, extension_end, section_y2, "#596573", 1)

            self.add_line(
                section_dimension_x, section_y1, section_dimension_x, section_y2,
                "#303943", 1.3,
            )
            arrow_size = 8 if name == "Footpath" else 10
            self.add_arrowhead(section_dimension_x, section_y1, "up", size=arrow_size)
            self.add_arrowhead(section_dimension_x, section_y2, "down", size=arrow_size)
            self.add_text(
                label_x, (section_y1 + section_y2) / 2 - 9,
                f"{name}: {section_width:,.2f} m", 10,
            )

        # Overall bridge width dimension.
        dimension_x = x0 - 35
        x_left_top = self._skew_x(x0, y0, y0, skew_angle)
        x_left_bottom = self._skew_x(x0, bridge_bottom, y0, skew_angle)

        self.add_line(dimension_x, y0, dimension_x, bridge_bottom, "#303943", 1.5)
        self.add_arrowhead(dimension_x, y0, "up")
        self.add_arrowhead(dimension_x, bridge_bottom, "down")
        self.add_line(dimension_x - 12, y0, dimension_x + 12, y0, "#303943", 1)
        self.add_line(dimension_x - 12, bridge_bottom, dimension_x + 12, bridge_bottom, "#303943", 1)

        width_label = self.add_text(0, 0, f"Overall Bridge Width: {total_model_width:,.2f} m", 11)
        width_label.setRotation(-90)
        width_label.setPos(5, y0 + total_width / 2 + 75)

        # Girder information.
        self.add_text(x0, y0 - 25, f"Number of Girders: {number_of_girders}", 10, True)
        self.add_text(x0 + 220, y0 - 25, f"Girder Spacing: {girder_spacing:,.2f} m", 10, True)

        # Origin.
        self.add_text(x0 - 45, bridge_bottom + 5, "(0, 0)", 12, True)

        # Coordinate axes.
        axis_x = 45
        axis_y = 505
        if self.detail_visibility["x_z_axis"]:
            self.add_line(axis_x, axis_y, axis_x + 55, axis_y, "#303943", 2)
            self.add_line(axis_x, axis_y, axis_x, axis_y - 55, "#303943", 2)
            self.add_arrowhead(axis_x + 55, axis_y, "right")
            self.add_arrowhead(axis_x, axis_y - 55, "up")
            self.add_text(axis_x + 62, axis_y - 10, "X", 12, True)
            self.add_text(axis_x - 8, axis_y - 80, "Z", 12, True)

        load_min_y = carriageway_y
        load_max_y = bottom_footpath_y
        barriers_inside_carriageway = (
            median_enabled and median_width > 0
        ) or (footpath_mode == "NONE" and not median_enabled)
        if barriers_inside_carriageway and barrier_spacing_drawing > 0:
            load_min_y += barrier_spacing_drawing + 2.5
            load_max_y -= barrier_spacing_drawing + 2.5
        if load_min_y > load_max_y:
            load_min_y = load_max_y = (load_min_y + load_max_y) / 2

        def map_load_position(load_x, load_z):
            load_x = min(max(load_x, 0.0), span_length)
            load_min_z = (
                (bridge_bottom - load_max_y) / total_width * total_model_width
            )
            load_max_z = (
                (bridge_bottom - load_min_y) / total_width * total_model_width
            )
            load_z = min(max(load_z, load_min_z), load_max_z)
            canvas_x = x0 + load_x / span_length * span
            canvas_y = bridge_bottom - load_z / total_model_width * total_width
            return self._skew_x(canvas_x, canvas_y, y0, skew_angle), canvas_y

        placed_load_label_rects = []

        def add_load_labels(magnitude_text, coordinate_text, anchor_x, center_y):
            magnitude = None
            coordinates = None
            labels = []
            if magnitude_text:
                magnitude = self.add_text(0, 0, magnitude_text, 11, True)
                magnitude.setDefaultTextColor(QColor("#111827"))
                magnitude.setZValue(7)
                magnitude.setParentItem(load_clip_boundary)
                labels.append(magnitude)
            if coordinate_text:
                coordinates = self.add_text(0, 0, coordinate_text, 10)
                coordinates.setDefaultTextColor(QColor("#111827"))
                coordinates.setZValue(7)
                coordinates.setParentItem(load_clip_boundary)
                labels.append(coordinates)

            label_height = sum(label.boundingRect().height() for label in labels)
            if magnitude and coordinates:
                label_height += 2
            label_width = max(label.boundingRect().width() for label in labels)
            min_label_y = load_min_y + 2
            max_label_y = load_max_y - label_height - 2
            preferred_y = min(max(center_y - label_height / 2, min_label_y), max_label_y)
            preferred_bottom = preferred_y + label_height
            preferred_left = max(
                self._skew_x(x0, preferred_y, y0, skew_angle),
                self._skew_x(x0, preferred_bottom, y0, skew_angle),
            ) + 2
            preferred_right = min(
                self._skew_x(x0 + span, preferred_y, y0, skew_angle),
                self._skew_x(x0 + span, preferred_bottom, y0, skew_angle),
            ) - label_width - 2
            label_x = (
                min(max(anchor_x, preferred_left), preferred_right)
                if preferred_right >= preferred_left else preferred_left
            )
            label_y = preferred_y
            step_y = label_height + 8
            row_count = max(0, int((max_label_y - min_label_y) / step_y))
            candidate_rows = [preferred_y]
            for row in range(1, row_count + 1):
                candidate_rows.extend((
                    preferred_y - row * step_y,
                    preferred_y + row * step_y,
                ))

            for candidate_y in candidate_rows:
                if candidate_y < min_label_y or candidate_y > max_label_y:
                    continue
                candidate_bottom = candidate_y + label_height
                label_left = max(
                    self._skew_x(x0, candidate_y, y0, skew_angle),
                    self._skew_x(x0, candidate_bottom, y0, skew_angle),
                ) + 2
                label_right = min(
                    self._skew_x(x0 + span, candidate_y, y0, skew_angle),
                    self._skew_x(x0 + span, candidate_bottom, y0, skew_angle),
                ) - label_width - 2
                if label_right < label_left:
                    continue

                preferred_x = min(max(anchor_x, label_left), label_right)
                candidate_xs = [preferred_x]
                slot_x = label_left
                while slot_x <= label_right:
                    candidate_xs.append(slot_x)
                    slot_x += label_width + 8
                for candidate_x in candidate_xs:
                    label_rect = QRectF(
                        candidate_x - 3, candidate_y - 2,
                        label_width + 6, label_height + 4,
                    )
                    if not any(
                        label_rect.intersects(existing_rect)
                        for existing_rect in placed_load_label_rects
                    ):
                        label_x, label_y = candidate_x, candidate_y
                        placed_load_label_rects.append(label_rect)
                        break
                else:
                    continue
                break

            if magnitude:
                magnitude.setPos(label_x, label_y)
            if coordinates:
                coordinates.setPos(
                    label_x,
                    label_y + (magnitude.boundingRect().height() + 2 if magnitude else 0),
                )
            background = QGraphicsRectItem(QRectF(
                label_x - 3, label_y - 2, label_width + 6, label_height + 4
            ))
            background.setPen(QPen(QColor("#667085"), 0.6))
            background.setBrush(QBrush(QColor("#ffffff")))
            background.setZValue(6)
            background.setParentItem(load_clip_boundary)
            return [background] + labels

        for load in self.custom_load_items:
            load_type = load.get("load_type")
            if load_type == "Point":
                load_x = float(load["point_bearing"])
                load_z = float(load["point_left"])
                px, py = map_load_position(load_x, load_z)
                marker = self.add_rect(
                    px - 2, py - 2, 4, 4,
                    _PALETTE["load"], _PALETTE["load"], z_value=4,
                )
                marker.setParentItem(load_clip_boundary)
                marker.set_hover_labels(add_load_labels(
                    f'{load["magnitude"]} kN',
                    f"({load_x:g}, {load_z:g})",
                    px + 28,
                    py,
                ))

            elif load_type == "Line":
                start_x = float(load["line_bearing_start"])
                start_z = float(load["line_left_start"])
                end_x = float(load["line_bearing_end"])
                end_z = float(load["line_left_end"])
                px1, py1 = map_load_position(start_x, start_z)
                px2, py2 = map_load_position(end_x, end_z)
                line = self.add_line(
                    px1, py1, px2, py2,
                    _PALETTE["load"], 2, z_value=4,
                )
                line.setParentItem(load_clip_boundary)
                line.set_hover_labels(
                    add_load_labels(
                        f'{load["magnitude"]} kN/m',
                        "",
                        (px1 + px2) / 2 + 28,
                        (py1 + py2) / 2 - 16,
                    )
                    + add_load_labels(
                        "",
                        f"({start_x:g}, {start_z:g})",
                        px1 + 28,
                        py1 - 10,
                    )
                    + add_load_labels(
                        "",
                        f"({end_x:g}, {end_z:g})",
                        px2 + 28,
                        py2 + 10,
                    )
                )

            elif load_type == "Area":
                start_x = float(load["line_bearing_start"])
                start_z = float(load["line_left_start"])
                end_x = float(load["line_bearing_end"])
                end_z = float(load["line_left_end"])
                corners = [
                    map_load_position(start_x, start_z),
                    map_load_position(end_x, start_z),
                    map_load_position(end_x, end_z),
                    map_load_position(start_x, end_z),
                ]
                area_color = QColor(_PALETTE["load"])
                area_color.setAlpha(120)
                area = _HoverablePolygonItem(
                    QPolygonF([QPointF(x, y) for x, y in corners])
                )
                area.setPen(QPen(QColor(_PALETTE["load"]), 1.5))
                area.setBrush(QBrush(area_color))
                area.setZValue(3)
                area.setParentItem(load_clip_boundary)
                area.set_hover_labels(add_load_labels(
                    f'{load["magnitude"]} kN/m²',
                    f"({start_x:g}, {start_z:g}) ({end_x:g}, {end_z:g})",
                    corners[0][0] + 28,
                    corners[0][1] - 18,
                ))

        # Keep the CAD drawing fit independent of the legend's size/position.
        # This prevents the compact legend from scaling the bridge CAD smaller.
        cad_fit_rect = QRectF(0, 0, x0 + span + 220, axis_y + 100)
        scene_bounds = self.scene.itemsBoundingRect().adjusted(-40, -40, 40, 40)
        self.scene.setSceneRect(scene_bounds)
        self._cad_fit_rect = cad_fit_rect
        if fit_view:
            self.fitInView(self._cad_fit_rect, Qt.AspectRatioMode.KeepAspectRatio)


    # --------------------------------------------------
    # Zoom controls
    # --------------------------------------------------

    def zoom_in(self):
        self.scale(1.5, 1.5)

    def zoom_out(self):
        self.scale(1 / 1.5, 1 / 1.5)

    def reset_view(self):
         self.resetTransform()
         self.scale(0.52, 0.52)
         self.centerOn(self._cad_fit_rect.center())

    def wheelEvent(self, event):
        if event.angleDelta().y() > 0:
            self.zoom_in()
        else:
            self.zoom_out()
        event.accept()

    # --------------------------------------------------
    # Resize event
    # --------------------------------------------------

    def resizeEvent(self, event):
        super().resizeEvent(event)


# ------------------------------------------------------
# Standalone testing
# ------------------------------------------------------

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = BridgePlanCanvas()
    window.resize(1500, 850)
    window.show()
    sys.exit(app.exec())

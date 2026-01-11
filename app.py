import csv
import os
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageTk

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None


class DigitizerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("getGdata - Graph Digitizer")
        self.root.geometry("1200x800")

        self.colors = [
            "#e6194b",
            "#3cb44b",
            "#ffe119",
            "#4363d8",
            "#f58231",
            "#911eb4",
            "#46f0f0",
            "#f032e6",
            "#bcf60c",
            "#fabebe",
            "#008080",
            "#e6beff",
            "#9a6324",
            "#fffac8",
            "#800000",
            "#aaffc3",
            "#808000",
            "#ffd8b1",
            "#000075",
            "#808080",
        ]
        self.color_index = 0
        self.pdf_dpi = 200

        self.image = None
        self.image_path = None
        self.image_size = (0, 0)
        self.tk_image = None
        self.image_id = None
        self.zoom = 1.0
        self._last_zoom = None
        self.offset_x = 0
        self.offset_y = 0
        self._pan_state = None

        self.origin = None
        self.x_axis = None
        self.y_axis = None
        self.x_value = None
        self.y_value = None
        self.mode = None

        self.curves = []
        self.active_curve = None

        self.file_var = tk.StringVar(value="No file loaded")
        self.origin_var = tk.StringVar(value="Origin: not set")
        self.x_axis_var = tk.StringVar(value="X axis: not set")
        self.y_axis_var = tk.StringVar(value="Y axis: not set")
        self.active_curve_var = tk.StringVar(value="Active curve: none")
        self.status_var = tk.StringVar(
            value="Load an image or PDF to start. Scroll to zoom, right drag to pan."
        )

        self._build_ui()
        self._bind_events()

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=8)
        main.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(main, bg="#1f1f1f", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        sidebar = ttk.Frame(main)
        sidebar.grid(row=0, column=1, sticky="ns")

        main.columnconfigure(0, weight=1)
        main.rowconfigure(0, weight=1)

        file_frame = ttk.LabelFrame(sidebar, text="File", padding=8)
        file_frame.pack(fill="x", pady=(0, 8))
        ttk.Button(file_frame, text="Open Image/PDF", command=self.open_file).pack(
            fill="x"
        )
        ttk.Label(file_frame, textvariable=self.file_var, wraplength=220).pack(
            fill="x", pady=(6, 0)
        )

        view_frame = ttk.LabelFrame(sidebar, text="View", padding=8)
        view_frame.pack(fill="x", pady=(0, 8))
        ttk.Button(view_frame, text="Fit To Window", command=self.fit_to_window).pack(
            fill="x"
        )
        ttk.Button(view_frame, text="Reset View", command=self.reset_view).pack(
            fill="x", pady=(6, 0)
        )

        calib_frame = ttk.LabelFrame(sidebar, text="Calibration", padding=8)
        calib_frame.pack(fill="x", pady=(0, 8))
        ttk.Button(
            calib_frame, text="Calibrate Axes", command=self.start_calibration
        ).pack(fill="x")
        ttk.Button(
            calib_frame, text="Reset Calibration", command=self.reset_calibration
        ).pack(fill="x", pady=(6, 0))
        ttk.Label(calib_frame, textvariable=self.origin_var, wraplength=220).pack(
            fill="x", pady=(6, 0)
        )
        ttk.Label(calib_frame, textvariable=self.x_axis_var, wraplength=220).pack(
            fill="x", pady=(2, 0)
        )
        ttk.Label(calib_frame, textvariable=self.y_axis_var, wraplength=220).pack(
            fill="x", pady=(2, 0)
        )

        capture_frame = ttk.LabelFrame(sidebar, text="Curves", padding=8)
        capture_frame.pack(fill="x", pady=(0, 8))
        ttk.Button(
            capture_frame, text="New Curve", command=self.start_new_curve
        ).pack(fill="x")
        ttk.Button(
            capture_frame, text="Stop Capture", command=self.stop_capture
        ).pack(fill="x", pady=(6, 0))
        ttk.Button(
            capture_frame, text="Undo Last Point", command=self.undo_last_point
        ).pack(fill="x", pady=(6, 0))
        ttk.Button(
            capture_frame, text="Delete Last Curve", command=self.delete_last_curve
        ).pack(fill="x", pady=(6, 0))
        ttk.Button(
            capture_frame, text="Clear Curves", command=self.clear_curves
        ).pack(fill="x", pady=(6, 0))
        ttk.Label(capture_frame, textvariable=self.active_curve_var).pack(
            fill="x", pady=(6, 0)
        )

        export_frame = ttk.LabelFrame(sidebar, text="Export", padding=8)
        export_frame.pack(fill="x", pady=(0, 8))
        ttk.Button(export_frame, text="Export CSV", command=self.export_csv).pack(
            fill="x"
        )

        status = ttk.Label(main, textvariable=self.status_var, anchor="w")
        status.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))

    def _bind_events(self) -> None:
        self.canvas.bind("<Button-1>", self.on_left_click)
        self.canvas.bind("<ButtonPress-2>", self.on_pan_start)
        self.canvas.bind("<B2-Motion>", self.on_pan_move)
        self.canvas.bind("<ButtonPress-3>", self.on_pan_start)
        self.canvas.bind("<B3-Motion>", self.on_pan_move)
        self.canvas.bind("<MouseWheel>", self.on_zoom)
        self.canvas.bind("<Button-4>", self.on_zoom)
        self.canvas.bind("<Button-5>", self.on_zoom)

    def status(self, message: str) -> None:
        self.status_var.set(message)

    def open_file(self) -> None:
        filetypes = [
            (
                "Image or PDF",
                "*.png *.jpg *.jpeg *.tif *.tiff *.bmp *.gif *.pdf",
            ),
            ("All files", "*.*"),
        ]
        path = filedialog.askopenfilename(title="Open image or PDF", filetypes=filetypes)
        if not path:
            return
        try:
            image = self.load_image(path)
        except Exception as exc:
            messagebox.showerror("Open failed", f"Unable to open file:\n{exc}")
            return

        self.image = image
        self.image_path = path
        self.image_size = self.image.size
        self.file_var.set(Path(path).name)
        self.reset_calibration()
        self.clear_curves()
        self.reset_view()
        self.fit_to_window()
        self.status("Image loaded. Calibrate axes to start digitizing.")
        self.render()

    def load_image(self, path: str) -> Image.Image:
        ext = Path(path).suffix.lower()
        if ext == ".pdf":
            return self.load_pdf(path)
        image = Image.open(path)
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGB")
        return image

    def load_pdf(self, path: str) -> Image.Image:
        if fitz is None:
            raise RuntimeError("PDF support requires PyMuPDF. Install it first.")

        doc = fitz.open(path)
        try:
            page_count = doc.page_count
            page_index = 0
            if page_count > 1:
                page_index = simpledialog.askinteger(
                    "Select page",
                    f"PDF has {page_count} pages. Enter page number (1-{page_count}):",
                    minvalue=1,
                    maxvalue=page_count,
                )
                if page_index is None:
                    raise RuntimeError("PDF open canceled.")
                page_index -= 1

            page = doc.load_page(page_index)
            zoom = self.pdf_dpi / 72.0
            matrix = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            return image
        finally:
            doc.close()

    def reset_view(self) -> None:
        if self.image is None:
            return
        self.zoom = 1.0
        self._last_zoom = None
        self.offset_x = 0
        self.offset_y = 0
        self.render()

    def fit_to_window(self) -> None:
        if self.image is None:
            return
        self.root.update_idletasks()
        canvas_w = self.canvas.winfo_width()
        canvas_h = self.canvas.winfo_height()
        if canvas_w <= 1 or canvas_h <= 1:
            return
        img_w, img_h = self.image_size
        zoom = min(canvas_w / img_w, canvas_h / img_h)
        self.zoom = max(zoom, 0.05)
        self._last_zoom = None
        self.offset_x = (canvas_w - img_w * self.zoom) / 2
        self.offset_y = (canvas_h - img_h * self.zoom) / 2
        self.render()

    def start_calibration(self) -> None:
        if self.image is None:
            self.status("Load an image before calibrating.")
            return
        self.mode = "calibrate_origin"
        self.status("Click the origin point (0, 0) on the axes.")

    def reset_calibration(self) -> None:
        self.origin = None
        self.x_axis = None
        self.y_axis = None
        self.x_value = None
        self.y_value = None
        self.mode = None
        self.origin_var.set("Origin: not set")
        self.x_axis_var.set("X axis: not set")
        self.y_axis_var.set("Y axis: not set")
        self.render()

    def start_new_curve(self) -> None:
        if self.image is None:
            self.status("Load an image before capturing curves.")
            return
        if not self.is_calibrated():
            self.status("Calibrate axes before capturing curves.")
            return
        curve = {
            "id": len(self.curves) + 1,
            "color": self.next_color(),
            "points": [],
        }
        self.curves.append(curve)
        self.active_curve = len(self.curves) - 1
        self.update_curve_status()
        self.status("Capturing points. Left click to add points.")
        self.render()

    def stop_capture(self) -> None:
        self.active_curve = None
        self.update_curve_status()
        self.status("Capture stopped.")
        self.render()

    def undo_last_point(self) -> None:
        if self.active_curve is None:
            self.status("No active curve to undo.")
            return
        points = self.curves[self.active_curve]["points"]
        if not points:
            self.status("Active curve has no points.")
            return
        points.pop()
        self.status("Removed last point.")
        self.render()

    def delete_last_curve(self) -> None:
        if not self.curves:
            self.status("No curves to delete.")
            return
        self.curves.pop()
        if self.active_curve is not None:
            if self.active_curve >= len(self.curves):
                self.active_curve = None
        self.update_curve_status()
        self.status("Deleted last curve.")
        self.render()

    def clear_curves(self) -> None:
        self.curves = []
        self.active_curve = None
        self.update_curve_status()
        self.render()

    def export_csv(self) -> None:
        if not self.curves:
            self.status("No curves to export.")
            return
        if not self.is_calibrated():
            self.status("Calibrate axes before exporting.")
            return
        path = filedialog.asksaveasfilename(
            title="Export CSV",
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
        )
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["curve_id", "point_index", "x", "y"])
            for curve in self.curves:
                for index, point in enumerate(curve["points"], start=1):
                    x_val, y_val = self.image_to_data(*point)
                    writer.writerow([curve["id"], index, x_val, y_val])
        self.status(f"Exported CSV: {os.path.basename(path)}")

    def update_curve_status(self) -> None:
        if self.active_curve is None:
            active = "none"
        else:
            active = str(self.curves[self.active_curve]["id"])
        self.active_curve_var.set(
            f"Curves: {len(self.curves)} | Active curve: {active}"
        )

    def next_color(self) -> str:
        color = self.colors[self.color_index % len(self.colors)]
        self.color_index += 1
        return color

    def is_calibrated(self) -> bool:
        if (
            self.origin is None
            or self.x_axis is None
            or self.y_axis is None
            or self.x_value is None
            or self.y_value is None
        ):
            return False
        det = self._axis_determinant()
        return abs(det) > 1e-8

    def _axis_determinant(self) -> float:
        ox, oy = self.origin
        ux = self.x_axis[0] - ox
        uy = self.x_axis[1] - oy
        vx = self.y_axis[0] - ox
        vy = self.y_axis[1] - oy
        return ux * vy - uy * vx

    def image_to_data(self, x_img: float, y_img: float) -> tuple[float, float]:
        if not self.is_calibrated():
            raise ValueError("Calibration incomplete.")
        ox, oy = self.origin
        ux = self.x_axis[0] - ox
        uy = self.x_axis[1] - oy
        vx = self.y_axis[0] - ox
        vy = self.y_axis[1] - oy
        det = ux * vy - uy * vx
        if abs(det) < 1e-8:
            raise ValueError("Calibration axes are colinear.")
        dx = x_img - ox
        dy = y_img - oy
        a = (dx * vy - dy * vx) / det
        b = (ux * dy - uy * dx) / det
        return a * self.x_value, b * self.y_value

    def on_left_click(self, event: tk.Event) -> None:
        if self.image is None:
            return
        img_point = self.canvas_to_image(event.x, event.y)
        if img_point is None:
            return
        if not self.point_in_image(*img_point):
            self.status("Click inside the image area.")
            return

        if self.mode == "calibrate_origin":
            self.origin = img_point
            self.origin_var.set(
                f"Origin: ({self.origin[0]:.1f}, {self.origin[1]:.1f}) px"
            )
            self.mode = "calibrate_x"
            self.status("Click a point on the X axis (non-zero value).")
        elif self.mode == "calibrate_x":
            if not self.origin:
                return
            if self.distance(self.origin, img_point) < 1.0:
                self.status("X axis point too close to origin.")
                return
            value = simpledialog.askfloat(
                "X axis value",
                "Enter the X value for the selected point:",
                parent=self.root,
            )
            if value is None:
                self.status("X value required. Click the X axis point again.")
                return
            if value == 0:
                messagebox.showerror(
                    "Invalid value", "X axis value must be non-zero."
                )
                return
            self.x_axis = img_point
            self.x_value = float(value)
            self.x_axis_var.set(
                f"X axis: {self.x_value:g} at ({self.x_axis[0]:.1f}, {self.x_axis[1]:.1f}) px"
            )
            self.mode = "calibrate_y"
            self.status("Click a point on the Y axis (non-zero value).")
        elif self.mode == "calibrate_y":
            if not self.origin:
                return
            if self.distance(self.origin, img_point) < 1.0:
                self.status("Y axis point too close to origin.")
                return
            value = simpledialog.askfloat(
                "Y axis value",
                "Enter the Y value for the selected point:",
                parent=self.root,
            )
            if value is None:
                self.status("Y value required. Click the Y axis point again.")
                return
            if value == 0:
                messagebox.showerror(
                    "Invalid value", "Y axis value must be non-zero."
                )
                return
            self.y_axis = img_point
            self.y_value = float(value)
            self.y_axis_var.set(
                f"Y axis: {self.y_value:g} at ({self.y_axis[0]:.1f}, {self.y_axis[1]:.1f}) px"
            )
            det = self._axis_determinant()
            if abs(det) < 1e-8:
                messagebox.showerror(
                    "Calibration error",
                    "Axis points are colinear. Please recalibrate.",
                )
                self.reset_calibration()
                return
            self.mode = None
            self.status("Calibration complete. Start a new curve to capture points.")
        else:
            if self.active_curve is None:
                self.status("Click New Curve to start capturing points.")
                return
            self.curves[self.active_curve]["points"].append(img_point)
            self.status("Point added.")

        self.render()

    def on_pan_start(self, event: tk.Event) -> None:
        if self.image is None:
            return
        self._pan_state = (event.x, event.y, self.offset_x, self.offset_y)

    def on_pan_move(self, event: tk.Event) -> None:
        if self.image is None or self._pan_state is None:
            return
        start_x, start_y, origin_x, origin_y = self._pan_state
        dx = event.x - start_x
        dy = event.y - start_y
        self.offset_x = origin_x + dx
        self.offset_y = origin_y + dy
        self.render()

    def on_zoom(self, event: tk.Event) -> None:
        if self.image is None:
            return
        if hasattr(event, "delta") and event.delta != 0:
            direction = 1 if event.delta > 0 else -1
        elif hasattr(event, "num"):
            direction = 1 if event.num == 4 else -1
        else:
            return

        factor = 1.1 if direction > 0 else 1 / 1.1
        new_zoom = self.zoom * factor
        new_zoom = max(0.05, min(new_zoom, 20.0))
        if abs(new_zoom - self.zoom) < 1e-6:
            return

        img_x = (event.x - self.offset_x) / self.zoom
        img_y = (event.y - self.offset_y) / self.zoom
        self.zoom = new_zoom
        self.offset_x = event.x - img_x * self.zoom
        self.offset_y = event.y - img_y * self.zoom
        self.render()

    def canvas_to_image(self, x: float, y: float) -> tuple[float, float] | None:
        if self.image is None:
            return None
        return (x - self.offset_x) / self.zoom, (y - self.offset_y) / self.zoom

    def image_to_canvas(self, x: float, y: float) -> tuple[float, float]:
        return x * self.zoom + self.offset_x, y * self.zoom + self.offset_y

    def point_in_image(self, x: float, y: float) -> bool:
        if self.image is None:
            return False
        w, h = self.image_size
        return 0 <= x <= w and 0 <= y <= h

    def distance(self, p1: tuple[float, float], p2: tuple[float, float]) -> float:
        dx = p1[0] - p2[0]
        dy = p1[1] - p2[1]
        return (dx * dx + dy * dy) ** 0.5

    def render(self) -> None:
        if self.image is None:
            self.canvas.delete("all")
            return
        self._update_image()
        self._draw_overlay()

    def _update_image(self) -> None:
        if self.image is None:
            return
        if self._last_zoom != self.zoom or self.tk_image is None:
            width = max(1, int(self.image_size[0] * self.zoom))
            height = max(1, int(self.image_size[1] * self.zoom))
            resized = self.image.resize((width, height), Image.LANCZOS)
            self.tk_image = ImageTk.PhotoImage(resized)
            self._last_zoom = self.zoom
            if self.image_id is None:
                self.image_id = self.canvas.create_image(
                    self.offset_x, self.offset_y, anchor="nw", image=self.tk_image
                )
            else:
                self.canvas.itemconfig(self.image_id, image=self.tk_image)
        if self.image_id is not None:
            self.canvas.coords(self.image_id, self.offset_x, self.offset_y)
            self.canvas.tag_lower(self.image_id)

    def _draw_overlay(self) -> None:
        self.canvas.delete("overlay")
        if self.origin:
            self.draw_marker(self.origin, "#00e5ff", "O")
        if self.x_axis:
            self.draw_marker(self.x_axis, "#00e5ff", "X")
        if self.y_axis:
            self.draw_marker(self.y_axis, "#00e5ff", "Y")
        if self.origin and self.x_axis:
            self.draw_line(self.origin, self.x_axis, "#00e5ff", dash=(4, 4))
        if self.origin and self.y_axis:
            self.draw_line(self.origin, self.y_axis, "#00e5ff", dash=(4, 4))

        for idx, curve in enumerate(self.curves):
            points = curve["points"]
            if not points:
                continue
            color = curve["color"]
            width = 3 if idx == self.active_curve else 2
            if len(points) >= 2:
                coords = []
                for point in points:
                    cx, cy = self.image_to_canvas(*point)
                    coords.extend([cx, cy])
                self.canvas.create_line(
                    *coords, fill=color, width=width, tags="overlay"
                )
            for point in points:
                self.draw_point(point, color, radius=3)

    def draw_marker(self, point: tuple[float, float], color: str, label: str) -> None:
        x, y = self.image_to_canvas(*point)
        radius = 4
        self.canvas.create_oval(
            x - radius,
            y - radius,
            x + radius,
            y + radius,
            outline=color,
            width=2,
            tags="overlay",
        )
        self.canvas.create_text(
            x + 6,
            y - 6,
            text=label,
            fill=color,
            anchor="nw",
            font=("TkDefaultFont", 10, "bold"),
            tags="overlay",
        )

    def draw_point(self, point: tuple[float, float], color: str, radius: int = 3) -> None:
        x, y = self.image_to_canvas(*point)
        self.canvas.create_oval(
            x - radius,
            y - radius,
            x + radius,
            y + radius,
            outline=color,
            fill=color,
            tags="overlay",
        )

    def draw_line(
        self,
        p1: tuple[float, float],
        p2: tuple[float, float],
        color: str,
        dash: tuple[int, int] | None = None,
    ) -> None:
        x1, y1 = self.image_to_canvas(*p1)
        x2, y2 = self.image_to_canvas(*p2)
        self.canvas.create_line(
            x1, y1, x2, y2, fill=color, dash=dash, tags="overlay"
        )


if __name__ == "__main__":
    root = tk.Tk()
    app = DigitizerApp(root)
    root.mainloop()

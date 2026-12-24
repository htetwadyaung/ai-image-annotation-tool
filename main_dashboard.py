"""
AI Image Annotation Review & Dataset Preparation Tool
Polished single-page CustomTkinter dashboard connected to local YOLO dataset services.

Install:
    pip install customtkinter pillow

Run:
    python app.py
"""
import logging
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont, ImageTk
from core.dataset_scanner import scan_dataset, read_class_names
from core.dataset_cleaner import split_dataset_by_issues
from core.report_generator import export_report

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

# ---------- Theme ----------
BG = "#EAF1FF"
WHITE = "#FFFFFF"
NAVY = "#10234D"
MUTED = "#657694"
BORDER = "#D8E3F8"
SOFT_BORDER = "#E5EEFF"
BLUE = "#1769F5"
BLUE_HOVER = "#0F56D3"
GREEN = "#0DB477"
RED = "#E9435B"
PURPLE = "#8247EF"
ORANGE = "#F59B24"
PALE_BLUE = "#F1F6FF"
PALE_GREEN = "#EFFBF6"
PALE_RED = "#FFF1F4"
PALE_PURPLE = "#F6F1FF"
SURFACE_ALT = "#F7FAFF"


def load_font(size, bold=False):
    candidates = (
        ["segoeui.ttf", "arial.ttf", "DejaVuSans-Bold.ttf"]
        if bold
        else ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"]
    )
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


class IconLoader:
    """Load pre-rendered, transparent Lucide PNG assets as reusable CTkImages."""

    def __init__(self, asset_dir=None):
        self.asset_dir = Path(asset_dir) if asset_dir else Path(__file__).resolve().parent / "assets" / "icons"
        self.cache = {}
        self.colors = {
            BLUE: "blue", GREEN: "green", RED: "red", PURPLE: "purple",
            ORANGE: "orange", WHITE: "white",
        }

    def load(self, name, color, size):
        color_key = self.colors.get(color.upper(), "blue")
        cache_key = (name, color_key, size)
        if cache_key in self.cache:
            return self.cache[cache_key]
        path = self.asset_dir / f"{name}-{color_key}.png"
        try:
            with Image.open(path) as source:
                icon = source.convert("RGBA")
        except (FileNotFoundError, OSError) as exc:
            logging.warning("Lucide icon asset unavailable: %s (%s)", path, exc)
            return None
        image = ctk.CTkImage(light_image=icon, dark_image=icon, size=(size, size))
        self.cache[cache_key] = image
        return image


class Dashboard(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("AI Image Annotation Review & Dataset Preparation Tool")
        self.geometry("1500x940")
        self.minsize(1080, 700)
        self.configure(fg_color=BG)

        self.dataset_path = ""
        self.image_dir = ""
        self.label_dir = ""
        self.result = None
        self.image_no = 0
        self.total_images = 0
        self.zoom = 1.0
        self.highlight_line = None
        self.preview_photo = None
        self.icon_refs = []
        self.icon_loader = IconLoader()
        self.metric_values = {}
        self.busy_operations = set()
        self.operation_buttons = {}
        self.operation_button_labels = {
            "scan": ("▶  Run Validation", "Scanning…"),
            "clean": ("Clean Dataset", "Cleaning…"),
            "report": ("Generate Report", "Exporting…"),
        }
        self.issue_items = []
        self.has_scan_result = False
        self.events = queue.Queue()
        self._resize_job = None

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.build_header()
        self.build_metrics()
        self.build_content()
        self.bind("<Configure>", self._on_window_resize)
        self.after(150, self._on_window_resize)
        self.after(100, self.poll_events)

    def icon_label(self, parent, kind, color, size=48, bg=None, radius=12):
        img = self.icon_loader.load(kind, color, size)
        if img is None:
            if bg:
                holder = ctk.CTkFrame(
                    parent, fg_color=bg, corner_radius=radius, width=size + 18, height=size + 18
                )
                holder.pack_propagate(False)
                return holder
            return ctk.CTkLabel(parent, text="", width=size, height=size)
        self.icon_refs.append(img)
        if bg:
            holder = ctk.CTkFrame(
                parent, fg_color=bg, corner_radius=radius, width=size + 18, height=size + 18
            )
            holder.pack_propagate(False)
            ctk.CTkLabel(holder, image=img, text="").place(relx=0.5, rely=0.5, anchor="center")
            return holder
        return ctk.CTkLabel(parent, image=img, text="")

    def set_operation_busy(self, operation, busy):
        if busy:
            self.busy_operations.add(operation)
        else:
            self.busy_operations.discard(operation)
        button = self.operation_buttons.get(operation)
        if button is not None:
            labels = self.operation_button_labels.get(operation)
            button.configure(
                state="disabled" if busy else "normal",
                text=labels[1] if busy and labels else labels[0] if labels else button.cget("text"),
            )
        if operation == "scan" and self.operation_buttons.get("dataset") is not None:
            self.operation_buttons["dataset"].configure(state="disabled" if busy else "normal")

    def panel(self, parent, **kwargs):
        options = {
            "fg_color": WHITE,
            "corner_radius": 16,
            "border_width": 1,
            "border_color": BORDER,
        }
        options.update(kwargs)
        return ctk.CTkFrame(parent, **options)

    def section_heading(self, parent, kind, text, color=BLUE, badge=None):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(13, 10))
        holder = self.icon_label(row, kind, color, 22)
        holder.pack(side="left", padx=(0, 9))
        ctk.CTkLabel(
            row, text=text, text_color=NAVY, font=ctk.CTkFont(size=17, weight="bold")
        ).pack(side="left")
        if badge:
            pill = ctk.CTkFrame(row, fg_color=PALE_BLUE, corner_radius=999, border_width=1, border_color=BORDER)
            pill.pack(side="right")
            badge_label = ctk.CTkLabel(
                pill, text=badge, text_color=MUTED, font=ctk.CTkFont(size=11, weight="bold")
            )
            badge_label.pack(padx=10, pady=2)
            if text == "Annotation Issues":
                self.issues_badge = badge_label
        return row

    @staticmethod
    def truncate_middle(text, max_len=42):
        if len(text) <= max_len:
            return text
        keep = (max_len - 3) // 2
        return f"{text[:keep]}...{text[-keep:]}"

    # ---------- Header ----------
    def build_header(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=22, pady=(16, 6))
        header.grid_columnconfigure(0, weight=1)

        left = ctk.CTkFrame(header, fg_color="transparent")
        left.grid(row=0, column=0, sticky="w")
        logo = self.icon_label(left, "scan-search", BLUE, 46)
        logo.pack(side="left", padx=(0, 13))
        text_box = ctk.CTkFrame(left, fg_color="transparent")
        text_box.pack(side="left")
        ctk.CTkLabel(
            text_box, text="Welcome Back!", text_color=NAVY, font=ctk.CTkFont(size=26, weight="bold")
        ).pack(anchor="w")
        ctk.CTkLabel(
            text_box,
            text="AI dataset review & quality overview",
            text_color=MUTED,
            font=ctk.CTkFont(size=13),
        ).pack(anchor="w", pady=(1, 0))

        right = ctk.CTkFrame(header, fg_color="transparent")
        right.grid(row=0, column=1, sticky="e")
        folder_icon = self.icon_loader.load("folder-open", BLUE, 20)
        if folder_icon is not None:
            self.icon_refs.append(folder_icon)
        btn = ctk.CTkButton(
            right,
            text="Select Dataset Folder",
            image=folder_icon,
            compound="left",
            command=self.select_folder,
            height=41,
            corner_radius=10,
            fg_color="#E6F0FF",
            hover_color="#D5E6FF",
            text_color=BLUE,
            border_width=1,
            border_color="#B9D2FF",
            font=ctk.CTkFont(size=13, weight="bold"),
        )
        self.operation_buttons["dataset"] = btn
        btn.pack(anchor="e")

        path_pill = ctk.CTkFrame(
            right, fg_color=WHITE, corner_radius=8, border_width=1, border_color=SOFT_BORDER
        )
        path_pill.pack(anchor="e", pady=(5, 0))
        self.path_label = ctk.CTkLabel(
            path_pill,
            text="No dataset selected",
            text_color=MUTED,
            font=ctk.CTkFont(size=11),
        )
        self.path_label.pack(padx=10, pady=2)

    # ---------- Summary cards ----------
    def build_metrics(self):
        wrap = ctk.CTkFrame(self, fg_color="transparent")
        wrap.grid(row=1, column=0, sticky="ew", padx=22, pady=(8, 12))
        for col in range(5):
            wrap.grid_columnconfigure(col, weight=1, uniform="metrics")

        cards = [
            ("images", "Total Images", BLUE, PALE_BLUE),
            ("tags", "Total Annotations", GREEN, PALE_GREEN),
            ("circle-check", "Valid Items", GREEN, PALE_GREEN),
            ("triangle-alert", "Issues Found", RED, PALE_RED),
            ("layers", "Total Classes", PURPLE, PALE_PURPLE),
        ]
        for i, (kind, label, color, tint) in enumerate(cards):
            card = self.panel(wrap, fg_color=tint)
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            card.grid_columnconfigure(1, weight=1)

            icon = self.icon_label(card, kind, color, 30, bg=WHITE, radius=11)
            icon.grid(row=0, column=0, rowspan=2, padx=(14, 11), pady=13)

            ctk.CTkLabel(
                card, text=label, text_color=MUTED, font=ctk.CTkFont(size=12, weight="bold")
            ).grid(row=0, column=1, sticky="sw", padx=(0, 12), pady=(12, 0))

            val_row = ctk.CTkFrame(card, fg_color="transparent")
            val_row.grid(row=1, column=1, sticky="nw", padx=(0, 12), pady=(1, 12))
            value_label = ctk.CTkLabel(val_row, text="—", text_color=NAVY,
                                       font=ctk.CTkFont(size=21, weight="bold"))
            value_label.pack(side="left")
            self.metric_values[label] = value_label

    # ---------- Main layout ----------
    def build_content(self):
        main = ctk.CTkFrame(self, fg_color="transparent")
        self.main_content = main
        main.grid(row=2, column=0, sticky="nsew", padx=22, pady=(0, 18))
        main.grid_columnconfigure(0, weight=70, uniform="dashboard-columns")
        main.grid_columnconfigure(1, weight=30, uniform="dashboard-columns")
        main.grid_rowconfigure(0, weight=6, uniform="dashboard-rows")
        main.grid_rowconfigure(1, weight=4, uniform="dashboard-rows")

        self.build_preview(main)
        self.build_issues(main)
        self.right_stack = ctk.CTkFrame(main, fg_color="transparent")
        self.right_stack.grid(row=0, column=1, rowspan=2, sticky="nsew", padx=(8, 0))
        self.right_stack.grid_columnconfigure(0, weight=1)
        self.right_stack.grid_rowconfigure(0, weight=6, uniform="right-panel-rows")
        self.right_stack.grid_rowconfigure(1, weight=4, uniform="right-panel-rows")
        self.build_validation(self.right_stack)
        self.build_dataset_info(self.right_stack)

    def _on_window_resize(self, event=None):
        if (event is not None and event.widget is not self) or not hasattr(self, "main_content"):
            return
        self.main_content.grid_columnconfigure(0, weight=70, uniform="dashboard-columns")
        self.main_content.grid_columnconfigure(1, weight=30, uniform="dashboard-columns")
        if hasattr(self, "dataset_details"):
            try:
                scale = self._get_widget_scaling()
            except (AttributeError, tk.TclError):
                return
            actual_width = self.winfo_width()
            window_width = actual_width / scale if scale else actual_width
            right_width = max(250, int((window_width - 80) * 0.30))
            self.dataset_details.configure(
                width=max(210, right_width - 50), wraplength=max(210, right_width - 62)
            )

    # ---------- Preview ----------
    def build_preview(self, main):
        panel = self.panel(main)
        panel.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 8))
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(1, weight=1)

        toolbar = ctk.CTkFrame(panel, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", padx=14, pady=(11, 8))
        toolbar.grid_columnconfigure(0, weight=1)

        title = ctk.CTkFrame(toolbar, fg_color="transparent")
        title.grid(row=0, column=0, sticky="w")
        self.icon_label(title, "image", BLUE, 23).pack(side="left", padx=(0, 8))
        ctk.CTkLabel(
            title, text="Image Preview", text_color=NAVY, font=ctk.CTkFont(size=17, weight="bold")
        ).pack(side="left")
        self.counter_badge = ctk.CTkLabel(
            title,
            text=f"  {self.image_no} / {self.total_images}",
            text_color=MUTED,
            font=ctk.CTkFont(size=12, weight="bold"),
        )
        self.counter_badge.pack(side="left", padx=(6, 0))

        actions = ctk.CTkFrame(toolbar, fg_color="transparent")
        actions.grid(row=0, column=1, sticky="e")
        for text, command in [
            ("← Prev", self.previous_image),
            ("Next →", self.next_image),
            ("＋", lambda: self.change_zoom(1.2)),
            ("－", lambda: self.change_zoom(0.83)),
            ("Fit", self.fit_image),
        ]:
            ctk.CTkButton(
                actions,
                text=text,
                width=64 if len(text) <= 4 else 76,
                height=31,
                corner_radius=8,
                fg_color="#F4F7FF",
                hover_color="#E4ECFF",
                text_color=NAVY,
                border_width=1,
                border_color=BORDER,
                font=ctk.CTkFont(size=12, weight="bold"),
                command=command,
            ).pack(side="left", padx=2)

        body = ctk.CTkFrame(panel, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=14, pady=(0, 14))
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(0, weight=1)

        self.preview_host = ctk.CTkFrame(body, fg_color="#E8EEF8", corner_radius=12)
        self.preview_host.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.preview_canvas = tk.Canvas(self.preview_host, bg="#E8EEF8", highlightthickness=0, bd=0)
        self.preview_canvas.pack(fill="both", expand=True, padx=8, pady=8)
        self.preview_canvas.create_text(300, 150, text="Select image and label folders to begin",
                                        fill=MUTED, font=("Segoe UI", 13), tags="empty_message")
        self.preview_canvas.bind("<Configure>", self._schedule_preview_redraw)
        self.preview_canvas.bind("<ButtonPress-1>", self._preview_pan_start)
        self.preview_canvas.bind("<B1-Motion>", self._preview_pan_move)
        self.preview_canvas.bind("<Control-MouseWheel>", self._preview_wheel_zoom)

        info = self.panel(body, fg_color=SURFACE_ALT, width=192)
        info.grid(row=0, column=1, sticky="ns")
        info.pack_propagate(False)

        ctk.CTkLabel(
            info, text="Image Info", text_color=NAVY, font=ctk.CTkFont(size=15, weight="bold")
        ).pack(anchor="w", padx=14, pady=(14, 10))

        self.meta_values = {}
        for k in ("File", "Size", "Boxes"):
            r = ctk.CTkFrame(info, fg_color="transparent")
            r.pack(fill="x", padx=14, pady=3)
            ctk.CTkLabel(r, text=k, text_color=MUTED, font=ctk.CTkFont(size=12)).pack(side="left")
            value_label = ctk.CTkLabel(r, text="—", text_color=NAVY, font=ctk.CTkFont(size=12, weight="bold"))
            value_label.pack(side="right")
            self.meta_values[k] = value_label

        ctk.CTkFrame(info, height=1, fg_color=BORDER).pack(fill="x", padx=14, pady=12)
        ctk.CTkLabel(
            info, text="Labels", text_color=NAVY, font=ctk.CTkFont(size=14, weight="bold")
        ).pack(anchor="w", padx=14, pady=(0, 6))

        self.labels_box = ctk.CTkFrame(info, fg_color="transparent")
        self.labels_box.pack(fill="x", padx=14)

    def _schedule_preview_redraw(self, _event):
        if self._resize_job:
            try:
                self.after_cancel(self._resize_job)
            except tk.TclError:
                pass
        self._resize_job = self.after(100, self.render_preview)

    def _preview_pan_start(self, event):
        self.preview_canvas.scan_mark(event.x, event.y)

    def _preview_pan_move(self, event):
        self.preview_canvas.scan_dragto(event.x, event.y, gain=1)

    def _preview_wheel_zoom(self, event):
        self.change_zoom(1.12 if event.delta > 0 else 0.89)
        return "break"

    # ---------- Validation ----------
    def build_validation(self, main):
        panel = self.panel(main)
        panel.grid(row=0, column=0, sticky="nsew", pady=(0, 8))
        heading = self.section_heading(panel, "shield-check", "Validation Results", BLUE)
        for widget in heading.winfo_children():
            if isinstance(widget, ctk.CTkLabel) and widget.cget("text") == "Validation Results":
                widget.configure(font=ctk.CTkFont(size=19, weight="bold"))
        self.validation_state = ctk.CTkLabel(
            heading, text="Waiting", text_color=MUTED, fg_color=PALE_BLUE,
            corner_radius=999, font=ctk.CTkFont(size=13, weight="bold"),
        )
        self.validation_state.pack(side="right", padx=(8, 0), pady=1)

        area = ctk.CTkFrame(panel, fg_color="transparent")
        area.pack(fill="both", expand=True, padx=16, pady=(0, 6))
        area.grid_columnconfigure(0, weight=1)
        area.grid_columnconfigure(1, weight=1)

        ring_img = self.make_ring(168, 0.0)
        self.ring_image = ring_img
        self.ring_label = ctk.CTkLabel(area, image=ring_img, text="")
        self.ring_label.grid(row=0, column=0, padx=(0, 8), pady=6)

        legend = ctk.CTkFrame(area, fg_color="transparent")
        legend.grid(row=0, column=1, sticky="w")
        legend.grid_columnconfigure(1, weight=1)
        self.valid_item_count = None
        self.invalid_item_count = None
        for row_index, (dot_color, label, count) in enumerate([
            (GREEN, "Valid Items", "0"), (RED, "Invalid Items", "0")
        ]):
            row = ctk.CTkFrame(legend, fg_color="transparent")
            row.grid(row=row_index, column=0, columnspan=3, sticky="ew", pady=6)
            row.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(row, text="●", text_color=dot_color, font=ctk.CTkFont(size=14)).grid(
                row=0, column=0, sticky="w", padx=(0, 7)
            )
            ctk.CTkLabel(
                row, text=label, text_color=MUTED, font=ctk.CTkFont(size=13), justify="left"
            ).grid(row=0, column=1, sticky="w")
            count_label = ctk.CTkLabel(row, text=count, text_color=NAVY, font=ctk.CTkFont(size=18, weight="bold"))
            count_label.grid(row=0, column=2, sticky="e", padx=(8, 0))
            if label == "Valid Items": self.valid_item_count = count_label
            else: self.invalid_item_count = count_label

        notice = ctk.CTkFrame(
            area, fg_color="#E4F9F0", corner_radius=11, border_width=1, border_color="#A8EBD1"
        )
        notice.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 10))
        self.validation_notice = ctk.CTkLabel(
            notice, text="Choose dataset folders to run validation.", text_color="#075D43",
            wraplength=370, justify="left", font=ctk.CTkFont(size=14, weight="bold"))
        self.validation_notice.pack(anchor="w", padx=12, pady=10)

        self.operation_buttons["scan"] = ctk.CTkButton(
            panel,
            text="▶  Run Validation",
            height=42,
            corner_radius=10,
            fg_color=BLUE,
            hover_color=BLUE_HOVER,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self.run_validation,
        )
        self.operation_buttons["scan"].pack(fill="x", padx=16, pady=(0, 15))

    @staticmethod
    def make_ring(size, percent):
        scale = 2
        s = size * scale
        im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        pad = 14
        box = (pad, pad, s - pad, s - pad)
        lw = 24
        d.arc(box, -90, 270, fill="#F3DCE3", width=lw)
        d.arc(box, -90, -90 + 360 * percent, fill=GREEN, width=lw)

        f_big = load_font(44, bold=True)
        f_sub = load_font(22, bold=False)
        d.text((s // 2, s // 2 - 14), f"{percent * 100:.1f}%", fill=NAVY, anchor="mm", font=f_big)
        d.text((s // 2, s // 2 + 26), "Valid", fill=MUTED, anchor="mm", font=f_sub)

        ring = im.resize((size, size), Image.Resampling.LANCZOS)
        return ctk.CTkImage(light_image=ring, dark_image=ring, size=(size, size))

    # ---------- Issues table ----------
    def build_issues(self, main):
        panel = self.panel(main)
        panel.grid(row=1, column=0, sticky="nsew", padx=(0, 8), pady=(8, 0))
        self.section_heading(panel, "circle-alert", "Annotation Issues", ORANGE, badge="0 found")

        frame = ctk.CTkFrame(panel, fg_color=WHITE, corner_radius=10, border_width=1, border_color=SOFT_BORDER)
        frame.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)

        header = ctk.CTkFrame(frame, fg_color="transparent", corner_radius=0)
        header.grid(row=0, column=0, sticky="ew", padx=9, pady=(9, 4))
        self.issue_column_specs = (("#", 5), ("Image", 23), ("Issue Type", 17), ("Details", 34), ("Severity", 11), ("Action", 10))
        for column, (label, weight) in enumerate(self.issue_column_specs):
            header.grid_columnconfigure(column, weight=weight, uniform="issue-columns")
            ctk.CTkLabel(
                header, text=label.upper(), text_color=MUTED,
                font=ctk.CTkFont(size=12, weight="bold"), anchor="center",
            ).grid(row=0, column=column, sticky="ew", padx=7, pady=(5, 7))
        ctk.CTkFrame(header, height=1, fg_color="#E2E8F0", corner_radius=0).grid(
            row=1, column=0, columnspan=len(self.issue_column_specs), sticky="ew"
        )

        self.issue_rows = ctk.CTkFrame(frame, fg_color=WHITE, corner_radius=0)
        self.issue_rows.grid(row=1, column=0, sticky="nsew", padx=4, pady=(0, 4))
        self.issue_rows.grid_columnconfigure(0, weight=1)

        pagination = ctk.CTkFrame(frame, fg_color="transparent")
        pagination.grid(row=2, column=0, sticky="e", padx=10, pady=(0, 7))
        self.issue_page_size = 3
        self.issue_page = 0
        self.issue_page_label = ctk.CTkLabel(
            pagination, text="0 issues", text_color=MUTED, font=ctk.CTkFont(size=11)
        )
        self.issue_page_label.pack(side="left", padx=(0, 9))
        self.issue_previous_icon = self.icon_loader.load("chevron-left", NAVY, 16)
        self.issue_next_icon = self.icon_loader.load("chevron-right", NAVY, 16)
        for icon in (self.issue_previous_icon, self.issue_next_icon):
            if icon is not None:
                self.icon_refs.append(icon)
        self.issue_previous_button = ctk.CTkButton(
            pagination, text="", image=self.issue_previous_icon, width=32, height=28, corner_radius=7,
            fg_color="#F1F6FF", hover_color="#E2EBFB", text_color=NAVY,
            border_width=1, border_color=BORDER, font=ctk.CTkFont(size=11, weight="bold"),
            command=self.previous_issue_page, state="disabled",
        )
        self.issue_previous_button.pack(side="left", padx=3)
        self.issue_next_button = ctk.CTkButton(
            pagination, text="", image=self.issue_next_icon, width=32, height=28, corner_radius=7,
            fg_color="#F1F6FF", hover_color="#E2EBFB", text_color=NAVY,
            border_width=1, border_color=BORDER, font=ctk.CTkFont(size=11, weight="bold"),
            command=self.next_issue_page, state="disabled",
        )
        self.issue_next_button.pack(side="left")
        self.render_issue_rows()

    def previous_issue_page(self):
        if self.issue_page > 0:
            self.issue_page -= 1
            self.render_issue_rows()

    def next_issue_page(self):
        max_page = max(0, (len(self.issue_items) - 1) // self.issue_page_size)
        if self.issue_page < max_page:
            self.issue_page += 1
            self.render_issue_rows()

    @staticmethod
    def issue_severity(issue_type):
        if issue_type in {
            "unknown_class_id", "negative_class_id", "non_numeric",
            "non_integer_class_id", "corrupted_image", "unreadable_label",
        }:
            return "High"
        if issue_type in {
            "coordinate_range", "invalid_box_size", "box_outside_image",
            "missing_label", "missing_image",
        }:
            return "Medium"
        return "Low"

    def render_issue_rows(self):
        if not hasattr(self, "issue_rows"):
            return
        for widget in self.issue_rows.winfo_children():
            widget.destroy()
        self.issue_thumb_cache = {}
        total = len(self.issue_items)
        max_page = max(0, (total - 1) // self.issue_page_size)
        self.issue_page = min(self.issue_page, max_page)
        start = self.issue_page * self.issue_page_size
        page_items = self.issue_items[start:start + self.issue_page_size]
        if total:
            self.issue_page_label.configure(
                text=f"{start + 1}–{min(start + self.issue_page_size, total)} of {total}"
            )
        else:
            self.issue_page_label.configure(text="0 issues")
        self.issue_previous_button.configure(state="normal" if self.issue_page > 0 else "disabled")
        self.issue_next_button.configure(state="normal" if self.issue_page < max_page else "disabled")
        if not total:
            ctk.CTkLabel(
                self.issue_rows,
                text=("No issues found in the scanned dataset." if self.has_scan_result
                      else "Select a dataset and run validation to see issues."),
                text_color=MUTED, font=ctk.CTkFont(size=12),
            ).grid(row=0, column=0, sticky="ew", padx=12, pady=20)
            return

        filtered = []
        for index, issue in enumerate(page_items, start=start):
            issue_name = issue["issue_type"].replace("_", " ").title()
            filtered.append((index, issue, issue_name))
        self.visible_issue_items = filtered

        for visible_index, (issue_index, issue, issue_name) in enumerate(filtered):
            severity = self.issue_severity(issue["issue_type"])
            severity_colors = {
                "High": (PALE_RED, RED),
                "Medium": ("#FFF5E8", "#B96508"),
                "Low": (PALE_BLUE, BLUE),
            }
            badge_bg, badge_fg = severity_colors[severity]
            row = ctk.CTkFrame(
                self.issue_rows,
                fg_color=WHITE if visible_index % 2 == 0 else "#F8FAFF",
                corner_radius=7,
            )
            row.grid(row=visible_index, column=0, sticky="ew", padx=3, pady=2)
            for column, (_, weight) in enumerate(self.issue_column_specs):
                row.grid_columnconfigure(column, weight=weight, uniform="issue-columns")
            values = (
                (str(issue_index + 1), 0, False),
                (issue.get("image_filename", "—"), 1, False),
                (issue_name, 2, True),
                (issue.get("details", ""), 3, False),
            )
            for value, column, bold in values:
                ctk.CTkLabel(
                    row, text=value, text_color=NAVY if bold else "#33466B",
                    font=ctk.CTkFont(size=11, weight="bold" if bold else "normal"),
                    anchor="center", justify="center", wraplength=280 if column == 3 else 180,
                ).grid(row=0, column=column, sticky="nsew", padx=7, pady=4)
            badge = ctk.CTkFrame(row, fg_color=badge_bg, corner_radius=999)
            badge.grid(row=0, column=4, sticky="nsew", padx=5, pady=4)
            ctk.CTkLabel(
                badge, text=severity, text_color=badge_fg,
                font=ctk.CTkFont(size=10, weight="bold"),
            ).pack(expand=True, padx=9, pady=2)
            view_icon = self.icon_loader.load("chevron-right", BLUE, 13)
            ctk.CTkButton(
                row, text="View", image=view_icon, compound="right", width=66, height=27, corner_radius=7,
                fg_color="transparent", hover_color="#EEF4FF", text_color=BLUE,
                border_width=1, border_color=BORDER,
                font=ctk.CTkFont(size=11, weight="bold"),
                command=lambda idx=issue_index: self.view_issue(idx),
            ).grid(row=0, column=5, sticky="nsew", padx=6, pady=3)

    # ---------- Dataset information ----------
    def build_dataset_info(self, main):
        panel = self.panel(main)
        panel.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        self.section_heading(panel, "database", "Dataset Information", BLUE)

        body = ctk.CTkFrame(panel, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=16, pady=(0, 14))

        meta_box = ctk.CTkFrame(
            body, fg_color=SURFACE_ALT, corner_radius=11, border_width=1, border_color=SOFT_BORDER
        )
        meta_box.pack(fill="x", pady=(0, 12))
        self.dataset_details = ctk.CTkLabel(
            meta_box,
            text="Images: —\nLabels: —\nFormat: YOLO (.txt)  |  Classes: 0",
            justify="left",
            anchor="w",
            text_color=NAVY,
            font=ctk.CTkFont(size=12),
            width=320,
            wraplength=295,
        )
        self.dataset_details.pack(fill="x", padx=12, pady=10)

        prog_header = ctk.CTkFrame(body, fg_color="transparent")
        prog_header.pack(fill="x")
        ctk.CTkLabel(
            prog_header, text="Validation Progress", text_color=NAVY, font=ctk.CTkFont(size=13, weight="bold")
        ).pack(side="left")
        self.progress_label = ctk.CTkLabel(prog_header, text="0%", text_color=BLUE,
                                           font=ctk.CTkFont(size=13, weight="bold"))
        self.progress_label.pack(side="right")

        self.validation_progress = ctk.CTkProgressBar(
            body, height=12, progress_color=BLUE, fg_color="#DCE6F8", corner_radius=6
        )
        self.validation_progress.pack(fill="x", pady=(7, 14))
        self.validation_progress.set(0.0)

        clean_icon = self.icon_loader.load("sparkles", WHITE, 19)
        if clean_icon is not None:
            self.icon_refs.append(clean_icon)
        self.operation_buttons["clean"] = ctk.CTkButton(
            body,
            text="Clean Dataset",
            image=clean_icon,
            compound="left",
            height=40,
            corner_radius=10,
            fg_color=GREEN,
            hover_color="#07945D",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.clean_dataset,
        )
        self.operation_buttons["clean"].pack(fill="x", side="bottom")

    # ---------- Dataset selection and backend actions ----------
    def select_folder(self):
        folder = filedialog.askdirectory(title="Select dataset folder (or image folder)")
        if not folder:
            return
        root = Path(folder)
        images = root / "images" if (root / "images").is_dir() else root
        labels = root / "labels" if (root / "labels").is_dir() else None
        if labels is None:
            selected = filedialog.askdirectory(title="Select matching YOLO .txt label folder")
            if not selected:
                messagebox.showinfo("Labels not selected", "Choose the label folder to finish selecting this dataset.")
                return
            labels = Path(selected)
        if not images.is_dir() or not labels.is_dir():
            messagebox.showerror("Invalid folders", "Both selected image and label folders must exist.")
            return
        self.dataset_path = folder
        self.image_dir = str(images)
        self.label_dir = str(labels)
        self.path_label.configure(text=self.truncate_middle(f"Images: {images} | Labels: {labels}"))
        self.dataset_details.configure(text=f"Images: {images}\nLabels: {labels}\nFormat: YOLO detection (.txt)\nClasses: reading configuration…")
        self.run_validation()

    def run_validation(self):
        if "scan" in self.busy_operations:
            return
        if not self.image_dir or not Path(self.image_dir).is_dir() or not self.label_dir or not Path(self.label_dir).is_dir():
            messagebox.showwarning("Select dataset", "Select an image folder and its matching YOLO label folder first.")
            return
        self.set_operation_busy("scan", True)
        self.validation_progress.set(0)
        self.progress_label.configure(text="0%")
        self.validation_notice.configure(text="Scanning images and validating annotations…")
        self.validation_state.configure(text="Scanning", text_color=BLUE, fg_color=PALE_BLUE)
        self.set_status("Validation running")

        def worker():
            try:
                candidates = [Path(self.dataset_path) / "data.yaml",
                              Path(self.image_dir).parent / "data.yaml",
                              Path(self.label_dir).parent / "data.yaml"]
                config = next((path for path in candidates if path.is_file()), None)
                class_file_candidates = [
                    Path(self.label_dir) / "classes.txt",
                    Path(self.label_dir).parent / "classes.txt",
                    Path(self.image_dir) / "classes.txt",
                    Path(self.image_dir).parent / "classes.txt",
                ]
                classes_file = next((path for path in class_file_candidates if path.is_file()), None)
                names = read_class_names(config, classes_file=classes_file)
                result = scan_dataset(
                    self.image_dir, self.label_dir, class_names=names,
                    progress=lambda current, total, item: self.events.put(("progress", current, total, item)))
                self.events.put(("scan_result", result))
            except Exception as exc:
                logging.exception("Dataset validation failed")
                self.events.put(("error", "scan", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def poll_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                if event[0] == "progress":
                    _, current, total, item = event
                    value = current / total if total else 0
                    self.validation_progress.set(value)
                    self.progress_label.configure(text=f"{int(value * 100)}%")
                    self.validation_state.configure(text="Scanning", text_color=BLUE, fg_color=PALE_BLUE)
                    self.set_status(f"Scanning {current}/{total}: {Path(item).name}")
                elif event[0] == "scan_result":
                    self.result = event[1]
                    try:
                        self.display_result()
                        self.validation_progress.set(1)
                        self.progress_label.configure(text="100%")
                        self.set_status("Validation completed")
                    finally:
                        self.set_operation_busy("scan", False)
                elif event[0] == "clean_result":
                    self.set_operation_busy("clean", False)
                    summary = event[1]
                    self.clear_dataset_state()
                    self.set_status("Dataset export complete; dashboard cleared")
                    messagebox.showinfo(
                        "Dataset export complete",
                        f"Valid set: {summary['valid_images']} images, {summary['valid_labels']} labels\n"
                        f"Review set: {summary['review_images']} images, {summary['review_labels']} labels\n\n"
                        f"Output folder:\n{summary['output_dir']}\n\n"
                        "The dashboard has been cleared. Source files were left unchanged.",
                    )
                elif event[0] == "report_result":
                    self.set_operation_busy("report", False)
                    self.set_status("Report exported")
                    messagebox.showinfo("Report exported", str(event[1]))
                elif event[0] == "error":
                    if len(event) == 3:
                        self.set_operation_busy(event[1], False)
                        if event[1] == "scan":
                            self.validation_state.configure(text="Failed", text_color=RED, fg_color=PALE_RED)
                            self.validation_notice.configure(
                                text="Validation failed. Review the error message and try again.",
                                text_color=RED,
                            )
                    self.set_status("Operation failed")
                    messagebox.showerror("Operation failed", event[-1])
        except queue.Empty:
            pass
        self.after(100, self.poll_events)

    def display_result(self):
        result = self.result
        self.has_scan_result = True
        self.total_images = result["total_images"]
        self.image_no = 1 if self.total_images else 0
        total_annotations = result["valid_annotations"] + result["invalid_annotations"]
        total_items = result.get("total_items", result["total_images"])
        invalid_items = result.get("invalid_items", result["invalid_files"])
        valid_items = max(0, total_items - invalid_items)
        valid_percent = valid_items / total_items if total_items else 0
        issues = list(result["issues"])
        for image in result["missing_labels"]:
            issues.append({"image_filename": Path(image).name, "line_number": None, "issue_type": "missing_label", "details": "Matching label file is missing."})
        for label in result["missing_images"]:
            issues.append({"image_filename": Path(label).name, "line_number": None, "issue_type": "missing_image", "details": "No matching image was found."})
        for broken in result["corrupted_images"]:
            issues.append({"image_filename": Path(broken["image_filename"]).name, "line_number": None, "issue_type": "corrupted_image", "details": "Image cannot be opened."})
        issue_count = len(issues)
        self.issue_items = issues
        self.issue_page = 0
        self.issues_badge.configure(text=f"{issue_count} found")
        self.metric_values["Total Images"].configure(text=f"{result['total_images']:,}")
        self.metric_values["Total Annotations"].configure(text=f"{total_annotations:,}")
        self.metric_values["Valid Items"].configure(text=f"{valid_items:,}")
        self.metric_values["Issues Found"].configure(text=f"{issue_count:,}")
        self.metric_values["Total Classes"].configure(text=f"{len(result['class_distribution']):,}")
        self.valid_item_count.configure(text=f"{valid_items:,}")
        self.invalid_item_count.configure(text=f"{invalid_items:,}")
        ring = self.make_ring(168, valid_percent)
        self.ring_image = ring
        self.ring_label.configure(image=ring)
        self.validation_state.configure(
            text="Complete", text_color=GREEN, fg_color=PALE_GREEN
        )
        if issue_count:
            self.validation_notice.master.configure(
                fg_color=PALE_RED, border_color="#F4B9C3"
            )
            self.validation_notice.configure(
                text=(
                    f"Dataset validity: {valid_percent:.1%} "
                    f"({valid_items:,}/{total_items:,} items). "
                    f"Needs review: {invalid_items:,} invalid item(s), {issue_count:,} issue(s)."
                ),
                text_color="#8F1D35",
            )
        else:
            self.validation_notice.master.configure(
                fg_color="#E4F9F0", border_color="#A8EBD1"
            )
            self.validation_notice.configure(
                text=(
                    f"Dataset validity: {valid_percent:.1%} "
                    f"({valid_items:,}/{total_items:,} items). "
                    "No dataset issues found."
                ),
                text_color="#075D43",
            )
        image_path = self.truncate_middle(result["image_dir"], 48)
        label_path = self.truncate_middle(result["label_dir"], 48)
        empty_count = len(result.get("empty_labels", []))
        self.dataset_details.configure(
            text=(
                f"Images: {result['total_images']:,}  |  Labels: {result['total_labels']:,}\n"
                f"Classes: {len(result['class_distribution'])}  |  Empty labels: {empty_count}\n"
                f"Format: YOLO (.txt)\nImage folder: {image_path}\nLabel folder: {label_path}"
            )
        )
        self.render_issue_rows()
        self.counter_badge.configure(text=f"  {self.image_no} / {self.total_images}")
        self.render_preview()

    def clear_dataset_state(self):
        """Remove loaded scan data from the dashboard after a successful export."""
        self.dataset_path = ""
        self.image_dir = ""
        self.label_dir = ""
        self.result = None
        self.issue_items = []
        self.issue_page = 0
        self.has_scan_result = False
        self.image_no = 0
        self.total_images = 0
        self.zoom = 1.0
        self.highlight_line = None
        self.selected_issue_index = None

        self.path_label.configure(text="No dataset selected")
        self.counter_badge.configure(text="  0 / 0")
        self.issues_badge.configure(text="0 found")
        self.dataset_details.configure(
            text="Images: —  |  Labels: —\nClasses: —  |  Empty labels: —\n"
                 "Format: YOLO (.txt)\nSelect a dataset folder to begin."
        )
        for label in self.metric_values.values():
            label.configure(text="—")
        self.valid_item_count.configure(text="0")
        self.invalid_item_count.configure(text="0")
        self.validation_state.configure(text="Waiting", text_color=MUTED, fg_color=PALE_BLUE)
        self.validation_notice.configure(
            text="Choose dataset folders to run validation.", text_color="#075D43"
        )
        self.validation_notice.master.configure(
            fg_color="#E4F9F0", border_color="#A8EBD1"
        )
        self.progress_label.configure(text="0%")
        self.validation_progress.set(0.0)
        self.ring_image = self.make_ring(168, 0.0)
        self.ring_label.configure(image=self.ring_image)
        self.preview_photo = None
        for value_label in self.meta_values.values():
            value_label.configure(text="—")
        for widget in self.labels_box.winfo_children():
            widget.destroy()

        self.render_issue_rows()
        self.render_preview()

    def render_preview(self):
        self._resize_job = None
        canvas = self.preview_canvas
        canvas_width = canvas.winfo_width()
        canvas_height = canvas.winfo_height()
        if canvas_width <= 1 or canvas_height <= 1:
            self._resize_job = self.after(50, self.render_preview)
            return
        canvas.delete("all")
        canvas.configure(scrollregion=(0, 0, canvas_width, canvas_height))
        canvas.xview_moveto(0)
        canvas.yview_moveto(0)
        if not self.result or not self.result["images"]:
            canvas.create_text(max(100, canvas.winfo_width() // 2), max(80, canvas.winfo_height() // 2),
                               text="Select image and label folders to begin" if not self.result else "No readable image available",
                               fill=MUTED, font=("Segoe UI", 13))
            return
        self.image_no = max(1, min(self.image_no, self.total_images))
        row = self.result["images"][self.image_no - 1]
        self.counter_badge.configure(text=f"  {self.image_no} / {self.total_images}")
        try:
            image = Image.open(row["image"]).convert("RGB")
            width, height = image.size
            draw = ImageDraw.Draw(image)
            names = self.result.get("class_names") or []
            colors = [BLUE, GREEN, RED, PURPLE, ORANGE, "#0C9BBC"]
            for box in row["validation"]["annotations"]:
                x1 = (box["x_center"] - box["width"] / 2) * width
                y1 = (box["y_center"] - box["height"] / 2) * height
                x2 = (box["x_center"] + box["width"] / 2) * width
                y2 = (box["y_center"] + box["height"] / 2) * height
                is_highlighted = box["line_number"] == self.highlight_line
                color = "#F04452" if is_highlighted else colors[box["class_id"] % len(colors)]
                draw.rectangle(
                    (x1, y1, x2, y2), outline=color,
                    width=max(3, width // 420) + (2 if is_highlighted else 0),
                )
                name = names[box["class_id"]] if 0 <= box["class_id"] < len(names) else f"class {box['class_id']}"
                label = name
                label_font = load_font(max(14, min(28, width // 100)), bold=True)
                text_box = draw.textbbox((0, 0), label, font=label_font)
                label_width = text_box[2] - text_box[0]
                label_height = text_box[3] - text_box[1]
                label_x = min(max(0, x1), max(0, width - label_width - 12))
                label_y = max(0, y1 - label_height - 12)
                draw.rounded_rectangle(
                    (label_x, label_y, label_x + label_width + 12, label_y + label_height + 8),
                    radius=max(3, width // 500), fill=color,
                )
                draw.text((label_x + 6, label_y + 3), label, fill=WHITE, font=label_font)
            max_w = max(1, canvas_width - 20)
            max_h = max(1, canvas_height - 20)
            scale = min(max_w / width, max_h / height) * self.zoom
            size = (max(1, int(width * scale)), max(1, int(height * scale)))
            image = image.resize(size, Image.Resampling.LANCZOS)
            self.preview_photo = ImageTk.PhotoImage(image)
            canvas_x = size[0] // 2 if size[0] > canvas_width else canvas_width // 2
            canvas_y = size[1] // 2 if size[1] > canvas_height else canvas_height // 2
            canvas.configure(scrollregion=(0, 0, max(canvas_width, size[0]), max(canvas_height, size[1])))
            canvas.create_image(canvas_x, canvas_y,
                                image=self.preview_photo, anchor="center", tags="preview_image")
            canvas.xview_moveto(max(0, (size[0] - canvas_width) / (2 * size[0])))
            canvas.yview_moveto(max(0, (size[1] - canvas_height) / (2 * size[1])))
            self.meta_values["File"].configure(text=Path(row["image"]).name)
            self.meta_values["Size"].configure(text=f"{width} × {height}")
            self.meta_values["Boxes"].configure(text=f"{len(row['validation']['annotations'])} object(s)")
            for widget in self.labels_box.winfo_children(): widget.destroy()
            class_ids = sorted({box["class_id"] for box in row["validation"]["annotations"]})
            for class_id in class_ids:
                name = names[class_id] if 0 <= class_id < len(names) else f"class {class_id}"
                ctk.CTkLabel(self.labels_box, text=f"●  {name} ({class_id})", text_color=colors[class_id % len(colors)],
                             font=ctk.CTkFont(size=12, weight="bold")).pack(anchor="w", pady=2)
        except Exception as exc:
            logging.exception("Preview render failed")
            canvas.delete("all")
            canvas.create_text(max(100, canvas.winfo_width() // 2), max(80, canvas.winfo_height() // 2),
                               text=f"Unable to open image: {exc}", fill=RED, font=("Segoe UI", 11),
                               width=max(200, canvas.winfo_width() - 40))

    def change_zoom(self, factor):
        self.zoom = min(3.0, max(0.4, self.zoom * factor))
        self.render_preview()

    def fit_image(self):
        self.zoom = 1.0
        self.render_preview()

    def clean_dataset(self):
        if not self.result:
            messagebox.showwarning("Scan first", "Run validation before creating a cleaned copy.")
            return
        if "clean" in self.busy_operations:
            return
        output = filedialog.askdirectory(title="Select an empty output folder for separated dataset files")
        if not output:
            return
        target = Path(output).resolve()
        sources = [Path(self.image_dir).resolve(), Path(self.label_dir).resolve()]
        if any(target == src or target in src.parents or src in target.parents for src in sources):
            messagebox.showerror("Unsafe output folder", "Choose an output folder separate from both source folders.")
            return
        if not messagebox.askyesno(
            "Separate dataset files",
            "Create valid and review folders in the selected output location?\n\n"
            "Original files will remain unchanged. The dashboard will clear after export.",
        ):
            return
        self.set_operation_busy("clean", True)
        image_dir = self.image_dir
        label_dir = self.label_dir
        class_names = self.result.get("class_names")
        def worker():
            try:
                summary = split_dataset_by_issues(
                    image_dir, label_dir, output, class_names=class_names
                )
                self.events.put(("clean_result", summary))
            except Exception as exc:
                logging.exception("Cleaner failed")
                self.events.put(("error", "clean", str(exc)))
        self.set_status("Separating valid and issue files")
        threading.Thread(target=worker, daemon=True).start()

    def generate_report(self):
        if not self.result:
            messagebox.showwarning("Scan first", "Run validation before exporting a report.")
            return
        if "report" in self.busy_operations:
            return
        path = filedialog.asksaveasfilename(title="Save validation report", defaultextension=".json", filetypes=[("JSON", "*.json"), ("CSV", "*.csv"), ("Text", "*.txt")])
        if not path:
            return
        self.set_operation_busy("report", True)
        def worker():
            try:
                export_report(self.result, path)
                self.events.put(("report_result", path))
            except Exception as exc:
                logging.exception("Report export failed")
                self.events.put(("error", "report", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def view_issue(self, issue_index=None):
        if not self.result or not self.result.get("images"):
            return
        if issue_index is None:
            issue_index = getattr(self, "selected_issue_index", None)
        if issue_index is None or issue_index < 0:
            return
        if issue_index >= len(self.issue_items):
            return
        issue = self.issue_items[issue_index]
        target = issue["image_filename"]
        for image_index, row in enumerate(self.result["images"]):
            if Path(row["image"]).name == target or Path(row["image"]).stem == Path(target).stem:
                self.image_no = image_index + 1
                self.highlight_line = issue.get("line_number")
                self.render_preview()
                return

    def issue_action_click(self, event):
        # Kept as a compatibility hook for older integrations.
        return None

    def previous_image(self):
        if self.total_images:
            self.image_no = (self.image_no - 2) % self.total_images + 1
            self.highlight_line = None
            self.render_preview()

    def next_image(self):
        if self.total_images:
            self.image_no = self.image_no % self.total_images + 1
            self.highlight_line = None
            self.render_preview()

    def set_status(self, status):
        self.title(f"AI Image Annotation Review & Dataset Preparation Tool — {status}")


if __name__ == "__main__":
    Dashboard().mainloop()

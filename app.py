import io
import re
import sqlite3
import threading
import urllib.request
import webbrowser
import tkinter as tk
from tkinter import messagebox, ttk

from PIL import Image, ImageTk

from database import TRAIL_FIELDS, TrailDatabase


DIFFICULTIES = ("Easy", "Moderate", "Challenging")
IMAGE_SIZE = (480, 250)
MAX_IMAGE_BYTES = 8 * 1024 * 1024


def make_trail_id(name, existing_ids):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "trail"
    trail_id = base
    suffix = 2
    while trail_id in existing_ids:
        trail_id = f"{base}-{suffix}"
        suffix += 1
    return trail_id


class PahadiPathApp:
    def __init__(self, root):
        self.root = root
        self.database = TrailDatabase()
        self.selected_id = None
        self.photo = None
        self.photo_request_id = 0
        self.closing = False

        root.title("PahadiPath — Uttarakhand Trail Explorer")
        root.geometry("1160x740")
        root.minsize(900, 600)
        root.configure(background="#f3f4ee")
        root.protocol("WM_DELETE_WINDOW", self.close)

        self._configure_style()
        self._build_ui()
        self.refresh_trails()
        root.bind("<Control-k>", lambda _event: self.search_entry.focus_set())

    def _configure_style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background="#f3f4ee")
        style.configure("Panel.TFrame", background="#fffefa")
        style.configure("TLabel", background="#f3f4ee", foreground="#20271f", font=("Segoe UI", 10))
        style.configure("Panel.TLabel", background="#fffefa", foreground="#20271f", font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 23, "bold"), foreground="#294d3a")
        style.configure("Subtitle.TLabel", foreground="#777b70")
        style.configure("Section.TLabel", background="#fffefa", font=("Segoe UI", 14, "bold"))
        style.configure("Accent.TButton", background="#294d3a", foreground="#ffffff", padding=(12, 8))
        style.map("Accent.TButton", background=[("active", "#193526")])
        style.configure("Treeview", rowheight=31, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))

    def _build_ui(self):
        header = ttk.Frame(self.root, padding=(24, 18))
        header.pack(fill="x")
        ttk.Label(header, text="PahadiPath", style="Title.TLabel").pack(side="left")
        ttk.Label(
            header,
            text="Discover trails across Uttarakhand",
            style="Subtitle.TLabel",
        ).pack(side="left", padx=(14, 0), pady=(8, 0))
        ttk.Button(header, text="Manage trails", command=self.open_manager).pack(side="right", pady=5)

        body = ttk.Frame(self.root, padding=(20, 0, 20, 18))
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=3, uniform="body")
        body.columnconfigure(1, weight=4, uniform="body")
        body.rowconfigure(0, weight=1)

        explorer = ttk.Frame(body, style="Panel.TFrame", padding=15)
        explorer.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        explorer.rowconfigure(3, weight=1)
        explorer.columnconfigure(0, weight=1)
        ttk.Label(explorer, text="Explore trails", style="Section.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 12)
        )

        search_row = ttk.Frame(explorer, style="Panel.TFrame")
        search_row.grid(row=1, column=0, sticky="ew", pady=(0, 9))
        search_row.columnconfigure(0, weight=1)
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(search_row, textvariable=self.search_var)
        self.search_entry.grid(row=0, column=0, sticky="ew")
        self.search_var.trace_add("write", lambda *_args: self.refresh_trails())
        self.difficulty_var = tk.StringVar(value="All")
        ttk.Combobox(
            search_row,
            textvariable=self.difficulty_var,
            values=("All", *DIFFICULTIES),
            state="readonly",
            width=13,
        ).grid(row=0, column=1, padx=(8, 0))
        self.difficulty_var.trace_add("write", lambda *_args: self.refresh_trails())

        sort_row = ttk.Frame(explorer, style="Panel.TFrame")
        sort_row.grid(row=2, column=0, sticky="ew", pady=(0, 9))
        ttk.Label(sort_row, text="Sort:", style="Panel.TLabel").pack(side="left")
        self.sort_var = tk.StringVar(value="Recommended")
        sort_menu = ttk.Combobox(
            sort_row,
            textvariable=self.sort_var,
            values=("Recommended", "Shortest first", "Longest first", "Highest altitude"),
            state="readonly",
            width=19,
        )
        sort_menu.pack(side="left", padx=(7, 12))
        sort_menu.bind("<<ComboboxSelected>>", lambda _event: self.refresh_trails())
        self.saved_only_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            sort_row,
            text="Saved only",
            variable=self.saved_only_var,
            command=self.refresh_trails,
        ).pack(side="left")

        list_frame = ttk.Frame(explorer, style="Panel.TFrame")
        list_frame.grid(row=3, column=0, sticky="nsew")
        list_frame.rowconfigure(0, weight=1)
        list_frame.columnconfigure(0, weight=1)
        self.trail_tree = ttk.Treeview(
            list_frame,
            columns=("region", "difficulty", "distance"),
            show="tree headings",
            selectmode="browse",
        )
        self.trail_tree.heading("#0", text="Trail")
        self.trail_tree.heading("region", text="Region")
        self.trail_tree.heading("difficulty", text="Level")
        self.trail_tree.heading("distance", text="Km")
        self.trail_tree.column("#0", width=145, minwidth=110)
        self.trail_tree.column("region", width=140, minwidth=90)
        self.trail_tree.column("difficulty", width=92, minwidth=80)
        self.trail_tree.column("distance", width=50, minwidth=45, anchor="e")
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.trail_tree.yview)
        self.trail_tree.configure(yscrollcommand=scrollbar.set)
        self.trail_tree.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.trail_tree.bind("<<TreeviewSelect>>", self.on_select_trail)

        details = ttk.Frame(body, style="Panel.TFrame", padding=18)
        details.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        details.columnconfigure(0, weight=1)
        details.rowconfigure(6, weight=1)
        ttk.Label(details, text="Trail details", style="Section.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, 12)
        )
        self.image_label = ttk.Label(
            details,
            text="Select a trail to get started",
            anchor="center",
            style="Panel.TLabel",
            background="#e3e9df",
        )
        self.image_label.grid(row=1, column=0, sticky="ew", ipady=60)
        self.name_label = ttk.Label(details, text="", style="Section.TLabel")
        self.name_label.grid(row=2, column=0, sticky="nw", pady=(15, 3))
        self.region_label = ttk.Label(details, text="", style="Subtitle.TLabel")
        self.region_label.grid(row=3, column=0, sticky="nw")
        self.facts_label = ttk.Label(details, text="", style="Panel.TLabel")
        self.facts_label.grid(row=4, column=0, sticky="ew", pady=(12, 8))
        self.summary_label = ttk.Label(
            details, text="", style="Panel.TLabel", wraplength=480, justify="left"
        )
        self.summary_label.grid(row=5, column=0, sticky="ew", pady=(0, 7))
        self.description_label = ttk.Label(
            details, text="", style="Panel.TLabel", wraplength=480, justify="left"
        )
        self.description_label.grid(row=6, column=0, sticky="ew", pady=(0, 12))
        actions = ttk.Frame(details, style="Panel.TFrame")
        actions.grid(row=7, column=0, sticky="ew")
        self.save_button = ttk.Button(actions, text="Save trail", command=self.toggle_saved)
        self.save_button.pack(side="left")
        self.open_image_button = ttk.Button(
            actions, text="Open image link", command=self.open_image_link, state="disabled"
        )
        self.open_image_button.pack(side="left", padx=(8, 0))
        self.result_label = ttk.Label(explorer, text="", style="Subtitle.TLabel")
        self.result_label.grid(row=4, column=0, sticky="w", pady=(9, 0))

    def _selected_sort_key(self):
        return {
            "Shortest first": "shortest",
            "Longest first": "longest",
            "Highest altitude": "altitude",
        }.get(self.sort_var.get(), "recommended")

    def refresh_trails(self):
        if not hasattr(self, "trail_tree"):
            return
        trails = self.database.list_trails(
            search=self.search_var.get(),
            difficulty=self.difficulty_var.get(),
            saved_only=self.saved_only_var.get(),
            sort=self._selected_sort_key(),
        )
        saved = self.database.saved_ids()
        for item in self.trail_tree.get_children():
            self.trail_tree.delete(item)
        for trail in trails:
            self.trail_tree.insert(
                "",
                "end",
                iid=trail["id"],
                text=("♥ " if trail["id"] in saved else "") + trail["name"],
                values=(trail["region"], trail["difficulty"], f'{trail["distanceKm"]:g}'),
            )
        self.result_label.configure(
            text=f"{len(trails)} {'trail' if len(trails) == 1 else 'trails'} · {len(saved)} saved"
        )
        if self.selected_id and self.trail_tree.exists(self.selected_id):
            self.trail_tree.selection_set(self.selected_id)
        elif trails:
            self.selected_id = trails[0]["id"]
            self.trail_tree.selection_set(self.selected_id)
            self.show_trail(self.selected_id)
        else:
            self.selected_id = None
            self.clear_details()

    def on_select_trail(self, _event=None):
        selection = self.trail_tree.selection()
        if selection:
            self.selected_id = selection[0]
            self.show_trail(self.selected_id)

    def show_trail(self, trail_id):
        trail = self.database.get_trail(trail_id)
        if trail is None:
            self.refresh_trails()
            return
        self.name_label.configure(text=trail["name"])
        self.region_label.configure(text=trail["region"])
        self.facts_label.configure(
            text=(
                f'{trail["difficulty"]}   ·   {trail["duration"]}   ·   '
                f'{trail["distanceKm"]:g} km   ·   {trail["altitudeM"]:,} m high point\n'
                f'Best season: {trail["season"]}'
            )
        )
        self.summary_label.configure(text=trail["summary"])
        self.description_label.configure(text=trail["description"])
        saved = trail_id in self.database.saved_ids()
        self.save_button.configure(text="Remove from saved" if saved else "Save trail")
        self.open_image_button.configure(
            state="normal" if trail["image"].startswith(("https://", "http://")) else "disabled"
        )
        self._load_image(trail)

    def _load_image(self, trail):
        self.photo_request_id += 1
        request_id = self.photo_request_id
        self.photo = None
        image_url = trail["image"]
        if not image_url.startswith(("https://", "http://")):
            self.image_label.configure(text="No online photo is available", image="")
            self.image_label.image = None
            return
        self.image_label.configure(text="Loading trail photo…", image="")
        self.image_label.image = None

        def download():
            try:
                request = urllib.request.Request(
                    image_url, headers={"User-Agent": "PahadiPath/1.0"}
                )
                with urllib.request.urlopen(request, timeout=8) as response:
                    image_data = response.read(MAX_IMAGE_BYTES + 1)
                if len(image_data) > MAX_IMAGE_BYTES:
                    raise ValueError("The image is larger than 8 MB.")
                self._schedule_image_callback(
                    lambda: self._display_image(request_id, image_data)
                )
            except (OSError, ValueError) as error:
                error_message = str(error)
                self._schedule_image_callback(
                    lambda message=error_message: self._image_error(request_id, message)
                )

        threading.Thread(target=download, daemon=True).start()

    def _schedule_image_callback(self, callback):
        if self.closing:
            return
        try:
            self.root.after(0, callback)
        except tk.TclError:
            return

    def _display_image(self, request_id, image_data):
        if request_id != self.photo_request_id:
            return
        try:
            with Image.open(io.BytesIO(image_data)) as image:
                image = image.convert("RGB")
                image.thumbnail(IMAGE_SIZE, Image.Resampling.LANCZOS)
                self.photo = ImageTk.PhotoImage(image)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            self._image_error(request_id, f"Could not decode image: {error}")
            return
        self.image_label.configure(image=self.photo, text="", background="#e3e9df")
        self.image_label.image = self.photo
        self.image_label.configure(anchor="center")

    def _image_error(self, request_id, error):
        if request_id == self.photo_request_id:
            self.image_label.configure(text=f"Photo unavailable\n{error}", image="")
            self.image_label.image = None

    def clear_details(self):
        self.photo_request_id += 1
        self.photo = None
        self.image_label.configure(text="No trails match these filters", image="")
        self.image_label.image = None
        self.name_label.configure(text="")
        self.region_label.configure(text="")
        self.facts_label.configure(text="")
        self.summary_label.configure(text="")
        self.description_label.configure(text="")
        self.save_button.configure(text="Save trail")
        self.open_image_button.configure(state="disabled")

    def toggle_saved(self):
        if not self.selected_id:
            return
        self.database.toggle_saved(self.selected_id)
        self.refresh_trails()
        if self.selected_id:
            self.show_trail(self.selected_id)

    def open_image_link(self):
        trail = self.database.get_trail(self.selected_id) if self.selected_id else None
        if trail and trail["image"].startswith(("https://", "http://")):
            webbrowser.open(trail["image"])

    def open_manager(self):
        TrailManager(self.root, self.database, self.refresh_trails)

    def close(self):
        self.closing = True
        self.database.close()
        self.root.destroy()


class TrailManager:
    def __init__(self, parent, database, on_change):
        self.database = database
        self.on_change = on_change
        self.window = tk.Toplevel(parent)
        self.window.title("Manage trails — PahadiPath")
        self.window.geometry("760x480")
        self.window.minsize(650, 380)
        self.window.transient(parent)
        self.window.columnconfigure(0, weight=1)
        self.window.rowconfigure(1, weight=1)

        ttk.Label(self.window, text="Trail directory", style="Title.TLabel").grid(
            row=0, column=0, sticky="w", padx=18, pady=(16, 10)
        )
        frame = ttk.Frame(self.window, padding=(18, 0, 18, 10))
        frame.grid(row=1, column=0, sticky="nsew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(
            frame, columns=("region", "difficulty", "duration"), show="headings", selectmode="browse"
        )
        for column, title, width in (
            ("region", "Region", 250),
            ("difficulty", "Difficulty", 130),
            ("duration", "Duration", 100),
        ):
            self.tree.heading(column, text=title)
            self.tree.column(column, width=width)
        self.tree.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        bar.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=bar.set)
        buttons = ttk.Frame(self.window, padding=(18, 0, 18, 16))
        buttons.grid(row=2, column=0, sticky="ew")
        ttk.Button(buttons, text="Add trail", style="Accent.TButton", command=self.add_trail).pack(
            side="left"
        )
        ttk.Button(buttons, text="Edit", command=self.edit_trail).pack(side="left", padx=7)
        ttk.Button(buttons, text="Delete", command=self.delete_trail).pack(side="left")
        ttk.Button(buttons, text="Restore starter trails", command=self.reset_trails).pack(
            side="right"
        )
        self.refresh()

    def refresh(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for trail in self.database.list_trails(sort="recommended"):
            self.tree.insert(
                "", "end", iid=trail["id"], values=(trail["region"], trail["difficulty"], trail["duration"])
            )

    def selected_trail(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("Select a trail", "Choose a trail from the list first.", parent=self.window)
            return None
        return self.database.get_trail(selection[0])

    def add_trail(self):
        TrailEditor(self.window, self.database, None, self._saved)

    def edit_trail(self):
        trail = self.selected_trail()
        if trail:
            TrailEditor(self.window, self.database, trail, self._saved)

    def delete_trail(self):
        trail = self.selected_trail()
        if not trail:
            return
        if messagebox.askyesno(
            "Delete trail",
            f'Delete "{trail["name"]}"? Its saved status will also be removed.',
            parent=self.window,
        ):
            self.database.delete_trail(trail["id"])
            self._saved()

    def reset_trails(self):
        if not messagebox.askyesno(
            "Restore starter trails",
            "Replace the trail list with the original starter trails? Saved trails will be cleared.",
            parent=self.window,
        ):
            return
        try:
            self.database.reset_trails()
        except sqlite3.Error as error:
            messagebox.showerror("Could not restore trails", str(error), parent=self.window)
            return
        self._saved()

    def _saved(self):
        self.refresh()
        self.on_change()


class TrailEditor:
    def __init__(self, parent, database, trail, on_save):
        self.database = database
        self.trail = trail
        self.on_save = on_save
        self.window = tk.Toplevel(parent)
        self.window.title("Edit trail" if trail else "Add trail")
        self.window.geometry("820x700")
        self.window.minsize(700, 600)
        self.window.transient(parent)
        self.window.grab_set()
        self.window.columnconfigure(0, weight=1)
        self.window.rowconfigure(1, weight=1)

        ttk.Label(
            self.window, text="Edit trail" if trail else "Add a trail", style="Title.TLabel"
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(15, 10))
        form = ttk.Frame(self.window, padding=(18, 0, 18, 10))
        form.grid(row=1, column=0, sticky="nsew")
        form.columnconfigure(1, weight=1)
        self.entries = {}
        self.texts = {}
        fields = (
            ("name", "Trail name"),
            ("region", "Starting region"),
            ("difficulty", "Difficulty"),
            ("duration", "Duration"),
            ("distanceKm", "Distance (km)"),
            ("altitudeM", "High point (m)"),
            ("season", "Best season"),
            ("image", "Image URL"),
            ("imageAlt", "Image description"),
        )
        for row, (key, label) in enumerate(fields):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", padx=(0, 12), pady=5)
            value = trail.get(key, "") if trail else ""
            if key == "difficulty":
                variable = tk.StringVar(value=value or "Easy")
                widget = ttk.Combobox(
                    form, textvariable=variable, values=DIFFICULTIES, state="readonly"
                )
                self.entries[key] = variable
            else:
                widget = ttk.Entry(form)
                widget.insert(0, str(value))
                self.entries[key] = widget
            widget.grid(row=row, column=1, sticky="ew", pady=5)

        row = len(fields)
        for key, label, height in (
            ("summary", "Short description", 3),
            ("description", "Full trail details", 5),
        ):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="nw", padx=(0, 12), pady=5)
            widget = tk.Text(form, height=height, wrap="word", font=("Segoe UI", 10))
            widget.insert("1.0", trail.get(key, "") if trail else "")
            widget.grid(row=row, column=1, sticky="ew", pady=5)
            self.texts[key] = widget
            row += 1

        actions = ttk.Frame(self.window, padding=(18, 8, 18, 16))
        actions.grid(row=2, column=0, sticky="ew")
        ttk.Button(actions, text="Save trail", style="Accent.TButton", command=self.save).pack(
            side="left"
        )
        ttk.Button(actions, text="Cancel", command=self.window.destroy).pack(side="left", padx=8)

    def save(self):
        values = {}
        for key, widget in self.entries.items():
            values[key] = widget.get().strip()
        for key, widget in self.texts.items():
            values[key] = widget.get("1.0", "end").strip()
        for key in TRAIL_FIELDS:
            if key not in ("id", "image") and not values.get(key):
                messagebox.showerror("Missing information", "Fill in all trail fields.", parent=self.window)
                return
        try:
            distance = float(values["distanceKm"])
            altitude = int(values["altitudeM"])
            if distance <= 0 or altitude < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Invalid measurements",
                "Distance must be greater than 0 and altitude cannot be negative.",
                parent=self.window,
            )
            return
        existing = self.database.list_trails()
        duplicate = next(
            (
                item
                for item in existing
                if item["name"].casefold() == values["name"].casefold()
                and (self.trail is None or item["id"] != self.trail["id"])
            ),
            None,
        )
        if duplicate:
            messagebox.showerror(
                "Duplicate trail", "A trail with this name already exists.", parent=self.window
            )
            return
        values["id"] = (
            self.trail["id"]
            if self.trail
            else make_trail_id(values["name"], {item["id"] for item in existing})
        )
        values["distanceKm"] = distance
        values["altitudeM"] = altitude
        try:
            self.database.save_trail(values)
        except sqlite3.IntegrityError as error:
            messagebox.showerror("Could not save trail", str(error), parent=self.window)
            return
        self.on_save()
        self.window.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = PahadiPathApp(root)
    root.mainloop()

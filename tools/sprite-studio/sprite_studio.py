"""Independent SuperTuxON animation editor."""
from pathlib import Path
import sys
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk
from sprite_model import SpriteDocument, SpriteError, ClippingError, Frame
from rig_studio import RigWindow


class Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SupertuxON Sprite Studio 2.0")
        self.rig_window = None
        self.geometry("1250x790")
        self.minsize(1000, 650)
        self.doc = None
        self.anim = None
        self.frame = 0
        self.playing = False
        self.deadline = 0
        self.cycles = 0
        self.names = []
        self.thumbs = []
        self.photo = None
        self.drag = None
        self.filter = tk.StringVar()
        self.zoom = tk.StringVar(value="4")
        self.loop_preview = tk.BooleanVar(value=True)
        self.show_box = tk.BooleanVar(value=True)
        self.onion = tk.BooleanVar(value=False)
        self.status = tk.StringVar(value="Abra um arquivo .sprite do projeto.")
        self.info = tk.StringVar()
        self.frame_info = tk.StringVar()
        self.props = {k: tk.StringVar() for k in ("FPS", "Repetições", "Retorno", "X", "Y", "Largura", "Altura")}
        self.crop = [tk.StringVar() for _ in range(4)]
        self.offset = [tk.StringVar(value="0") for _ in range(2)]
        self.edit_buttons = []
        self.make_ui()
        self.filter.trace_add("write", lambda *_: self.refresh_actions())
        self.protocol("WM_DELETE_WINDOW", self.close)
        for key, callback in (("<Control-o>", self.open), ("<Control-s>", self.save),
                              ("<Control-z>", self.undo), ("<Control-y>", self.redo)):
            self.bind(key, lambda e, cb=callback: self.safe(cb))
        self.after(16, self.tick)

    def button(self, parent, label, cb, edit=False, **pack):
        w = ttk.Button(parent, text=label, command=lambda: self.safe(cb))
        w.pack(**({"side": "left", "padx": 3} | pack))
        if edit:
            self.edit_buttons.append(w)
        return w

    def make_ui(self):
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("TButton", padding=6)
        bar = ttk.Frame(self, padding=8)
        bar.pack(fill="x")
        for text, cb in (("Abrir .sprite", self.open), ("Salvar", self.save),
                         ("Salvar cópia", self.save_as), ("Desfazer", self.undo), ("Refazer", self.redo),
                         ("Rig 2D", self.open_rig)):
            self.button(bar, text, cb)
        ttk.Label(bar, textvariable=self.status, anchor="e").pack(side="right", fill="x", expand=True, padx=8)
        body = ttk.Panedwindow(self, orient="horizontal")
        body.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        left = ttk.Frame(body, padding=8, width=245)
        center = ttk.Frame(body, padding=6)
        right = ttk.Frame(body, padding=8, width=245)
        body.add(left, weight=1); body.add(center, weight=4); body.add(right, weight=1)
        ttk.Label(left, text="Ações / animações", font=("", 12, "bold")).pack(anchor="w", pady=(0, 8))
        ttk.Entry(left, textvariable=self.filter).pack(fill="x", pady=(0, 6))
        wrap = ttk.Frame(left); wrap.pack(fill="both", expand=True)
        self.actions = tk.Listbox(wrap, exportselection=False, width=26, font=("Consolas", 10), activestyle="none")
        scroll = ttk.Scrollbar(wrap, command=self.actions.yview)
        self.actions.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y"); self.actions.pack(side="left", fill="both", expand=True)
        self.actions.bind("<<ListboxSelect>>", self.action_chosen)
        ttk.Label(left, text="Ações herdadas são editadas na origem.", wraplength=205).pack(anchor="w", pady=8)
        self.origin_button = self.button(left, "Ir para origem", self.goto_origin, side="top", fill="x")

        ttk.Label(center, textvariable=self.info, wraplength=630, font=("", 11, "bold")).pack(fill="x", pady=(0, 6))
        viewtools = ttk.Frame(center); viewtools.pack(fill="x", pady=4)
        ttk.Checkbutton(viewtools, text="Hitbox", variable=self.show_box, command=self.draw).pack(side="left")
        ttk.Checkbutton(viewtools, text="Quadro anterior", variable=self.onion, command=self.draw).pack(side="left")
        ttk.Label(viewtools, text="Zoom").pack(side="left", padx=(12, 2))
        combo = ttk.Combobox(viewtools, textvariable=self.zoom, values=("1", "2", "3", "4", "6", "8"), state="readonly", width=4)
        combo.pack(side="left"); combo.bind("<<ComboboxSelected>>", lambda _: self.draw())
        self.canvas = tk.Canvas(center, bg="#202835", highlightthickness=0, height=330)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _: self.draw())
        self.canvas.bind("<ButtonPress-1>", self.anchor_start)
        self.canvas.bind("<B1-Motion>", self.anchor_move)
        self.canvas.bind("<ButtonRelease-1>", self.anchor_end)
        controls = ttk.Frame(center); controls.pack(fill="x", pady=6)
        self.button(controls, "|<", lambda: self.select_frame(0))
        self.button(controls, "<", lambda: self.step(-1))
        self.play_button = self.button(controls, "Reproduzir", self.toggle)
        self.button(controls, ">", lambda: self.step(1))
        self.button(controls, ">|", lambda: self.select_frame(len(self.anim.frames)-1) if self.anim else None)
        ttk.Checkbutton(controls, text="Repetir prévia", variable=self.loop_preview).pack(side="right")
        self.counter = ttk.Label(center, text="0 / 0"); self.counter.pack(anchor="w")
        timeline = ttk.Frame(center); timeline.pack(fill="x", pady=4)
        self.strip = tk.Canvas(timeline, height=100, bg="#202835", highlightthickness=0)
        sc = ttk.Scrollbar(timeline, orient="horizontal", command=self.strip.xview)
        self.strip.configure(xscrollcommand=sc.set)
        self.strip.pack(fill="x"); sc.pack(fill="x")
        self.strip.bind("<ButtonPress-1>", self.strip_start)
        self.strip.bind("<ButtonRelease-1>", self.strip_end)
        edits = ttk.Frame(center); edits.pack(fill="x")
        for text, cb in (("< Mover", lambda: self.move(-1)), ("Mover >", lambda: self.move(1)),
                         ("Duplicar", self.duplicate), ("Excluir", self.delete), ("Adicionar", lambda: self.import_images(False)),
                         ("Substituir", lambda: self.import_images(True))):
            self.button(edits, text, cb, edit=True)
        ttk.Label(center, textvariable=self.frame_info, wraplength=620).pack(fill="x", pady=6)

        ttk.Label(right, text="Propriedades da ação", font=("", 12, "bold")).pack(anchor="w", pady=(0, 8))
        fields = ttk.Frame(right); fields.pack(fill="x")
        for i, (label, var) in enumerate(self.props.items()):
            ttk.Label(fields, text=label).grid(row=i, column=0, sticky="w", pady=2)
            e = ttk.Entry(fields, textvariable=var, width=10)
            e.grid(row=i, column=1, sticky="ew", padx=(8, 0), pady=2)
            self.edit_buttons.append(e)
            e.bind("<FocusIn>", lambda _: self.stop())
        fields.columnconfigure(1, weight=1)
        ttk.Label(right, text="Repetições: auto, -1 (infinito) ou número positivo. Retorno: quadro a partir de 1.", wraplength=215).pack(anchor="w", pady=6)
        self.button(right, "Aplicar propriedades", self.apply_properties, edit=True, side="top", fill="x")
        ttk.Separator(right).pack(fill="x", pady=12)
        ttk.Label(right, text="Recorte do quadro (PNG)", font=("", 10, "bold")).pack(anchor="w")
        crop = ttk.Frame(right); crop.pack(fill="x", pady=6)
        for i, (label, var) in enumerate(zip(("X", "Y", "W", "H"), self.crop)):
            ttk.Label(crop, text=label).grid(row=i//2, column=(i%2)*2, sticky="w")
            e = ttk.Entry(crop, textvariable=var, width=6); e.grid(row=i//2, column=(i%2)*2+1, padx=4, pady=2)
            self.edit_buttons.append(e)
            e.bind("<FocusIn>", lambda _: self.stop())
        self.button(right, "Aplicar recorte", self.apply_crop, edit=True, side="top", fill="x")
        ttk.Separator(right).pack(fill="x", pady=12)
        ttk.Label(right, text="Deslocar pixels deste quadro", font=("", 10, "bold"), wraplength=215).pack(anchor="w")
        off = ttk.Frame(right); off.pack(fill="x", pady=6)
        for label, var in zip(("ΔX", "ΔY"), self.offset):
            ttk.Label(off, text=label).pack(side="left")
            e = ttk.Entry(off, textvariable=var, width=5); e.pack(side="left", padx=4)
            self.edit_buttons.append(e)
            e.bind("<FocusIn>", lambda _: self.stop())
        self.button(right, "Aplicar deslocamento", self.apply_offset, edit=True, side="top", fill="x")
        self.button(right, "Exportar quadro PNG", self.export, side="top", fill="x", pady=8)
        ttk.Label(right, text="Arraste a hitbox na prévia para ajustar a âncora da ação. O deslocamento individual salva uma nova imagem.", wraplength=215).pack(anchor="w")
        self.enable_edit(False)

    def safe(self, cb):
        try:
            return cb()
        except (ValueError, OSError, KeyError, IndexError) as exc:
            messagebox.showerror("Sprite Studio", str(exc), parent=self)

    def enable_edit(self, enabled):
        for w in self.edit_buttons:
            w.configure(state="normal" if enabled else "disabled")

    def confirm_leave(self):
        if not self.doc or not self.doc.dirty:
            return True
        result = messagebox.askyesnocancel("Alterações não salvas", "Salvar antes de continuar?", parent=self)
        return result is False or (result is True and bool(self.safe(self.save)))

    def open_rig(self):
        self.stop()
        if self.rig_window is not None and self.rig_window.winfo_exists():
            self.rig_window.lift()
            return
        self.rig_window = RigWindow(self)

    def close(self):
        if self.confirm_leave():
            if self.rig_window is not None and self.rig_window.winfo_exists():
                if not self.rig_window.close():
                    return
            self.destroy()

    def open(self, filename=None):
        if not self.confirm_leave():
            return
        filename = filename or filedialog.askopenfilename(filetypes=[("SuperTux sprite", "*.sprite"), ("Todos", "*.*")], parent=self)
        if not filename:
            return
        self.doc = SpriteDocument(Path(filename))
        self.anim = None
        self.filter.set("")
        self.refresh_actions()
        if self.names:
            self.choose(self.names[0])
        self.update_status()

    def update_status(self):
        if self.doc:
            self.status.set(self.doc.path.name + ("  • Não salvo" if self.doc.dirty else "  • Salvo"))
            self.title("SupertuxON Sprite Studio — " + str(self.doc.path) + (" *" if self.doc.dirty else ""))

    def save(self):
        if self.doc:
            backup = self.doc.save()
            self.update_status()
            if backup:
                self.status.set("Salvo • backup criado")
            return True
        return False

    def save_as(self):
        if not self.doc:
            return
        path = filedialog.asksaveasfilename(initialdir=self.doc.path.parent, defaultextension=".sprite",
                                            filetypes=[("SuperTux sprite", "*.sprite")], parent=self)
        if path:
            self.doc.save(path); self.update_status()

    def refresh_actions(self):
        selected = self.anim.name if self.anim else None
        self.names = [n for n in self.doc.actions if self.filter.get().lower() in n.lower()] if self.doc else []
        self.actions.delete(0, "end")
        for n in self.names:
            self.actions.insert("end", n)
        if selected in self.names:
            self.actions.selection_set(self.names.index(selected))

    def action_chosen(self, _):
        sel = self.actions.curselection()
        if sel:
            self.safe(lambda: self.select_action(self.names[sel[0]]))

    def choose(self, name):
        if name not in self.names:
            self.filter.set("")
        self.actions.selection_clear(0, "end")
        self.actions.selection_set(self.names.index(name))
        self.actions.see(self.names.index(name))
        self.select_action(name)

    def goto_origin(self):
        if self.anim and self.anim.source:
            name = self.anim.source
            while self.doc.actions[name].dependency:
                name = self.doc.actions[name].dependency
            self.choose(name)

    def select_action(self, name, index=0):
        self.stop()
        self.anim = None
        self.enable_edit(False)
        self.origin_button.configure(state="disabled")
        self.strip.delete("all"); self.canvas.delete("all")
        try:
            a = self.doc.resolve(name)
            self.anim = a
            self.frame = min(max(index, 0), len(a.frames)-1)
            self.info.set(name + ("  • herdada de " + a.source if a.source else ""))
            for var, value in zip(self.props.values(), (a.fps, a.loops if a.custom_loops else "auto", a.loop_frame, *a.hitbox)):
                var.set(str(value))
            self.enable_edit(self.doc.actions[name].editable)
            self.origin_button.configure(state="normal" if a.source else "disabled")
            self.rebuild_strip(); self.update_frame()
        except (OSError, ValueError) as exc:
            self.anim = None
            self.info.set(name + " — " + str(exc))
            self.frame_info.set(""); self.counter.configure(text="0 / 0")
        self.update_status()

    def refresh(self, index=None):
        if self.anim:
            self.select_action(self.anim.name, self.frame if index is None else index)

    def undo(self):
        if self.doc and self.doc.undo():
            self.refresh(); self.update_status()

    def redo(self):
        if self.doc and self.doc.redo():
            self.refresh(); self.update_status()

    def rebuild_strip(self):
        self.strip.delete("all")
        self.thumbs = []
        for i, fr in enumerate(self.anim.frames):
            im = self.doc.load_frame(fr)
            im.thumbnail((70, 66), Image.Resampling.NEAREST)
            img = ImageTk.PhotoImage(im)
            self.thumbs.append(img)
            x = i*90
            self.strip.create_rectangle(x+3, 3, x+87, 95, fill="#344054", outline="#526074", tags=("cell", f"cell{i}"))
            self.strip.create_image(x+45, 39, image=img)
            self.strip.create_text(x+45, 84, text=str(i+1), fill="white")
        self.strip.configure(scrollregion=(0, 0, len(self.thumbs)*90, 100))
        self.highlight()

    def highlight(self):
        if not self.anim:
            return
        self.strip.itemconfigure("cell", outline="#526074", width=1)
        self.strip.itemconfigure(f"cell{self.frame}", outline="#71d4ff", width=3)
        total = len(self.anim.frames)*90
        if total > self.strip.winfo_width():
            lo, hi = self.strip.xview()
            if self.frame*90 < lo*total:
                self.strip.xview_moveto(self.frame*90/total)
            elif (self.frame+1)*90 > hi*total:
                self.strip.xview_moveto(max(0, ((self.frame+1)*90-self.strip.winfo_width())/total))

    def strip_start(self, e):
        if self.anim:
            i = int(self.strip.canvasx(e.x)//90)
            if 0 <= i < len(self.anim.frames):
                self.select_frame(i); self.strip_drag = i

    def strip_end(self, e):
        if self.anim and getattr(self, "strip_drag", None) is not None:
            old = self.strip_drag; self.strip_drag = None
            new = int(self.strip.canvasx(e.x)//90)
            if self.doc.actions[self.anim.name].editable and 0 <= new < len(self.anim.frames) and old != new:
                self.safe(lambda: self.move_to(old, new))

    def select_frame(self, i):
        if self.anim:
            self.stop(); self.frame = max(0, min(i, len(self.anim.frames)-1)); self.update_frame()

    def step(self, delta):
        if self.anim:
            self.select_frame((self.frame+delta) % len(self.anim.frames))

    def update_frame(self):
        if not self.anim:
            return
        fr = self.anim.frames[self.frame]
        self.counter.configure(text=f"Quadro {self.frame+1} / {len(self.anim.frames)}  •  {self.anim.fps:g} FPS")
        self.frame_info.set(fr.path + (f"   • recorte {fr.region}" if fr.region else ""))
        for var, val in zip(self.crop, fr.region or (0, 0, *self.doc.asset_size(fr.path))):
            var.set(str(val))
        self.highlight(); self.draw()

    def draw(self):
        c = self.canvas
        c.delete("all")
        if not self.anim:
            c.create_text(c.winfo_width()/2, c.winfo_height()/2, text="Abra um .sprite e selecione uma ação", fill="#c1cbd9")
            return
        z = int(self.zoom.get())
        cw, ch = c.winfo_width(), c.winfo_height()
        # Stable hitbox origin: all frames are compared against the same physics anchor.
        x, y, w, h = self.anim.hitbox
        ax, ay = cw/2-w*z/2, ch/2-h*z/2
        ix, iy = ax-x*z, ay-y*z
        if self.drag:
            ax, ay = ix+self.drag[2]*z, iy+self.drag[3]*z
        for row in range(0, ch, 24):
            for col in range(0, cw, 24):
                if (row//24+col//24)%2:
                    c.create_rectangle(col, row, col+24, row+24, outline="", fill="#293343")
        im = self.doc.load_frame(self.anim.frames[self.frame])
        if self.onion.get() and len(self.anim.frames)>1:
            prev = self.doc.load_frame(self.anim.frames[(self.frame-1)%len(self.anim.frames)])
            overlay = Image.new("RGBA", (max(prev.width, im.width), max(prev.height, im.height)))
            prev.putalpha(prev.getchannel("A").point(lambda p: p*0.32))
            overlay.alpha_composite(prev); overlay.alpha_composite(im)
            im = overlay
        self.photo = ImageTk.PhotoImage(im.resize((im.width*z, im.height*z), Image.Resampling.NEAREST))
        c.create_image(ix, iy, image=self.photo, anchor="nw")
        c.create_line(0, ay+h*z, cw, ay+h*z, fill="#9ba6b8", dash=(4, 4))
        if self.show_box.get():
            c.create_rectangle(ax, ay, ax+w*z, ay+h*z, outline="#58e3ad", width=2)
            c.create_text(ax+4, ay-5, text=f"{w:g} × {h:g}", fill="#58e3ad", anchor="sw")
        self.anchor_rect = (ax, ay, ax+w*z, ay+h*z)

    def anchor_start(self, e):
        if not self.anim or not self.show_box.get() or not self.doc.actions[self.anim.name].editable:
            return
        ax, ay, bx, by = self.anchor_rect
        if ax-5 <= e.x <= bx+5 and ay-5 <= e.y <= by+5:
            self.stop()
            x, y, *_ = self.anim.hitbox
            self.drag = (e.x, e.y, x, y)

    def anchor_move(self, e):
        if self.drag and self.anim:
            sx, sy, _, _ = self.drag
            z = int(self.zoom.get())
            x, y, *_ = self.anim.hitbox
            self.drag = (sx, sy, x+round((e.x-sx)/z), y+round((e.y-sy)/z))
            self.draw()

    def anchor_end(self, _):
        if self.drag and self.anim:
            _, _, x, y = self.drag; self.drag = None
            self.safe(lambda: self.doc.set_hitbox(self.anim.name, (x, y, *self.anim.hitbox[2:])))
            self.refresh()

    def stop(self):
        self.playing = False
        self.play_button.configure(text="Reproduzir")

    def toggle(self):
        if not self.anim:
            return
        if self.playing:
            self.stop()
        else:
            self.playing = True; self.cycles = 0
            self.deadline = time.monotonic()+1/max(self.anim.fps, .01)
            self.play_button.configure(text="Pausar")

    def tick(self):
        try:
            if self.playing and self.anim and time.monotonic() >= self.deadline:
                if self.frame+1 >= len(self.anim.frames):
                    self.cycles += 1
                    if not self.loop_preview.get() and self.anim.loops > 0 and self.cycles >= self.anim.loops:
                        self.stop()
                    else:
                        self.frame = self.anim.loop_frame-1
                else:
                    self.frame += 1
                period = 1/max(self.anim.fps, .01)
                self.deadline = max(self.deadline+period, time.monotonic()-period)
                self.update_frame()
        except (OSError, ValueError) as exc:
            self.stop(); self.status.set(str(exc))
        finally:
            self.after(16, self.tick)

    def editable(self):
        return self.anim and self.doc.actions[self.anim.name].editable

    def apply_properties(self):
        if self.editable():
            fps, loops, ret, *box = [v.get() for v in self.props.values()]
            self.doc.set_properties(self.anim.name, fps, None if loops.strip().lower()=="auto" else loops, ret, box)
            self.refresh()

    def frames(self):
        return list(self.doc.direct_frames(self.anim.name))

    def commit_frames(self, frames, index):
        self.doc.set_frames(self.anim.name, frames); self.refresh(index)

    def move(self, delta):
        if self.editable():
            self.move_to(self.frame, self.frame+delta)

    def move_to(self, old, new):
        if self.editable() and 0 <= new < len(self.anim.frames):
            self.doc.move_frame(self.anim.name, old, new); self.refresh(new)

    def duplicate(self):
        if self.editable():
            frames = self.frames(); frames.insert(self.frame+1, frames[self.frame])
            self.commit_frames(frames, self.frame+1)

    def delete(self):
        if self.editable():
            frames = self.frames(); frames.pop(self.frame)
            self.commit_frames(frames, self.frame)

    def import_images(self, replace):
        if not self.editable():
            return
        self.stop()
        files = (filedialog.askopenfilename if replace else filedialog.askopenfilenames)(filetypes=[("PNG", "*.png")], parent=self)
        if not files:
            return
        if replace:
            files = (files,)
        imported = [self.doc.import_png(f) for f in files]
        frames = self.frames()
        start = self.frame if replace else self.frame+1
        frames[start:start+1 if replace else start] = imported
        self.commit_frames(frames, start)

    def apply_crop(self):
        if self.editable():
            self.stop()
            frames = self.frames()
            frames[self.frame] = Frame(frames[self.frame].path, tuple(int(v.get()) for v in self.crop))
            self.commit_frames(frames, self.frame)

    def apply_offset(self):
        if self.editable():
            self.stop()
            frames = self.frames()
            dx, dy = [int(v.get()) for v in self.offset]
            if not (dx or dy):
                return
            try:
                frames[self.frame] = self.doc.offset_frame(frames[self.frame], dx, dy)
            except ClippingError as exc:
                if not messagebox.askyesno("Atenção", str(exc), parent=self):
                    return
                frames[self.frame] = self.doc.offset_frame(frames[self.frame], dx, dy, allow_clip=True)
            self.commit_frames(frames, self.frame)
            for v in self.offset:
                v.set("0")

    def export(self):
        if self.anim:
            self.stop()
            path = filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG", "*.png")],
                                                initialfile=f"{self.anim.name}-{self.frame+1}.png", parent=self)
            if path:
                self.doc.load_frame(self.anim.frames[self.frame]).save(path)


if __name__ == "__main__":
    app = Studio()
    if len(sys.argv) > 1:
        app.after(50, lambda: app.safe(lambda: app.open(sys.argv[1])))
    app.mainloop()

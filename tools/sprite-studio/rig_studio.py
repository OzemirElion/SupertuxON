"""Rig editor window. Artwork is supplied locally; no generative services."""
from copy import deepcopy
from pathlib import Path
import time
import json
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

from PIL import Image, ImageTk, ImageOps
from rig_model import Rig, RigError, Transform, Clip, cut_polygon, rotate, reference_frame, encode_png
from pixel_edit import PixelEdit
from rig_collection import RigCollection
from sprite_model import SpriteDocument


class PolygonDialog(tk.Toplevel):
    def __init__(self, owner, image):
        super().__init__(owner)
        self.title("Isolar camada de imagem própria")
        self.transient(owner)
        self.image=image.convert("RGBA")
        self.points=[]
        self.result=None
        self.zoom=min(12,560/max(self.image.size))
        view=self.image.resize((max(1,round(self.image.width*self.zoom)),max(1,round(self.image.height*self.zoom))),Image.Resampling.NEAREST)
        self.photo=ImageTk.PhotoImage(view,master=self)
        ttk.Label(self,text="Clique ao redor da parte a extrair. Botão direito remove o último ponto.").pack(padx=12,pady=10)
        self.canvas=tk.Canvas(self,width=view.width,height=view.height,bg="#697482",highlightthickness=0)
        self.canvas.pack(padx=12,pady=4)
        self.canvas.bind("<Button-1>",self.add)
        self.canvas.bind("<Button-3>",self.remove)
        bar=ttk.Frame(self);bar.pack(pady=10)
        ttk.Button(bar,text="Recortar",command=self.finish).pack(side="left",padx=4)
        ttk.Button(bar,text="Limpar",command=self.clear).pack(side="left",padx=4)
        ttk.Button(bar,text="Cancelar",command=self.destroy).pack(side="left",padx=4)
        self.draw()
        self.grab_set()
        self.wait_window(self)

    def add(self,e):
        self.points.append((e.x/self.zoom,e.y/self.zoom));self.draw()

    def remove(self,_):
        if self.points:self.points.pop()
        self.draw()

    def clear(self):
        self.points.clear();self.draw()

    def draw(self):
        self.canvas.delete("all")
        self.canvas.create_image(0,0,anchor="nw",image=self.photo)
        pts=[(x*self.zoom,y*self.zoom) for x,y in self.points]
        for i,(x,y) in enumerate(pts):
            if i:self.canvas.create_line(*pts[i-1],x,y,fill="#3ef5aa",width=2)
            self.canvas.create_oval(x-3,y-3,x+3,y+3,fill="#3ef5aa")
        if len(pts)>2:self.canvas.create_line(*pts[-1],*pts[0],fill="#3ef5aa",dash=(3,3))

    def finish(self):
        try:
            self.result=cut_polygon(self.image,self.points)
        except ValueError as exc:
            messagebox.showerror("Recorte",str(exc),parent=self);return
        self.destroy()


class PixelDialog(tk.Toplevel):
    """Erase only selected pixels; keep the layer dimensions and pivot."""
    def __init__(self, owner, name):
        super().__init__(owner)
        self.title("Editar pixels — "+name)
        self.transient(owner)
        self.protocol("WM_DELETE_WINDOW",self.destroy)
        self.rig=Rig.from_dict(owner.rig.as_dict())
        self.name=name
        self.clip=self.rig.clips[owner.clip.name]
        self.frame=owner.frame
        self.flip_x,self.flip_y=owner.flipped()
        self.edit=PixelEdit(self.rig.image(self.rig.part(name)))
        self.result=None
        self.last=None
        self.restore=False
        self.zoom=max(1,min(28,500//max(self.edit.image.size)))
        self.grid=tk.BooleanVar(value=True)
        ttk.Label(self,text="Esquerdo: apagar • Direito: restaurar pixel original • Arraste para editar vários.").pack(padx=12,pady=(12,4),anchor="w")
        content=ttk.Frame(self,padding=10);content.pack(fill="both",expand=True)
        left=ttk.Frame(content);left.grid(row=0,column=0,sticky="n")
        right=ttk.Frame(content);right.grid(row=0,column=1,sticky="n",padx=(12,0))
        ttk.Label(left,text="Camada isolada").grid(row=0,column=0,sticky="w")
        self.canvas=tk.Canvas(left,width=min(500,self.edit.image.width*self.zoom),
            height=min(440,self.edit.image.height*self.zoom),bg="#777",highlightthickness=0)
        self.canvas.grid(row=1,column=0,sticky="nsew")
        vs=ttk.Scrollbar(left,orient="vertical",command=self.canvas.yview);vs.grid(row=1,column=1,sticky="ns")
        hs=ttk.Scrollbar(left,orient="horizontal",command=self.canvas.xview);hs.grid(row=2,column=0,sticky="ew")
        self.canvas.configure(xscrollcommand=hs.set,yscrollcommand=vs.set,
            scrollregion=(0,0,self.edit.image.width*self.zoom,self.edit.image.height*self.zoom))
        for button,restore in ((1,False),(3,True)):
            self.canvas.bind(f"<Button-{button}>",lambda e,r=restore:self.start(e,r))
            self.canvas.bind(f"<B{button}-Motion>",self.drag)
            self.canvas.bind(f"<ButtonRelease-{button}>",self.finish_stroke)
        self.canvas.bind("<Motion>",self.inspect)
        self.info=tk.StringVar(value=f"{self.edit.image.width} × {self.edit.image.height} px")
        ttk.Label(left,textvariable=self.info).grid(row=3,column=0,sticky="w",pady=4)
        ttk.Checkbutton(left,text="Mostrar grade",variable=self.grid,command=self.draw).grid(row=4,column=0,sticky="w")
        ttk.Label(right,text=f"Prévia da pose • {self.clip.name}").pack(anchor="w")
        ttk.Label(right,text=f"Quadro {self.frame+1}").pack(anchor="w")
        self.preview=tk.Canvas(right,width=288,height=288,bg="#808080",highlightthickness=0)
        self.preview.pack(pady=4)
        bar=ttk.Frame(self,padding=10);bar.pack(fill="x")
        for label,command in (("Desfazer",self.undo),("Refazer",self.redo),("Restaurar tudo",self.reset)):
            ttk.Button(bar,text=label,command=command).pack(side="left",padx=3)
        ttk.Button(bar,text="Cancelar",command=self.destroy).pack(side="right",padx=3)
        ttk.Button(bar,text="Aplicar a todas as ações",command=self.apply).pack(side="right",padx=3)
        self.bind("<Control-z>",lambda _:self.undo())
        self.bind("<Control-y>",lambda _:self.redo())
        self.bind("<Escape>",lambda _:self.destroy())
        self.draw()
        self.grab_set();self.wait_window(self)

    def point(self,e):
        return (int(self.canvas.canvasx(e.x)//self.zoom),int(self.canvas.canvasy(e.y)//self.zoom))

    def inspect(self,e):
        x,y=self.point(e)
        if 0<=x<self.edit.image.width and 0<=y<self.edit.image.height:
            self.info.set(f"X: {x}  Y: {y}   RGBA: {self.edit.image.getpixel((x,y))}")

    def start(self,e,restore):
        self.last=self.point(e);self.restore=restore
        self.edit.begin();self.edit.stroke(self.last,self.last,restore);self.draw();self.inspect(e)

    def drag(self,e):
        if self.last is None:return
        point=self.point(e)
        if point!=self.last:
            self.edit.stroke(self.last,point,self.restore);self.last=point;self.draw()
        self.inspect(e)

    def finish_stroke(self,_):
        self.edit.end();self.last=None

    def undo(self):
        self.finish_stroke(None);self.edit.undo();self.draw()

    def redo(self):
        self.finish_stroke(None);self.edit.redo();self.draw()

    def reset(self):
        self.finish_stroke(None);self.edit.reset();self.draw()

    def draw(self):
        im=self.edit.image
        # Checkerboard makes fully transparent pixels unambiguous.
        board=Image.new("RGBA",im.size)
        board.putdata([(180,180,180,255) if (x+y)%2==0 else (110,110,110,255)
                       for y in range(im.height) for x in range(im.width)])
        board.alpha_composite(im)
        img=board.resize((im.width*self.zoom,im.height*self.zoom),Image.Resampling.NEAREST)
        self.photo=ImageTk.PhotoImage(img,master=self)
        self.canvas.delete("all");self.canvas.create_image(0,0,anchor="nw",image=self.photo)
        if self.grid.get() and self.zoom>=5:
            for x in range(0,img.width+1,self.zoom):self.canvas.create_line(x,0,x,img.height,fill="#606060")
            for y in range(0,img.height+1,self.zoom):self.canvas.create_line(0,y,img.width,y,fill="#606060")
        self.rig.part(self.name).png=encode_png(im)
        self.rig._cache.clear()
        rendered=self.rig.render(self.clip,self.frame)
        if self.flip_x:rendered=ImageOps.mirror(rendered)
        if self.flip_y:rendered=ImageOps.flip(rendered)
        scale=min(288/rendered.width,288/rendered.height)
        rendered=rendered.resize((max(1,round(rendered.width*scale)),max(1,round(rendered.height*scale))),Image.Resampling.NEAREST)
        self.preview_photo=ImageTk.PhotoImage(rendered,master=self)
        self.preview.delete("all");self.preview.create_image(144,144,image=self.preview_photo)

    def apply(self):
        if not self.edit.image.getchannel("A").getbbox():
            messagebox.showerror("Editar pixels","A camada não pode ficar totalmente transparente.",parent=self)
            return
        if self.edit.changed:self.result=self.edit.image.copy()
        self.destroy()


class RigWindow(tk.Toplevel):
    def __init__(self,owner):
        super().__init__(owner)
        self.title("SupertuxON Sprite Studio 2.0 — Rig 2D")
        self.geometry("1330x840")
        self.minsize(1040,720)
        self.protocol("WM_DELETE_WINDOW",self.close)
        self.rig=Rig()
        self.collection=None;self.group=None;self.action_name=None
        self.histories={}
        self.path=None
        self.saved=deepcopy(self.rig.as_dict())
        self.undo_stack=[];self.redo_stack=[]
        self.selected=None
        self.clip_name="small-walk-right"
        self.frame=0
        self.playing=False;self.play_start=0;self.play_origin=0;self.elapsed=0
        self.ref_doc=None;self.ref_anim=None
        self.drag=None;self.photos=[]
        self.status=tk.StringVar(value="Novo projeto. Importe camadas PNG próprias ou recorte uma imagem do Puff.")
        self.mode=tk.StringVar(value="rest")
        self.clip_var=tk.StringVar(value=self.clip_name)
        self.ref_var=tk.StringVar()
        self.sync=tk.StringVar(value="phase")
        self.zoom=tk.StringVar(value="4")
        self.bones=tk.BooleanVar(value=True)
        self.frame_label=tk.StringVar()
        self.ref_label=tk.StringVar(value="Sem referência")
        self.part_label=tk.StringVar(value="Nenhuma camada")
        self.rest_vars={k:tk.StringVar() for k in ("parent","pivot x","pivot y","x","y","ângulo","opacidade")}
        self.pose_vars={k:tk.StringVar(value="0") for k in ("x","y","ângulo","opacidade")}
        self.clip_vars={k:tk.StringVar() for k in ("quadros","FPS","retorno","repetições")}
        self.box_vars={k:tk.StringVar() for k in ("W","H","X","Y","hit W","hit H")}
        self.make_ui()
        self.refresh()
        self.timer=self.after(16,self.tick)

    @property
    def clip(self):
        return self.rig.clips[self.clip_name]

    @property
    def dirty(self):
        return self.document_snapshot()!=self.saved

    def safe(self,cb):
        try:return cb()
        except (OSError,ValueError,KeyError,TypeError,IndexError,OverflowError) as exc:
            messagebox.showerror("Rig 2D",str(exc),parent=self)

    def button(self,parent,text,command,**pack):
        w=ttk.Button(parent,text=text,command=lambda:self.safe(command))
        w.pack(**({"side":"left","padx":2}|pack))
        return w

    def make_ui(self):
        toolbar=ttk.Frame(self,padding=6);toolbar.pack(fill="x")
        for text,cb in (("Novo",self.new),("Abrir rig",self.open),("Salvar rig",self.save),
                        ("Salvar como",lambda:self.save(True)),("Desfazer",self.undo),("Refazer",self.redo),
                        ("Exportar .sprite",self.export)):
            self.button(toolbar,text,cb)
        ttk.Label(self,textvariable=self.status,wraplength=1200,padding=(8,3)).pack(fill="x")
        pane=ttk.Panedwindow(self,orient="horizontal");pane.pack(fill="both",expand=True,padx=6,pady=6)
        layers=ttk.Frame(pane,padding=5,width=200)
        mid=ttk.Frame(pane,padding=5,width=650)
        right=ttk.Frame(pane,padding=5,width=270)
        pane.add(layers,weight=1);pane.add(mid,weight=5);pane.add(right,weight=2)
        ttk.Label(layers,text="Camadas (fundo → frente)",font=("",11,"bold")).pack(anchor="w")
        self.layer_list=tk.Listbox(layers,exportselection=False,width=22)
        self.layer_list.pack(fill="both",expand=True,pady=5)
        self.layer_list.bind("<<ListboxSelect>>",self.layer_select)
        for title,cb in (("Importar PNG",lambda:self.import_part(False)),("Recortar polígono",lambda:self.import_part(True)),
                         ("Recortar quadro aberto",self.cut_current_frame),("Editar pixels",self.edit_pixels),
                         ("Substituir imagem",self.replace_part),("Excluir camada",self.delete_part)):
            self.button(layers,title,cb,side="top",fill="x",pady=2)
        order=ttk.Frame(layers);order.pack(fill="x",pady=4)
        self.button(order,"↑ Fundo",lambda:self.move_layer(-1),expand=True,fill="x")
        self.button(order,"↓ Frente",lambda:self.move_layer(1),expand=True,fill="x")
        ttk.Label(layers,text="Importe peças transparentes próprias; a referência é somente para comparação.",wraplength=185).pack(anchor="w",pady=5)

        bar=ttk.Frame(mid);bar.pack(fill="x")
        ttk.Label(bar,text="Ação").pack(side="left")
        self.clips=ttk.Combobox(bar,textvariable=self.clip_var,state="readonly",width=25)
        self.clips.pack(side="left",padx=4)
        self.clips.bind("<<ComboboxSelected>>",lambda _:self.safe(self.select_clip))
        self.button(bar,"+ Ação",self.add_clip)
        self.button(bar,"Duplicar",self.duplicate_clip)
        self.button(bar,"Excluir",self.delete_clip)
        view=ttk.Frame(mid);view.pack(fill="x",pady=4)
        ttk.Radiobutton(view,text="Montagem",variable=self.mode,value="rest",command=self.mode_change).pack(side="left")
        ttk.Radiobutton(view,text="Animar",variable=self.mode,value="pose",command=self.mode_change).pack(side="left")
        ttk.Checkbutton(view,text="Articulações",variable=self.bones,command=self.draw).pack(side="left",padx=4)
        ttk.Label(view,text="Zoom").pack(side="left",padx=(8,2))
        zoom=ttk.Combobox(view,textvariable=self.zoom,values=("1","2","3","4","5","6","8"),width=3,state="readonly")
        zoom.pack(side="left");zoom.bind("<<ComboboxSelected>>",lambda _:self.draw())
        canvasrow=ttk.Frame(mid);canvasrow.pack(fill="both",expand=True)
        canvasrow.columnconfigure(0,weight=1);canvasrow.columnconfigure(1,weight=1);canvasrow.rowconfigure(1,weight=1)
        ttk.Label(canvasrow,text="Rig / quadro renderizado").grid(row=0,column=0,sticky="w")
        ttk.Label(canvasrow,textvariable=self.ref_label).grid(row=0,column=1,sticky="w",padx=4)
        self.canvas=tk.Canvas(canvasrow,bg="#243040",height=300,width=280,highlightthickness=0)
        self.canvas.grid(row=1,column=0,sticky="nsew",padx=(0,3))
        self.ref_canvas=tk.Canvas(canvasrow,bg="#243040",height=300,width=280,highlightthickness=0)
        self.ref_canvas.grid(row=1,column=1,sticky="nsew",padx=(3,0))
        for canvas in (self.canvas,self.ref_canvas):
            canvas.bind("<Configure>",lambda _:self.draw())
        self.canvas.bind("<Button-1>",self.drag_start)
        self.canvas.bind("<B1-Motion>",self.drag_move)
        self.canvas.bind("<ButtonRelease-1>",self.drag_end)
        refs=ttk.Frame(mid);refs.pack(fill="x",pady=4)
        self.button(refs,"Abrir referência .sprite",self.open_ref)
        self.ref_actions=ttk.Combobox(refs,textvariable=self.ref_var,width=23,state="readonly")
        self.ref_actions.pack(side="left",padx=2)
        self.ref_actions.bind("<<ComboboxSelected>>",lambda _:self.safe(self.choose_ref))
        self.button(refs,"Usar tempos",self.copy_timing)
        sync=ttk.Frame(mid);sync.pack(fill="x")
        ttk.Radiobutton(sync,text="Comparar por fase",variable=self.sync,value="phase",command=self.draw).pack(side="left")
        ttk.Radiobutton(sync,text="Comparar por tempo",variable=self.sync,value="time",command=self.draw).pack(side="left")
        transport=ttk.Frame(mid);transport.pack(fill="x",pady=4)
        self.button(transport,"|<",lambda:self.seek(0))
        self.button(transport,"<",lambda:self.seek(self.frame-1))
        self.play_button=self.button(transport,"Reproduzir",self.toggle)
        self.button(transport,">",lambda:self.seek(self.frame+1))
        ttk.Label(transport,textvariable=self.frame_label).pack(side="left",padx=6)
        self.timeline=tk.Canvas(mid,height=63,bg="#293448",highlightthickness=0)
        self.timeline.pack(fill="x")
        self.timeline.bind("<Configure>",lambda _:self.timeline_draw())
        self.timeline.bind("<Button-1>",self.timeline_click)
        self.timeline.bind("<B1-Motion>",self.timeline_click)
        keys=ttk.Frame(mid);keys.pack(fill="x",pady=4)
        self.button(keys,"Gravar keyframe",self.apply_pose)
        self.button(keys,"Remover keyframe",self.remove_key)
        self.button(keys,"Copiar pose para outro quadro",self.copy_pose)
        ttk.Label(mid,text="Arraste um ponto verde para reposicionar a peça. Keyframes da camada selecionada aparecem na linha do tempo.",wraplength=600).pack(fill="x")

        # Scrollable property area for smaller Windows screens.
        prop_canvas=tk.Canvas(right,highlightthickness=0,width=255)
        sy=ttk.Scrollbar(right,orient="vertical",command=prop_canvas.yview)
        prop_canvas.configure(yscrollcommand=sy.set)
        sy.pack(side="right",fill="y");prop_canvas.pack(side="left",fill="both",expand=True)
        props=ttk.Frame(prop_canvas,padding=4)
        win=prop_canvas.create_window((0,0),window=props,anchor="nw")
        props.bind("<Configure>",lambda _:prop_canvas.configure(scrollregion=prop_canvas.bbox("all")))
        prop_canvas.bind("<Configure>",lambda e:prop_canvas.itemconfigure(win,width=e.width))
        ttk.Label(props,text="Tela e hitbox",font=("",11,"bold")).pack(anchor="w")
        self.entries(props,self.box_vars)
        self.button(props,"Aplicar tela",self.apply_box,side="top",fill="x",pady=4)
        ttk.Separator(props).pack(fill="x",pady=5)
        ttk.Label(props,text="Parâmetros da ação",font=("",11,"bold")).pack(anchor="w")
        self.entries(props,self.clip_vars)
        self.button(props,"Aplicar tempos",self.apply_clip,side="top",fill="x",pady=4)
        ttk.Separator(props).pack(fill="x",pady=5)
        ttk.Label(props,textvariable=self.part_label,font=("",11,"bold"),wraplength=220).pack(anchor="w")
        ttk.Label(props,text="Montagem: X/Y relativos ao pai atual. Mudar pai ou pivô preserva a montagem.",wraplength=220).pack(anchor="w")
        grid=ttk.Frame(props);grid.pack(fill="x")
        ttk.Label(grid,text="Pai").grid(row=0,column=0,sticky="w")
        self.parent_combo=ttk.Combobox(grid,textvariable=self.rest_vars["parent"],state="readonly",width=16)
        self.parent_combo.grid(row=0,column=1,sticky="ew")
        grid.columnconfigure(1,weight=1)
        self.entries(props,{k:v for k,v in self.rest_vars.items() if k!="parent"})
        self.button(props,"Aplicar montagem",self.apply_rest,side="top",fill="x",pady=4)
        ttk.Separator(props).pack(fill="x",pady=5)
        ttk.Label(props,text="Pose (deslocamento local)",font=("",10,"bold")).pack(anchor="w")
        self.entries(props,self.pose_vars)
        self.button(props,"Gravar pose no quadro",self.apply_pose,side="top",fill="x",pady=4)

    def entries(self,owner,variables):
        box=ttk.Frame(owner);box.pack(fill="x",pady=2)
        for i,(k,var) in enumerate(variables.items()):
            ttk.Label(box,text=k).grid(row=i,column=0,sticky="w",pady=1)
            e=ttk.Entry(box,textvariable=var,width=10);e.grid(row=i,column=1,sticky="ew",padx=4,pady=1)
            e.bind("<FocusIn>",lambda _:self.stop())
        box.columnconfigure(1,weight=1)

    def snapshot(self):
        return deepcopy(self.rig.as_dict())

    def document_snapshot(self):
        return deepcopy(self.collection.as_dict() if self.collection else self.rig.as_dict())

    def replace_active_rig(self,rig):
        self.rig=rig
        if self.collection:self.collection.rigs[self.group]=rig

    def activate_action(self,name):
        self.action_name=name
        a=self.collection.actions[name]
        group=a["group"]
        if group!=self.group:
            if self.group is not None:
                self.histories[self.group]=(self.undo_stack,self.redo_stack)
            self.group=group
            self.undo_stack,self.redo_stack=self.histories.setdefault(group,([],[]))
        self.rig=self.collection.rigs[group]
        self.clip_name=a["clip"]
        self.frame=0
        self.mode.set("pose")
        self.refresh()

    def flipped(self):
        if not self.collection:return False,False
        a=self.collection.actions[self.action_name]
        return a["flip_x"],a["flip_y"]

    def mutate(self,fn):
        self.stop()
        before=self.snapshot()
        try:
            fn()
            self.rig.validate()
        except Exception:
            self.replace_active_rig(Rig.from_dict(before))
            self.refresh()
            raise
        after=self.rig.as_dict()
        if before!=after:
            self.undo_stack.append(before);del self.undo_stack[:-40];self.redo_stack.clear()
        self.refresh()

    def restore(self,source,target):
        if not source:return
        self.stop();target.append(self.snapshot());self.replace_active_rig(Rig.from_dict(source.pop()));self.refresh()

    def undo(self):self.restore(self.undo_stack,self.redo_stack)
    def redo(self):self.restore(self.redo_stack,self.undo_stack)

    def confirm(self):
        if not self.dirty:return True
        answer=messagebox.askyesnocancel("Rig 2D","Salvar alterações do projeto?",parent=self)
        return answer is False or (answer is True and self.save())

    def new(self):
        if not self.confirm():return
        self.stop();self.collection=None;self.group=None;self.action_name=None;self.rig=Rig();self.path=None;self.reset_history()

    def open(self):
        if not self.confirm():return
        filename=filedialog.askopenfilename(parent=self,filetypes=[("Projeto rig","*.rig.json"),("JSON","*.json")])
        if filename:
            data=json.loads(Path(filename).read_text(encoding="utf-8"))
            project=RigCollection.load(filename) if data.get("version") in (2,3) else Rig.from_dict(data)
            self.stop();self.path=Path(filename)
            self.collection=project if isinstance(project,RigCollection) else None
            self.group=None;self.action_name=None;self.histories={}
            self.undo_stack=[];self.redo_stack=[]
            if self.collection:
                self.saved=self.document_snapshot()
                self.selected=None
                self.activate_action(next(iter(self.collection.actions)))
            else:
                self.rig=project;self.reset_history()

    def reset_history(self):
        self.saved=self.document_snapshot();self.histories={};self.undo_stack=[];self.redo_stack=[]
        self.selected=None;self.clip_name=next(iter(self.rig.clips));self.frame=0;self.refresh()

    def save(self,ask=False):
        external=self.path is not None and self.path.is_file() and json.loads(self.path.read_text(encoding="utf-8")).get("version")==3
        if self.path is None or ask or external:
            filename=filedialog.asksaveasfilename(parent=self,defaultextension=".rig.json",filetypes=[("Projeto rig","*.rig.json")])
            if not filename:return False
            path=Path(filename)
            if path.is_file() and json.loads(path.read_text(encoding="utf-8")).get("version")==3:
                raise ValueError("Salve as alterações do Rig 2D em um novo JSON; não sobrescreva o manifesto de PNGs.")
        else:path=self.path
        (self.collection or self.rig).save(path);self.path=path;self.saved=self.document_snapshot();self.update_status();return True

    def close(self):
        if self.safe(self.confirm):
            self.stop();self.after_cancel(self.timer);self.destroy();return True
        return False

    def update_status(self):
        name=self.path.name if self.path else "Novo projeto"
        extra=""
        if self.collection:
            extra=f"  • {len(self.collection.actions)} ações • {self.group}"
            if self.action_name!=self.clip_name:extra+=f" • Fonte: {self.clip_name}"
            if self.group in self.collection.frame_groups:extra+=" • Quadros completos (sem ossos separados)"
        self.status.set(name+("  • não salvo" if self.dirty else "  • sem alterações")+"  •  "+str(len(self.rig.parts))+" camadas"+extra)

    def refresh(self):
        if self.clip_name not in self.rig.clips:self.clip_name=next(iter(self.rig.clips))
        self.clips.configure(values=list(self.collection.actions if self.collection else self.rig.clips))
        self.clip_var.set(self.action_name if self.collection else self.clip_name)
        names=[p.name for p in self.rig.parts]
        if self.selected not in names:self.selected=names[-1] if names else None
        self.layer_list.delete(0,"end")
        for p in self.rig.parts:self.layer_list.insert("end",p.name+("  ↳ "+p.parent if p.parent else ""))
        if self.selected:self.layer_list.selection_set(names.index(self.selected))
        self.frame=min(max(self.frame,0),self.clip.frames-1)
        for v,value in zip(self.box_vars.values(),(self.rig.width,self.rig.height,*self.rig.hitbox)):v.set(str(value))
        for v,value in zip(self.clip_vars.values(),(self.clip.frames,self.clip.fps,self.clip.loop_frame,self.clip.loops if self.clip.loops is not None else "auto")):v.set(str(value))
        self.load_part_fields();self.update_status();self.draw()

    def load_part_fields(self):
        names=[p.name for p in self.rig.parts]
        self.parent_combo.configure(values=[""]+[n for n in names if n!=self.selected])
        if self.selected:
            p=self.rig.part(self.selected)
            self.part_label.set(p.name)
            for v,value in zip(self.rest_vars.values(),(p.parent,p.pivot_x,p.pivot_y,p.rest.x,p.rest.y,p.rest.angle,p.rest.opacity)):v.set(str(value))
        else:
            self.part_label.set("Nenhuma camada")
            for v in self.rest_vars.values():v.set("")
        self.load_pose_fields()

    def load_pose_fields(self):
        pose=self.clip.pose(self.selected,self.frame) if self.selected else Transform()
        for v,value in zip(self.pose_vars.values(),(pose.x,pose.y,pose.angle,pose.opacity)):v.set(f"{value:.6f}".rstrip("0").rstrip(".") or "0")

    def layer_select(self,_):
        sel=self.layer_list.curselection()
        if sel:
            self.stop();self.selected=self.rig.parts[sel[0]].name
            self.load_part_fields();self.draw()

    def select_clip(self):
        self.stop()
        if self.collection:self.activate_action(self.clip_var.get())
        else:self.clip_name=self.clip_var.get();self.frame=0;self.refresh()

    def unique_clip_name(self):
        name=simpledialog.askstring("Ação","Nome (ex.: small-run-right):",parent=self)
        if not name:return None
        name=name.strip()
        if not name or name in self.rig.clips:raise RigError("Nome inválido ou já existente.")
        return name

    def add_clip(self):
        if self.collection:raise RigError("A coleção mantém o catálogo do jogo. Abra um rig individual para alterar a lista de ações.")
        name=self.unique_clip_name()
        if name:
            self.mutate(lambda:self.rig.clips.update({name:Clip(name)}))
            self.clip_name=name;self.frame=0;self.refresh()

    def duplicate_clip(self):
        if self.collection:raise RigError("A coleção mantém o catálogo do jogo. Abra um rig individual para alterar a lista de ações.")
        name=self.unique_clip_name()
        if name:
            clip=deepcopy(self.clip);clip.name=name
            self.mutate(lambda:self.rig.clips.update({name:clip}));self.clip_name=name;self.refresh()

    def delete_clip(self):
        if self.collection:raise RigError("A coleção mantém o catálogo do jogo. Abra um rig individual para alterar a lista de ações.")
        if len(self.rig.clips)<=1:raise RigError("Mantenha pelo menos uma ação.")
        if messagebox.askyesno("Excluir ação",self.clip.name,parent=self):
            self.mutate(lambda:self.rig.clips.pop(self.clip_name))

    def import_part(self,polygon):
        self.stop()
        path=filedialog.askopenfilename(parent=self,filetypes=[("PNG","*.png")])
        if not path:return
        with Image.open(path) as src:im=src.convert("RGBA")
        origin=None
        if polygon:
            result=PolygonDialog(self,im).result
            if not result:return
            im,origin=result
        name=simpledialog.askstring("Camada","Nome da parte (ex.: torso, asa-frontal):",initialvalue=Path(path).stem,parent=self)
        if not name:return
        self.mutate(lambda:self.rig.add_part(name,im,origin=origin))
        self.selected=name.strip();self.mode.set("rest");self.refresh()

    def cut_current_frame(self):
        self.stop()
        if not self.master.doc or not self.master.anim:
            raise RigError("Abra e selecione antes um quadro de sua própria arte na janela principal.")
        im=self.master.doc.load_frame(self.master.anim.frames[self.master.frame])
        result=PolygonDialog(self,im).result
        if not result:return
        piece,origin=result
        name=simpledialog.askstring("Camada","Nome da parte:",parent=self)
        if not name:return
        self.mutate(lambda:self.rig.add_part(name,piece,origin=origin))
        self.selected=name.strip();self.mode.set("rest");self.refresh()

    def edit_pixels(self):
        if not self.selected:
            raise RigError("Selecione uma camada para editar.")
        self.stop()
        selected=self.selected
        dialog=PixelDialog(self,selected)
        if dialog.result is not None:
            image=dialog.result
            self.mutate(lambda:setattr(self.rig.part(selected),"png",encode_png(image)))

    def replace_part(self):
        if not self.selected:return
        path=filedialog.askopenfilename(parent=self,filetypes=[("PNG","*.png")])
        if not path:return
        from rig_model import encode_png
        with Image.open(path) as im:
            if not im.convert("RGBA").getbbox():raise RigError("Imagem vazia.")
            encoded=encode_png(im)
        self.mutate(lambda:setattr(self.rig.part(self.selected),"png",encoded))

    def delete_part(self):
        if not self.selected:return
        name=self.selected
        if any(p.parent==name for p in self.rig.parts):raise RigError("Desvincule as camadas-filhas primeiro.")
        if not messagebox.askyesno("Excluir camada","Remover camada e todos os seus keyframes?",parent=self):return
        def change():
            self.rig.parts.remove(self.rig.part(name))
            for clip in self.rig.clips.values():clip.tracks.pop(name,None)
        self.mutate(change)

    def move_layer(self,d):
        if not self.selected:return
        i=self.rig.parts.index(self.rig.part(self.selected));j=i+d
        if 0<=j<len(self.rig.parts):
            self.mutate(lambda:self.rig.parts.insert(j,self.rig.parts.pop(i)))

    def apply_box(self):
        w,h,x,y,bw,bh=[v.get() for v in self.box_vars.values()]
        def change():
            self.rig.width=int(w);self.rig.height=int(h);self.rig.hitbox=tuple(map(float,(x,y,bw,bh)))
        self.mutate(change)

    def apply_clip(self):
        frames,fps,ret,loops=[v.get() for v in self.clip_vars.values()]
        def change():
            self.clip.frames=int(frames);self.clip.fps=float(fps);self.clip.loop_frame=int(ret)
            self.clip.loops=None if loops.lower().strip()=="auto" else int(loops)
        self.mutate(change)

    def apply_rest(self):
        if not self.selected:return
        parent,px,py,x,y,a,opacity=[v.get() for v in self.rest_vars.values()]
        def change():
            p=self.rig.part(self.selected)
            p.rest=Transform(float(x),float(y),float(a),float(opacity))
            self.rig.change_pivot(p.name,px,py)
            self.rig.change_parent(p.name,parent)
        self.mutate(change);self.mode.set("rest");self.draw()

    def apply_pose(self):
        if not self.selected:return
        x,y,angle,opacity=map(float,[v.get() for v in self.pose_vars.values()])
        self.mutate(lambda:self.clip.tracks.setdefault(self.selected,{}).update({self.frame:Transform(x,y,angle,opacity)}))
        self.mode.set("pose");self.draw()

    def remove_key(self):
        if self.selected:
            self.mutate(lambda:self.clip.tracks.get(self.selected,{}).pop(self.frame,None))

    def copy_pose(self):
        if not self.selected:return
        to=simpledialog.askinteger("Copiar pose","Quadro de destino (base 1):",minvalue=1,maxvalue=self.clip.frames,parent=self)
        if to is None:return
        pose=deepcopy(self.clip.pose(self.selected,self.frame))
        self.mutate(lambda:self.clip.tracks.setdefault(self.selected,{}).update({to-1:pose}))
        self.seek(to-1)

    def open_ref(self):
        filename=filedialog.askopenfilename(parent=self,filetypes=[("SuperTux sprite","*.sprite")])
        if not filename:return
        self.ref_doc=SpriteDocument(Path(filename))
        names=list(self.ref_doc.actions)
        self.ref_actions.configure(values=names)
        self.ref_var.set(self.clip_name if self.clip_name in names else names[0])
        self.choose_ref()

    def choose_ref(self):
        self.stop()
        self.ref_anim=None
        self.ref_label.set("Referência")
        try:
            self.ref_anim=self.ref_doc.resolve(self.ref_var.get())
        finally:
            self.draw()

    def copy_timing(self):
        if not self.ref_anim:raise RigError("Abra uma referência primeiro.")
        ref=self.ref_anim
        def change():
            self.clip.frames=len(ref.frames)
            self.clip.fps=ref.fps
            self.clip.loop_frame=ref.loop_frame
            self.clip.loops=ref.loops if ref.custom_loops else None
        self.mutate(change)

    def mode_change(self):
        self.stop();self.draw()

    def seek(self,i):
        self.stop();self.frame=max(0,min(self.clip.frames-1,i));self.mode.set("pose");self.load_pose_fields();self.draw()

    def stop(self):
        self.playing=False
        if hasattr(self,"play_button"):self.play_button.configure(text="Reproduzir")

    def toggle(self):
        if self.playing:self.stop();return
        self.mode.set("pose");self.play_origin=self.frame/self.clip.fps;self.play_start=time.monotonic()
        self.elapsed=self.play_origin;self.playing=True;self.play_button.configure(text="Pausar")

    def tick(self):
        try:
            if self.playing:
                elapsed=self.play_origin+time.monotonic()-self.play_start
                self.elapsed=elapsed
                new=self.clip.frame_at(elapsed)
                if new!=self.frame:
                    self.frame=new;self.load_pose_fields();self.draw()
                elif self.ref_anim and self.sync.get()=="time":
                    self.draw()
                span=self.clip.frames-self.clip.loop_frame+1
                if self.clip.loops is not None and self.clip.loops>0 and elapsed*self.clip.fps>=self.clip.frames+(self.clip.loops-1)*span:
                    self.stop()
        except (ValueError,OSError) as exc:
            self.stop();self.status.set(str(exc))
        finally:
            if self.winfo_exists():self.timer=self.after(16,self.tick)

    def timeline_draw(self):
        c=self.timeline;c.delete("all")
        width=max(1,c.winfo_width()-16);n=self.clip.frames
        cell=width/n
        keys=self.clip.tracks.get(self.selected,{})
        # A dense timeline remains usable with scrubbing even when labels don't fit.
        c.create_rectangle(8,22,8+width,51,fill="#35465b",outline="")
        for i in range(n):
            x=8+(i+.5)*cell
            if i==self.frame:c.create_rectangle(x-cell/2,18,x+cell/2,54,fill="#24658d",outline="")
            if i in keys:c.create_polygon(x,25,x+5,33,x,41,x-5,33,fill="#4fefb6",outline="")
            if cell>=18:c.create_text(x,55,text=str(i+1),fill="white",font=("",8))
        x=8+(self.clip.loop_frame-1)*cell
        c.create_line(x,3,x,52,fill="#ffc06d",dash=(3,2))
        c.create_text(min(x+5,width-60),7,text="retorno",fill="#ffc06d",anchor="nw",font=("",8))

    def timeline_click(self,e):
        n=self.clip.frames
        self.seek(int((e.x-8)*n/max(1,self.timeline.winfo_width()-16)))

    def draw_panel(self,canvas,im,hitbox,z,world=None):
        canvas.delete("all")
        w,h=max(1,canvas.winfo_width()),max(1,canvas.winfo_height())
        x,y,bw,bh=hitbox
        left=w/2-(x+bw/2)*z
        top=h/2-(y+bh/2)*z
        canvas.create_rectangle(left,top,left+im.width*z,top+im.height*z,fill="#34465a",outline="#66798e")
        pic=ImageTk.PhotoImage(im.resize((im.width*z,im.height*z),Image.Resampling.NEAREST),master=self)
        self.photos.append(pic);canvas.create_image(left,top,image=pic,anchor="nw")
        line=top+(y+bh)*z
        canvas.create_line(0,line,w,line,fill="#9daec0",dash=(4,3))
        canvas.create_rectangle(left+x*z,top+y*z,left+(x+bw)*z,line,outline="#78e0a8",dash=(4,2))
        if world is not None and self.bones.get():
            for p in self.rig.parts:
                t=world[p.name];cx,cy=left+t.x*z,top+t.y*z
                if p.parent:
                    a=world[p.parent];canvas.create_line(left+a.x*z,top+a.y*z,cx,cy,fill="#6de7be",width=2)
                canvas.create_oval(cx-4,cy-4,cx+4,cy+4,fill="#f7d284" if p.name==self.selected else "#58e6b0",outline="#17212b")
        return left,top,z

    def draw(self):
        if not hasattr(self,"timeline"):return
        self.photos=[]
        clip=self.clip if self.mode.get()=="pose" else None
        im=self.rig.render(clip,self.frame)
        world=self.rig.world(clip,self.frame)
        z=int(self.zoom.get())
        fx,fy=self.flipped()
        if fx:im=ImageOps.mirror(im)
        if fy:im=ImageOps.flip(im)
        # Inherited actions show the actual flipped image. Edit its
        # source action to manipulate bones without inverted coordinates.
        self.canvas_origin=self.draw_panel(self.canvas,im,self.rig.hitbox,z,None if fx or fy else world)
        ref=self.ref_anim
        if ref:
            try:
                if self.sync.get()=="phase":
                    i=reference_frame(self.clip,self.frame,ref)
                else:
                    timing=Clip(ref.name,len(ref.frames),ref.fps,ref.loop_frame,ref.loops if ref.custom_loops else None)
                    i=timing.frame_at(self.elapsed if self.playing else self.frame/self.clip.fps)
                refim=self.ref_doc.load_frame(ref.frames[i])
                self.draw_panel(self.ref_canvas,refim,ref.hitbox,z)
                self.ref_label.set(f"Referência: {i+1}/{len(ref.frames)} • {ref.fps:g} FPS")
            except (OSError,ValueError) as exc:
                self.ref_canvas.delete("all");self.ref_label.set("Referência indisponível")
                self.status.set(str(exc))
        else:
            self.ref_canvas.delete("all")
            self.ref_canvas.create_text(self.ref_canvas.winfo_width()/2,self.ref_canvas.winfo_height()/2,fill="#bfcddf",text="Abra um .sprite de referência")
        self.frame_label.set(f"{self.frame+1}/{self.clip.frames} • {self.clip.fps:g} FPS")
        self.timeline_draw()

    def drag_start(self,e):
        if any(self.flipped()) or not self.rig.parts or not self.bones.get():return
        self.stop()
        world=self.rig.world(self.clip if self.mode.get()=="pose" else None,self.frame)
        lx,ly,z=self.canvas_origin
        name=min(world,key=lambda n:(lx+world[n].x*z-e.x)**2+(ly+world[n].y*z-e.y)**2)
        t=world[name]
        if (lx+t.x*z-e.x)**2+(ly+t.y*z-e.y)**2>144:return
        self.selected=name
        self.layer_list.selection_clear(0,"end");self.layer_list.selection_set([p.name for p in self.rig.parts].index(name))
        self.load_part_fields()
        p=self.rig.part(name)
        base=deepcopy(self.clip.pose(name,self.frame) if self.mode.get()=="pose" else p.rest)
        parent_angle=world[p.parent].angle if p.parent else 0
        self.drag=(e.x,e.y,base,parent_angle,self.snapshot(),self.mode.get())
        self.draw()

    def drag_move(self,e):
        if not self.drag:return
        sx,sy,base,a,_,mode=self.drag
        z=int(self.zoom.get())
        dx,dy=rotate((e.x-sx)/z,(e.y-sy)/z,-a)
        val=Transform(base.x+dx,base.y+dy,base.angle,base.opacity)
        if mode=="pose":self.clip.tracks.setdefault(self.selected,{})[self.frame]=val
        else:self.rig.part(self.selected).rest=val
        self.load_part_fields();self.draw()

    def drag_end(self,_):
        if not self.drag:return
        before=self.drag[4];self.drag=None
        try:self.rig.validate()
        except ValueError as exc:
            self.replace_active_rig(Rig.from_dict(before));self.refresh();messagebox.showerror("Rig",str(exc),parent=self);return
        if before!=self.rig.as_dict():
            self.undo_stack.append(before);del self.undo_stack[:-40];self.redo_stack.clear()
        self.refresh()

    def export(self):
        self.stop()
        if self.collection and self.action_name!=self.clip_name:
            raise RigError("Selecione a ação-fonte para exportar a animação e seu espelhamento.")
        parent=filedialog.askdirectory(parent=self,title="Escolha a pasta que receberá uma nova subpasta de exportação")
        if not parent:return
        name=simpledialog.askstring("Exportar","Nome da nova pasta:",initialvalue=self.clip.name,parent=self)
        if not name:return
        if name in (".","..") or "/" in name or "\\" in name:raise RigError("Use apenas um nome de pasta.")
        mirror=self.clip.name.endswith("-right") and messagebox.askyesno("Exportação","Incluir ação espelhada à esquerda?",parent=self)
        clipped=self.rig.possible_clipping(self.clip)
        if clipped and not messagebox.askyesno("Possível recorte",f"Camadas podem ultrapassar a tela nos quadros {clipped}. Exportar mesmo assim?",parent=self):return
        output=self.rig.export(self.clip,Path(parent)/name,mirror)
        messagebox.showinfo("Exportado",str(output),parent=self)

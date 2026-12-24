"""Non-destructive pixel mask editing for a single local PNG layer."""
from PIL import Image


class PixelEdit:
    def __init__(self, image):
        self.original=image.convert("RGBA")
        self.image=self.original.copy()
        self.undo_stack=[]
        self.redo_stack=[]
        self.before=None

    def begin(self):
        self.before=self.image.copy()

    def stroke(self, start, end, restore=False):
        # Bresenham: no gaps when dragging quickly across several cells.
        x,y=start
        x1,y1=end
        dx=abs(x1-x); dy=-abs(y1-y)
        sx=1 if x<x1 else -1; sy=1 if y<y1 else -1
        err=dx+dy
        while True:
            if 0<=x<self.image.width and 0<=y<self.image.height:
                self.image.putpixel((x,y),self.original.getpixel((x,y)) if restore
                                    else (0,0,0,0))
            if (x,y)==(x1,y1):break
            e2=2*err
            if e2>=dy:err+=dy;x+=sx
            if e2<=dx:err+=dx;y+=sy

    def end(self):
        if self.before is not None and self.before.tobytes()!=self.image.tobytes():
            self.undo_stack.append(self.before)
            self.undo_stack=self.undo_stack[-100:]
            self.redo_stack.clear()
        self.before=None

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(self.image)
            self.image=self.undo_stack.pop()

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(self.image)
            self.image=self.redo_stack.pop()

    def reset(self):
        self.begin()
        self.image=self.original.copy()
        self.end()

    @property
    def changed(self):
        return self.image.tobytes()!=self.original.tobytes()

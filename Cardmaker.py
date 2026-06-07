import tkinter as tk
from tkinter import Tk, ttk, filedialog, messagebox
import numpy as np
from PIL import Image, ImageTk, ImageEnhance
from typing import Optional
import os

BAYER_2 = np.array([[0, 2], [3, 1]], dtype=np.float32) / 4.0
BAYER_4 = np.array([
    [0, 8, 2, 10], [12, 4, 14, 6],
    [3, 11, 1,  9], [15, 7, 13, 5]
], dtype=np.float32) / 16.0
BAYER_8 = np.array([
    [ 0,32, 8,40, 2,34,10,42],
    [48,16,56,24,50,18,58,26],
    [12,44, 4,36,14,46, 6,38],
    [60,28,52,20,62,30,54,22],
    [ 3,35,11,43, 1,33, 9,41],
    [51,19,59,27,49,17,57,25],
    [15,47, 7,39,13,45, 5,37],


    
    [63,31,55,23,61,29,53,21]
], dtype=np.float32) / 64.0

def to_grey(img):
    return np.array(img.convert ("RGB").convert("L"),dtype=np.float32)

def get_alp(img):
    if img.mode in ("RGBA","LA","PA"):
        return np.array(img.split()[-1],dtype=np.uint8)
    return None

def apply_contrast(gray,factor):
    out=(gray-128)*factor+128
    return np.clip(out,0,255)

def tile_matrix(matrix,h,w):
    mh,mw=matrix.shape
    reps_h=(h+mh-1)
    reps_w=(w+mw-1)
    tiled=np.tile(matrix,(reps_h,reps_w))
    return tiled[:h,:w]

def dither(gray,mode,thre):
    h,w=gray.shape
    norm=gray/255
    thr=thre/255

    if mode=="threshold":
        return (norm>=thr).astype(np.uint8)*255
    if mode=="checkerboard":
        xs=np.arange(w)
        ys=np.arange(h)
        xx,yy=np.meshgrid(xs,ys)
        pattern=((xx+yy)%2)*0.5+0.25
        return ((norm*0.5 + pattern*0.5)>=thr).astype(np.uint8)*255
    
    matrix_map={"bayer2": BAYER_2,"bayer4": BAYER_4,"bayer8": BAYER_8}

    mat=tile_matrix(matrix_map[mode],h,w)
    return((norm*0.5 + mat*0.5)>=thr).astype(np.uint8)*255
def scale_img(img,mode,cw,ch):
    sw,sh=img.size
    if mode=="none":
        return img
    if mode=="exact":
        return img.resize((400,240),Image.Resampling.LANCZOS)
    if mode =="fit":
        s=min(400/sw, 240/sh)
        return img.resize((max(1,int(sw*s)),max(1,int(sh*s))),Image.Resampling.LANCZOS)
    if mode =="fill":
        s=max(400/sw,240/sh)
        resized=img.resize((max(1,int(sw*s)),max(1,int(sh*s))), Image.Resampling.LANCZOS)
        left=(resized.width -400) //2
        top=(resized.height -240) //2
        return resized.crop((left,top,left+400,top+240))
    if mode == "custom":
        return img.resize((max(1,cw),max(1,ch)),Image.LANCZOS)
    return img

def convert(img: Image.Image, dither_mode: str, thr: int, contrast: float, scale_mode: str, cw: int, ch: int) -> Image.Image:
    scaled = scale_img(img, scale_mode, cw, ch)
    alpha = get_alp(scaled)

    gray = to_grey(scaled)
    gray = apply_contrast(gray, contrast)
    bits = dither(gray, dither_mode, thr)

    if alpha is not None:
        rgba = np.stack([bits, bits, bits, alpha], axis=-1)
        return Image.fromarray(rgba.astype(np.uint8), mode="RGBA")
    else:
        return Image.fromarray(bits.astype(np.uint8), mode="L")
    
def save_pdi(result,path):
    print("Not developed yet")

def composite_on_checker(img,tile: int=8):
    img =img.convert("RGBA")
    w,h=img.size
    checker=Image.new("RGB",(w,h))
    c1,c2=(200,200,200),(160,160,160)
    for y in range(h):
        for x in range(w):
            checker.putpixel((x, y), c1 if (x // tile + y // tile) % 2 == 0 else c2)
    checker.paste(img,mask=img.split()[3])
    return checker

def composite_on_color(img,bg):
    if img.mode =="RGBA":
        bg_img = Image.new("RGB",img.size,bg)
        bg_img.paste(img.convert("RGB"),mask=img.split()[3])
        return bg_img
    return img.convert("RGB")

# UI

PREVIEW_MAX=320

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Card maker")
        self.resizable(True,True)
        self.minsize(700,480)

        self.src_img: Optional[Image.Image] = None
        self.result_img: Optional[Image.Image] = None
        self._orig_tk: Optional[ImageTk.PhotoImage] = None
        self._result_tk: Optional[ImageTk.PhotoImage] = None

        self._build_ui()

    def _build_ui(self):
        pad=dict(padx=8,pady=4)
        
        top =ttk.Frame(self)
        top.pack(fill="x",padx=12,pady=(10,4))
        ttk.Button(top,text="Open Image",command=self._open).pack(side="left")
        self.file_lbl=ttk.Label(top,text="No Image Selected",foreground="#888")
        self.file_lbl.pack(side="left",padx=10)

        main =ttk.Frame(self)
        main.pack(fill="both",expand=True,padx=12,pady=4)

        ctrl=ttk.LabelFrame(main,text="settings",padding=10)
        ctrl.pack(side="left",fill="y",padx=(0,10))

        ttk.Label(ctrl,text="Dither mode").grid(row=0,column=0,sticky="w",padx=8,pady=4)
        self.dither_var=tk.StringVar(value="bayer4")
        dither_cb=ttk.Combobox(ctrl,textvariable=self.dither_var,state="readonly",width=22,values=["bayer2","bayer4","bayer8","checkerboard","threshold"])
        dither_cb.grid(row=0,column=1,sticky="ew",padx=8,pady=4)
        dither_cb.bind("<<ComboboxSelected>>",self._on_change)
        #threshold
        ttk.Label(ctrl,text="Threshold").grid(row=1,column=0,sticky="w",padx=8,pady=4)
        self.thresh_var=tk.IntVar(value=128)
        thresh_frame=ttk.Frame(ctrl)
        thresh_frame.grid(row=1,column=1,sticky="ew",padx=8,pady=4)
        thresh_sl=ttk.Scale(thresh_frame,from_=0,to=255,orient="horizontal",variable=self.thresh_var,command=self._on_slider)
        thresh_sl.pack(side="left",fill="x",expand=True)
        self.thresh_lbl=ttk.Label(thresh_frame,text="128",width=4)
        self.thresh_lbl.pack(side="left")

        #contrast
        ttk.Label(ctrl,text="Contrast").grid(row=2,column=0,sticky="w",padx=8,pady=4)
        self.contrast_var=tk.DoubleVar(value=1.2)
        cont_frame=ttk.Frame(ctrl)
        cont_frame.grid(row=2,column=1,sticky="ew",**pad)
        cont_sl=ttk.Scale(cont_frame, from_=0.5,to=3.0,orient="horizontal",variable=self.contrast_var,command=self._on_slider)
        cont_sl.pack(side="left",fill="x",expand=True)
        self.cont_lbl=ttk.Label(cont_frame,text="1.02x",width=6)
        self.cont_lbl.pack(side="left")

        #Scale
        ttk.Label(ctrl,text="Scale mode").grid(row=3,column=0,sticky="w",padx=8,pady=4)
        self.scale_var=tk.StringVar(value="fit")
        scale_cb=ttk.Combobox(ctrl,textvariable=self.scale_var,state="readonly",width=22,values=["none","fit","fill","exact","custom"])
        scale_cb.grid(row=3,column=1,sticky="ew",padx=8,pady=4)
        scale_cb.bind("<<ComboboxSelected>>",self._on_scale_mode)

        #Custom scaling
        self.custom_frame=ttk.Frame(ctrl)
        self.custom_frame.grid(row=4,column=0,columnspan=2,sticky="ew",padx=8,pady=4)

        ttk.Label(self.custom_frame,text="Width").grid(row=0,column=0,sticky="w")
        self.cw_var=tk.IntVar(value=400)
        cw_sp=ttk.Spinbox(self.custom_frame,from_=1,to=4000, textvariable=self.cw_var,width=6,command=self._on_custom_w)
        cw_sp.grid(row=0,column=1,padx=(4,8))
        cw_sp.bind("<FocusOut>",self._on_custom_w)
        cw_sp.bind("<Return>",self._on_custom_w)

        ttk.Label(self.custom_frame,text="Height").grid(row=0,column=2,sticky="w")
        self.ch_var=tk.IntVar(value=240)
        ch_sp=ttk.Spinbox(self.custom_frame,from_=1,to=4000,textvariable=self.ch_var,width=6,command=self._on_custom_h)
        ch_sp.grid(row=0,column=3,padx=(4,8))
        ch_sp.bind("<FocusOut>",self._on_custom_h)
        ch_sp.bind("<Return>",self._on_custom_h)

        self.lock_var=tk.BooleanVar(value=True)
        lock_btn=ttk.Checkbutton(self.custom_frame,text="Lock aspect ratio",variable=self.lock_var)
        lock_btn.grid(row=0,column=4)
        self.scale_hint_lbl=ttk.Label(self.custom_frame,text="",foreground="#888",font=("",9))
        self.scale_hint_lbl.grid(row=1,column=0,columnspan=5,sticky="w",pady=(2,0))
        self.custom_frame.grid_remove()

        #Output
        ttk.Separator(ctrl,orient="horizontal").grid(row=5,column=0,columnspan=2,sticky="ew",pady=8)
        self.info_lbl=ttk.Label(ctrl,text="Output: ",foreground="#888",font=("",9))
        self.info_lbl.grid(row=6,column=0,columnspan=2,sticky="w",padx=8,pady=4)

        self.dark_var=tk.BooleanVar(value=False)
        ttk.Checkbutton(ctrl,text="Dark background",variable=self.dark_var,command=self._refresh_canvas_bg).grid(row=7,column=0,columnspan=2,sticky="w",padx=8,pady=4)

        ttk.Separator(ctrl,orient="horizontal").grid(row=8,column=0,columnspan=2,sticky="ew",pady=8)
        ttk.Button(ctrl,text="Save PNG",command=self._save_png).grid(row=9,column=0,columnspan=2,sticky="ew",padx=8,pady=4)
        ttk.Button(ctrl,text="Save .pdi",command=self._save_pdi).grid(row=10,column=0,columnspan=2,sticky="ew",padx=8,pady=4)
        ctrl.columnconfigure(1,weight=1)

        prev=ttk.Frame(main)
        prev.pack(side="left",fill="both",expand=True,padx=(0,6))
        orig_frame=ttk.LabelFrame(prev,text="Original")
        orig_frame.pack(side="left",fill="both",expand=True)
        self._orig_canvas=tk.Canvas(orig_frame,bg="#e0e0e0",width=PREVIEW_MAX,height=PREVIEW_MAX)
        self._orig_canvas.pack(fill="both",expand=True,padx=4,pady=4)
        
        res_frame=ttk.LabelFrame(prev,text="Output")
        res_frame.pack(side="left",fill="both",expand=True)
        self.res_canvas=tk.Canvas(res_frame,bg="#ffffff",width=PREVIEW_MAX,height=PREVIEW_MAX)
        self.res_canvas.pack(fill="both",expand=True,padx=4,pady=4)

    def _on_change(self,*_):
        self._render()

    def _on_slider(self,*_):
        self.thresh_lbl.config(text=str(self.thresh_var.get()))
        self.cont_lbl.config(text=f"{self.contrast_var.get():.2f}*")
        self._render()

    def _on_scale_mode(self,*_):
        if self.scale_var.get()=="custom":
            self.custom_frame.grid()
            if self.src_img:
                self._init_custom_dims()
        else:
            self.custom_frame.grid_remove()
        self._render()

    def _on_custom_w(self,*_):
        if self.lock_var.get() and self.src_img:
            ratio=self.src_img.height/self.src_img.width
            self.ch_var.set(max(1,round(self.cw_var.get() * ratio)))
        self._update_scale_hint()
        self._render()

    def _on_custom_h(self,*_):
            if self.lock_var.get() and self.src_img:
                ratio=self.src_img.width/self.src_img.height
                self.cw_var.set(max(1,round(self.cw_var.get() * ratio)))
            self._update_scale_hint()
            self._render()

    def _init_custom_dims(self,*_):
        if self.src_img is None:
            return
        sw,sh=self.src_img.size
        s=min(144/sw,240/sh)
        self.cw_var.set(max(1,round(sw*s)))
        self.ch_var.set(max(1,round(sh*s)))
        self._update_scale_hint()

    def _update_scale_hint(self):
        if not self.src_img:
            return
        sw,sh=self.src_img.size
        tw, th =self.cw_var.get(),self.ch_var.get()
        sx, sy=tw/sw, th/sh
        self.scale_hint_lbl.config(text=f"{sw}*{sh} = {tw}*{th} ({sx:.2f}* horiz,{sy:.2f}* vert)")

    def _refresh_canvas_bg(self):
        bg="#111111" if self.dark_var.get() else "#ffffff"
        self.res_canvas.config(bg=bg)
        self._draw_previews()

    def _open(self):
        path=filedialog.askopenfilename(filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.gif *.bmp"),("All files", "*.*")])
        if not path:
            return
        self.src_img=Image.open(path)
        self.file_lbl.config(text=os.path.basename(path),foreground="#333")
        if self.scale_var.get()=="custom":
            self._init_custom_dims()
        self._render()

    def _render(self):
        if self.src_img is None:
            return
        assert self.src_img is not None
        self.result_img = convert(self.src_img,dither_mode=self.dither_var.get(),thr=self.thresh_var.get(),contrast=self.contrast_var.get(),scale_mode=self.scale_var.get(),cw=self.cw_var.get(),ch=self.ch_var.get(),)
        assert self.result_img is not None
        w,h=self.result_img.size
        self.info_lbl.config(text=f"Output:{w}*{h} px")
        self._draw_previews()

    def _fit_to_canvas(self,img,canvas):
        cw=canvas.winfo_width() or PREVIEW_MAX
        ch=canvas.winfo_height() or PREVIEW_MAX
        iw,ih=img.size
        s=min(cw/iw,ch/ih,1)
        nw,nh=max(1,int(iw*s)),max(1,int(ih*s))
        resized=img.resize((nw,nh),Image.Resampling.NEAREST)
        return ImageTk.PhotoImage(resized)

    def _draw_previews(self):
        if self.src_img is None or self.result_img is None:
            return
        
        orig_disp= composite_on_checker(self.src_img)
        self._orig_tk=self._fit_to_canvas(orig_disp, self._orig_canvas)
        self._orig_canvas.delete("all")
        cw=self._orig_canvas.winfo_width() or PREVIEW_MAX
        ch=self._orig_canvas.winfo_height() or PREVIEW_MAX
        self._orig_canvas.create_image(cw // 2,ch//2,anchor="center",image=self._orig_tk)

        bg_color=(17,17,17) if self.dark_var.get() else (255,255,255)
        res_disp= composite_on_color(self.result_img,bg_color)
        self._result_tk=self._fit_to_canvas(res_disp,self.res_canvas)
        self.res_canvas.delete("all")
        cw2=self.res_canvas.winfo_width() or PREVIEW_MAX
        ch2=self.res_canvas.winfo_height() or PREVIEW_MAX
        self.res_canvas.create_image(cw2 // 2,ch2//2,anchor="center",image=self._result_tk)

    def _save_png(self):
        if self.result_img is None:
            messagebox.showwarning("No image input","Open an image first")
            return
        path= filedialog.asksaveasfilename(defaultextension=".png", filetypes=[("PNG","*.png")])
        if path:
            self.result_img.save(path)
            messagebox.showinfo("Saved",f"PNG saved to:\n{path}")

    def _save_pdi(self):
        if self.result_img is None:
            messagebox.showwarning("No image input","Open an image first")
            return
        path= filedialog.asksaveasfilename(defaultextension=".pdi", filetypes=[("Playdate image","*.pdi"), ("All files","*.*")])
        if path:
            save_pdi(self.result_img, path)
            messagebox.showinfo("Saved",f"PDI saved to:\n{path}")

if __name__=="__main__":
    app=App()
    app.mainloop()


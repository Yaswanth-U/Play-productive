import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import numpy as np
from PIL import Image, ImageTk, ImageEnhcnce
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
    h,w=grey.shape
    norm=grey/255
    thr=thre/255

    if mode=="threshold":
        return (norm>=thr).astype(np.unit8)*255
    if mode=="checkerboard":
        xs=np.arrange(w)
        ys=np.arrange(h)
        xx,yy=np.meshgrid(xs,ys)
        pattern=((xx+yy)%2)*0.5+0.25
        return ((norm*0.5 + pattern*0.5)>=thr).astype(np.unit8)*255
    
    matrix_map={"bayer2": BAYER_2,"bayer4": BAYER_4,"bayer8": BAYER_8}

    mat=tile_matrix(matrix_map[mode],h,w)
    return((norm*0.5 + mat*0.5)>=thr).astype(np.unit8)*255
def scale_img(img,mode,cw,ch):
    sw,sh=img.size
    if mode=="none":
        return img
    if mode=="exact":
        return img.resize((400,240),Image.LANCZOS)
    if mode =="fit":
        s=min(400/sw, 240/sh)
        return img.resize((max(1,int(sw*s)),max(1,int(sh*s))),Image.LANCZOS)
    if mode =="fill":
        s=max(400/sw,240/sh)
        resized=img.resize((max(1,int(sw*s)),max(1,int(sh*s))), Image.LANCZOS)
        left=(resized.width -400) //2
        top=(resized.height -240) //2
        return resized.crop((left,top,left+400,top+240))
    if mode == "custom":
        return img.resize((max(,cw),max(1,ch)),Image.LANCZOS)
    return img

def convert (img,dither_mode,thr,contrast,scale_moe,cw,ch):
    scaled =scale_img(img,scale_mode,cw,ch)
    alpha =get_alp(scaled)

    gray=to_grey(scaled)
    gray=apply_contrast(grey,contrast)
    bits=dither(gray,dither_mode,thr)

    if alpha is not None:
        rgba=np.stack([bits,bits,bits,alpha],axis=-1)
        return Image.fromarray(rgba.astype(np.uint8),mode="RGBA")
    else:
        return Image.fromarray(bits.astype(np.uint8),mode="L")
    
def save_pdi(result,path):
    print("Not developed yet")

def comp_on_checker(img,tile: int=8):
    img =img.convert("RGBA")
    w,h=img.size
    checker=Image.new("RGB",(w,h))
    pix=checker.load()
    c1,c2=(200,200,200),(160,160,160)
    for y in range(h):
        for x in range(w):
            pix[x,y]=c1 if(x // tile+y // tile)%2 ==0 else c2
    checker.paste(img,mask=img.split()[3])
    return checker

def comp_on_color(img,bg):
    if img.mode =="RGBA":
        bg_img = Image.new("RGB",img.size,bg)
        bg_img.paste(img.convert("RGB"),mask=img.split()[3])
        return bg_img
    return img.convert("RGB")

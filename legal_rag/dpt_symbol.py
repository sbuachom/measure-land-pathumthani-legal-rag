"""Read only the actual DPT use-code swatch already loaded in its result card.

The original November application displayed this image next to NAME (area).
Clear solid colors may be named conservatively. Complex/patterned/empty icons
are retained visually but not guessed. No coordinate-to-color lookup table.
"""
import base64
import colorsys
import struct
from urllib.parse import urlsplit
import fitz
import numpy as np

PREFIX="data:image/png;base64,"
MAX_PNG_BYTES=256*1024

def is_dpt_usecode_url(value):
    try:
        p=urlsplit(str(value or ""))
        return p.scheme=="https" and p.hostname=="landuseplan.dpt.go.th" and p.port in (None,443) and not p.username and not p.password and p.path.startswith("/files/images/usecode/") and len(p.path)>len("/files/images/usecode/")
    except (TypeError,ValueError):
        return False

def classify_solid_rgb(rgb):
    r,g,b=(int(v) for v in rgb)
    h,s,v=colorsys.rgb_to_hsv(r/255,g/255,b/255)
    h*=360
    # White/black may be empty pixels or border: do not infer them.
    if s<.12:
        if 100<=max(r,g,b)<=165:return "สีเทา"
        if 175<=max(r,g,b)<=219:return "สีเทาอ่อน"
        return None
    if s<.24 or v<.48:return None
    if h<=12 or h>=344:
        if s>=.72:return "สีแดง"
        if v>=.8 and .28<=s<=.65:return "สีชมพู"
    if 325<=h<344 and v>=.8 and .28<=s<=.67:return "สีชมพู"
    if 20<=h<=44 and s>=.55 and v>=.75:return "สีส้ม"
    if 49<=h<=72 and s>=.5 and v>=.78:return "สีเหลือง"
    if 67<=h<=87 and .30<=s<=.70 and .50<=v<=.77:return "สีเขียวมะกอก"
    if 88<=h<=158:
        if .25<=s<=.47 and v>=.73:return "สีเขียวอ่อน"
        if s>=.52:return "สีเขียว"
    if 194<=h<=251 and s>=.48:return "สีน้ำเงิน"
    if 260<=h<=308:
        if v>=.75 and .24<=s<=.45:return "สีม่วงอ่อน"
        if s>=.48:return "สีม่วง"
    return None

def decode_dpt_symbol(data_url,source_url):
    """Decode a bounded PNG, then check its dominant color; return evidence.

    The exact actual icon (not a generated color card) is retained even when
    it cannot be converted into a trustworthy color name.
    """
    if not is_dpt_usecode_url(source_url) or not isinstance(data_url,str) or not data_url.startswith(PREFIX) or len(data_url)>MAX_PNG_BYTES*2:return {}
    try:
        data=base64.b64decode(data_url[len(PREFIX):],validate=True)
        if not 24<=len(data)<=MAX_PNG_BYTES or data[:8]!=bytes.fromhex("89504e470d0a1a0a") or data[12:16]!=b"IHDR":return {}
        width,height=struct.unpack(">II",data[16:24])
        if not (8<=width<=512 and 8<=height<=512):return {}
        pix=fitz.Pixmap(data)
        if pix.colorspace.n!=3:pix=fitz.Pixmap(fitz.csRGB,pix)
        arr=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width,pix.n)
        # Exclude tiny antialiased margins, but do not crop away a broad frame.
        dx=max(1,width//20);dy=max(1,height//20)
        a=arr[dy:height-dy,dx:width-dx]
        rgb=a[:,:,:3].reshape(-1,3)
        opaque=a[:,:,3].reshape(-1)>=245 if pix.alpha else np.ones(len(rgb),dtype=bool)
        if not len(rgb) or np.mean(opaque)<.90:return {"data_url":data_url,"source_url":source_url,"color":None}
        sample=rgb[opaque]
        med=np.median(sample,axis=0)
        # Strong requirement: a large majority must be one close RGB cluster.
        coherent=np.mean(np.max(np.abs(sample.astype(float)-med),axis=1)<=18)
        color=classify_solid_rgb(med) if coherent>=.92 else None
        return {"data_url":data_url,"source_url":source_url,"color":color,"dominant_rgb":[int(round(c)) for c in med],"solid_share":round(float(coherent),4)}
    except (ValueError,TypeError,RuntimeError,IndexError,struct.error):
        return {}

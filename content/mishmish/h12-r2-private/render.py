"""Run from task root. Private outputs only. Pixel rectangles use exclusive right/bottom."""
from pathlib import Path
import math,json,subprocess as sp, functools, wave, hashlib
import numpy as np, freetype, uharfbuzz as hb, imageio_ffmpeg
from PIL import Image,ImageDraw,ImageFilter,ImageChops
src=Path('source')
out=Path('private')
out.mkdir(exist_ok=True)
base=Path(__file__).parent.parent
a,b=sorted(base.glob('mm-ar-d1215h12-*/storyboard3.json'))
v,p=[json.loads(i.read_text('utf8')) for i in (a,b)]
V,P=v['id']+'-r2',p['id']+'-r2'
photos=out/P
photos.mkdir(exist_ok=True)
ff=imageio_ffmpeg.get_ffmpeg_exe()
movie=out/(V+'.mp4')
face=freetype.Face(str(src/'bold.ttf'))
font=hb.Font(hb.Face((src/'bold.ttf').read_bytes()))
@functools.lru_cache(None)
def ink(line,size):
    buf=hb.Buffer()
    import re
    # Single RTL shaping run: supply numeric subruns in reverse so visual digits stay LTR.
    buf.add_str(re.sub('[٠-٩]+',lambda m:m[0][::-1],line))
    buf.guess_segment_properties()
    font.scale=(size*64,size*64)
    face.set_pixel_sizes(0,size)
    hb.shape(font,buf)
    mask=Image.new('L',(2400,400))
    x=100
    for g,t in zip(buf.glyph_infos,buf.glyph_positions):
        assert g.codepoint
        face.load_glyph(g.codepoint,freetype.FT_LOAD_RENDER)
        s=face.glyph
        m=s.bitmap
        if m.width:
            patch=Image.frombytes('L',(m.width,m.rows),bytes(m.buffer))
            pos=(round(x+t.x_offset/64)+s.bitmap_left,240-round(t.y_offset/64)-s.bitmap_top)
            if not (0<=pos[0]<=mask.width-m.width and 0<=pos[1]<=mask.height-m.rows):
                raise ValueError('glyph buffer overflow')
            layer=Image.new('L',mask.size)
            layer.paste(patch,pos)
            mask=ImageChops.lighter(mask,layer)
        x+=t.x_advance/64
    return mask.crop(mask.getbbox())
imgs={k:Image.open(src/(k+'.jpg')).convert('RGB') for k in v['assets']}
# All demo pixels reproduced at native scale or smaller
rects={'sun':('app_companion_ar',(246,1112,994,1650)),
       'room':('app_companion_ar',(249,1102,1001,2142)),
       'rug':('app_companion_ar',(249,1585,1001,2120)),
       'friend':('app_companion_ar',(476,1602,814,1940)),
       'focus':('app_focus_ar',(416,1252,840,1676)),
       'day':('app_companion_ar',(496,1122,882,1508)),
       'old':('app_insights_ar',(286,1580,1034,2240))}
# Reviewed native RGB interiors: artwork only. Reject any unclassified UI.
artwork={
    "sun": "dd5d4b52a5f3386551193a6f7c3ffb2fbf76ea0f0d1ae54f4059333349ac130b",
    "room": "5a13abbef62d0ba4df41186205b373a5a54926e2715e12a872bcb763f3ac198a",
    "rug": "a9be0f12fe1e6867ab253845fc055cff76d9a9a11e704515b520c042b7727640",
    "friend": "32cedeb0f0e610a61f28615722f5818ea9f279518f667cde9f5a8f4a526d3ea6",
    "focus": "9be2631640f9411312f096869022b75e3fb322fa15dfaacedc380a3ab9b676ec",
    "day": "060fb5fe48855f94508a266c2f8825dd1c506171ff562c5166b9b99d20324a63"
}
def safe_box(mask,x,y):
    # All nonzero coverage, before canvas clipping, in half-open coordinates.
    l,t,r,b=mask.getbbox()
    box=(x+l,y+t,x+r,y+b)
    if box[0]<65 or box[1]<270 or box[2]>1016 or box[3]>1241:
        raise ValueError(f'unsafe ink {box}')
    return box

def paint(im,color,mask,x,y,boxes):
    boxes.append(safe_box(mask,x,y))
    im.paste(color,(x,y,x+mask.width,y+mask.height),mask)

bounds={}
gold='#edc686'
@functools.lru_cache(None)
def page(text):
    im=Image.new('RGB',(1080,1920),'#132c45')
    d=ImageDraw.Draw(im)
    layers={'glyph':[], 'stroke':[], 'controls':[]}
    lines=text.split('|')
    for size in range(110,66,-1):
        masks=[ink(line,146 if line=='مشمش' else size) for line in lines]
        if max(m.width for m in masks)<=800:break
    for m,y in zip(masks,[410] if len(lines)==1 else [343,494]):
        x,y=500-m.width//2,y-m.height//2
        assert x>=72 and x+m.width<=928 and y>=230 and y+m.height<600
        bounds.setdefault(text,[]).append([x,y,x+m.width,y+m.height])
        shadow=Image.new('L',(m.width+18,m.height+18))
        shadow.paste(m,(9,9))
        paint(im,'#07192b',shadow.filter(ImageFilter.MaxFilter(11)),x-9,y-5,layers['stroke'])
        paint(im,'white',m,x,y,layers['glyph'])
    return im,layers
def star(d,x,y,r):
    d.polygon([(x,y-r),(x+r*.23,y-r*.22),(x+r*.75,y),(x+r*.23,y+r*.22),(x,y+r),(x-r*.23,y+r*.22),(x-r*.75,y),(x-r*.23,y-r*.22)],fill=gold)
def render(text,key,u=.65,evidence=None):
    template,layers=page(text)
    im=template.copy()
    d=ImageDraw.Draw(im)
    name,box=rects[key]
    pic=imgs[name].crop(box)
    if hashlib.sha256(pic.tobytes()).hexdigest()!=artwork.get(key):
        raise ValueError('Unreviewed crop: '+key)
    if evidence is not None:
        evidence.update(layers,crop=key)
    w,h=pic.size
    circle=w==h
    # Uniform subpixel camera move within a stationary aperture
    scale=(.84+.16*u if circle else .91+.09*u)
    W,H=round(w*(.84 if circle else .91)),round(h*(.84 if circle else .91))
    if key=='room':W,H=572,790
    if key=='room':scale=.761+.036*u
    dx,dy=(w-W/scale)/2,(h-H/scale)/2
    pic=pic.resize((W,H),Image.Resampling.LANCZOS,box=(max(0,dx),max(0,dy),min(w,w-dx),min(h,h-dy)))
    cx,cy=500,1010
    x,y=cx-W//2,cy-H//2
    if circle:
        for i,col in enumerate(['#1a3753','#21415d','#294963']):
            r=352-i*56+round(10*u)
            d.ellipse((cx-r,cy-r,cx+r,cy+r),fill=col)
        for t in range(12):
            ang=t*math.pi/6+.08*u
            star(d,cx+round(310*math.cos(ang)),cy+round(310*math.sin(ang)),16 if t%3==0 else 7)
    radius=W//2 if circle else 64
    mask=Image.new('L',(W*3,H*3))
    ImageDraw.Draw(mask).rounded_rectangle((0,0,W*3-1,H*3-1),radius*3,fill=255)
    mask=mask.resize((W,H),Image.Resampling.LANCZOS)
    d.rounded_rectangle((x-10,y-10,x+W+9,y+H+9),radius+10,outline=gold,width=3)
    im.paste(pic,(x,y),mask)
    if not circle and key!='room':
        for yy in (y-65,y+H+65):
            star(d,500,yy,21)
            for s in (-1,1):d.line((500+s*34,yy,500+s*129,yy),gold,2)
    return im
cuts=[0,39,75,117,189,255,327]
video=['كم مرّة قلت:|بعد هذا الفيديو؟','هذا هو|الفيديو الأخير.','مشمش ينبّهك|عند دخول الوقت','وتتابع صلواتك|يومًا بيوم','والقطّ ينتظرك|بعد الصلاة','مشمش|مواقيت الصلاة وتتبّعها']
vk=['focus','rug','focus','sun','room','focus']
slides=['يومك فيه|١٤٤٠ دقيقة','الصلوات الخمس:|١٧ ركعة','كم دقيقة|تخصّص للصلاة؟','فأين تذهب|بقية الدقائق؟',video[2],'وشاشة هادئة|حتى تصلّي','وترى صلواتك|يومًا بيوم','وقطّ صغير|يرافقك','كم ساعة|على هاتفك اليوم؟','اكتب الرقم|في التعليقات']
pk=['focus','room','day','rug','sun','focus','sun','friend','focus','room']
def frame(i,evidence=None):
    j=sum(i>=k for k in cuts)-1
    u=(i-cuts[j])/(cuts[j+1]-cuts[j]-1)
    return render(video[j],vk[j],u if j!=5 else 1-u,evidence)
def sound():
    rate=48000
    rng=np.random.default_rng(1215)
    def air(n,w):
        a=np.convolve(rng.normal(size=n),np.hanning(w),'same')
        return a/np.std(a)
    n=327*1600
    t=np.arange(n)/rate
    track=air(n,110)*.0035*np.minimum(1,np.minimum(t,10.9-t)*25)
    for i,fr in enumerate(cuts[:-1]):
        start=fr*1600
        z=t[:24000]
        # finger contact on glass, cloth swipe, soft padded landing
        decay=[38,18,42,37,14,30][i]
        amp=[.145,.075,.105,.108,.069,.083][i]
        hit=air(len(z),[21,50,24,27,83,39][i])
        env=(1-np.exp(-z*(120 if i in (1,4) else 1700)))*np.exp(-z*decay)
        f=amp*env*hit
        f+=.19*np.sin(2*np.pi*(185-85*z)*z)*np.exp(-z*47)
        track[start:start+len(z)]+=f
    with wave.open(str(src/'ambient.wav'),'wb') as w:
        w.setparams((1,2,rate,0,'NONE',''))
        w.writeframes((track*.59/max(abs(track))*32767).astype('<i2').tobytes())
def build():
    sound()
    for i,(s,k) in enumerate(zip(slides,pk),1):
        render(s,k).save(photos/f'{i:02}.jpg',quality=97,subsampling=0)
    proc=sp.Popen([ff,'-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920','-r','30','-i','-','-i',str(src/'ambient.wav'),'-c:v','libx264','-threads','4','-crf','15','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',str(movie)],stdin=sp.PIPE)
    for i in range(327):proc.stdin.write(frame(i).tobytes())
    proc.stdin.close()
    assert proc.wait()==0
    (out/'layout.json').write_text(json.dumps(dict(rects=rects,bounds=bounds,cuts=cuts,video=video,shots=vk,photos=slides,details=pk),ensure_ascii=False,indent=2),'utf8')
if __name__=='__main__':build()


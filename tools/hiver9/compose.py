"""Run from task root with Pillow, numpy, imageio-ffmpeg. Offline only."""
from pathlib import Path as P
import hashlib, json, subprocess as sp, re, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import imageio_ffmpeg

take=P('data/take/data/capture/hiver-asr-fr/take-3c426a5')
seal=P('data/seal/private-fr-asr-seal/take-ac508e19')
board=P('storyboard-r9.json')
b=json.loads(board.read_bytes())
shots=b['shots']
out=P('private-r9')
ff=[imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-nostdin','-y']
def require(ok,what):
    if not ok: raise ValueError(what)
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def frame(i):
    return f'frame_{i:04d}.png'
def verify():
    for path,root,pin,count in [
        (P('data/take/SHA256SUMS.txt'),take,'3bc5fb7718cfeaf8d1803123b52f0f5aed68cd2b21acfe732afd3d6f8de8443f',100),
        (seal/'SHA256SUMS.txt',seal,'3ff6914af31524555344678a0e3704c536bcc34092f8ca868eab36aa1f2bea5e',51)]:
        require(sha(path)==pin,path)
        sums={line.split()[1]:line.split()[0] for line in path.read_text().splitlines()}
        require(sorted(x.name for x in root.glob('frame_*.png'))==[frame(i) for i in range(count)],root)
        for name,h in sums.items():
            if name=='content-mm-fr-asr-take.md': continue # not a capture input
            require(sha(root/name)==h,root/name)
        meta=json.loads((root/('bounds.json' if root==take else 'frame-map.json')).read_bytes())
        require(meta['fps']==25 and len(meta['frames'])==count,root)
        prev=0
        for i,row in enumerate(meta['frames']):
            name=frame(i)
            with Image.open(root/name) as im:
                require(list(im.size)==meta['size_px']==([1179,2556] if root==take else [864,864]),name)
            require(row['file']==name and row['t_ms']==40*i and name in sums,name)
            if root==seal:
                require(row['index']==i and row['reference_frame']==30+i and row['sha256']==sums[name],name)
                require(prev<=row['check_progress']<=1,name)
                prev=row['check_progress']
            else:
                require(row['state']==('focus' if i<30 else 'confirmation' if i<85 else 'today'),name)
                if i==85:
                    require(row['icon']==[118,1339,176,1397] and row['text'][0]['value']=='Asr',name)
                    require(all(t['bounds'][0]>206 for t in row['text']),name)
    require(prev==1 and meta['frames'][0]['check_progress']==0 and meta['sheet_indices']==[0,25,50],'map')
    require('9e8ba1bbc3a9' in P('data/seal/RESULT.md').read_text() and 'Verdict: PASSED' in P('data/seal/RESULT.md').read_text(),'seal test')
    for k in ('bold.ttf','room.png','bed.mp3'):
        require(sha(P('inputs')/k)==b['inputs'][k],k)
    require(b['inputs']['bed.mp3']==b['sound']['sha256'] and b['sound']['start']==196,'bed')
    require([(s['start'],s['end']) for s in shots]==[(0,40),(40,80),(80,131),(131,161),(161,206),(206,286)],'timing')
    print('Verified 100 take and 51 seal frames, maps, sheet, assets',flush=True)

def line(im,txt,y,size,limit=834):
    draw=ImageDraw.Draw(im)
    while size>40:
        font=ImageFont.truetype('inputs/bold.ttf',size)
        if draw.textlength(txt,font=font)<limit: break
        size-=1
    require(size>40,txt)
    draw.text((510,y),txt,font=font,anchor='mm',fill='white',stroke_width=4,stroke_fill='#0a1525')
def band(im,cap):
    if cap:
        h=140 if len(cap)==2 else 88
        ImageDraw.Draw(im).rectangle((0,470-h,1080,470+h),fill='#14273d')
        for i,text in enumerate(cap): line(im,text,470+112*(i-(len(cap)-1)/2),94)
def roomshot(room,crop,zoom):
    x,y,r,t=crop
    cx,cy=(x+r)*660,(y+t)*1434
    w=(r-x)*660/zoom
    h=w*16/9
    return room.resize((1080,1920),Image.Resampling.LANCZOS,box=(cx-w,cy-h,cx+w,cy+h))
def render():
    room=Image.open('inputs/room.png').convert('RGB')
    matte=Image.new('RGB',(1080,1920),'#14273d')
    # Preserve the exported ring pixels only. All timer lettering lies inside r=266.
    y,x=np.ogrid[:640,:640]
    radius=np.hypot(x-319,y-317.5)
    mask=Image.fromarray((np.clip((radius-275)/6,0,1)*np.clip((304-radius)/6,0,1)*255).astype('uint8'))
    tile=Image.open(take/frame(85)).convert('RGB').crop((88,1309,206,1427))
    # Extract the brighter native tile from the darker row without tracing its shape.
    tile_mask=Image.fromarray((np.clip((np.asarray(tile.convert('L'),dtype=float)-65)/12,0,1)*255).astype('uint8'))
    blur=ImageEnhance.Brightness(roomshot(room,shots[4]['crop'],1.08).filter(ImageFilter.GaussianBlur(40))).enhance(.38)
    for k,s in enumerate(shots):
        cap=s['caption']
        for n in range(s['start'],s['end']):
            i=n-s['start']
            f=i/(s['end']-s['start']-1)
            if k==0:
                im=matte.copy()
                with Image.open(take/frame(min(i,29))) as src:
                    ring=src.crop((270,405,910,1045)).convert('RGB')
                w=round(640+70*f)
                pos=(510-w//2,880-w//2)
                im.paste(ring.resize((w,w)),pos,mask.resize((w,w)))
                for j,t in enumerate(cap): line(im,t,825+110*j,78,496)
            elif k==1:

                w=round(207+20*f)
                top=945-w//2
                im=matte.copy()
                im.paste(tile.resize((w,w),Image.Resampling.LANCZOS),(510-w//2,top),tile_mask.resize((w,w)))
                band(im,cap)
            elif k==2:
                im=matte.copy()
                with Image.open(seal/frame(i)) as src: im.paste(src,(78,513),src)
                band(im,cap)
            elif k<5:
                im=roomshot(room,s['crop'],1+.09*f)
                band(im,cap)
            else:
                im=blur.resize((1080,1920),box=(24*f,42*f,1080-24*f,1920-42*f))
                for t,y0,fs in zip(cap,[660,875,963,1160],[140,59,55,64]): line(im,t,y0,fs)
            yield im

def run(args):
    p=sp.run(ff+args,stdout=sp.DEVNULL,stderr=sp.PIPE,text=True,errors='replace')
    require(p.returncode==0,p.stderr[-1800:])
    return p.stderr
def loud(log):
    return json.loads(re.findall(r'\{[^{}]*"input_i"[^{}]*\}',log)[-1])
def encode():
    out.mkdir(exist_ok=True)
    target=out/(b['id']+'.mp4')
    bed=['-ss','196','-t','11.44','-i','inputs/bed.mp3']
    mix='atrim=duration=11.44,asetpts=PTS-STARTPTS,afade=t=in:d=0.05,afade=t=out:st=10.24:d=1.2,loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json'
    stats=loud(run(bed+['-af',mix,'-f','null','-']))
    mix+=':measured_I={input_i}:measured_LRA={input_lra}:measured_TP={input_tp}:measured_thresh={input_thresh}:offset={target_offset}:linear=true'.format(**stats)
    cmd=ff+['-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920','-r','25','-i','-']+bed+['-af',mix,'-c:v','libx264','-threads','4','-preset','veryfast','-crf','15','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-ac','2','-ar','48000','-movflags','+faststart',str(target)]
    with sp.Popen(cmd,stdin=sp.PIPE) as p:
        for im in render(): p.stdin.write(im.tobytes())
        p.stdin.close()
        require(p.wait()==0,'encode')
    audit(target,stats)
def audit(target,stats):
    log=run(['-i',str(target),'-vf','showinfo','-af','silencedetect=n=-50dB:d=0.1,loudnorm=print_format=json','-f','null','-'])
    (out/'decode.log').write_text(log,encoding='utf8')
    pts=[float(x) for x in re.findall(r'\bn:\s*\d+\s+pts:\s*\d+\s+pts_time:([\d.]+)',log)]
    require(pts==[i/25 for i in range(286)] and '1080x1920' in log and '25 fps' in log,'PTS')
    levels=loud(log)
    require(-16<=float(levels['input_i'])<=-12 and float(levels['input_tp'])<=-1,'levels')
    cells=[0,8,20,39,40,60,79,80,90,91,96,105,106,130,131,146,160,161,183,205,206,246,284,285]
    sheet=Image.new('RGB',(6*220,4*410),'#101824')
    full=out/'decoded'
    full.mkdir(exist_ok=True)
    run(['-i',str(target),'-vf','select='+'+'.join(f'eq(n\\,{n})' for n in cells),'-fps_mode','passthrough','-start_number','0',str(full/'%02d.png')])
    for i,n in enumerate(cells):
        x,y=i%6*220,i//6*410
        with Image.open(full/f'{i:02d}.png') as im: sheet.paste(im.resize((216,384)),(x,y))
        ImageDraw.Draw(sheet).text((x+6,y+385),f'{i:02d}    f{n}    {n/25:.2f} s',font=ImageFont.truetype('inputs/bold.ttf',15))
    sheet.save(out/'transitions.png')
    windows={}
    for start,end in [(0,.5),(1.6,2),(3.64,4),(5.24,5.64),(8.24,8.64),(10.94,11.44)]:
        w=run(['-i',str(target),'-vn','-af',f'atrim=start={start}:end={end},volumedetect','-f','null','-'])
        windows[str(start)]=re.findall(r'(?:mean|max)_volume: (.+)',w)
    report=dict(file=target.name,sha256=sha(target),bytes=target.stat().st_size,board=sha(board),streams=[l.strip() for l in log.split('Stream mapping:')[0].splitlines() if 'Stream #' in l or 'Duration:' in l],frames=len(pts),every_pts_step_ms=40,card_frames=80,sheet=cells,first_pass=stats,decoded=levels,silence=[l for l in log.splitlines() if 'silence_' in l],window_mean_peak=windows)
    (out/'report.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':
    verify()
    if '--verify' not in sys.argv: encode()

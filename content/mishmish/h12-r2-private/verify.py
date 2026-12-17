from render import *
if not __debug__:
    raise RuntimeError("Run without -O")
# Single faint pixels count, including outlines and any future controls.
probe=Image.new('L',(3,3))
probe.putpixel((1,1),1)
for x,y in [(65,270),(1015,1240)]:
    assert safe_box(probe,x-1,y-1)==(x,y,x+1,y+1)
tests=[]
for x,y in [(64,500),(1016,500),(500,269),(500,1241)]:
    try:
        paint(Image.new('RGB',(1080,1920)),'black',probe,x-1,y-1,[])
    except ValueError as exc:
        tests.append(str(exc))
    else:
        raise AssertionError('escaped unsafe paint')
evidence=[]
def record(item,im,expected,layers):
    boxes=layers['glyph']+layers['stroke']+layers['controls']
    union=[op(col) for op,col in zip((min,min,max,max),zip(*boxes))]
    result=check(im,expected)
    evidence.append(dict(item=item,**layers,ink_union=union,
        decoded_bright=result[2:],raw_sha256=hashlib.sha256(expected.tobytes()).hexdigest()))
    rows.append(','.join(map(str,[item]+result+union)))
review=out/'review'
review.mkdir(exist_ok=True)
def sheet(ims,cols,name,w=1080):
    h=w*16//9
    canvas=Image.new('RGB',(w*cols,h*((len(ims)+cols-1)//cols)))
    for i,img in enumerate(ims):
        canvas.paste(img.resize((w,h)),(i%cols*w,i//cols*h))
    canvas.save(review/(name+'.png'))
def check(im,expected):
    assert im.size==(1080,1920)
    err=ImageChops.difference(im.convert('L'),expected.convert('L'))
    mean=float(np.asarray(err).mean())
    peak=err.getextrema()[1]
    assert mean<2 and peak<90,(mean,peak)
    box=im.convert('L').point(lambda x:255 if x>150 else 0).getbbox()
    # Diagnostic only. Brightness includes decor and misses dark strokes.
    return [round(mean,4),peak,*box]
def decode(args):
    return [ff,'-v','error','-xerror','-i',str(movie)]+args+['-']
sound()
audio=np.frombuffer(sp.check_output(decode(['-vn','-f','f32le'])),dtype='<f4')
assert abs(len(audio)-523200)<1024 and abs(audio).max()<1
summary={'peak_dBFS':float(20*np.log10(abs(audio).max())),'samples':len(audio),'cue_ms_and_correlation':[]}
ref=np.frombuffer((src/'ambient.wav').read_bytes()[44:],dtype='<i2')
for fr in cuts[:-1]:
    a=fr*1600
    z=audio[a:a+7200]
    corr=float(np.corrcoef(z,ref[a:a+7200])[0,1])
    assert corr>.9
    summary['cue_ms_and_correlation'].append([fr*1000/30,corr])
proc=sp.Popen(decode(['-an','-f','rawvideo','-pix_fmt','rgb24']),stdout=sp.PIPE)
indices=[0,9,19,39,57,75,96,117,153,188,189,222,255,291,326]
select={}
allframes=[]
rows=['item,mean_abs_luma_error,max_abs_luma_error,bright_l,bright_t,bright_r,bright_b,ink_l,ink_t,ink_r,ink_b']
for i in range(327):
    im=Image.frombytes('RGB',(1080,1920),proc.stdout.read(1080*1920*3))
    layers={}
    record(i,im,frame(i,layers),layers)
    if i in indices or i in [116,190,38,74,254]:select[i]=im
    allframes.append(im.resize((90,160)))
assert not proc.stdout.read() and proc.wait()==0
sheet(allframes,21,'all327',90)
sheet(allframes[117:189],12,'window72',90)
sheet([select[i] for i in indices],5,V+'.contact')
sheet([select[i] for i in indices],5,'video-small',216)
sheet([select[i] for i in [116,117,153,188,189,190]],3,'edges')
pics=[]
for i,path in enumerate(sorted(photos.glob('*.jpg'))):
    im=Image.open(path).convert('RGB')
    assert path.name==f'{i+1:02}.jpg'
    layers={}
    record(path.name,im,render(slides[i],pk[i],evidence=layers),layers)
    pics.append(im)
assert len(pics)==10
sheet(pics,5,P+'.contact')
sheet(pics,5,'photos-small',252)
sheet([select[i] for j in cuts[1:-1] for i in (j-1,j)],2,'cut-pairs',390)
sheet([select[i] for i in cuts[:-1]],3,'phone-video',390)
sheet(pics,5,'phone-slides',390)
(review/'ink.json').write_text(json.dumps(dict(half_open_limits=[65,270,1016,1241],
    rejected=tests,items=evidence),indent=2))
(review/'inspection.csv').write_text('\n'.join(rows))
(review/'audio.json').write_text(json.dumps(summary,indent=2))
print(summary)


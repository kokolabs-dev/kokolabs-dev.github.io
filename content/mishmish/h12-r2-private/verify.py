from render import *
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
    assert box[0]>=60 and box[1]>=220 and box[2]<=940 and box[3]<=1440,box
    return [round(mean,4),peak,*box]
def decode(args):
    return [ff,'-v','error','-xerror','-i',str(movie)]+args+['-']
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
rows=['item,mean_abs_luma_error,max_abs_luma_error,left,top,right,bottom']
for i in range(327):
    im=Image.frombytes('RGB',(1080,1920),proc.stdout.read(1080*1920*3))
    rows.append(','.join(map(str,[i]+check(im,frame(i)))))
    if i in indices or i in [116,190]:select[i]=im
    allframes.append(im.resize((90,160)))
assert not proc.stdout.read() and proc.wait()==0
sheet(allframes,21,'all327',90)
sheet(allframes[117:189],12,'changed72',90)
sheet([select[i] for i in indices],5,V+'.contact')
sheet([select[i] for i in indices],5,'video-small',216)
sheet([select[i] for i in [116,117,153,188,189,190]],3,'edges')
pics=[]
for i,path in enumerate(sorted(photos.glob('*.jpg'))):
    im=Image.open(path).convert('RGB')
    rows.append(','.join(map(str,[path.name]+check(im,render(slides[i],pk[i])))))
    pics.append(im)
assert len(pics)==10
sheet(pics,5,P+'.contact')
sheet(pics,5,'photos-small',252)
for label,im in [('f117',select[117]),('f153',select[153]),('f188',select[188]),('03',pics[2]),('07',pics[6])]:
    detail=Image.new('RGB',(1600,800),'#132c45')
    detail.paste(imgs['app_insights_ar'].crop(rects['old'][1]),(26,70))
    detail.paste(im.crop((100,610,900,1410)),(800,0))
    detail.save(review/(label+'-comparison.png'))
(review/'inspection.csv').write_text('\n'.join(rows))
(review/'audio.json').write_text(json.dumps(summary,indent=2))
print(summary)


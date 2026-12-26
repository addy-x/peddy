"""Hugo as a jointed paper doll: cut from one clean drawing (design/pet-motion/hugo.png), moved round its joints.

  python packaging/make_hugo.py

pets/run-Hugo.png          how it stands
frames/run-Hugo.png        the row of 16 drawings every pet has, and four rows of 16 for its tricks
frames/run-Hugo-moves.png  one round of walking in 24 drawings
frames/run-Hugo-shows.png  the tricks in more drawings: showing its muscles, dumbbells, a nap, sunglasses
In design/pet-motion/hugo.png its front stands beside it, seen for a moment while it turns round.
"""
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

from make_pets import cutout

HERE = Path(__file__).resolve().parent.parent
PEDDY, W, H, K = HERE / "peddy", 336, 378, 2          # size of the source, and how much larger it is worked on
STEPS, SHOW, SMALL = 24, 96, 240                      # drawings of a round of walking and of a trick; size of the latter
strip = Image.open(HERE / "design" / "pet-motion" / "hugo.png")
src = cutout(strip.crop((0, 0, W, H))).resize((W * K, H * K), Image.LANCZOS)
INK=(27,30,43)
def curve(pts,n=14,closed=True):
    out=[];m=len(pts)
    for i in range(m if closed else m-1):
        a,b,c,d=(pts[(i+j)%m] if closed else pts[min(m-1,max(0,i+j))] for j in (-1,0,1,2))
        for k in range(n):
            t=k/n; out.append(tuple(.5*((2*b[q])+(-a[q]+c[q])*t+(2*a[q]-5*b[q]+4*c[q]-d[q])*t*t+(-a[q]+3*b[q]-3*c[q]+d[q])*t**3)*K for q in (0,1)))
    return out
def mask(pts,smooth=True,soft=.8):
    m=Image.new("L",src.size); ImageDraw.Draw(m).polygon(curve(pts) if smooth else [(x*K,y*K) for x,y in pts],fill=255); return m.filter(ImageFilter.GaussianBlur(soft*K))
def part(m,img=src): o=img.copy(); o.putalpha(ImageChops.multiply(img.getchannel("A"),m)); return o
blue=src.getpixel((147*K,212*K))[:3]; near=src.getpixel((145*K,300*K))[:3]
# torso: painted, because the arms hide its sides; the belly and the neck are Gemini's
T=[(130,182),(116,212),(109,250),(112,282),(128,301),(166,307),(203,303),(224,284),(231,250),(226,214),(212,182),(170,178)]
torso=Image.new("RGBA",src.size); d=ImageDraw.Draw(torso); c=curve(T); d.polygon(c,fill=(*blue,255))
sh=Image.new("L",src.size); ImageDraw.Draw(sh).polygon(curve([(100,200),(121,215),(119,250),(124,280),(140,296),(170,300),(210,296),(215,315),(120,315),(98,280)]),fill=70); inside=mask(T)
torso.paste((86,102,124),mask=ImageChops.multiply(sh.filter(ImageFilter.GaussianBlur(2)),inside)); torso.putalpha(inside)
d=ImageDraw.Draw(torso); d.line(c+c[:2],fill=INK,width=round(4.6*K),joint="curve")
r,g,b=(src.getchannel(x) for x in "RGB")
warm=ImageChops.subtract(r,b).point(lambda v:255 if v>2 else 0); belly=ImageChops.multiply(warm.filter(ImageFilter.MedianFilter(5)),mask([(140,210),(232,210),(232,296),(140,296)],False,0))
belly=belly.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1)); torso.alpha_composite(part(belly)); torso.alpha_composite(part(mask([(180,266),(192,266),(192,277),(180,277)],False,1)))
torso.alpha_composite(part(mask([(140,176),(208,176),(206,196),(190,203),(165,204),(146,197)],True,1.5)))
head=part(mask([(92,22),(236,22),(266,105),(246,160),(228,174),(212,183),(190,188),(165,189.5),(143,186.5),(126,181),(98,165)],False,.5))
HIP,FHIP,NECK,G=(144,284),(198,284),(168,186),351
def make_leg(img,colour,pts):
    """The leg nearest to us out of a drawing, with a round top so that the joint does not show."""
    leg=Image.new("RGBA",src.size); hp=Image.new("L",src.size); ImageDraw.Draw(hp).ellipse([v*K for v in (124.5,277,170.5,318)],fill=255); leg.paste((*colour,255),mask=hp.filter(ImageFilter.GaussianBlur(1)))
    leg.alpha_composite(part(mask(pts,False,.5),img))
    ImageDraw.Draw(leg).line([v*K for v in (172,303,172.3,325,173.2,343)],fill=INK,width=round(4.2*K),joint='curve'); return leg
leg=make_leg(src,near,[(112,296),(122,293),(172,297),(171.5,320),(171,343),(175,347),(175,356),(112,356)])
# the far leg: the same one, darker
dark=lambda im,f=.80:Image.merge("RGBA",(*ImageEnhance.Brightness(im.convert("RGB")).enhance(f).split(),im.getchannel("A")))
fleg=dark(leg)
def moved(im,at,deg=0,sy=1.0,dx=0,dy=0):
    """Turned round a joint, forward and up is positive; `sy` shortens it along its length."""
    a=math.radians(deg); co,si=math.cos(a),math.sin(a); cx,cy=at[0]*K,at[1]*K; X,Y=cx+dx*K,cy+dy*K
    return im.transform(im.size,Image.AFFINE,(co,-si,cx-co*X+si*Y,si/sy,co/sy,cy-si/sy*X-co/sy*Y),Image.BICUBIC)
A,L=30,66      # how far a leg swings, in degrees, and how long it is
def swing(p):
    p%=1
    if p<.5: return A*(1-4*p)*(.85)+A*.15*math.cos(2*math.pi*p), 0.0          # on the ground, going back evenly
    q=(p-.5)*2; e=q*q*(3-2*q); return A*(2*e-1), math.sin(math.pi*q)**1.3      # through the air
def cell(im):
    s=237/291; w=im.resize((round(W*s),round(H*s)),Image.LANCZOS); o=Image.new("RGBA",(340,340)); o.paste(w,(170-round(168*s),300-round(G*s))); return o
SHN,SHF=(125,203),(217,203); BL,DK=blue,tuple(round(v*.86) for v in blue)
def elbow(a,h,bend,L1=45,L2=43):
    dx,dy=h[0]-a[0],h[1]-a[1]; q=max(8,math.hypot(dx,dy)); f=max(1,q/(L1+L2-1)); l1,l2=L1*f,L2*f
    c=max(-1,min(1,(l1*l1+q*q-l2*l2)/(2*l1*q))); t=math.atan2(dy,dx)+bend*math.acos(c); return (a[0]+l1*math.cos(t),a[1]+l1*math.sin(t))
def middle(a,h,bend,L1=45,L2=43):
    """61 places along the middle of an arm: a rubbery bend instead of a corner."""
    e=elbow(a,h,bend,L1,L2); m=[e[i]*1.45-(a[i]+h[i])*.225 for i in (0,1)]
    return [tuple((1-u)**2*a[i]+2*u*(1-u)*m[i]+u*u*h[i] for i in (0,1)) for u in (k/60 for k in range(61))]
SLEEVE,ONHEAD,HEM,BACK,FRONT={},[],[],[],[]     # clothes, by make_hugo_outfits.py: colour and how much wider along each arm; a hat; what hangs over the legs; a cape or a bag behind it; seen from the front
def behind(im,deg,dx,dy):
    """A cape, a bag or balloons, never below the ground."""
    for back in BACK:
        lay=moved(back,(168,300),deg,1,dx,dy); lay.paste((0,0,0,0),(0,round((G+1.5)*K),W*K,H*K)); im.alpha_composite(lay)
def limb(im,a,h,bend,col,bulge=0,joint=True,L1=45,L2=43):
    """Upper arm and forearm from the shoulder to the hand; `bend` says to which side the elbow goes."""
    sleeve=SLEEVE.get("far" if col==DK or a[0]>170 else "near")
    if sleeve: sleeve=[(c or col,w) for c,w in sleeve]
    e=elbow(a,h,bend,L1,L2)
    lay=Image.new("RGBA",im.size); d=ImageDraw.Draw(lay)
    def blobs(g,fill):
        for k,(x,y) in enumerate(middle(a,h,bend,L1,L2)):
            u=k/60; r=mix(15,13,u)+g+(sleeve[k][1] if sleeve else 0); d.ellipse([v*K for v in (x-r,y-r,x+r,y+r)],fill=(*sleeve[k][0],255) if sleeve and g<0 else fill)
        if bulge: x,y,r=mix(a[0],e[0],.55),mix(a[1],e[1],.55)-6*bulge,13+3*bulge+g; d.ellipse([v*K for v in (x-r,y-r,x+r,y+r)],fill=(*sleeve[0][0],255) if sleeve and g<0 else fill)
    blobs(2.3,(*INK,255)); blobs(-2.3,(*col,255))
    ang=math.atan2(h[1]-e[1],h[0]-e[0])
    for w in (-.55,.05,.6):                                   # fingers
        x,y=h[0]+11*math.cos(ang+w),h[1]+11*math.sin(ang+w); d.line([v*K for v in (h[0]+6*math.cos(ang+w),h[1]+6*math.sin(ang+w),x,y)],fill=INK,width=round(2*K))
    more=3 if sleeve and a[0]<170 else 0
    if joint: d.ellipse([v*K for v in (a[0]-12.4-more,a[1]-more-(18 if h[1]<a[1]-30 else 12.4),a[0]+19 if col==BL and a[0]<170 else a[0]+12.4,a[1]+13.5)],fill=(*(sleeve[0][0] if sleeve else col),255))
    im.alpha_composite(lay)
mix=lambda a,b,t:a+(b-a)*t
def bell(im,x,y,turn=0):
    lay=Image.new("RGBA",im.size); d=ImageDraw.Draw(lay); R=lambda x0,y0,x1,y1,r,c:d.rounded_rectangle([v*K for v in (x0,y0,x1,y1)],r*K,fill=c,outline=INK,width=round(3.6*K))
    R(x-30,y-5,x+30,y+5,3,(188,150,170))
    for s in (-1,1): R(x+s*27-7,y-17,x+s*27+7,y+17,5,(224,58,132)); R(x+s*37-5,y-12,x+s*37+5,y+12,4,(196,38,110))
    im.alpha_composite(lay.rotate(turn,Image.BICUBIC,center=(x*K,y*K)) if turn else lay)
def shades(im,x,y,turn=0,s=1):
    lay=Image.new("RGBA",im.size); d=ImageDraw.Draw(lay)
    for x0,x1 in ((-31,-2),(9,33)):
        d.polygon([(int((x+s*u)*K),int((y+s*v)*K)) for u,v in ((x0,-9),(x1,-9),(x1-2,7),(x1-8,12),(x0+8,12),(x0+2,7))],fill=(24,26,36)); d.line([((x+s*(x0+7))*K,(y+s*5)*K),((x+s*(x0+15))*K,(y-s*4)*K)],fill=(150,165,190),width=round(3*K*s))
    d.line([((x-s*33)*K,(y-s*8)*K),((x+s*34)*K,(y-s*8)*K)],fill=(24,26,36),width=round(5*K*s)); d.line([((x-s*31)*K,(y-s*7)*K),((x-s*50)*K,(y-s*3)*K)],fill=(24,26,36),width=round(4*K*s))
    im.alpha_composite(lay.rotate(turn,Image.BICUBIC,center=(x*K,y*K)) if turn else lay)
skin=src.getpixel((130*K,120*K))[:3]
def face(lid,yawn,glasses):
    """The head with its eyelids down (0 to 1), yawning, or with sunglasses."""
    o=head.copy(); d=ImageDraw.Draw(o)
    if lid>.05:
        for x,y,w in ((160,109,13),(207.5,105,10)):
            h=17*lid; d.rectangle([v*K for v in (x-w,y-10,x+w,y-10+h)],fill=(*skin,255)); yy=y-10+h
            d.arc([v*K for v in (x-w+1,yy-6,x+w-1,yy+3)],15,165,fill=INK,width=round(3*K))
    for hat in ONHEAD: o.alpha_composite(hat)
    if yawn>.15:
        x,y=188,166; w,h=19,17*yawn; d.ellipse([v*K for v in (x-w,y-6,x+w,y-6+2*h)],fill=(110,40,52),outline=INK,width=round(3.6*K)); d.ellipse([v*K for v in (x-w*.55,y-6+h*1.05,x+w*.55,y-6+1.85*h)],fill=(224,122,130))
    if glasses: shades(o,182,105)
    return o
BASE=dict(n=(107,286),f=(238,284),bn=1,bf=-1,c=0,roll=0,hr=0,hy=0,lid=0,yawn=0,on=0,bulge=0,x=0,item=0,lift=0,front=0,ln=0,lf=0)
def doll(k):
    k={**BASE,**k}; im=Image.new("RGBA",src.size); c=k["c"]; sy=1-c/67; T=lambda p:(p[0]+k["x"],p[1]+c)
    n,f=T(k["n"]),T(k["f"]); wide=c*.22
    behind(im,k["roll"],k["x"]*.7,c)
    def arm_f(): limb(im,T(SHF),f,k["bf"],DK if not k["front"] else tuple(round(v*.95) for v in BL),k["bulge"],joint=k["front"]>0)
    if not k["front"]: arm_f()
    im.alpha_composite(moved(fleg,(144,284),k["lf"],sy,FHIP[0]-HIP[0]-8+wide,c)); im.alpha_composite(moved(torso,(168,300),k["roll"],1,k["x"]*.7,c))
    im.alpha_composite(moved(leg,HIP,k["ln"],sy,-wide,c))
    for hem in HEM: im.alpha_composite(moved(hem,(168,300),k["roll"],1,k["x"]*.7,c))
    if k["item"]==1 : bell(im,f[0],f[1])
    if k["front"]: arm_f()
    hd=moved(face(k["lid"],k["yawn"],k["on"]),NECK,k["roll"]+k["hr"],1,k["x"],c+k["hy"])
    over=n[1]<c+185 and n[0]>130                  # the hand is before the face
    if k["item"]==2: pass
    if over: im.alpha_composite(hd)
    limb(im,T(SHN),n,k["bn"],BL,k["bulge"])
    if k["item"]==1: bell(im,n[0],n[1]); 
    if k["item"]==2: shades(im,n[0]+12,n[1]-8,-8,.8)
    if not over: im.alpha_composite(hd)
    return im
def play(keys,t):
    """Between two keys everything moves with an even start and stop; switches (item, on, front, bends) change at the key."""
    i=max(j for j,(u,_) in enumerate(keys) if u<=t+1e-9); a={**BASE,**keys[i][1]}
    if i+1==len(keys): return a
    b={**BASE,**keys[i+1][1]}; q=(t-keys[i][0])/(keys[i+1][0]-keys[i][0]); q=q*q*(3-2*q); o={}
    for m,v in a.items():
        o[m]=v if m in("item","on","front","bn","bf") else (mix(v[0],b[m][0],q),mix(v[1],b[m][1],q)) if isinstance(v,tuple) else mix(v,b[m],q)
    return o
fl=dict(bn=-1,bf=1); up=dict(n=(76,157),f=(266,157),bulge=1,**fl); out=dict(n=(40,222),f=(302,222))
FLEX=[(0,{}),(.08,dict(c=7,n=(92,270),f=(254,268),lid=.3)),(.16,dict(**out)),(.165,dict(**out,**fl)),(.25,dict(**up,c=-2,hy=-2)),(.33,dict(n=(70,168),f=(272,168),bulge=.5,c=2,**fl)),(.41,dict(**up,c=-2,lid=1,hy=-2)),(.50,dict(**up,roll=3,hr=7)),(.58,dict(**up,roll=3,hr=9,lid=1,x=-3)),(.67,dict(**up,roll=-3,hr=-5)),(.76,dict(**up,c=-2)),(.85,dict(**out,**fl)),(.855,dict(**out)),(1,{})]
D=dict(item=1); lo=dict(n=(96,292),f=(248,290))
LIFT=[(0,{}),(.10,dict(n=(98,294),f=(246,292),c=36,hr=-5,lid=.4)),(.105,dict(n=(98,294),f=(246,292),c=36,hr=-5,lid=.4,**D)),(.20,dict(**lo,**D)),(.29,dict(n=(92,214),f=(248,290),bulge=.6,roll=2,**D)),(.38,dict(**lo,**D)),(.47,dict(n=(96,292),f=(256,212),bulge=.6,roll=-2,**D)),(.55,dict(n=(82,190),f=(264,188),c=8,lid=.5,**D)),(.65,dict(n=(74,128),f=(272,126),c=-2,hy=-2,bulge=.5,**D)),(.74,dict(n=(74,130),f=(272,128),c=0,lid=1,bulge=.6,**D)),(.85,dict(**lo,**D)),(.93,dict(n=(98,294),f=(246,292),c=36,hr=-4,**D)),(.935,dict(n=(98,294),f=(246,292),c=36,hr=-4)),(1,{})]
cr=dict(n=(192,240),f=(150,246),front=1,bn=1,bf=-1,on=1)
POSE=[(0,{}),(.10,dict(n=(122,268))),(.105,dict(n=(122,268),item=2)),(.19,dict(n=(128,238),item=2,hr=-3)),(.31,dict(n=(170,113),item=2,hr=3,lid=1)),(.315,dict(n=(170,113),on=1,hr=3)),(.41,dict(n=(112,270),on=1)),(.415,dict(n=(112,270),f=(240,280),front=1,on=1)),(.52,dict(**cr,hr=5,hy=-2)),(.62,dict(**cr,hr=-3)),(.70,dict(**cr,hr=5,roll=2,hy=-1)),(.79,dict(**cr)),(.85,dict(n=(112,270),f=(240,280),front=1,on=1)),(.855,dict(n=(112,270),on=1)),(.92,dict(n=(168,112),on=1)),(.925,dict(n=(168,112),item=2)),(.97,dict(n=(122,268),item=2)),(.975,dict(n=(122,268))),(1,{})]
YAWN=[(0,{}),(.2,dict(lid=.5,hr=-3,c=3)),(.45,dict(lid=1,yawn=1,n=(172,186),hr=7,hy=-3)),(.62,dict(lid=1,yawn=.9,n=(172,186),hr=8,hy=-3)),(.78,dict(lid=.9,c=10,hr=-6,x=5)),(1,dict(lid=1,c=42,hr=-9,x=12,n=(118,280),f=(236,278)))]
WAKE=[(0,dict(c=42,hr=-6,x=8,n=(118,280),f=(236,278),lid=.3)),(.35,dict(c=8)),(.6,dict(n=(78,140),f=(268,138),c=-3,lid=1,hr=4,yawn=.4)),(.75,dict(n=(80,144),f=(266,142),c=-3,lid=1,hr=-3)),(1,{})]
def lying(t):
    """Falls gently on its back and snoozes with a hand on its belly; `t` 0 to 1."""
    e=min(1,t/.3); e=e*e*(3-2*e); br=math.sin(2*math.pi*(t-.3)/.35) if t>.3 else 0
    k=play(YAWN,1); k.update(c=mix(42,6,e),hr=mix(-9,4,e),x=mix(12,0,e),n=(mix(118,150,e),mix(280,250+br*1.5,e)),f=(mix(236,232,e),mix(278,282,e)))
    s=237/291/K
    def turned(im):
        big=Image.new("RGBA",(1400,1400)); big.paste(im,(700-168*K,700-300*K))
        return big.rotate(84*e,Image.BICUBIC,center=(700,700)).resize((round(1400*s),)*2,Image.LANCZOS)
    r=turned(doll(k)); b=r.getbbox(); left=lambda w:round(mix(b[0]-700*s+170,170-w/2,e))
    if BACK:                                                  # it lies on the ground and not on its cape or bag
        kept=BACK[:]; BACK.clear(); b=turned(doll(k)).getbbox(); BACK[:]=kept
        if b[3]<r.height: r.paste((0,0,0,0),(0,b[3],r.width,r.height))
        whole=r.getbbox()
    else: whole=b
    o=Image.new("RGBA",(340,340)); x=left(b[2]-b[0])+whole[0]-b[0]; w=r.crop((whole[0],whole[1],whole[2],b[3]))
    if e>.99: w=w.resize((w.width,round(w.height*(1+.018*br))),Image.LANCZOS)
    o.alpha_composite(w.crop((max(0,-x),0,w.width,w.height)),(max(0,x),304-w.height)); return o
def nap(t):
    if t<.36: return cell(doll(play(YAWN,t/.36)))
    if t<.80: return lying((t-.36)/.44)
    if t<.86: return lying(.3*(1-(t-.80)/.06))
    return cell(doll(play(WAKE,(t-.86)/.14)))
def step(p):
    """Walking: one round of both legs."""
    n,nl=swing(p); f,fl=swing(p+.5); stand=n if p%1<.5 else f; y=L*(1-math.cos(math.radians(stand)))*.9
    roll=1.3*math.sin(2*math.pi*p+.5); w=math.cos(2*math.pi*(p-.03)); im=Image.new("RGBA",src.size)
    hand=lambda s,deg:(s[0]+84*math.sin(math.radians(deg))+roll*1.7,s[1]+y+84*math.cos(math.radians(deg)))
    behind(im,-roll,0,y)
    limb(im,(SHF[0]+roll,SHF[1]+y),hand(SHF,14+20*w),-1,DK,joint=False)
    im.alpha_composite(moved(fleg,(144,284),f,1-.16*fl,FHIP[0]-HIP[0]-16,y-1)); im.alpha_composite(moved(torso,(168,300),-roll,1,0,y))
    im.alpha_composite(moved(leg,HIP,n,1-.16*nl,0,y))
    for hem in HEM: im.alpha_composite(moved(hem,(168,300),-roll,1,0,y))
    limb(im,(SHN[0]+roll*1.7,SHN[1]+y),hand(SHN,-6-26*w),1,BL)
    im.alpha_composite(moved(face(0,0,0),NECK,-roll*.5+1.2*math.sin(4*math.pi*p-.9),1,roll*1.9,y+.9*math.sin(4*math.pi*p-.6)+.6)); return im
def tidy(c):
    """The front drawing with the clean line of the others: its outline is kept, evened and made the same on both sides;
    what is inside is drawn anew."""
    k=4; n=340*k; line,body,dark=(26,26,44),(137,154,173),(112,130,152)
    a=c.getchannel("A").resize((n,n),Image.BICUBIC)
    b=a.getbbox(); a=ImageChops.offset(a,n//2-(b[0]+b[2])//2,0)
    a=Image.blend(a,a.transpose(Image.FLIP_LEFT_RIGHT),.5).filter(ImageFilter.GaussianBlur(11)).point(lambda v:255*(v>127))
    inside=a.filter(ImageFilter.GaussianBlur(4)).point(lambda v:255*(v>127)).filter(ImageFilter.MinFilter(17))
    im=Image.new("RGB",(n,n),body); d=ImageDraw.Draw(im); X=170
    p=lambda pts:[(x*k,y*k) for x,y in pts]
    def smooth(pts):
        out=[]; q=[pts[0]]+pts+[pts[-1]]
        for i in range(1,len(q)-2):
            for t in range(16):
                t/=16; out.append(tuple(.5*(2*q[i][j]+(q[i+1][j]-q[i-1][j])*t+(2*q[i-1][j]-5*q[i][j]+4*q[i+1][j]-q[i+2][j])*t*t+(3*q[i][j]-q[i-1][j]-3*q[i+1][j]+q[i+2][j])*t**3) for j in (0,1)))
        return out+[pts[-1]]
    def stroke(pts,w,col=line):
        for x,y in p(smooth(pts)): d.ellipse((x-w*k/2,y-w*k/2,x+w*k/2,y+w*k/2),fill=col)
    def oval(x,y,rx,ry,col): d.ellipse(((x-rx)*k,(y-ry)*k,(x+rx)*k,(y+ry)*k),fill=col)
    def both(f):
        for s in (-1,1): f(lambda x,y,s=s:(X+s*x,y))
    oval(X,176,40,9,dark); oval(X,150,50,28.5,body)                  # the shade under the head
    both(lambda m: oval(*m(43,65),7,8,(160,150,152)))                                  # ears
    both(lambda m: oval(*m(0,232),40,31,(199,193,188)))
    stroke([(166,246),(170,248.5),(174,246)],1.6,dark)
    stroke([(124,167),(146,177),(170,179),(194,177),(216,167)],3)                   # neck
    both(lambda m: stroke([m(48,194),m(51,212),m(54,230),m(54,246)],3))                 # arms
    both(lambda m: [stroke([m(x,249),m(x+.4,253)],1.6) for x in (60,65)])
    both(lambda m: d.polygon(p(smooth([m(22,157),m(23,163),m(27,164.5),m(31,162),m(31,155)])),fill=(245,243,238)))     # teeth
    both(lambda m: stroke([m(22,157),m(23,163),m(27,164.5),m(31,162),m(31,155)],1.8))
    d.polygon(p(smooth([(126,140),(131,122),(148,114),(170,117),(192,114),(209,122),(214,140),(205,154),(188,158),(170,154),(152,158),(135,154),(126,140)])),fill=(170,165,166))
    stroke([(124,139),(128,149),(138,156),(153,158),(170,154),(187,158),(202,156),(212,149),(216,139)],3)
    both(lambda m: (oval(*m(18,125),5,4.2,line),oval(*m(17.5,126.2),3,2.3,(120,116,124))))
    both(lambda m: (oval(*m(22,104),7,5,(236,238,240)),oval(*m(20.5,104.5),3.6,4,line),oval(*m(19.6,103.4),1.1,1.1,(255,255,255)),
                    d.polygon(p([m(13,96),m(31,96),m(31,102.5),m(13,103.5)]),fill=body),stroke([m(14.5,103.5),m(22,102),m(30,102)],2.6),stroke([m(16,110),m(22,111),m(28,109.5)],1.4,dark)))
    both(lambda m: d.polygon(p(smooth([m(13,93),m(14,87.5),m(24,82.5),m(33,83.5),m(35,87),m(26,89.5),m(17,93.5),m(13,93)])),fill=line))
    for x in (127,136,145,195,204,213):                                                   # toes
        d.pieslice(((x-4)*k,290*k,(x+4)*k,304*k),180,360,fill=(245,243,238)); stroke([(x-4.2,298),(x-3,292.5),(x,290.5),(x+3,292.5),(x+4.2,298)],1.6)
    o=Image.new("RGB",(n,n),line); o.paste(im,(0,0),inside); o.putalpha(a)
    return o.resize((340,340),Image.LANCZOS)
def seen_from_front(tall):
    c=cutout(strip.crop((340,0,680,H))); c=c.crop(c.getbbox()); c=c.resize((round(c.width*tall/c.height),tall),Image.LANCZOS)
    o=Image.new("RGBA",(340,340)); o.paste(c,(170-c.width//2,301-tall)); return tidy(o)
def held():
    """Hanging from the mouse: arms up, legs apart."""
    return cell(moved(doll(dict(n=(62,150),f=(278,150),ln=-17,lf=17,hr=5,yawn=.8)),(168,200),-6))
def pic(a):
    what,t=a
    return cell(step(t)) if what=="WALK" else nap(t) if what=="NAP" else cell(doll(play(globals()[what],t)))
def sheet(rows,side):
    o=Image.new("RGBA",(side*len(rows[0]),side*len(rows)))
    for y,r in enumerate(rows):
        for x,c in enumerate(r): o.paste(c if side==340 else c.resize((side,side),Image.LANCZOS),(x*side,y*side))
    return o
def save(im,name): im.quantize(256,method=Image.Quantize.FASTOCTREE,dither=Image.Dither.NONE).save(PEDDY/name,optimize=True)
NAMES=("FLEX","LIFT","NAP","POSE")
def drawings(start=None,*a):
    """The drawings of itself that every pet has, the round of walking, and the tricks; `start` is called first where they are made."""
    jobs=[("WALK",i/STEPS) for i in range(STEPS)]+[(n,i/(SHOW-1)) for n in NAMES for i in range(SHOW)]
    with ProcessPoolExecutor(initializer=start,initargs=a) as ex: q=list(ex.map(pic,jobs,chunksize=8))
    walk,shows=q[:STEPS],[q[STEPS+SHOW*i:STEPS+SHOW*(i+1)] for i in range(4)]
    stand=shows[0][0]; half=stand.resize((306,340),Image.LANCZOS); turn=Image.new("RGBA",(340,340)); turn.paste(half,(17,0)); front=FRONT[0] if FRONT else seen_from_front(301-stand.getbbox()[1])
    return walk[::3]+[lying(.3+.35/4),lying(.3+.35*3/4),held(),shows[0][round(.25*SHOW)],stand,turn,front,front],walk,shows
def table(first,shows): return sheet([first]+[[r[round(i*(SHOW-1)/15)] for i in range(16)] for r in shows],340)
def main():
    first,walk,shows=drawings(); stand=first[12]
    save(table(first,shows),"frames/run-Hugo.png")
    save(sheet([walk],340),"frames/run-Hugo-moves.png"); save(sheet(shows,SMALL),"frames/run-Hugo-shows.png")
    stand.crop(stand.getbbox()).save(PEDDY/"pets/run-Hugo.png",optimize=True)
if __name__=="__main__": main()

from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
W,H=1500,1010
im=Image.new("RGB",(W,H),"#f4f7fb")
d=ImageDraw.Draw(im)
FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
def f(n,b=False):return ImageFont.truetype(BOLD if b else FONT,n)
def txt(x,y,s,n=21,b=False,color="#172b46",anchor="mm"):d.text((x,y),s,font=f(n,b),fill=color,anchor=anchor)
def rect(box,fill="#ffffff",stroke="#c5d4e5",r=14,width=2):d.rounded_rectangle(box,radius=r,fill=fill,outline=stroke,width=width)
def line(points,color="#748ca7",width=4,dashed=False):
    if not dashed:d.line(points,fill=color,width=width,joint="curve")
    else:
        import math
        for (x,y),(a,b) in zip(points,points[1:]):
            n=math.hypot(a-x,b-y)
            for i in range(0,int(n),18):
                j=min(i+10,n)
                d.line([(x+(a-x)*i/n,y+(b-y)*i/n),(x+(a-x)*j/n,y+(b-y)*j/n)],fill=color,width=width)
def arrow(points,color="#748ca7",dashed=False):
    import math
    line(points,color,3,dashed)
    x,y=points[-1]; a,b=points[-2];angle=math.atan2(y-b,x-a)
    d.polygon([(x,y),(x-14*math.cos(angle-.45),y-14*math.sin(angle-.45)),(x-14*math.cos(angle+.45),y-14*math.sin(angle+.45))],fill=color)
txt(750,50,"CloudBridge: Hybrid Cloud Deployment",36,True)
txt(750,88,"VirtualBox private cloud + Microsoft Azure public cloud",22,color="#566e88")
rect((510,120,990,190),"#e7efff","#94b0da")
txt(750,145,"Laptop browser",25,True);txt(750,171,"Dashboard and Jenkins via SSH tunnel",17,color="#536a86")
rect((410,220,1090,520),"#e8eef7","#9eb4cf",20)
txt(750,246,"Controller VM · Ubuntu Server",23,True)
rect((460,275,1040,354))
txt(750,300,"CloudBridge portal",24,True);txt(750,328,"FastAPI · SQLite · dashboard :8000",19,color="#536a86")
rect((460,404,1040,488))
txt(750,428,"Jenkins CI/CD · :8080",24,True);txt(750,457,"Checkout → Build → Test → Package → Deploy",18,color="#536a86")
arrow([(520,190),(520,220),(520,275)])
arrow([(750,354),(750,404)]);txt(767,378,"REST API",17,color="#536a86",anchor="lm")
rect((66,605,704,872),"#e7f5ec","#8abf9f",20)
rect((796,605,1434,872),"#e6f0fe","#8aafda",20)
txt(385,632,"PRIVATE CLOUD · VirtualBox",24,True,color="#246444")
txt(1115,632,"PUBLIC CLOUD · Azure",24,True,color="#25578c")
rect((100,665,670,726),"#f9fcfa","#a0cbb1")
txt(385,682,"UFW firewall",21,True);txt(385,706,"Editable inbound IPv4 rules",17,color="#476e5c")
rect((830,665,1400,726),"#f8fbff","#adcaec")
txt(1115,682,"Azure NSG",21,True);txt(1115,706,"Editable inbound IPv4 rules",17,color="#4c6f95")
rect((100,760,670,844))
rect((830,760,1400,844))
txt(385,780,"Local Ubuntu target VM(s)",22,True)
txt(385,807,"Docker / K3s  •  Application :8081",18,color="#536a86")
txt(1115,780,"Azure Ubuntu VM",22,True)
txt(1115,807,"Docker / K3s  •  Application :8081",18,color="#536a86")
arrow([(385,726),(385,760)],"#54946f");arrow([(1115,726),(1115,760)],"#5b8ab8")
# Orchestration arrows go to the cloud boxes, not through firewall labels.
arrow([(620,488),(620,550),(385,550),(385,605)]);txt(410,535,"SSH · private target",17,color="#526b87",anchor="lm")
arrow([(880,488),(880,550),(1115,550),(1115,605)]);txt(1100,535,"SSH · Azure target",17,color="#526b87",anchor="rm")
# Management arrows track outside controller edges and enter firewall cards from sides.
arrow([(460,313),(40,313),(40,695),(100,695)],"#54836b",True)
txt(55,337,"SSH / UFW helper",17,color="#397657",anchor="lm")
arrow([(1040,313),(1460,313),(1460,695),(1400,695)],"#577eaa",True)
txt(1445,337,"Azure CLI",17,color="#3c6d9e",anchor="rm")
# VPN line below workloads.
line([(385,844),(385,922),(1115,922),(1115,844)],"#287e70",3,True)
arrow([(385,922),(385,844)],"#287e70",True);arrow([(1115,922),(1115,844)],"#287e70",True)
rect((451,900,1049,946),"#f4f7fb","#8eb7ad",9)
txt(750,923,"WireGuard · direct private-to-public network link",21,True,color="#26776a")
txt(750,982,"Deployment choices: Private  /  Public  /  Hybrid",20,color="#526b87")
im.save(Path(__file__).with_name("architecture.png"))

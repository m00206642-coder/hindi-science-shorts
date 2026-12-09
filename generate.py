import os,json,urllib.request,datetime,subprocess
from pathlib import Path
import edge_tts,asyncio
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from PIL import Image,ImageDraw,ImageFont

def request(url,data=None):
    req=urllib.request.Request(url,data=json.dumps(data).encode() if data else None,headers={"Content-Type":"application/json","x-goog-api-key":os.environ["GEMINI_API_KEY"]})
    import time
    from urllib.error import HTTPError, URLError
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req,timeout=45) as r:return json.load(r)
        except (HTTPError, URLError, TimeoutError) as exc:
            if isinstance(exc, HTTPError) and exc.code not in (429, 500, 502, 503, 504):
                raise
            if attempt == 1:
                raise
            delay = 5 * 2**attempt
            print(f"Temporary API failure; retrying in {delay}s", flush=True)
            time.sleep(delay)

prompt="Create an original accurate Hindi science or astronomy short for "+str(datetime.date.today())+". Return JSON with title, source (a real NASA or ESA educational URL), and scenes (5 short Hindi narration strings, total 75-100 words). Avoid sensational misinformation. No markdown."
d=None
preview_mode = os.environ.get("UPLOAD_PRIVATE") != "true"
for model in ([] if preview_mode else ["gemini-2.5-flash","gemini-2.5-flash-lite"]):
    try:
        print("Trying model:",model,flush=True)
        res=request("https://generativelanguage.googleapis.com/v1beta/models/"+model+":generateContent",{"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"responseMimeType":"application/json"}})
        d=json.loads(res["candidates"][0]["content"]["parts"][0]["text"])
        break
    except Exception as exc:
        print("Model unavailable:",type(exc).__name__,flush=True)
if d is None:
    print("Using fixed educational script for private pipeline test only",flush=True)
    d={"title":"अंतरिक्ष में आवाज क्यों नहीं सुनाई देती?","source":"https://science.nasa.gov/","scenes":["क्या आपने कभी सोचा है कि अंतरिक्ष में आवाज क्यों नहीं सुनाई देती? इसका कारण ध्वनि की प्रकृति है।","ध्वनि एक यांत्रिक तरंग है। इसे आगे बढ़ने के लिए हवा, पानी या किसी ठोस पदार्थ की जरूरत होती है।","अंतरिक्ष के अधिकांश हिस्सों में पदार्थ बहुत कम होता है। इसलिए सामान्य आवाज हमारे कानों तक नहीं पहुँच पाती।","अंतरिक्ष यात्री रेडियो तरंगों से बातचीत करते हैं। रेडियो तरंगों को फैलने के लिए हवा की जरूरत नहीं होती।","यही कारण है कि अंतरिक्ष में संचार संभव है, लेकिन सामान्य आवाज सुनना मुश्किल है।"]}
Path("output").mkdir(exist_ok=True)
from PIL import ImageOps
import math, random
W,H=1080,1920
font_path="/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"
font=ImageFont.truetype(font_path,66)
small=ImageFont.truetype(font_path,36)
latin=ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",28)
base="https://assets.science.nasa.gov/content/dam/science/cds/svs/a030000/a030700/a030771/"
assets=[
    (base+"ISS_View_of_Planet_Earth_720p.mp4","earth.mp4"),
    (base+"view_of_earth_00720_print.jpg","earth.jpg"),
    (base+"ISS_Crew_Earth_Observations_720p.mp4","crew.mp4"),
]
def download(url,name):
    dest=Path("output")/name
    try:
        req=urllib.request.Request(url,headers={"User-Agent":"ScienceShortPreview/1.0"})
        with urllib.request.urlopen(req,timeout=30) as src, dest.open("wb") as out:
            while True:
                chunk=src.read(1024*1024)
                if not chunk: break
                out.write(chunk)
        print("Downloaded NASA media:",name,flush=True)
        return str(dest)
    except Exception as exc:
        dest.unlink(missing_ok=True)
        print("Media unavailable:",name,type(exc).__name__,flush=True)
        return None
media=[download(*a) for a in assets] if preview_mode else [None,None,None]
def wrap(s,maxwidth=920):
    lines=[]; line=""
    for w in s.split():
        test=(line+" "+w).strip()
        if font.getlength(test)>maxwidth and line:
            lines.append(line); line=w
        else: line=test
    if line: lines.append(line)
    return lines
def overlay(i,text):
    im=Image.new("RGBA",(W,H),(0,0,0,0))
    draw=ImageDraw.Draw(im)
    for y in range(1050,H):
        opacity=int(225*((y-1050)/(H-1050))**0.7)
        draw.line((0,y,W,y),fill=(3,9,25,opacity))
    draw.rounded_rectangle((55,75,340,132),radius=28,fill=(10,23,45,220))
    draw.text((78,87),"SCIENCE / SPACE",font=latin,fill=(125,221,255,255))
    draw.text((1020,95),f"{i+1:02d}",font=latin,fill="white",anchor="rt")
    lines=wrap(text)
    draw.multiline_text((W//2,1460),"\n".join(lines),font=font,fill="white",anchor="mm",align="center",spacing=18,stroke_width=2,stroke_fill=(0,0,0,255))
    draw.rounded_rectangle((60,1770,1020,1780),radius=5,fill=(255,255,255,95))
    draw.rounded_rectangle((60,1770,60+int(960*(i+1)/len(d["scenes"])),1780),radius=5,fill=(98,218,255,255))
    return im
def diagram(i):
    im=Image.new("RGB",(W,H),(6,13,33))
    draw=ImageDraw.Draw(im)
    rnd=random.Random(43+i)
    for _ in range(220):
        x,y=rnd.randrange(W),rnd.randrange(H)
        v=rnd.randrange(70,185)
        draw.ellipse((x,y,x+2,y+2),fill=(v,v,min(255,v+35)))
    if i in (1,2):
        for row in range(7):
            for col in range(9):
                x=155+col*95; y=410+row*86
                if i==1 or (row*9+col)%13==0:
                    draw.ellipse((x-12,y-12,x+12,y+12),fill=(108,220,255))
        if i==1:
            for j in range(3):
                draw.arc((130-j*30,360-j*65,890+j*30,1000+j*65),-65,65,fill=(255,205,110),width=7)
        label="माध्यम" if i==1 else "लगभग निर्वात"
    elif i==3:
        for r in (120,230,345):
            draw.arc((540-r,700-r,540+r,700+r),-155,-25,fill=(105,220,255),width=10)
        draw.line((540,690,540,965),fill="white",width=13)
        draw.ellipse((520,675,560,715),fill=(255,204,105))
        label="रेडियो तरंगें"
    else:
        draw.ellipse((175,350,905,1080),fill=(20,69,135),outline=(100,207,255),width=5)
        for j in range(12):
            draw.arc((220,410+j*12,860,1020-j*12),10,168,fill=(52,116,172),width=4)
        label="अंतरिक्ष"
    draw.text((W//2,1110),label,font=font,anchor="mm",fill=(125,221,255))
    return im
def duration(path):
    return float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",path],text=True).strip())
async def render():
    for i,s in enumerate(d["scenes"]):
        audio=f"output/{i}.mp3"
        await edge_tts.Communicate(s,"hi-IN-SwaraNeural",rate="+5%",pitch="-2Hz").save(audio)
        seconds=duration(audio)
        cap=overlay(i,s)
        caption=f"output/{i}-caption.png"
        cap.save(caption)
        # Alternate real footage, a NASA photograph and explanatory diagrams.
        asset=media[0] if i==0 else media[2] if i==3 else media[1] if i==4 else None
        if asset and asset.endswith(".mp4"):
            inp=["-stream_loop","-1","-i",asset]
            vf="[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30[bg];[bg][1:v]overlay=0:0[v]"
        else:
            bg=f"output/{i}-bg.png"
            if asset:
                ImageOps.fit(Image.open(asset).convert("RGB"),(W,H)).save(bg)
            else:
                diagram(i).save(bg)
            inp=["-i",bg]
            vf="[0:v]scale=2160:3840,zoompan=z='min(1+on*0.00045,1.12)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s=1080x1920:fps=30[bg];[bg][1:v]overlay=0:0[v]"
            inp=["-loop","1","-framerate","30"]+inp
        if asset:
            credit=Image.open(caption).convert("RGBA"); pen=ImageDraw.Draw(credit)
            pen.text((60,1825),"Visuals: NASA",font=latin,fill="white")
            credit.save(caption)
        subprocess.run(["ffmpeg","-loglevel","error","-y"]+inp+["-i",caption,"-i",audio,"-filter_complex_threads","1","-filter_complex",vf,"-map","[v]","-map","2:a:0","-t",f"{seconds:.3f}","-c:v","libx264","-preset","fast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","160k","-ar","48000","-ac","2",f"output/{i}.mp4"],check=True)
    Path("output/list.txt").write_text("\n".join(f"file '{i}.mp4'" for i in range(len(d["scenes"]))))
    subprocess.run(["ffmpeg","-loglevel","error","-y","-f","concat","-safe","0","-i","output/list.txt","-c","copy","output/short.mp4"],check=True)
asyncio.run(render())
if os.environ.get("UPLOAD_PRIVATE")=="true":
    creds=Credentials(None,refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],token_uri="https://oauth2.googleapis.com/token",client_id=os.environ["YOUTUBE_CLIENT_ID"],client_secret=os.environ["YOUTUBE_CLIENT_SECRET"])
    result=build("youtube","v3",credentials=creds).videos().insert(part="snippet,status",body={"snippet":{"title":d["title"][:95],"description":"AI-assisted educational draft. Verify source before publication: "+d["source"],"categoryId":"28"},"status":{"privacyStatus":"private"}},media_body=MediaFileUpload("output/short.mp4",resumable=True)).execute()
    print("Private upload:",result["id"])

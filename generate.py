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
for model in ["gemini-2.5-flash","gemini-2.5-flash-lite"]:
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
font=ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",62)
async def render():
    for i,s in enumerate(d["scenes"]):
        await edge_tts.Communicate(s,"hi-IN-MadhurNeural").save(f"output/{i}.mp3")
        im=Image.new("RGB",(1080,1920),(12,20,45))
        draw=ImageDraw.Draw(im)
        lines=[]; line=""
        for w in s.split():
            if draw.textlength(line+" "+w,font=font)>900:lines.append(line);line=w
            else:line=(line+" "+w).strip()
        lines.append(line)
        draw.multiline_text((540,960),"\n".join(lines),font=font,fill="white",anchor="mm",align="center",spacing=24)
        im.save(f"output/{i}.png")
        subprocess.run(["ffmpeg","-y","-loop","1","-i",f"output/{i}.png","-i",f"output/{i}.mp3","-c:v","libx264","-pix_fmt","yuv420p","-r","30","-c:a","aac","-shortest",f"output/{i}.mp4"],check=True)
    Path("output/list.txt").write_text("\n".join(f"file '{i}.mp4'" for i in range(len(d["scenes"]))))
    subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i","output/list.txt","-c","copy","output/short.mp4"],check=True)
asyncio.run(render())
if os.environ.get("UPLOAD_PRIVATE")=="true":
    creds=Credentials(None,refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],token_uri="https://oauth2.googleapis.com/token",client_id=os.environ["YOUTUBE_CLIENT_ID"],client_secret=os.environ["YOUTUBE_CLIENT_SECRET"])
    result=build("youtube","v3",credentials=creds).videos().insert(part="snippet,status",body={"snippet":{"title":d["title"][:95],"description":"AI-assisted educational draft. Verify source before publication: "+d["source"],"categoryId":"28"},"status":{"privacyStatus":"private"}},media_body=MediaFileUpload("output/short.mp4",resumable=True)).execute()
    print("Private upload:",result["id"])

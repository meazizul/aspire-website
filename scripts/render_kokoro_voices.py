import re, sys, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro
import os; M=os.environ.get('KOKORO_MODEL_DIR', os.path.expanduser('~/Projects/aspire-main/models/kokoro')) + '/'
k=Kokoro(M+'kokoro-v1.0.onnx', M+'voices-v1.0.bin')
SCR=os.path.dirname(os.path.abspath(__file__)) + '/'
pres_voice, desc_voice = sys.argv[1], sys.argv[2]
pres_speed, desc_speed = float(sys.argv[3]), float(sys.argv[4])
def tts(text, voice, speed):
    s, sr = k.create(text, voice=voice, speed=speed, lang='en-us')
    return np.asarray(s, np.float32), sr
# presenter: keep the original pause markup ([[slnc ms]]) as real silences
raw = open(SCR+'demo_presenter.txt').read().strip()
parts = re.split(r'\[\[slnc (\d+)\]\]', raw)
out=[]; sr=24000
for i,p in enumerate(parts):
    if i % 2 == 1: out.append(np.zeros(int(sr*int(p)/1000), np.float32)); continue
    p=p.strip()
    if not p: continue
    a, sr = tts(p, pres_voice, pres_speed)
    # trim leading/trailing near-silence so pauses are exactly as scripted
    nz=np.where(np.abs(a)>0.01)[0]
    if len(nz): a=a[max(0,nz[0]-240):nz[-1]+480]
    out.append(a)
sf.write('presenter.wav', np.concatenate(out), sr)
d, sr = tts(open(SCR+'demo_description.txt').read().strip(), desc_voice, desc_speed)
nz=np.where(np.abs(d)>0.01)[0]; d=d[max(0,nz[0]-240):nz[-1]+480]
sf.write('description.wav', d, sr)
print('ok', round(sum(len(x) for x in out)/sr,1), 's presenter;', round(len(d)/sr,1), 's description')

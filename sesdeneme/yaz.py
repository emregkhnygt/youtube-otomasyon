import json,glob,os,subprocess
import numpy as np
from faster_whisper import WhisperModel
m=WhisperModel('medium',compute_type='int8');os.makedirs('cikti',exist_ok=True)
for f in sorted(glob.glob('sesdeneme/*.mp3')):
    s,_=m.transcribe(np.frombuffer(subprocess.run(['ffmpeg','-nostdin','-v','error','-i',f,'-ac','1','-ar','16000','-f','f32le','-'],capture_output=True,check=True).stdout,np.float32),language='tr',word_timestamps=True,beam_size=5);w=[(x.start,x.end,x.word.strip()) for q in s for x in q.words]
    n=os.path.basename(f)[:-4];json.dump(w,open(f'cikti/{n}.json','w'),ensure_ascii=False);print('METIN',n,' '.join(x[2] for x in w))

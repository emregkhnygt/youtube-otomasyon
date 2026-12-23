import json,glob,os
from faster_whisper import WhisperModel
m=WhisperModel('medium',compute_type='int8');os.makedirs('cikti',exist_ok=True)
for f in sorted(glob.glob('sesdeneme/*.mp3')):
    s,_=m.transcribe(f,language='tr',word_timestamps=True,beam_size=5);w=[(x.start,x.end,x.word.strip()) for q in s for x in q.words]
    n=os.path.basename(f)[:-4];json.dump(w,open(f'cikti/{n}.json','w'),ensure_ascii=False);print('METIN',n,' '.join(x[2] for x in w))

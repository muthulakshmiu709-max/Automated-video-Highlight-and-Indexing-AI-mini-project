import os, json, uuid, re, subprocess, shutil
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_from_directory, url_for
from werkzeug.utils import secure_filename

BASE = Path(__file__).resolve().parent
UPLOADS = BASE / 'uploads'; OUTPUTS = BASE / 'outputs'
UPLOADS.mkdir(exist_ok=True); OUTPUTS.mkdir(exist_ok=True)
ALLOWED = {'mp4','mov','mkv','webm','avi','m4v'}
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 1024 * 1024 * 1024
app.config['UPLOAD_FOLDER'] = str(UPLOADS)


def ffmpeg_path(): return shutil.which('ffmpeg')
def run(cmd): return subprocess.run(cmd, capture_output=True, text=True, check=True)
def get_duration(path):
    if not shutil.which('ffprobe'): return 0
    p = run(['ffprobe','-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',str(path)])
    return max(0, float(p.stdout.strip()))
def fmt(t):
    t=max(0,int(t)); return f'{t//3600:02d}:{(t%3600)//60:02d}:{t%60:02d}'

def transcribe(path):
    """Whisper transcription; returns timestamped segments. Requires optional faster-whisper model download."""
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel(os.getenv('WHISPER_MODEL','base'), device=os.getenv('WHISPER_DEVICE','cpu'), compute_type='int8')
        segments, info = model.transcribe(str(path), vad_filter=True, beam_size=5)
        return [{'start':float(s.start),'end':float(s.end),'text':s.text.strip()} for s in segments], info.language or 'unknown'
    except ImportError:
        raise RuntimeError('Speech recognition package is not installed. Install requirements.txt, or paste a transcript in the Transcript tab.')

def split_sentences(text):
    return [x.strip() for x in re.split(r'(?<=[.!?])\s+', text.strip()) if x.strip()]

def build_from_transcript(text, duration):
    # Evenly place transcript sentences over the media duration as a transparent fallback.
    sentences=split_sentences(text)
    if not sentences: return []
    weights=[max(1,len(s.split())) for s in sentences]; total=sum(weights); cursor=0; out=[]
    for s,w in zip(sentences,weights):
        start=duration*cursor/total if duration else cursor*3
        cursor += w
        end=duration*cursor/total if duration else cursor*3
        out.append({'start':start,'end':end,'text':s})
    return out

def make_chapters(segments, duration):
    if not segments: return []
    # Group consecutive transcript segments into coherent ~3-minute chapters.
    chapters=[]; group=[]; group_start=segments[0]['start']
    for seg in segments:
        if group and seg['end']-group_start > 180:
            chapters.append(group); group=[]; group_start=seg['start']
        group.append(seg)
    if group: chapters.append(group)
    result=[]
    for i,g in enumerate(chapters):
        text=' '.join(x['text'] for x in g)
        words=re.findall(r"[A-Za-z][A-Za-z'-]{2,}",text)
        stop={'this','that','with','from','have','will','your','about','there','their','what','when','then','into','also','just','like','some','more','than','them','they','were','been','being','which','would','could','should','have','here','very','because','using','used','each','such','only','make','made','does','doing'}
        freq={}
        for w in words:
            k=w.lower()
            if k not in stop: freq[k]=freq.get(k,0)+1
        title=' '.join(w.title() for w,_ in sorted(freq.items(),key=lambda x:(-x[1],x[0]))[:3]) or f'Chapter {i+1}'
        result.append({'id':i+1,'start':g[0]['start'],'end':g[-1]['end'],'title':title,'summary':text[:260]+('…' if len(text)>260 else ''),'transcript':text})
    return result

def make_highlights(segments, duration):
    if not segments: return []
    cues=['important','key','remember','example','finally','result','conclusion','first','second','therefore','demonstrate','in summary','main point','step']
    ranked=[]
    for s in segments:
        txt=s['text'].lower(); words=len(txt.split())
        cue=sum(1 for c in cues if c in txt)
        score=cue*2 + min(words/18,2)
        ranked.append((score,s))
    ranked.sort(key=lambda x:x[0],reverse=True)
    chosen=[]
    for score,s in ranked:
        start=max(0,s['start']-5); end=min(duration or s['end']+10,s['end']+12)
        if end-start<4: end=start+4
        if all(end<=h['start'] or start>=h['end'] for h in chosen):
            chosen.append({'start':start,'end':end,'score':round(score,2),'title':s['text'][:72] or 'Key moment'})
        if len(chosen)>=min(5,len(segments)): break
    return sorted(chosen,key=lambda x:x['start'])

@app.route('/')
def index(): return render_template('index.html')

@app.route('/api/analyze', methods=['POST'])
def analyze():
    f=request.files.get('video'); transcript=request.form.get('transcript','').strip()
    if not f or not f.filename: return jsonify(error='Choose a video file first.'),400
    ext=f.filename.rsplit('.',1)[-1].lower()
    if ext not in ALLOWED: return jsonify(error='Unsupported video format. Use MP4, MOV, MKV, WEBM, AVI or M4V.'),400
    job=uuid.uuid4().hex[:12]; name=secure_filename(f.filename) or 'video.'+ext
    path=UPLOADS/f'{job}_{name}'; f.save(path)
    try: duration=get_duration(path)
    except Exception: duration=0
    language='manual transcript'
    if transcript:
        segments=build_from_transcript(transcript,duration)
        mode='Transcript-assisted mode: timestamps are estimated across the video duration.'
    else:
        try:
            segments,language=transcribe(path)
            mode=f'Automatic speech recognition completed ({language}).'
        except Exception as e:
            return jsonify(error=str(e), job_id=job, video_url=url_for('uploaded',filename=path.name), duration=duration),422
    chapters=make_chapters(segments,duration)
    highlights=make_highlights(segments,duration)
    data={'job_id':job,'filename':name,'duration':duration,'duration_text':fmt(duration),'language':language,'mode':mode,'chapters':chapters,'highlights':highlights,'transcript':segments}
    (OUTPUTS/f'{job}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    data['video_url']=url_for('uploaded',filename=path.name)
    return jsonify(data)

@app.route('/api/clip/<job>/<int:index>', methods=['POST'])
def create_clip(job,index):
    data_path=OUTPUTS/f'{job}.json'
    if not data_path.exists(): return jsonify(error='Analysis not found.'),404
    data=json.loads(data_path.read_text()); items=data['highlights']
    if index<0 or index>=len(items): return jsonify(error='Highlight not found.'),404
    source=next(UPLOADS.glob(f'{job}_*'),None)
    if not source: return jsonify(error='Original video is missing.'),404
    h=items[index]; target=OUTPUTS/f'{job}_highlight_{index+1}.mp4'
    if not ffmpeg_path(): return jsonify(error='FFmpeg is required to export video clips. Install FFmpeg and try again.'),503
    try:
        run(['ffmpeg','-y','-ss',str(h['start']),'-i',str(source),'-t',str(max(2,h['end']-h['start'])),'-c:v','libx264','-c:a','aac','-preset','veryfast','-movflags','+faststart',str(target)])
        return jsonify(url=url_for('output_file',filename=target.name))
    except Exception as e: return jsonify(error='Clip export failed: '+str(e)[:220]),500

@app.route('/api/export/<job>/<kind>')
def export(job,kind):
    p=OUTPUTS/f'{job}.json'
    if not p.exists(): return jsonify(error='Analysis not found.'),404
    data=json.loads(p.read_text())
    if kind=='json': return jsonify(data)
    if kind=='chapters':
        lines=['# Chapters']+[f"- {fmt(c['start'])} {c['title']} — {c['summary']}" for c in data['chapters']]
        from flask import Response
        return Response('\n'.join(lines),mimetype='text/markdown',headers={'Content-Disposition':f'attachment; filename={job}_chapters.md'})
    if kind=='srt':
        def ts(t):
            ms=int((t-int(t))*1000); sec=int(t); return f'{sec//3600:02}:{(sec%3600)//60:02}:{sec%60:02},{ms:03}'
        lines=[]
        for i,s in enumerate(data['transcript'],1): lines += [str(i),f"{ts(s['start'])} --> {ts(s['end'])}",s['text'],'']
        from flask import Response
        return Response('\n'.join(lines),mimetype='text/plain',headers={'Content-Disposition':f'attachment; filename={job}_transcript.srt'})
    return jsonify(error='Unknown export type.'),400

@app.route('/uploads/<path:filename>')
def uploaded(filename): return send_from_directory(UPLOADS,filename)
@app.route('/outputs/<path:filename>')
def output_file(filename): return send_from_directory(OUTPUTS,filename,as_attachment=True)

if __name__=='__main__': app.run(host='127.0.0.1',port=5000,debug=True)

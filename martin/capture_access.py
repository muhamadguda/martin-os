"""Observed PipeWire capture streams; never infer complete system privacy."""
import json
import subprocess
import sys


def inspect(objects):
    streams=[]
    for obj in objects:
        if not obj.get('type','').endswith(':Node') or not obj.get('info'):continue
        info=obj['info'];p=info.get('props',{});media=p.get('media.class','')
        if media not in ('Stream/Input/Audio','Stream/Input/Video'):continue
        state=str(info.get('state','unknown'))
        # An open capture stream has access even while paused; make that distinction.
        streams.append(dict(id=obj['id'],serial=str(p.get('object.serial','')),kind='Microphone/audio' if media.endswith('/Audio') else 'Video/screen',
                            app=str(p.get('application.name') or p.get('node.description') or p.get('node.name') or 'Unnamed application')[:200],
                            state=state,active=state=='running'))
    return dict(ok=True,streams=streams,text='Observed PipeWire capture streams. Direct ALSA/V4L2 access and capture outside PipeWire are not covered.' if streams else 'No PipeWire capture streams observed. Direct device access is not covered.')


def handle():
    result=subprocess.run(['pw-dump'],capture_output=True,text=True,timeout=5)
    if result.returncode:raise ValueError('Capture status unavailable. PipeWire did not respond.')
    if len(result.stdout)>16*1024*1024:raise ValueError('Capture status unavailable. Audio/video graph is too large.')
    return inspect(json.loads(result.stdout))


def main():
    try:reply=handle()
    except (ValueError,OSError,subprocess.SubprocessError):reply=dict(ok=False,streams=[],text='Capture status unavailable. Refresh after PipeWire reconnects.')
    print(json.dumps(reply,ensure_ascii=False))
if __name__=='__main__':main()

"""Generate a short original numbered-notation study and a synchronised audio example.
Needs reportlab. For video, also install PyMuPDF and imageio-ffmpeg.
"""
import math
import struct
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TMP = ROOT / '.local'
OUT = ROOT / 'demo'
NOTES = [1, 3, 5, 2, 3, 4, 2, 1, 3, 5, 6, 5, 4, 2, 3, 1]
MIDI = [60, 62, 64, 65, 67, 69, 71]
BEAT = 60 / 96
RATE = 48000


def music():
    # A short struck string envelope with a second and third harmonic.
    samples = bytearray()
    for note in NOTES:
        f = 440 * 2 ** ((MIDI[note - 1] - 69) / 12)
        for i in range(int(RATE * BEAT)):
            t = i / RATE
            phase = math.tau * f * t
            amp = min(1, t / .006, (BEAT-t) / .052) * math.exp(-3.6*t)
            v = amp * (math.sin(phase) + .32*math.sin(2*phase) + .10*math.sin(3*phase))
            samples.extend(struct.pack('<h', int(15700*v)))
    with wave.open(str(TMP / 'study.wav'), 'wb') as wav:
        wav.setparams((1, 2, RATE, 0, 'NONE', 'NONE'))
        wav.writeframes(samples)


def score():
    from reportlab.pdfgen.canvas import Canvas
    out = OUT / 'Window-Light.pdf'
    frames = TMP / 'beats.pdf'
    for video, path in [(False, out), (True, frames)]:
        c = Canvas(str(path), pagesize=(960, 540), invariant=1)
        c.setTitle('Window Light | Piano study in C')
        c.setAuthor('ScoreVault teaching example')
        paper, ink, accent, mute = '#fbfaf4', '#192f2a', '#b2472d', '#52655e'
        def line(x,y,x2,y2,col=ink,width=1):
            c.setStrokeColor(col)
            c.setLineWidth(width)
            c.line(x,y,x2,y2)
        def label(x,y,t,size=14,font='Helvetica',col=ink,center=False):
            c.setFont(font,size)
            c.setFillColor(col)
            (c.drawCentredString if center else c.drawString)(x,y,t)
        for active in range(16) if video else [-1]:
            c.setFillColor(paper)
            c.rect(0,0,960,540,fill=1,stroke=0)
            label(58,486,'S C O R E V A U L T     /     P I A N O    S T U D I E S',12,'Helvetica-Bold',accent)
            label(815,486,'NO.   01',12,'Helvetica-Bold')
            line(58,467,902,467)
            label(58,389,'Window Light',61,'Times-Roman')
            label(60,350,'Right hand     /     C major     /     4 beats per bar     /     96 bpm',17)
            label(755,391,'1 = C4',24,'Times-Italic',accent)
            label(755,357,'One note per beat',15,'Helvetica',mute)
            for bar in range(4):
                x = 60 + 209*bar
                label(x + 8,289, f'BAR  0{bar+1}',11,'Helvetica-Bold',mute)
                line(x,176,x,270,'#a0ada4')
                for n in range(4):
                    i = bar*4+n
                    note = NOTES[i]
                    cx = x + 27 + n*51
                    if i == active:
                        c.setFillColor(accent)
                        c.roundRect(cx-22,177,44,92,6,fill=1,stroke=0)
                    label(cx,216,str(note),44,'Times-Bold',paper if i==active else ink,True)
                    label(cx,190,'CDEFGAB'[note-1]+'4',13,'Helvetica',paper if i==active else mute,True)
            line(896,176,896,270)
            line(902,176,902,270,ink,3)
            line(58,138,902,138,'#98a49e')
            label(58,94,'Listen for the return to C.',26,'Times-Italic')
            label(58,61,'Keep the pulse steady. Play the last bar more softly than the first.',16)
            label(792,63,f'Beat  {active+1:02d} / 16' if video else 'Practice copy',14,'Helvetica-Bold',accent)
            if video:
                line(0,4,960*(active+1)/16,4,accent,8)
            c.showPage()
        c.save()
    music()


def render():
    import pymupdf
    import imageio_ffmpeg
    pdf = pymupdf.open(OUT / 'Window-Light.pdf')
    assert len(pdf)==1 and 'Window Light' in pdf[0].get_text()
    pdf[0].get_pixmap().save(TMP / 'practice-preview.png')
    frames = pymupdf.open(TMP / 'beats.pdf')
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ffmpeg,'-v','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size','1280x720',
           '-framerate','8/5','-i','-','-i',str(TMP/'study.wav'),'-c:v','libx264','-crf','18',
           '-pix_fmt','yuv420p','-r','24','-c:a','aac','-b:a','128k','-movflags','+faststart',
           str(OUT/'Window-Light.mp4')]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as process:
        for page in frames:
            px = page.get_pixmap(matrix=pymupdf.Matrix(4/3,4/3))
            assert (px.width,px.height) == (1280,720)
            process.stdin.write(px.samples)
    assert process.returncode == 0
    subprocess.run([ffmpeg,'-v','error','-xerror','-i',str(OUT/'Window-Light.mp4'),
                    '-map','0:v','-map','0:a','-f','null','-'],check=True)


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    TMP.mkdir(mode=0o700, exist_ok=True)
    render() if '--render' in sys.argv else score()

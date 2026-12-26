"""Bounded mono PCM speech validation; never store uploaded audio."""
import io, math, struct, wave
RATE=16000
MAX_SECONDS=20
MAX_WAV=44+RATE*2*MAX_SECONDS+4096
def validate_wav(data):
    if not isinstance(data,bytes) or not 44<=len(data)<=MAX_WAV:
        raise ValueError("Audio 20 soniyadan oshmasin.")
    try:
        with wave.open(io.BytesIO(data),"rb") as f:
            if (f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getcomptype())!=(1,2,RATE,"NONE"):
                raise ValueError("Faqat mono PCM 16-bit, 16 kHz WAV.")
            count=f.getnframes()
            if not RATE//4<=count<=RATE*MAX_SECONDS:raise ValueError("Audio davomiyligi noto'g'ri.")
            frames=f.readframes(count)
            if len(frames)!=count*2:raise ValueError("Audio to'liq emas.")
    except (wave.Error,EOFError,struct.error) as exc:raise ValueError("WAV formati noto'g'ri.") from exc
    # Silence guard, not speaker identity recognition.
    samples=struct.iter_unpack("<h",frames)
    step=RATE//10;energy=n=0;peak=0
    for (value,) in samples:
        energy+=value*value;n+=1
        if n==step:peak=max(peak,math.sqrt(energy/n));n=energy=0
    if n:peak=max(peak,math.sqrt(energy/n))
    if peak<85:raise ValueError("Ovoz eshitilmadi.")
    return data

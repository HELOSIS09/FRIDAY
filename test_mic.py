import sounddevice as sd
import soundfile as sf

MIC_INDEX = 1
SAMPLE_RATE = 16000
DURATION = 5

print("🎙️ F.R.I.D.A.Y is listening...")

audio = sd.rec(
    int(DURATION * SAMPLE_RATE),
    samplerate=SAMPLE_RATE,
    channels=1,
    dtype="float32",
    device=MIC_INDEX
)

sd.wait()

sf.write("test.wav", audio, SAMPLE_RATE)

print("✅ Recording finished!")
print("📁 Saved as test.wav")
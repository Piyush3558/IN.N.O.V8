import sounddevice as sd

print("Default input/output device indexes:", sd.default.device)
print()
print("Available input devices:")
for idx, info in enumerate(sd.query_devices()):
    if int(info.get("max_input_channels", 0)) > 0:
        print(
            f"[{idx}] {info.get('name')} | in={info.get('max_input_channels')} "
            f"| default_sr={int(float(info.get('default_samplerate') or 0))}",
        )

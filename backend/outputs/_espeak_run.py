from pathlib import Path
from dotenv import load_dotenv
import os, subprocess

BASE_DIR = Path('backend').resolve()
load_dotenv(BASE_DIR / '.env')
exe = os.getenv('ESPEAK_BIN')

out_dir = Path('backend/outputs').resolve()
text_path = out_dir / 'espeak_debug_file.txt'
text_path.write_text('Hello from script file', encoding='utf-8')
wave_path = out_dir / 'espeak_debug_file.wav'

res = subprocess.run([exe, '-v', 'en-us', '-s', '175', '-w', str(wave_path), '-f', str(text_path), '-q'], cwd=str(out_dir))
print('code', res.returncode)
print('wav_exists', wave_path.exists(), wave_path.stat().st_size if wave_path.exists() else None)

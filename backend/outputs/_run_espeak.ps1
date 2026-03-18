$exe = "C:\Program Files\eSpeak NG\espeak-ng.exe"
$text = "C:\Users\lenovo\OneDrive\Desktop\ai_avatar\backend\outputs\ps_espeak.txt"
$wav = "C:\Users\lenovo\OneDrive\Desktop\ai_avatar\backend\outputs\ps_espeak.wav"
"Hello from ps1" | Set-Content -Encoding UTF8 $text
& $exe -v en-us -s 175 -w $wav -f $text -q

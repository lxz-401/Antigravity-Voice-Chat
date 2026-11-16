# Antigravity Voice Chat (Text-to-Speech)

Antigravity dasturida chat orqali yozilgan barcha javoblarni real vaqtda tabiiy ovozda (Text-to-Speech) o‘qib beruvchi kengaytma va yordamchi dastur.

---

## 🌟 Asosiy Xususiyatlari

- **Avtomatik O‘qish (Auto-Speak):** Antigravity AI o‘z javobini yozib tugatishi bilan darhol ovozda o‘qish boshlanadi.
- **Tabiiy O‘zbek Tili:**
  - `uz-UZ-MadinaNeural` (Ayol kishi)
  - `uz-UZ-SardorNeural` (Erkak kishi)
  - Rus va ingliz tillari ham mavjud.
- **Aqlli Matn Tozalagich:** Kod bloklari (` ```python ... ``` `), havolalar, markdown belgilari va keraksiz simvollarni nutq uchun qulay holatga keltiradi.
- **Boshqaruv Paneli (Web UI):**
  - Ovoz to‘lqinlari animatsiyasi (Wave visualizer)
  - To‘xtatish (Stop) va Qayta o‘qish (Replay) tugmalari
  - Ovoz va tezlikni (1.0x, 1.2x, 1.5x) sozlash
  - Ovozni sinash uchun test maydonchasi
- **Antigravity bilan 2 xil integratsiya:**
  1. **Companion (Watcher) Rejimi:** Antigravity transcript fayllarini fonda kuzatib boradi.
  2. **Native Plugin Rejimi:** Antigravity `Stop` hodisasi orqali to‘g‘ridan-to‘g‘ri ishlaydi.

---

## 🚀 Ishga Tushirish

### 1-usul: Boshqaruv paneli bilan ishga tushirish (Tavsiya etiladi)

Terminalda quyidagi buyruqni bering:

```bash
./start.sh
```

Yoki Python orqali:

```bash
source .venv/bin/activate
python main.py
```

Brauzerda avtomatik ravishda `http://127.0.0.1:8765` ochiladi. Bu yerda siz:
- Ovozni yoqishingiz / o‘chirishingiz,
- Tezlikni o‘zgartirishingiz,
- Oxirgi javobni qayta eshitishingiz mumkin.

Endi Antigravity dasturida odatdagidek yozishingiz mumkin — har bir javob avtomatik tarzda o‘qib beriladi!

---

## 🛠️ Loyiha Tuzilishi

```
Antigravity Voice Chat/
├── core/
│   ├── text_processor.py      # Markdown va kodlarni tozalash, tilni aniqlash
│   ├── tts_engine.py          # Edge-TTS integratsiyasi va audio pleyer
│   ├── transcript_watcher.py  # Antigravity suhbatlarini real-time kuzatuvchi
│   └── cli_speak.py           # Mustaqil gapirish skripti
├── server/
│   ├── app.py                 # FastAPI backend va WebSocket
│   └── static/                # Zamonaviy qorong'i dizayndagi web panel
│       ├── index.html
│       ├── style.css
│       └── app.js
├── extension_plugin/          # Antigravity native plagin fayllari (hooks.json)
├── main.py                    # Asosiy ishga tushiruvchi fayl
├── start.sh                   # 1-tugmali tezkor ishga tushirish skripti
└── requirements.txt
```

---

## ⚙️ Sozlamalar

Web-panel orqali quyidagilarni o‘zgartirish mumkin:
1. **Auto-Speak:** AI har safar javob berganda avtomatik o‘qish (Yoqilgan/O‘chirilgan).
2. **Auto-detect Language:** O‘zbekcha, Ruscha yoki Inglizcha matnni o‘zi aniqlab, mos ovozda o‘qiydi.
3. **Clean Code:** Kod qismlarini o‘tkazib yuborib, faqat tushuntirish matnini o‘qiydi.
4. **Ovoz Tezligi:** -40% dan +60% gacha sozlash.


## Regression testlari

Muhitdagi kutubxonalar va Chrome/Chromium bilan:

```bash
.venv/bin/python -m unittest discover -s tests -v
# Brauzer PATH orqali topilmasa:
CHROME_BIN=/opt/google/chrome/chrome .venv/bin/python -m unittest discover -s tests -v
```

Testlar haqiqiy brauzerda DOM o‘zgarishidan keyin interfeys javob berishini, takroriy injection bitta WebSocket va mavjud ovoz tugmalarini saqlashini, yangi xabarlarga tugma qo‘shilishini va playback boshqaruvlarini tekshiradi. Brauzer o‘rnatilmagan bo‘lsa, brauzer testlari o‘tkazib yuboriladi.

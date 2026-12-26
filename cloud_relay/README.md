# ABROR AI 7 — shaxsiy cloud relay

Bu Android'dan HTTPS orqali qabul qiluvchi shaxsiy server. Lokal Windows modeliga bog'liq emas. Hostingda deploy qilinmaguncha bulut rejimi ishlamaydi. Ilova uchun API key serverda qoladi.

## Joylashtirish

1. OpenAI API hisobini o'zingiz oching va billingni tekshiring. API kalitini yarating. Kalitni GitHub, mobil ilova yoki chatga yozmang.
2. Shu **cloud_relay papkasining ichidagilarni** xususiy Git repository yoki Docker build context sifatida tanlang (data/ va .env joylamang).
3. Python/Docker web service uchun ishonchli hosting tanlang, masalan Docker build'ni qo'llaydigan Render. HTTPS reverse proxy va internetga outbound access shart. Host hisobiga kiring va Dockerfile orqali web service yarating; HTTP portga hosting ichidagi proxy ulansin. Serverni to'g'ridan-to'g'ri shifrlanmagan public HTTP orqali ishlatmang.
4. Hosting Environment / Secrets bo'limida quyidagilarni yarating:

| Nomi | Qiymat |
|---|---|
| OPENAI_API_KEY | o'zingizning maxfiy API key |
| ABROR_PAIR_CODE | tasodifiy 16–80 belgili kod (A-Z a-z 0-9 _ -) |
| ABROR_CHAT_MODEL | gpt-4.1-mini (standart, API hisobida mavjud bo'lsa) |
| ABROR_TRANSCRIBE_MODEL | gpt-transcribe (standart, API hisobida mavjud bo'lsa) |
| ABROR_DATA_DIR | ixtiyoriy yoziladigan persistent disk papkasi |

Juftlash kodi uchun mahalliy Python'da: `python -c "import secrets; print(secrets.token_urlsafe(24))"`. Kodni begonalarga bermang.

5. Dockerfile standart 8080 portni ko'rsatadi; hosting PORT ni o'zgartirsa server moslashadi. Health check: `/health`. HTTPS sertifikatli servis URL ni Android appdagi BULUT ga kiriting.
6. Lokal hamda bulut rejimi orasida sessiyani to'xtating va ulanishni uzing, keyin qayta juftlang.

## Ma'lumotlar, xarajat va foydalanish cheklovi

- 8 soatlik token; 5 faol sessiya; juftlash urinishlari cheklangan.
- UTC kuniga ko'pi bilan 120 STT, 80 AI chat, 120 TTS so'rovi. Disk persistent bo'lsa limit restartdan keyin ham qoladi; ephemeral diskda qayta boshlanishi mumkin. Bu to'lovni qat'iy cheklovchi mexanizm emas. Uchinchi tomon billing va limitlarini alohida tekshiring.
- Ovoz WAV, matn va kontekst OpenAI API'ga yuboriladi. Madina TTS uchun javob matni edge-tts yordamida onlayn ovoz xizmatiga boradi. Uchinchi tomonning ma'lumot saqlash siyosatlari tatbiq qilinadi.
- Server faqat chat matnining oxirgi 80 xabarini data/cloud_state.json faylida saqlaydi. Fayl shifrlanmagan; hostning disk himoyasiga tayanadi. Persistent disk ixtiyoriy.
- Tarixni tozalash uchun serverni to'xtatib, shu faylni (kerakli zaxirani olgandan keyin) olib tashlang; bu kundalik so'rov hisobini ham tozalaydi. Serverni qayta ishga tushirsangiz tokenlar bekor bo'ladi. Juftlash kodi va API key sizga tegishli, kerak bo'lsa almashtiring.
- Cloud relay Windows dasturlarini ochmaydi, fayl tizimi/kamera/veb qidiruvga kirmaydi. Bu ovozli va yozma suhbat uchun. Telefon ichida to'liq offline AI emas.
- Native Android ilovadan foydalaning. Browser CORS yoqilmagan.
- Deploy, haqiqiy API va hosting ishlashi bu paket tayyorlangan muhitda sinovdan o'tkazilmagan. API/hosting tariflari va model mavjudligi o'zgarishi mumkin.
- Serverni shaxsiy servis sifatida ishlating; ochiq ro'yxatdan o'tish, ommaviy yoki ko'p foydalanuvchili SaaS uchun emas.

Rasmiy manbalar:
- https://platform.openai.com/docs/guides/speech-to-text
- https://platform.openai.com/docs/api-reference/chat
- https://platform.openai.com/docs/models/gpt-4.1-mini

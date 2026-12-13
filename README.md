# Transport yangiliklari Telegram boti

Ushbu bot O'zbekistonning asosiy yangilik manbalari (Kun.uz, Gazeta.uz, Daryo.uz, UzNews.uz, Podrobno.uz) RSS tasmalari hamda **`@Mintrans_uz`**, **`@uzrailpassuz`** va **`@uzrailways_uz`** rasmiy Telegram kanallarini tekshirib, **avtobuslar, qo'shimcha poyezdlar, talabalar chegirmalari** hamda **Shahrisabz / Qarshi** yo'nalishlariga oid yangiliklar chiqishi bilan Telegram'ingizga xabar yuboradi.

> Eslatma: Bot qo'shimcha kutubxonalar (`pip install`) talab qilmaydi — faqat Python 3 standart kutubxonasi bilan ishlaydi.

---

## 1-usul: GitHub Actions orqali 24/7 tekin ishlatish (kompyuter o'chiq bo'lsa ham)

1. GitHub'da **yangi repository** yarating (masalan, `transport-bot`, **Private** bo'lishi ham mumkin).
2. Ushbu papkadagi fayllarni GitHub'ga yuklang (`config.json` faylini yuklamang — `.gitignore` uni avtomatik chetlab o'tadi).
3. GitHub repository sahifasida **Settings → Secrets and variables → Actions → New repository secret** ga kirib quyidagi 2 ta maxfiy o'zgaruvchini qo'shing:
   * `BOT_TOKEN` — `@BotFather` bergan bot tokeningiz
   * `CHAT_ID` — sizning Telegram Chat ID'ingiz
4. **Actions** bo'limiga kiring, **Transport yangiliklarini tekshirish** workflow'ini tanlang va **Run workflow** tugmasini bir marta bosing. Shundan so'ng u har 5 daqiqada 24/7 avtomatik ishlab turadi.

---

## 2-usul: O'z kompyuteringizda (har 30 soniyada) ishlatish

```powershell
python bot.py
```

Birinchi marta ishga tushganda bot tokenini kiritasiz va Telegram'da botingizga `/start` yuborasiz.

# Roblox Limited Trading Bot (Discord + Rolimons + Gemini)

Bahasa Indonesia di atas, English below.

## 🇮🇩 Tutorial pasang dari awal

Bot ini hanya **analisis dan notifikasi**. Tidak memakai cookie Roblox dan tidak melakukan trade otomatis.

1. **Buat bot Discord**: https://discord.com/developers/applications → New Application → tab *Bot* → *Reset Token* (simpan tokennya).
   Undang bot: tab *OAuth2 → URL Generator*, centang scope `bot` dan `applications.commands`, buka URL-nya, pilih server.
2. **API key Gemini**: https://aistudio.google.com → Get API key.
3. **Upload folder ini ke VPS** (misal ke `/root/roblox-bot`), lewat `scp -r roblox-bot root@IP:/root/` atau upload zip lalu `unzip roblox-bot.zip -d /root/`.
4. **Di VPS**:
   ```bash
   cd /root/roblox-bot
   apt update && apt install -y python3-venv unzip
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env
   nano .env        # isi DISCORD_TOKEN dan GEMINI_API_KEY, simpan: Ctrl+O, Enter, Ctrl+X
   python bot.py    # tes dulu, kalau muncul tanpa error, tekan Ctrl+C
   ```
5. **Jalan 24 jam (systemd)**:
   ```bash
   cp roblox-bot.service /etc/systemd/system/
   systemctl daemon-reload
   systemctl enable --now roblox-bot
   systemctl status roblox-bot      # cek status
   journalctl -u roblox-bot -f      # lihat log
   ```
   Kalau folder bukan di `/root/roblox-bot`, ubah path di file `.service`.
6. **Pakai di Discord**: ketik `/help`. Ganti bahasa dengan `/lang`.

### Perintah
`/item`, `/calc`, `/deals`, `/watch`, `/watchlist`, `/unwatch`, `/ask`, `/lang`, `/help`

Contoh `/calc`: give = `Dominus Empyreus, Sparkle Time Fedora`, get = `Valkyrie Helm`.

### Catatan
- Data Rolimons di-cache 5 menit supaya tidak kena rate limit.
- Alert dikirim lewat DM, pastikan DM dari server terbuka.
- Kalau ganti `GEMINI_MODEL`, cek daftar model terbaru di dokumentasi Gemini.
- Timer "Time remaining" di konsol VPS-mu: kalau itu batas hidup VPS (trial/gratis), bot tidak akan jalan 24 jam setelah habis. Kalau hanya timer sesi konsol, aman, systemd tetap jalan.
- Value dan demand dari Rolimons adalah estimasi komunitas, bukan jaminan untung.

## 🇬🇧 Install tutorial from scratch

This bot is **analysis and alerts only**. It never uses a Roblox cookie and never auto-trades.

1. **Create a Discord bot** at https://discord.com/developers/applications → New Application → *Bot* tab → *Reset Token* (save it).
   Invite it: *OAuth2 → URL Generator*, tick `bot` and `applications.commands`, open the URL, pick your server.
2. **Gemini API key**: https://aistudio.google.com → Get API key.
3. **Upload this folder to your VPS** (e.g. `/root/roblox-bot`) with `scp -r` or by uploading the zip and running `unzip`.
4. **On the VPS**: run the same commands as in step 4 above.
5. **Run 24/7 with systemd**: same as step 5 above.
6. **Use it in Discord**: type `/help`. Switch language with `/lang`.

### Commands
`/item`, `/calc`, `/deals`, `/watch`, `/watchlist`, `/unwatch`, `/ask`, `/lang`, `/help`

### Notes
- Rolimons data is cached for 5 minutes to respect rate limits.
- Alerts are sent by DM, so keep DMs from the server enabled.
- Values and demand are community estimates, not guaranteed profit.

## Ide fitur berikutnya / Next feature ideas
Grafik riwayat harga, portfolio tracker, alert deal otomatis ke channel, anti-scam checklist / price history charts, portfolio tracker, automatic deal alerts to a channel, anti-scam checklist.

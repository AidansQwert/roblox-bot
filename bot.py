import os
import json
import time
import asyncio
import sqlite3

import aiohttp
import discord
from discord import app_commands
from discord.ext import tasks
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("MTU3OTU1NDc1MzU5ODQ2NDA5Mw.G9pfxf.JNFMJei5LXqq9yWR1JS4Mqy0nsuwhvKmgwsP04")
GEMINI_KEY = os.getenv("AQ.Ab8RN6Lzzm1Eg5UrF1DrS2mZ3Q539I4NvPhVJ847gYvKofwUHg")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
API_URLS = [
    "https://api.rolimons.com/items/v1/itemdetails",
    "https://www.rolimons.com/itemapi/itemdetails",
]
CACHE_TTL = 300  # detik. Jangan terlalu kecil, Rolimons punya rate limit.

BASE = os.path.dirname(os.path.abspath(__file__))

# ---------- Bahasa / Language ----------
LOCALES = {}
for code in ("id", "en"):
    with open(os.path.join(BASE, "locales", f"{code}.json"), encoding="utf-8") as f:
        LOCALES[code] = json.load(f)


def t(key, lang, **kw):
    val = LOCALES.get(lang, LOCALES["id"]).get(key, key)
    return val.format(**kw) if isinstance(val, str) else val


# ---------- Database ----------
db = sqlite3.connect(os.path.join(BASE, "bot.db"))
db.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, lang TEXT NOT NULL DEFAULT 'id')")
db.execute(
    "CREATE TABLE IF NOT EXISTS watch (user_id INTEGER, item_id TEXT, direction TEXT, price INTEGER, "
    "PRIMARY KEY (user_id, item_id, direction))"
)
db.commit()


def get_lang(uid):
    row = db.execute("SELECT lang FROM users WHERE user_id=?", (uid,)).fetchone()
    return row[0] if row else "id"


def set_lang(uid, lang):
    db.execute("INSERT INTO users (user_id, lang) VALUES (?, ?) ON CONFLICT(user_id) DO UPDATE SET lang=excluded.lang", (uid, lang))
    db.commit()


# ---------- Rolimons ----------
_cache = {"time": 0, "items": {}}
_lock = asyncio.Lock()


async def get_items():
    async with _lock:
        if _cache["items"] and time.time() - _cache["time"] < CACHE_TTL:
            return _cache["items"]
        headers = {"User-Agent": "RobloxTradingHelperBot/1.0"}
        async with aiohttp.ClientSession(headers=headers) as s:
            for url in API_URLS:
                try:
                    async with s.get(url, timeout=aiohttp.ClientTimeout(total=20)) as r:
                        if r.status != 200:
                            continue
                        data = await r.json(content_type=None)
                    if not data.get("success"):
                        continue
                    items = {}
                    for iid, v in data["items"].items():
                        items[iid] = {
                            "id": iid, "name": v[0], "acr": v[1] or "", "rap": v[2], "value": v[3],
                            "demand": v[5], "trend": v[6],
                            "projected": v[7] == 1, "hyped": v[8] == 1, "rare": v[9] == 1,
                        }
                    _cache.update(time=time.time(), items=items)
                    return items
                except Exception as e:
                    print("Rolimons error:", e)
        return _cache["items"]  # data lama kalau gagal


def worth(i):
    return i["value"] if i["value"] > 0 else i["rap"]


def find_item(items, q):
    q = q.strip().lower()
    vals = list(items.values())
    for i in vals:
        if i["name"].lower() == q or (i["acr"] and i["acr"].lower() == q):
            return i
    for i in vals:
        if i["name"].lower().startswith(q):
            return i
    for i in vals:
        if q in i["name"].lower():
            return i
    return None


# ---------- Gemini ----------
async def ask_gemini(prompt, lang):
    if not GEMINI_KEY:
        return None
    from google import genai

    client_g = genai.Client(api_key=GEMINI_KEY)
    language = "Bahasa Indonesia" if lang == "id" else "English"
    system = (
        "You are a Roblox limited trading assistant. Use ONLY the item data given. "
        "Value/demand are Rolimons estimates, never promise profit. Never ask for passwords or cookies. "
        f"Answer in {language}, under 1500 characters."
    )

    def run():
        r = client_g.models.generate_content(
            model=GEMINI_MODEL, contents=f"{system}\n\n{prompt}"
        )
        return r.text

    return await asyncio.to_thread(run)


# ---------- Discord ----------
class Bot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        await get_items()
        await self.tree.sync()
        check_watch.start()


client = Bot()


async def item_autocomplete(interaction: discord.Interaction, current: str):
    items = await get_items()
    cur = current.lower()
    out = []
    for i in items.values():
        if cur in i["name"].lower() or cur == i["acr"].lower():
            out.append(app_commands.Choice(name=i["name"][:100], value=i["name"][:100]))
        if len(out) >= 25:
            break
    return out


def fmt_item(i, lang):
    flags = [t(k, lang) for k, on in (("flag_projected", i["projected"]), ("flag_hyped", i["hyped"]), ("flag_rare", i["rare"])) if on]
    return t(
        "item_info", lang,
        name=i["name"], acr=i["acr"] or "-", rap=i["rap"],
        value=f"{i['value']:,}" if i["value"] > 0 else t("unvalued", lang),
        demand=t("demand", lang)[i["demand"] + 1], trend=t("trend", lang)[i["trend"] + 1],
        flags=", ".join(flags) if flags else t("flag_none", lang),
    )


@client.tree.command(name="item", description="Item info (RAP, value, demand)")
@app_commands.autocomplete(name=item_autocomplete)
async def item_cmd(interaction: discord.Interaction, name: str):
    lang = get_lang(interaction.user.id)
    await interaction.response.defer()
    items = await get_items()
    if not items:
        return await interaction.followup.send(t("api_error", lang))
    i = find_item(items, name)
    await interaction.followup.send(fmt_item(i, lang) if i else t("not_found", lang, q=name))


@client.tree.command(name="calc", description="Trade calculator: item1, item2 | item3, item4")
@app_commands.describe(give="Items kamu kasih, pisah koma / items you give, comma-separated",
                       get="Items kamu terima, pisah koma / items you get, comma-separated")
async def calc_cmd(interaction: discord.Interaction, give: str, get: str):
    lang = get_lang(interaction.user.id)
    await interaction.response.defer()
    items = await get_items()
    if not items:
        return await interaction.followup.send(t("api_error", lang))
    sides, missing = [], []
    for raw in (give, get):
        found = []
        for part in raw.split(","):
            if not part.strip():
                continue
            i = find_item(items, part)
            (found if i else missing).append(i if i else part.strip())
        sides.append(found)
    g_tot = sum(worth(i) for i in sides[0])
    r_tot = sum(worth(i) for i in sides[1])
    if g_tot == 0:
        return await interaction.followup.send(t("calc_empty", lang))
    diff = r_tot - g_tot
    pct = diff / g_tot * 100
    verdict = t("verdict_win", lang) if pct >= 5 else t("verdict_lose", lang) if pct <= -5 else t("verdict_fair", lang)
    msg = t(
        "calc_result", lang,
        give=", ".join(i["name"] for i in sides[0]), g=g_tot,
        get=", ".join(i["name"] for i in sides[1]), r=r_tot,
        diff=f"{diff:+,}", pct=f"{pct:+.1f}", verdict=verdict,
    )
    if any(i["projected"] for i in sides[0] + sides[1]):
        msg += "\n" + t("calc_projected", lang)
    if missing:
        msg += "\n" + t("calc_missing", lang, names=", ".join(missing))
    await interaction.followup.send(msg[:1900])


@client.tree.command(name="deals", description="Items with RAP below value")
async def deals_cmd(interaction: discord.Interaction):
    lang = get_lang(interaction.user.id)
    await interaction.response.defer()
    items = await get_items()
    if not items:
        return await interaction.followup.send(t("api_error", lang))
    cand = [
        i for i in items.values()
        if i["value"] > 0 and i["rap"] > 0 and i["demand"] >= 2 and not i["projected"] and i["rap"] <= i["value"] * 0.92
    ]
    cand.sort(key=lambda i: i["rap"] / i["value"])
    if not cand:
        return await interaction.followup.send(t("deals_none", lang))
    lines = [t("deals_title", lang)]
    for i in cand[:10]:
        disc = round((1 - i["rap"] / i["value"]) * 100)
        lines.append(t("deal_line", lang, name=i["name"], rap=i["rap"], value=i["value"], disc=disc))
    lines.append(t("disclaimer", lang))
    await interaction.followup.send("\n".join(lines)[:1900])


@client.tree.command(name="lang", description="Set language / Atur bahasa")
@app_commands.choices(language=[app_commands.Choice(name="Bahasa Indonesia", value="id"), app_commands.Choice(name="English", value="en")])
async def lang_cmd(interaction: discord.Interaction, language: app_commands.Choice[str]):
    set_lang(interaction.user.id, language.value)
    await interaction.response.send_message(t("lang_set", language.value), ephemeral=True)


@client.tree.command(name="watch", description="Alert when RAP hits a target (DM)")
@app_commands.autocomplete(name=item_autocomplete)
@app_commands.choices(direction=[app_commands.Choice(name="below / di bawah", value="below"), app_commands.Choice(name="above / di atas", value="above")])
async def watch_cmd(interaction: discord.Interaction, name: str, direction: app_commands.Choice[str], price: int):
    lang = get_lang(interaction.user.id)
    items = await get_items()
    i = find_item(items, name) if items else None
    if not i:
        return await interaction.response.send_message(t("not_found", lang, q=name), ephemeral=True)
    db.execute("INSERT OR REPLACE INTO watch VALUES (?,?,?,?)", (interaction.user.id, i["id"], direction.value, price))
    db.commit()
    await interaction.response.send_message(
        t("watch_added", lang, name=i["name"], dir=t(f"dir_{direction.value}", lang), price=price), ephemeral=True
    )


@client.tree.command(name="watchlist", description="Your alerts")
async def watchlist_cmd(interaction: discord.Interaction):
    lang = get_lang(interaction.user.id)
    items = await get_items()
    rows = db.execute("SELECT item_id, direction, price FROM watch WHERE user_id=?", (interaction.user.id,)).fetchall()
    if not rows:
        return await interaction.response.send_message(t("watch_empty", lang), ephemeral=True)
    lines = [t("watchlist_title", lang)]
    for iid, d, p in rows:
        nm = items.get(iid, {}).get("name", iid)
        lines.append(t("watch_line", lang, name=nm, dir=t(f"dir_{d}", lang), price=p))
    await interaction.response.send_message("\n".join(lines), ephemeral=True)


@client.tree.command(name="unwatch", description="Remove an alert")
@app_commands.autocomplete(name=item_autocomplete)
async def unwatch_cmd(interaction: discord.Interaction, name: str):
    lang = get_lang(interaction.user.id)
    items = await get_items()
    i = find_item(items, name) if items else None
    if i:
        db.execute("DELETE FROM watch WHERE user_id=? AND item_id=?", (interaction.user.id, i["id"]))
        db.commit()
    await interaction.response.send_message(t("watch_removed", lang), ephemeral=True)


@client.tree.command(name="ask", description="Ask Gemini about trading / Tanya Gemini")
async def ask_cmd(interaction: discord.Interaction, question: str):
    lang = get_lang(interaction.user.id)
    await interaction.response.defer()
    if not GEMINI_KEY:
        return await interaction.followup.send(t("ask_no_key", lang))
    items = await get_items()
    ctx = []
    for i in items.values():
        if len(i["name"]) > 3 and i["name"].lower() in question.lower():
            ctx.append(f"{i['name']}: RAP {i['rap']}, value {i['value']}, demand {i['demand']}, trend {i['trend']}, projected {i['projected']}")
        if len(ctx) >= 6:
            break
    prompt = "Item data:\n" + ("\n".join(ctx) or "(none matched)") + f"\n\nQuestion: {question}"
    try:
        answer = await ask_gemini(prompt, lang)
    except Exception as e:
        print("Gemini error:", e)
        return await interaction.followup.send(t("ask_error", lang))
    await interaction.followup.send((answer or t("ask_error", lang))[:1900])


@client.tree.command(name="help", description="Help / Bantuan")
async def help_cmd(interaction: discord.Interaction):
    await interaction.response.send_message(t("help", get_lang(interaction.user.id)), ephemeral=True)


@tasks.loop(minutes=5)
async def check_watch():
    items = await get_items()
    if not items:
        return
    rows = db.execute("SELECT user_id, item_id, direction, price FROM watch").fetchall()
    for uid, iid, d, price in rows:
        it = items.get(iid)
        if not it:
            continue
        if (d == "below" and it["rap"] <= price) or (d == "above" and it["rap"] >= price):
            lang = get_lang(uid)
            try:
                user = await client.fetch_user(uid)
                await user.send(t("alert", lang, name=it["name"], rap=it["rap"], dir=t(f"dir_{d}", lang), price=price))
            except Exception as e:
                print("DM failed:", e)
            db.execute("DELETE FROM watch WHERE user_id=? AND item_id=? AND direction=?", (uid, iid, d))
            db.commit()


@check_watch.before_loop
async def _wait():
    await client.wait_until_ready()


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("DISCORD_TOKEN belum diisi di .env")
    client.run(TOKEN)

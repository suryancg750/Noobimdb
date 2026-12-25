import os
import requests
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from anyascii import anyascii
BOT_TOKEN = os.environ.get("BOT_TOKEN")
TMDB_API_KEY = os.environ.get("TMDB_API_KEY")


GENRE_EMOJIS = {
    "Action": "👊",
    "Adventure": "🧭",
    "Action & Adventure": "🏔️",
    "Animation": "🎨",
    "Comedy": "😂",
    "Crime": "🔪",
    "Documentary": "📽",
    "Drama": "🎭",
    "Family": "👨‍👩‍👧‍👦",
    "Fantasy": "🪄",
    "Sci-Fi & Fantasy": "🪄",
    "Science Fiction": "🚀",
    "History": "📜",
    "Horror": "🧟‍♂️",
    "Music": "🎵",
    "Mystery": "🕵️",
    "Romance": "❤️",
    "Thriller": "⚡",
    "War": "⚔️",
    "Western": "🤠"
}

LANG_MAP = {
    "en": "English", "ml": "Malayalam", "ta": "Tamil",
    "hi": "Hindi", "te": "Telugu", "kn": "Kannada",
    "ko": "Korean", "ja": "Japanese", "es": "Spanish",
    "fr": "French", "de": "German"
}

def get_tmdb_data(query):
    url = f"https://api.themoviedb.org/3/search/multi?api_key={TMDB_API_KEY}&query={query}"
    res = requests.get(url).json()
    results = res.get("results", [])
    if not results:
        return None, None

    item = next((x for x in results if x.get("media_type") in ["movie", "tv"]), None)
    if not item:
        return None, None

    media_type = item["media_type"]
    item_id = item["id"]

    detail_url = (
        f"https://api.themoviedb.org/3/{media_type}/{item_id}"
        f"?api_key={TMDB_API_KEY}&append_to_response=images,external_ids,alternative_titles"
        f"&include_image_language=null,en"
    )
    details = requests.get(detail_url).json()

    backdrops = details.get("images", {}).get("backdrops", [])
    textless = [b for b in backdrops if b.get("iso_639_1") is None]

    image_url = None
    if textless:
        image_url = f"https://image.tmdb.org/t/p/w1280{textless[0]['file_path']}"
    elif details.get("backdrop_path"):
        image_url = f"https://image.tmdb.org/t/p/w1280{details['backdrop_path']}"
    elif details.get("poster_path"):
        image_url = f"https://image.tmdb.org/t/p/w780{details['poster_path']}"

    title = details.get("title") or details.get("name") or "Unknown"
    orig = details.get("original_title") or details.get("original_name") or title
        aka = orig
    alt_titles = details.get("alternative_titles", {}).get("titles", [])
    for t in alt_titles:
        t_title = t.get("title", "")
        if t.get("iso_3166_1") == "IN" and t_title.isascii() and t_title.lower() != title.lower():
            aka = t_title
            break





    date = details.get("release_date") or details.get("first_air_date") or ""
    year = date[:4] if len(date) >= 4 else "N/A"

    imdb_id = details.get("external_ids", {}).get("imdb_id")
    if imdb_id:
        title_link = f'<a href="https://www.imdb.com/title/{imdb_id}/">{title}</a>'
    else:
        title_link = f'<a href="https://www.themoviedb.org/{media_type}/{item_id}">{title}</a>'

    genres_list = []
    for g in details.get("genres", [])[:3]:
        name = g["name"]
        if "&" in name:
            name = name.split("&")[0].strip()
        emoji = GENRE_EMOJIS.get(name, "🎬")
        genres_list.append(f"{emoji} #{name.replace(' ', '').replace('-', '')}")

    genres_str = ", ".join(genres_list) if genres_list else "N/A"

    langs = []
    for l in details.get("spoken_languages", []):
        code = l.get("iso_639_1", "")
        name = LANG_MAP.get(code, l.get("english_name") or code.upper())
        tag = f"#{name.replace(' ', '')}"
        if name and tag not in langs:
                    langs.append(tag)

          
    if not langs:
      lang_code = details.get("original_language", "")
      name = LANG_MAP.get(lang_code, lang_code.upper() or "N/A")
      langs.append(f"#{name.replace(' ', '')}")
    language = ", ".join(langs)

    caption = (
        f"<b>Movie:</b> {title_link} [{year}]\n"
        f"𝘈𝘭𝘴𝘰 𝘬𝘯𝘰𝘸𝘯 𝘢𝘴: <code>{aka}</code>\n"
        f"<b>Genre:</b> {genres_str}\n"
        f"<b>Language:</b> {language}" )

    return image_url, caption

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Send a movie or series name to get details and a textless backdrop.")

async def search_movie(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.message.text.strip()
    if not query:
        return

    msg = await update.message.reply_text("Searching...")
    image_url, caption = get_tmdb_data(query)

    if not caption:
        await msg.edit_text("Sorry, no results found.")
        return

    await msg.delete()
    if image_url:
        await update.message.reply_photo(photo=image_url, caption=caption, parse_mode="HTML")
    else:
        await update.message.reply_text(caption, parse_mode="HTML", disable_web_page_preview=True)

class DummyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running")

def run_dummy_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), DummyHandler)
    server.serve_forever()

def main():
    threading.Thread(target=run_dummy_server, daemon=True).start()
    app = Application.builder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, search_movie))
    print("Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()

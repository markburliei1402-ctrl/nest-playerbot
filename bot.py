import os
import telebot
from telebot import types
import pychromecast
import yt_dlp
import threading

# --- НАСТРОЙКИ ---
BOT_TOKEN = "СЮДА_ВСТАВЬ_ТОКЕН_ИЗ_BOTFATHER"
# Имя колонки в приложении Google Home (важно точное совпадение)
CAST_NAME = "Google Nest Mini" 
# Ссылка на твой развернутый index.html (можно захостить на GitHub Pages)
WEBAPP_URL = "https://твоя-ссылка.github.io/index.html" 

bot = telebot.TeleBot(BOT_TOKEN)

# Глобальные переменные для управления потоком
cast_device = None
media_controller = None

def init_chromecast():
    """Ищет колонку в локальной сети"""
    global cast_device, media_controller
    print("Ищу Google Nest Mini в сети...")
    chromecasts, browser = pychromecast.get_chromecasts()
    try:
        cast_device = next(cc for cc in chromecasts if cc.device.friendly_name == CAST_NAME)
        cast_device.wait()
        media_controller = cast_device.media_controller
        print(f"Успешно подключено к {CAST_NAME}!")
    except StopIteration:
        print(f"Ошибка: Колонка '{CAST_NAME}' не найдена в этой Wi-Fi сети.")
    finally:
        browser.stop_discovery()

# Запускаем поиск колонки в отдельном потоке, чтобы бот не зависал при старте
threading.Thread(target=init_chromecast, daemon=True).start()

def get_audio_url(query):
    """Ищет трек на YouTube и возвращает прямую ссылку на аудиопоток"""
    ydl_opts = {
        'format': 'bestaudio/best',
        'noplaylist': True,
        'default_search': 'ytsearch1', # Берем строго первый (лучший) результат
        'quiet': True
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        try:
            info = ydl.extract_info(f"ytsearch1:{query}", download=False)
            if 'entries' in info and len(info['entries']) > 0:
                video = info['entries'][0]
                return video['url'], video.get('title', 'Unknown Track')
        except Exception as e:
            print(f"Ошибка поиска: {e}")
    return None, None

# --- КОМАНДЫ ТЕЛЕГРАМ ---

@bot.message_handler(commands=['start'])
def send_welcome(message):
    """Главное меню с прикольной кнопкой-интерфейсом"""
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    # Кнопка, которая открывает красивый плеер прямо внутри Telegram
    webapp_button = types.KeyboardButton(
        text="🎵 Открыть Плеер Nest", 
        web_app=types.WebAppInfo(url=WEBAPP_URL)
    )
    markup.add(webapp_button)
    
    bot.send_message(
        message.chat.id,
        "Привет! Я твой персональный Nest-стример. 🚀\n\n"
        "• Отправь мне **название песни** текстом (или через NFC-автоматизацию), и я сразу включу её.\n"
        "• Или нажми на кнопку ниже, чтобы открыть пульт управления!",
        reply_markup=markup,
        parse_mode="Markdown"
    )

@bot.message_handler(content_types=['text'])
def handle_music_request(message):
    """Обработка поисковых запросов (включая те, что прилетели от NFC-диктофона)"""
    query = message.text
    if query.startswith('/') or query == "🎵 Открыть Плеер Nest":
        return

    msg = bot.reply_to(message, f"🔍 Ищу '{query}' на серверах...")
    
    url, title = get_audio_url(query)
    
    if url and media_controller:
        try:
            # Отправляем прямой поток на колонку
            media_controller.play_media(url, 'audio/mp3')
            bot.edit_message_text(f"🎶 Играет на Nest Mini:\n**{title}**", chat_id=msg.chat.id, message_id=msg.message_id, parse_mode="Markdown")
        except Exception as e:
            bot.edit_message_text(f"❌ Ошибка отправки на колонку: {e}", chat_id=msg.chat.id, message_id=msg.message_id)
    else:
        bot.edit_message_text("❌ Трек не найден или колонка недоступна.", chat_id=msg.chat.id, message_id=msg.message_id)

# Хэндлеры для WebApp (пауза, громкость и т.д.)
@bot.message_handler(content_types=['web_app_data'])
def handle_webapp_data(message):
    global media_controller, cast_device
    command = message.web_app_data.data
    
    if not media_controller:
        return

    if command == "pause":
        media_controller.pause()
    elif command == "play":
        media_controller.play()
    elif command == "stop":
        media_controller.stop()
    elif command.startswith("vol_"):
        level = int(command.split("_")[1]) / 100
        cast_device.set_volume(level)

if __name__ == '__main__':
    bot.polling(none_stop=True)
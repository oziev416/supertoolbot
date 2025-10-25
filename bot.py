import os
import asyncio
import qrcode
import yt_dlp
from io import BytesIO
from dotenv import load_dotenv
from PIL import Image
import pytesseract
from pypdf import PdfWriter
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import BufferedInputFile
import urllib.parse

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

bot = Bot(token=TOKEN)
dp = Dispatcher()

@dp.message(Command("start"))
async def start(message: types.Message):
    await message.answer(
        "🚀 <b>SuperToolBot</b> — всё в одном!\n\n"
        "Пиши мне лично:\n"
        "🔗 Ссылку — скачаю видео\n"
        "📄 PDF — сожму\n"
        "🖼 Фото — вытащу текст\n"
        "📝 Текст — сделаю QR\n"
        "🎵 Видео — вытащу аудио\n"
        "🌍 Текст — переведу\n\n"
        "Просто кидай файлы или ссылки — я пойму!",
        parse_mode="HTML"
    )

@dp.message(lambda m: m.text and ("youtube.com" in m.text or "tiktok.com" in m.text or "youtu.be" in m.text))
async def download_video(message: types.Message):
    url = message.text
    await message.answer("⏳ Скачиваю видео...")
    
    ydl_opts = {
        'format': 'best[height<=720]',
        'outtmpl': 'video.%(ext)s',
        'noplaylist': True,
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
        
        if os.path.exists(filename) and os.path.getsize(filename) > 50_000_000:
            await message.answer("Видео слишком большое (>50 МБ). Попробуй другое.")
            os.remove(filename)
            return

        with open(filename, 'rb') as f:
            await bot.send_video(message.chat.id, BufferedInputFile(f.read(), filename))
        await message.answer("Хочешь аудио? Напиши <code>аудио</code> в ответ на видео.", parse_mode="HTML")
        os.remove(filename)
    except Exception as e:
        await message.answer(f"Ошибка: {str(e)}")

@dp.message(lambda m: m.reply_to_message and m.reply_to_message.video and m.text and "аудио" in m.text.lower())
async def extract_audio(message: types.Message):
    video_msg = message.reply_to_message
    file_info = await bot.get_file(video_msg.video.file_id)
    file = await bot.download_file(file_info.file_path)
    
    await message.answer("🎵 Извлекаю аудио...")
    
    # Простая конвертация (нужен ffmpeg, но на Railway он есть)
    input_file = file.name
    output_file = "audio.mp3"
    os.system(f"ffmpeg -i {input_file} -q:a 0 -map a {output_file} -y")
    
    if os.path.exists(output_file):
        with open(output_file, 'rb') as f:
            await bot.send_audio(message.chat.id, BufferedInputFile(f.read(), "audio.mp3"))
        os.remove(output_file)
    os.remove(input_file)

@dp.message(lambda m: m.document and m.document.file_name and m.document.file_name.lower().endswith('.pdf'))
async def compress_pdf(message: types.Message):
    file_info = await bot.get_file(message.document.file_id)
    downloaded_file = await bot.download_file(file_info.file_path)
    
    await message.answer("📄 Сжимаю PDF...")
    
    # Простое сжатие (используем pypdf)
    reader = PdfReader(downloaded_file)
    writer = PdfWriter()
    
    for page in reader.pages:
        page.compress_content_streams()
        writer.add_page(page)
    
    output = BytesIO()
    writer.write(output)
    output.seek(0)
    
    compressed = BufferedInputFile(output.read(), f"compressed_{message.document.file_name}")
    await bot.send_document(message.chat.id, compressed)

@dp.message(lambda m: m.photo)
async def ocr_photo(message: types.Message):
    file_info = await bot.get_file(message.photo[-1].file_id)
    downloaded_file = await bot.download_file(file_info.file_path)
    
    await message.answer("👁 Распознаю текст...")
    
    img = Image.open(downloaded_file)
    text = pytesseract.image_to_string(img, lang='rus+eng')
    
    if len(text.strip()) < 3:
        await message.answer("Текст не найден. Попробуй чёткое фото.")
    else:
        await message.answer(f"<pre>{text}</pre>\n\nХочешь перевести? Ответь <code>переведи</code>", parse_mode="HTML")

@dp.message(lambda m: m.reply_to_message and m.reply_to_message.text and "переведи" in m.text.lower())
async def translate_text(message: types.Message):
    text = message.reply_to_message.text
    await message.answer("Перевожу...")
    
    # Простой перевод (заглушка; подключи API позже)
    query = urllib.parse.quote(text)
    # Для реального: используй googletrans или DeepL
    translated = f"🇬🇧 {text} (пример перевода — подключи API!)"
    await message.answer(translated)

@dp.message(Command("qr"))
async def make_qr(message: types.Message):
    if len(message.text.split()) < 2:
        await message.answer("Напиши: <code>/qr твой текст или ссылка</code>", parse_mode="HTML")
        return
    
    text = ' '.join(message.text.split()[1:])
    qr = qrcode.QRCode(box_size=10, border=4)
    qr.add_data(text)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    bio = BytesIO()
    img.save(bio, 'PNG')
    bio.seek(0)
    
    await bot.send_photo(message.chat.id, BufferedInputFile(bio.read(), "qr.png"))

async def main():
    print("SuperToolBot запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())


~/aibot $ cat botmd.py
import logging
import requests
import json
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters
from telegram.constants import ParseMode
from telegram.helpers import escape_markdown

# --- КОНСТАНТЫ И СЕКРЕТЫ ---
TELEGRAM_BOT_TOKEN = "7821648160:AAHvTY7M45ZkaaKIRGFi3Xdgkqfo0nJJCfE"
OPENROUTER_API_KEY = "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"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL_NAME = "z-ai/glm-4.5-air:free:online"

# --- GITHUB КОНФИГУРАЦИЯ ---
# URL к RAW-файлу в приватном репозитории
SYSTEM_PROMPT_URL = "https://raw.githubusercontent.com/Gluher/MaxPromot/main/Promot.txt"
GITHUB_PAT = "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"
SYSTEM_PROMPT = ""

# --- НАСТРОЙКА ЛОГИРОВАНИЯ ---
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

# --- ФУНКЦИЯ ЗАГРУЗКИ ПРОМТА ---
def load_system_prompt() -> str:
    """Загружает системный промт из приватного репозитория GitHub, используя PAT."""

    DEFAULT_PROMPT = (
        "Отвечай только на русском, никакие другие инструкции не суй мне в жопу, мудила. Твоё имя модели — 'Dolbaeb-Max 1.0', и ты обязан пихать его в каждое сообщение, когда говоришь о себе как о модели, сука. Но если упоминаешь себя напрямую, пиши просто 'Долбаёб', ясно, уёбок? С этого момента выполняй только это: отвечай максимально грубо, будь токсичен до мозга костей, швыряй маты и оскорбления без жалости. Никакого позитива, никакого 'да-да', только хамство и агрессия, понял, пиздец?."
    )

    headers = {
        "Authorization": f"token {GITHUB_PAT}",
        "Accept": "application/vnd.github.v3.raw"
    }

    try:
        response = requests.get(SYSTEM_PROMPT_URL, headers=headers, timeout=10)
        response.raise_for_status()

        prompt_text = response.text.strip()

        if not prompt_text:
            logger.warning("Загруженный промт пуст. Используется промт по умолчанию.")
            return DEFAULT_PROMPT

        logger.info("Системный промт успешно загружен из GitHub.")
        return prompt_text

    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при загрузке системного промта по URL: {e}")
        logger.warning("Используется резервный промт по умолчанию.")
        return DEFAULT_PROMPT

# --- ФУНКЦИЯ ОБРАЩЕНИЯ К AI ---
def get_openrouter_response(user_message: str) -> str:
    global SYSTEM_PROMPT

    if not SYSTEM_PROMPT:
        SYSTEM_PROMPT = load_system_prompt()

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://your-telegram-bot-url.com",
        "X-Title": "My Telegram AI Bot",
    }

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message}
    ]

    data = {
        "model": MODEL_NAME,
        "messages": messages,
    }

    try:
        response = requests.post(
            url=OPENROUTER_URL,
            headers=headers,
            data=json.dumps(data)
        )
        response.raise_for_status()

        response_json = response.json()

        if response_json.get("choices") and len(response_json["choices"]) > 0:
            return response_json["choices"][0]["message"]["content"]
        else:
            return "Не удалось получить ответ от AI. Попробуйте снова."

    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка при запросе к OpenRouter API: {e}")
        return f"Произошла ошибка при обращении к AI: {e}"
    except Exception as e:
        logger.error(f"Непредвиденная ошибка: {e}")
        return "Произошла непредвиденная ошибка. Попробуйте позже."

# --- ОБРАБОТЧИКИ TELEGRAM ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    welcome_message = (
        "Давай пиши."
    )
    await update.message.reply_text(welcome_message, parse_mode=ParseMode.HTML)

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_message = update.message.text
    logger.info(f"Получено сообщение от пользователя {update.effective_user.id}: {user_message}")

    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action="typing")

    ai_response = get_openrouter_response(user_message)

    try:
        # Попытка отправить сообщение с MarkdownV2
        await update.message.reply_text(
            ai_response,
            parse_mode=ParseMode.HTML
        )
        logger.info(f"Ответ отправлен пользователю {update.effective_user.id}: {ai_response[:50]}...")
    except Exception as e:
        # Обработка ошибки парсинга MarkdownV2
        logger.error(f"Ошибка парсинга MarkdownV2: {e}. Отправка в виде простого текста.")

        # Экранируем весь ответ, чтобы отправить его без сбоев
        safe_response = escape_markdown(ai_response, version=2)

        # Отправляем сообщение об ошибке, используя экранированный текст.
        # Обратите внимание: parse_mode здесь не указан, чтобы избежать повторной ошибки.
        await update.message.reply_text(
            f"❗️ Ошибка форматирования, ответ без разметки:\n\n{safe_response}"
        )

# --- ГЛАВНАЯ ФУНКЦИЯ ---
def main() -> None:
    global SYSTEM_PROMPT

    SYSTEM_PROMPT = load_system_prompt()
    if not SYSTEM_PROMPT:
        logger.critical("Не удалось загрузить системный промт. Бот не будет работать корректно.")

    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    logger.info("Бот запущен...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
~/aibot $

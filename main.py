import asyncio
import json
import os
from aiogram import Bot, Dispatcher, types
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.utils.markdown import escape_md
from telethon import TelegramClient

# ====== Конфиги и токены ======
API_ID = 26353217
API_HASH = "761cb9be5cc97f58c7fdf4fcf5d98d4f"
ADMIN_BOT_TOKEN = "7361085192:AAHihxoNR5ib_iMT7458Css_d7g0ksjeieY"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

bot = Bot(token=ADMIN_BOT_TOKEN)
dp = Dispatcher(bot, storage=MemoryStorage())
userbot = TelegramClient("session", API_ID, API_HASH)

class Form(StatesGroup):
    waiting_for_text = State()

# ====== Работа с конфигом ======
def load_config():
    if not os.path.exists(CONFIG_PATH):
        return {
            "ad_texts": [],
            "groups": [],
            "ads_enabled": False,
            "interval_seconds": 7200
        }
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def save_config(data):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

# ====== Рассылка ======
periodic_task = None

async def periodic_ad_sender(interval_seconds):
    while True:
        config = load_config()
        if config.get("ads_enabled"):
            texts = config.get("ad_texts", [])
            groups = config.get("groups", [])
            if texts and groups:
                for group in groups:
                    for text in texts:
                        try:
                            await userbot.send_message(group, text)
                            print(f"✅ Отправлено в {group}")
                        except Exception as e:
                            print(f"❌ Ошибка при отправке в {group}: {e}")
            else:
                print("⚠️ Нет текста или групп для рассылки")
        else:
            print("ℹ️ Рассылка выключена")
        await asyncio.sleep(interval_seconds)

async def cancel_periodic_task():
    global periodic_task
    if periodic_task and not periodic_task.done():
        periodic_task.cancel()
        try:
            await periodic_task
        except asyncio.CancelledError:
            pass
    periodic_task = None

async def restart_periodic_task():
    global periodic_task
    await cancel_periodic_task()
    config = load_config()
    interval = config.get("interval_seconds", 7200)
    loop = asyncio.get_event_loop()
    periodic_task = loop.create_task(periodic_ad_sender(interval))
    print(f"🔄 Запущена задача рассылки с интервалом {interval} секунд")

# ====== Пинг-задача для предотвращения сна ======
async def keep_alive_ping():
    while True:
        try:
            await userbot.send_message("me", "👀 Пинг: я активен.")
            print("📡 Ping отправлен (me)")
        except Exception as e:
            print(f"❌ Ошибка ping: {e}")
        await asyncio.sleep(600)  # каждые 10 минут

# ====== Команды ======
@dp.message_handler(commands=["start", "help"])
async def cmd_start(msg: types.Message):
    await msg.answer("\n".join([
        "📋 Команды:",
        "/settext — добавить сообщение в список рекламы",
        "/texts — список рекламных сообщений",
        "/cleartexts — удалить все сообщения",
        "/addgroup — добавить группу",
        "/removegroup — удалить группу",
        "/groups — список групп",
        "/startads — включить рассылку",
        "/stopads — остановить рассылку",
        "/status — статус",
        "/sendtest — тестовое сообщение",
        "/setinterval — установить интервал в минутах"
    ]))

@dp.message_handler(commands=["settext"])
async def cmd_settext(msg: types.Message):
    await msg.answer("✍️ Отправь рекламное сообщение (оно будет добавлено в список):")
    await Form.waiting_for_text.set()

@dp.message_handler(state=Form.waiting_for_text)
async def set_text(msg: types.Message, state: FSMContext):
    config = load_config()
    config.setdefault("ad_texts", []).append(msg.text)
    save_config(config)
    await msg.answer("✅ Сообщение добавлено. Отправь еще или /done чтобы выйти.")
    await state.finish()

@dp.message_handler(commands=["texts"])
async def cmd_texts(msg: types.Message):
    texts = load_config().get("ad_texts", [])
    if not texts:
        await msg.answer("⚠️ Список сообщений пуст.")
    else:
        out = "\n\n".join(f"{i+1}. {escape_md(t)}" for i, t in enumerate(texts))
        await msg.answer(f"*Рекламные сообщения:*\n\n{out}", parse_mode="MarkdownV2")

@dp.message_handler(commands=["cleartexts"])
async def cmd_cleartexts(msg: types.Message):
    config = load_config()
    config["ad_texts"] = []
    save_config(config)
    await msg.answer("🗑 Все рекламные сообщения удалены.")

@dp.message_handler(commands=["addgroup"])
async def cmd_addgroup(msg: types.Message):
    args = msg.get_args()
    if not args:
        await msg.answer("❗ Формат: /addgroup @username или ID")
        return
    config = load_config()
    if args not in config.get("groups", []):
        config.setdefault("groups", []).append(args)
        save_config(config)
        await msg.answer(f"✅ Группа {args} добавлена.")
    else:
        await msg.answer("⚠️ Группа уже есть в списке.")

@dp.message_handler(commands=["removegroup"])
async def cmd_removegroup(msg: types.Message):
    args = msg.get_args()
    config = load_config()
    if args in config.get("groups", []):
        config["groups"].remove(args)
        save_config(config)
        await msg.answer("✅ Группа удалена.")
    else:
        await msg.answer("❌ Группа не найдена.")

@dp.message_handler(commands=["groups"])
async def cmd_groups(msg: types.Message):
    groups = load_config().get("groups", [])
    if groups:
        await msg.answer("📂 Группы:\n" + "\n".join(groups))
    else:
        await msg.answer("— Список групп пуст —")

@dp.message_handler(commands=["startads"])
async def cmd_startads(msg: types.Message):
    config = load_config()
    config["ads_enabled"] = True
    save_config(config)
    await msg.answer("✅ Рассылка включена.")
    await restart_periodic_task()

@dp.message_handler(commands=["stopads"])
async def cmd_stopads(msg: types.Message):
    config = load_config()
    config["ads_enabled"] = False
    save_config(config)
    await msg.answer("⛔️ Рассылка выключена.")
    await cancel_periodic_task()

@dp.message_handler(commands=["status"])
async def cmd_status(msg: types.Message):
    config = load_config()
    status = "✅ ВКЛЮЧЕНА" if config.get("ads_enabled") else "⛔️ ВЫКЛЮЧЕНА"
    groups = ", ".join(config.get("groups", [])) or "—"
    texts = config.get("ad_texts", [])
    interval = config.get("interval_seconds", 7200) // 60

    texts_md = "\n\n".join(f"{i+1}. {escape_md(t)}" for i, t in enumerate(texts)) or "—"

    await msg.answer(
        f"*Статус:* {escape_md(status)}\n"
        f"*Интервал:* {interval} мин\n"
        f"*Группы:* {escape_md(groups)}\n"
        f"*Сообщения:*\n{texts_md}",
        parse_mode="MarkdownV2"
    )

@dp.message_handler(commands=["sendtest"])
async def cmd_sendtest(msg: types.Message):
    config = load_config()
    groups = config.get("groups", [])
    texts = config.get("ad_texts", [])
    if not groups or not texts:
        await msg.answer("❗ Нет групп или сообщений.")
        return
    try:
        await userbot.send_message(groups[0], texts[0])
        await msg.answer(f"✅ Сообщение отправлено в {groups[0]}")
    except Exception as e:
        await msg.answer(f"❌ Ошибка: {e}")

@dp.message_handler(commands=["setinterval"])
async def cmd_setinterval(msg: types.Message):
    args = msg.get_args()
    if not args.isdigit():
        await msg.answer("❗ Укажи интервал в минутах, например: /setinterval 30")
        return
    minutes = int(args)
    if minutes < 1:
        await msg.answer("❗ Интервал не может быть меньше 1 минуты.")
        return
    config = load_config()
    config["interval_seconds"] = minutes * 60
    save_config(config)
    await msg.answer(f"✅ Интервал установлен: {minutes} минут.")
    await restart_periodic_task()

# ====== Запуск ======
async def on_startup_handler(dp):
    print("⏳ Авторизация userbot...")
    await userbot.start()
    print("✅ Userbot авторизован.")
    await restart_periodic_task()

    # 🔁 Запускаем keep-alive ping
    loop = asyncio.get_event_loop()
    loop.create_task(keep_alive_ping())

if __name__ == "__main__":
    from aiogram import executor
    executor.start_polling(dp, on_startup=on_startup_handler)

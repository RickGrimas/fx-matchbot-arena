import asyncio
import logging
from aiogram.exceptions import TelegramNetworkError, TelegramConflictError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


async def main():
    from app.bot.bot import bot, dp
    if not bot:
        logger.error("Telegram Bot ishga tushirilmadi: BOT_TOKEN o'rnatilmagan yoki noto'g'ri. Polling to'xtatildi.")
        return

    while True:
        try:
            logger.info("Starting Telegram Bot Polling...")
            await bot.delete_webhook(drop_pending_updates=True)
            await dp.start_polling(bot, handle_signals=False)
            break
        except TelegramConflictError:
            logger.warning("Another bot instance is running or terminating. Retrying in 5s...")
            await asyncio.sleep(5)
        except TelegramNetworkError as e:
            logger.warning(f"Telegram network connection error: {e}. Retrying in 5s...")
            await asyncio.sleep(5)
        except (KeyboardInterrupt, SystemExit):
            logger.info("Telegram Bot stopped by user.")
            break
        except Exception as e:
            logger.error(f"Bot polling exception: {e}. Retrying in 5s...")
            await asyncio.sleep(5)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Telegram Bot stopped.")

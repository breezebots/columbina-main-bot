import asyncio
import os
import traceback

import discord
import discord.http

from columbina.engine.Bot import AutoShardedBot
from columbina.console.logging import logger
from columbina.config.config import BotConfigClass

BotConfig = BotConfigClass()
bot = AutoShardedBot()


def _has_value(value: str | None) -> bool:
    return bool(value and value.strip())


async def main():
    try:
        from columbina.workflows.bootstrap import prepare_runtime
        from columbina.style.sync_emojis import run_sync

        mongo_uri = os.getenv("MONGO_URI", "")
        runtime_ready = False

        if _has_value(mongo_uri):
            try:
                await prepare_runtime()
                runtime_ready = True
            except Exception:
                logger.error(
                    "Failed to prepare runtime (MongoDB unreachable).\n"
                    f"{traceback.format_exc()}"
                )
        else:
            logger.info(
                "MONGO_URI is not configured. Skipping database preparation. "
                "Set MONGO_URI in your environment to enable persistence."
            )

        logger.separator()

        if BotConfig.SYNC_EMOJIS and runtime_ready:
            run_sync()
            import importlib
            from columbina.style import emoji as _emoji_module
            importlib.reload(_emoji_module)
            bot.emoji = _emoji_module
        else:
            logger.info("EmojiSync is currently disabled via config.")

        logger.separator()

        if runtime_ready:
            try:
                await bot.load_extension("columbina.src")
            except Exception:
                logger.error(
                    "Failed to load bot extensions.\n"
                    f"{traceback.format_exc()}"
                )

        async def start_bot():
            try:
                await bot.start(BotConfig.TOKEN, reconnect=True)
            except KeyboardInterrupt:
                logger.error("Bot has been stopped")
            except discord.RateLimited as error:
                logger.error(f"Bot is rate limited. Retrying in {error.retry_after} seconds")
            except discord.LoginFailure as error:
                logger.error(f"Login failed. {error}")
            except discord.HTTPException as error:
                retry_after = error.response.headers.get("Retry-After", "N/A")
                logger.error(f"Bot is rate limited. Retrying in {retry_after} seconds")
                if retry_after == "N/A":
                    return
                await asyncio.sleep(int(retry_after))

        if _has_value(BotConfig.TOKEN) and runtime_ready:
            await start_bot()
        else:
            if not _has_value(BotConfig.TOKEN):
                logger.info(
                    "Discord TOKEN is not configured. "
                    "Set TOKEN in your environment to start the bot."
                )
            elif not runtime_ready:
                logger.info(
                    "Skipping bot login because the database runtime is not ready."
                )

    except Exception:
        logger.error(f"Error in file {__file__}: {traceback.format_exc()}")


if __name__ == "__main__":
    asyncio.run(main())

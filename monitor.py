import asyncio
import re
import logging
from telethon import TelegramClient, events
from telethon.errors import PhonePasswordFloodError, SessionPasswordNeededError
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import config
import database as db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Clientni main ichida ishga tushirish tavsiya etiladi, lekin globalda ham qolishi mumkin
client = (
    TelegramClient(
        str(config.DB_PATH).replace(".db", "") + "_session",
        config.API_ID,
        config.API_HASH,
    )
    if config.API_ID
    else None
)
bot = Bot(token=config.BOT_TOKEN)


@client.on(events.NewMessage(chats=config.HUMO_BOT_USERNAME))
async def handle_new_payment(event):
    msg = (
        event.message.message
    )  # Kengaytirilgan regex: probellar va har xil formatlar uchun
    match = re.search(r"([\d\s,.]+)\s*so['`‘]m", msg)

    if match:
        amount_str = re.sub(r"[^\d.]", "", match.group(1).replace(",", "."))
        amount_tiyin = int(float(amount_str) * 100)
        amount = amount_tiyin / 100

        order = await db.mark_as_paid_and_get_order(amount_tiyin)
        if order:
            (
                order_id,
                user_id,
                target_user,
                service_type,
                amount_val,
                status,
                created_at,
            ) = order
            print(
                f"💰 To'lov aniqlandi va tasdiqlandi: {amount_tiyin} tiyin ({amount} so'm) -> order {order_id}"
            )
            msg = await bot.send_message(
                user_id,
                f"✅ To'lov qabul qilindi!\nBuyurtma ID: {order_id}\nXizmat: {service_type}\nSumma: {amount:,} so'm\n\nAdmin buyurtmangizni tasdiqlaydi.",
            )
            await db.update_order_feedback_id(order_id, msg.message_id)

            adm_kb = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text="✅ Bajarildi",
                            callback_data=f"admin_done_{order_id}",
                        )
                    ]
                ]
            )
            await bot.send_message(
                config.ADMIN_IDS[0],
                f"💳 To'lov tasdiqlandi!\nID: {order_id}\nUser: @{target_user}\nXizmat: {service_type}\nSumma: {amount:,} so'm",
                reply_markup=adm_kb,
            )
        else:
            print(f"❓ Noma'lum to'lov keldi: {amount_tiyin} tiyin ({amount} so'm)")


def request_code():
    return input("Please enter the Humo Telegram login code you received: ")


def request_2fa():
    if config.HUMO_PASSWORD:
        return config.HUMO_PASSWORD
    return input("Please enter your Humo Telegram two-step password: ")


async def main():
    print("Monitor ishga tushmoqda...")

    if not client:
        print("❌ Xatolik: API_ID yoki API_HASH .env faylda ko'rsatilmagan!")
        return

    phone = config.HUMO_PHONE
    if not phone:
        print("❌ Xatolik: HUMO_PHONE .env faylda ko'rsatilmagan!")
        return

    # Telefon raqami + bilan boshlanishi shart
    if not phone.startswith("+"):
        phone = "+" + phone

    try:
        # Agar parol .env da bo'lsa ishlatadi, bo'lmasa o'zi konsolda so'raydi
        # code_callback orqali kodni kiritasiz
        await client.start(
            phone=phone,
            password=lambda: (
                config.HUMO_PASSWORD
                if config.HUMO_PASSWORD
                else input("2FA parolini kiriting: ")
            ),
            code_callback=request_code,
        )
        print("✅ Monitor muvaffaqiyatli ishga tushdi va akkauntga ulandi!")
        await client.run_until_disconnected()
    except PhonePasswordFloodError:
        print("❌ Xatolik: Telegram sizni vaqtincha blokladi (Flood). Biroz kuting.")
    except Exception as exc:
        print(f"❌ Monitor login xatosi ({type(exc).__name__}): {exc}")


if __name__ == "__main__":
    asyncio.run(main())

from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes, MessageHandler, filters

from . import config
from .agent import AYUDA, Agente

agente = Agente()


async def inicio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(AYUDA)


async def carrito(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(agente.ver_carrito(str(update.effective_chat.id)))


async def perfil(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(agente.ver_perfil(str(update.effective_chat.id)))


async def quitar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    codigo = context.args[0] if context.args else ""
    await update.message.reply_text(agente.quitar_item(str(update.effective_chat.id), codigo))


async def cantidad(update: Update, context: ContextTypes.DEFAULT_TYPE):
    codigo = context.args[0] if context.args else ""
    valor = context.args[1] if len(context.args) > 1 else "1"
    await update.message.reply_text(
        agente.cambiar_cantidad(str(update.effective_chat.id), codigo, valor)
    )


async def mensaje(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texto = update.message.text or ""
    chat_id = str(update.effective_chat.id)
    msg_id = str(update.message.message_id)
    respuesta = agente.responder(chat_id, texto, msg_id)
    await update.message.reply_text(respuesta)


def main():
    if not config.TELEGRAM_TOKEN:
        raise SystemExit(
            "Falta TELEGRAM_TOKEN. Cópialo en proyecto/.env o expórtalo en la sesión."
        )
    app = ApplicationBuilder().token(config.TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", inicio))
    app.add_handler(CommandHandler("ayuda", inicio))
    app.add_handler(CommandHandler("carrito", carrito))
    app.add_handler(CommandHandler("perfil", perfil))
    app.add_handler(CommandHandler("quitar", quitar))
    app.add_handler(CommandHandler("cantidad", cantidad))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, mensaje))
    print("Bot EFY escuchando...")
    app.run_polling()


if __name__ == "__main__":
    main()

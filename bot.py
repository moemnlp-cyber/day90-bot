import os
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("أهلا بيك في بوت Day90 🔥\nاكتب /day1 عشان تبدأ")

async def day1(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("يوم 1: مفيش تسويف النهاردة. اعمل حاجة واحدة 10 دقايق بس.")

def main():
    token = os.environ.get("BOT_TOKEN")
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("day1", day1))
    app.run_polling()

if __name__ == "__main__":
    main()

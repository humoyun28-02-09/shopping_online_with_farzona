from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, ConversationHandler
import logging
import asyncio
import random
import time
import uuid
from datetime import datetime

# Logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# Global orders dict
orders = {}  # {user_id: [{'order_id': str, 'data': dict, 'timestamp': float, 'status': 'active/cancelled'}]}

# FSM states
NAME, PHONE, OTP_VERIFY, LOCATION, PRODUCT = range(5)

# Bot token and admin
BOT_TOKEN = '8470960203:AAEOU0T5Qy4vMMXzvGU5JF6PiXI_2TeHUzo'
ADMIN_ID = 5770213376  # Замените на ваш ID

# Rus tilidagi matnlar
TEXTS = {
    'ru': {
        'start': 'Привет! 😊 Я бот для заказов.\nВыберите из меню: 📋',
        'order': 'Сделать заказ 🛒',
        'info': 'Дополнительная информация ℹ️',
        'my_orders': 'Мои Заказы 📦',
        'orders_list': 'Ваши заказы: 📋\n',
        'no_orders': 'Нет заказов. 😔\nСделайте новый! 🛒',
        'cancel_order': 'Отменить ❌',
        'order_cancelled': 'Заказ отменен! ✅\nСпасибо, до новых встреч! 👋',
        'cannot_cancel': 'Этот заказ нельзя отменить (прошло 2 часа). ⏰',
        'name_prompt': 'Введите имя и фамилию: 👤',
        'phone_prompt': 'Введите номер телефона 📱\n(Например, +998901234567)',
        'phone_invalid': 'Неверный номер! 😕\nВведите заново (+998 в начале):',
        'otp_prompt': 'Ваш OTP код: {code} 🔑\nСохраните его! Введите в течение 5 минут (3 попытки). ⏳',
        'otp_enter': 'Введите код: 🔑',
        'otp_invalid': 'Неверный код! 😞\nОсталось попыток: {remaining}. Повторите:',
        'otp_limit': '3 попытки исчерпаны! 😔\nЗаказ отменен. /start для повторного начала. 🔄',
        'otp_success': 'Код верный! ✅\nТеперь введите локацию текстом. 📍',
        'location_prompt': 'Введите вашу локацию текстом 📍',
        'product_prompt': 'Опишите нужный товар: 🛍\n(С деталями)',
        'confirmation': 'Заказ принят! 🎉\nСкоро свяжемся с вами. 📞\nСпасибо! 😊'
    }
}

# Start
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texts = TEXTS['ru']
    keyboard = [
        [KeyboardButton(texts['order'])],
        [KeyboardButton(texts['info']), KeyboardButton(texts['my_orders'])]
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    await update.message.reply_text(texts['start'], reply_markup=reply_markup)

# Order start
async def order_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texts = TEXTS['ru']
    if update.message.text != texts['order']:
        return ConversationHandler.END
    await update.message.reply_text(texts['name_prompt'], reply_markup=ReplyKeyboardRemove())
    return NAME

# Get name
async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data['name'] = update.message.text
    texts = TEXTS['ru']
    await update.message.reply_text(texts['phone_prompt'])
    return PHONE

# Get phone + OTP
async def get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = update.message.text
    texts = TEXTS['ru']
    if not phone.startswith('+998') or len(phone) < 12:
        await update.message.reply_text(texts['phone_invalid'])
        return PHONE
    context.user_data['phone'] = phone
    context.user_data['otp_attempts'] = 0
    return await send_otp(update, context)

# Send OTP
async def send_otp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texts = TEXTS['ru']
    otp_code = str(random.randint(100000, 999999))
    context.user_data['otp_code'] = otp_code
    context.user_data['otp_timestamp'] = time.time()
    await update.message.reply_text(texts['otp_prompt'].format(code=otp_code))
    await update.message.reply_text(texts['otp_enter'])
    return OTP_VERIFY


# Check OTP
async def get_otp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texts = TEXTS['ru']
    entered_otp = update.message.text
    attempts = context.user_data.get('otp_attempts', 0) + 1
    context.user_data['otp_attempts'] = attempts

    if attempts > 3:
        await update.message.reply_text(texts['otp_limit'])
        context.user_data.clear()
        await start(update, context)
        return ConversationHandler.END

    if entered_otp == context.user_data.get('otp_code'):
        await update.message.reply_text(texts['otp_success'])
        await update.message.reply_text(texts['location_prompt'])
        return LOCATION
    else:
        remaining = 3 - attempts
        await update.message.reply_text(texts['otp_invalid'].format(remaining=remaining))
        return OTP_VERIFY

# Get location
async def get_location_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texts = TEXTS['ru']
    if update.message.location:
        await update.message.reply_text("Пожалуйста, введите локацию только текстом ✍️")
        return LOCATION
    context.user_data['location'] = update.message.text
    await update.message.reply_text("Локация принята ✅")
    await update.message.reply_text(texts['product_prompt'])
    return PRODUCT

# Get product
async def get_product(update: Update, context: ContextTypes.DEFAULT_TYPE):
    texts = TEXTS['ru']
    context.user_data['product'] = update.message.text

    if 'location' not in context.user_data or not context.user_data['location'].strip():
        await update.message.reply_text("Пожалуйста, введите локацию 📍")
        return LOCATION
    
    user = update.effective_user
    profile_info = (
    f"User ID: {user.id}\n"
    f"Username: @{user.username}\n"
    f"First Name: {user.first_name}"
)

    user_id = update.effective_user.id
    order_id = str(uuid.uuid4())[:8]
    order_data = {
    'name': context.user_data.get('name'),
    'phone': context.user_data.get('phone'),
    'location': context.user_data.get('location'),
    'product': context.user_data.get('product'),
    'profile': profile_info
}


    new_order = {
        'order_id': order_id,
        'data': order_data,
        'timestamp': time.time(),
        'status': 'active'
    }

    orders.setdefault(user_id, []).append(new_order)

    order_text = (
    f"📦 Новый заказ (ID: {order_id})\n\n"
    f"👤 Имя: {order_data['name']}\n"
    f"📞 Телефон: {order_data['phone']}\n"
    f"📍 Локация: {order_data['location']}\n"
    f"🛒 Товар: {order_data['product']}\n\n"
    f"👤 Профиль:\n{order_data.get('profile', 'Не указан')}\n\n"
    f"⏰ Время: {datetime.fromtimestamp(new_order['timestamp']).strftime('%Y-%m-%d %H:%M:%S')}"
)


    await context.bot.send_message(ADMIN_ID, order_text)
    await update.message.reply_text(texts['confirmation'], reply_markup=ReplyKeyboardRemove())
    context.user_data.clear()
    await start(update, context)
    return ConversationHandler.END

# Show orders
async def show_orders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    texts = TEXTS['ru']
    if user_id not in orders or not orders[user_id]:
        await update.message.reply_text(texts['no_orders'])
        return

    orders_list = texts['orders_list']
    for order in orders[user_id][-5:]:
        status = "Активный" if order['status'] == 'active' else "Отменен"
        can_cancel = (time.time() - order['timestamp']) < 7200
        orders_list += (
            f"ID: {order['order_id']}\nТовар: {order['data']['product']}\nСтатус: {status}\nВремя: {datetime.fromtimestamp(order['timestamp'])}\n"
        )
        if can_cancel and order['status'] == 'active':
            orders_list += f"{texts['cancel_order']}: /cancel_{order['order_id']}\n\n"
        else:
            orders_list += f"{texts['cannot_cancel']}\n\n"
    await update.message.reply_text(orders_list)


# Cancel order
async def cancel_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text.startswith('/cancel_'):
        return
    order_id = update.message.text.split('_')[1]
    user_id = update.effective_user.id
    texts = TEXTS['ru']
    for order in orders.get(user_id, []):
        if order['order_id'] == order_id:
            if order['status'] == 'active' and (time.time() - order['timestamp']) < 7200:
                order['status'] = 'cancelled'
                await update.message.reply_text(f"Ваш заказ отменен ✅\nID: {order_id}")
                await context.bot.send_message(ADMIN_ID, f"Заказ отменен (ID: {order_id})\nUser: {user_id}\nТовар: {order['data']['product']}")
                return
            else:
                await update.message.reply_text(texts['cannot_cancel'])
                return
    await update.message.reply_text("Заказ не найден или уже нельзя отменить.")

# Handle menu
async def handle_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    texts = TEXTS['ru']
    if text == texts['order']:
        await order_start(update, context)
    elif text == texts['info']:
        await update.message.reply_text("""🛒 Добро пожаловать в наш онлайн-шоппинг!
            Мы работаем в Ташкенте и Анжане.
            У нас вы найдёте самые качественные товары с быстрой доставкой прямо к вам!
            📦 Особенности:
            Доставка по городу за 3 дня заказа
            Проверенные товары
            Удобная оплата: 
             Clcik, Payme, PayPal                           
            📲 Связаться с администрацией:
            +998932130550, +998335499340 или @Humoyunm1rzo чтобы узнать админов и задать вопрос.
            ✨ Присоединяйтесь к нам и делайте покупки легко и быстро!
            Наш канал: https://t.me/farzonashuniversalgroup
                                        """)
    elif text == texts['my_orders']:
        await show_orders(update, context)
    else:
        await update.message.reply_text("Выберите вариант из меню.")

# Main
def main():
    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    cancel_handler = MessageHandler(filters.Regex(r'^/cancel_\w+$'), cancel_order)
    application.add_handler(cancel_handler)

    conv_handler = ConversationHandler(
        entry_points=[MessageHandler(filters.Regex(f"^{TEXTS['ru']['order']}$"), order_start)],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
            PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_phone)],
            OTP_VERIFY: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_otp)],
            LOCATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_location_text)],
            PRODUCT: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_product)]
        },
        fallbacks=[CommandHandler("cancel", cancel_order)]
    )

    application.add_handler(conv_handler)
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu))

    while True:
        try:
            application.run_polling()
            break
        except Exception as e:
            logger.error(f"Bot error: {e}")
            asyncio.sleep(5)

if __name__ == '__main__':
    main()

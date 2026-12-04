import json
import os
import re
import threading

import requests
import telebot
from flask import Flask
from telebot import types

# Keep this lightweight endpoint for uptime monitoring.
app = Flask(__name__)

@app.route("/")
def home():
    return "StarGrow Bot is Alive and Running!"

def run_flask():
    port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port)

# Load all credentials from the bot host environment.
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
ADMIN_CHAT_ID = int(os.environ.get("ADMIN_CHAT_ID", "0"))
STARGROW_API_BASE = os.environ.get("STARGROW_API_BASE", "https://stargrowmm.com").rstrip("/")
STARGROW_BOT_API_SECRET = os.environ.get("STARGROW_BOT_API_SECRET", "").strip()

if not BOT_TOKEN or not ADMIN_CHAT_ID or not STARGROW_BOT_API_SECRET:
    raise RuntimeError("BOT_TOKEN, ADMIN_CHAT_ID, and STARGROW_BOT_API_SECRET must be configured")

bot = telebot.TeleBot(BOT_TOKEN)

# Persist user lists and website username mappings on the bot host.
USERS_FILE = "bot_users.json"
MAPPINGS_FILE = "user_mappings.json"

def load_data(file_path, default_value):
    if os.path.exists(file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as file:
                return json.load(file)
        except (OSError, json.JSONDecodeError):
            return default_value
    return default_value

def save_data(file_path, data):
    with open(file_path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)

bot_users = {str(user_id) for user_id in load_data(USERS_FILE, [])}
user_mappings = load_data(MAPPINGS_FILE, {})
user_states = {}

def track_user(chat_id):
    chat_id = str(chat_id)
    if chat_id not in bot_users:
        bot_users.add(chat_id)
        save_data(USERS_FILE, sorted(bot_users))
        try:
            stargrow_api("register-bot-user", chat_id=chat_id)
        except Exception:
            # Keep local tracking available if the website API is temporarily unreachable.
            pass

def get_broadcast_users():
    users = {str(user_id) for user_id in bot_users}
    try:
        remote_users = stargrow_api("list-bot-users")
        users.update(
            str(user_id)
            for user_id in remote_users.get("chat_ids", [])
            if str(user_id).lstrip("-").isdigit()
        )
    except Exception:
        pass
    return sorted(users)

def sync_local_users():
    local_users = sorted(bot_users)
    for offset in range(0, len(local_users), 500):
        try:
            stargrow_api("register-bot-users", chat_ids=local_users[offset:offset + 500])
        except Exception:
            # Continue startup; the local audience remains available as a fallback.
            return

def stargrow_api(action, **payload):
    response = requests.post(
        f"{STARGROW_API_BASE}/api/admin-tools",
        headers={"X-StarGrow-Bot-Secret": STARGROW_BOT_API_SECRET},
        json={"action": action, **payload},
        timeout=15,
    )
    try:
        data = response.json()
    except ValueError:
        data = {}
    if not response.ok:
        raise RuntimeError(data.get("error") or "StarGrow service is unavailable")
    if data.get("success") is not True:
        raise RuntimeError("StarGrow service did not confirm the request")
    return data

def valid_username(value):
    username = str(value or "").strip().lstrip("@")
    return username if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}", username) else None

def welcome_text(username):
    return (
        f"👋 မင်္ဂလာပါ @{username}\n\n"
        "💰 လက်ကျန်ငွေကို Website မှာ စစ်ဆေးနိုင်ပါတယ်။\n\n"
        "အောက်ပါခလုတ်ကိုနှိပ်၍ ငွေဖြည့်သွင်းနိုင်ပါသည် 👇"
    )

def get_main_menu():
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("💳 ငွေဖြည့်မည်", callback_data="menu_deposit"))
    markup.add(types.InlineKeyboardButton("⚙️ Username ပြောင်းမည်", callback_data="menu_change_user"))
    return markup

@bot.message_handler(commands=["start"])
def send_welcome(message):
    chat_id = str(message.chat.id)
    track_user(message.chat.id)
    current_user = user_mappings.get(chat_id)
    if not current_user:
        user_states[message.chat.id] = {"step": "WAITING_INITIAL_USERNAME"}
        bot.send_message(
            message.chat.id,
            "👋 မင်္ဂလာပါခင်ဗျာ!\n\nStarGrow Website မှာ ဖွင့်ထားတဲ့ Username ကို ရိုက်ထည့်ပေးပါခင်ဗျာ:",
            parse_mode="Markdown",
        )
        return
    bot.send_message(message.chat.id, welcome_text(current_user), reply_markup=get_main_menu())

@bot.message_handler(func=lambda message: user_states.get(message.chat.id, {}).get("step") == "WAITING_INITIAL_USERNAME")
def process_initial_username(message):
    username = valid_username(message.text)
    if not username:
        bot.send_message(message.chat.id, "Username ကို မှန်ကန်စွာ ပြန်ရိုက်ပေးပါခင်ဗျာ။")
        return
    user_mappings[str(message.chat.id)] = username
    save_data(MAPPINGS_FILE, user_mappings)
    user_states.pop(message.chat.id, None)
    bot.send_message(message.chat.id, f"✅ @{username} အကောင့်အား ချိတ်ဆက်ပြီးပါပြီ!")
    bot.send_message(message.chat.id, welcome_text(username), reply_markup=get_main_menu())

@bot.callback_query_handler(func=lambda call: call.data == "menu_change_user")
def handle_inline_change_username(call):
    bot.answer_callback_query(call.id)
    user_states[call.message.chat.id] = {"step": "CHANGING_USERNAME"}
    bot.send_message(
        call.message.chat.id,
        "⚙️ Username အသစ်ကို ရိုက်ပို့ပေးပါ။ မပြောင်းလိုပါက /cancel ဟု ရိုက်ပါ။",
    )

@bot.message_handler(func=lambda message: user_states.get(message.chat.id, {}).get("step") == "CHANGING_USERNAME")
def process_new_username(message):
    if not message.text or message.text.startswith("/"):
        return
    username = valid_username(message.text)
    if not username:
        bot.send_message(message.chat.id, "Username ကို မှန်ကန်စွာ ပြန်ရိုက်ပေးပါခင်ဗျာ။")
        return
    user_mappings[str(message.chat.id)] = username
    save_data(MAPPINGS_FILE, user_mappings)
    user_states.pop(message.chat.id, None)
    bot.send_message(message.chat.id, f"✅ @{username} အကောင့်အား ချိတ်ဆက်ပြီးပါပြီ!")
    bot.send_message(message.chat.id, welcome_text(username), reply_markup=get_main_menu())

@bot.callback_query_handler(func=lambda call: call.data == "menu_deposit")
def handle_inline_deposit(call):
    bot.answer_callback_query(call.id)
    show_payment_methods(call.message.chat.id)

def show_payment_methods(chat_id):
    username = user_mappings.get(str(chat_id), "user")
    markup = types.InlineKeyboardMarkup()
    markup.row(
        types.InlineKeyboardButton("🌊 WavePay", callback_data="pay_wave"),
        types.InlineKeyboardButton("💛 KPay", callback_data="pay_kpay"),
    )
    bot.send_message(
        chat_id,
        f"💳 ငွေပေးချေမှု နည်းလမ်း ရွေးချယ်ပါ\n\n👤 လက်ရှိ User: @{username}\n\nအောက်ပါ Payment ခလုတ်ကို နှိပ်ပါခင်ဗျာ။",
        reply_markup=markup,
    )

def begin_amount_step(call, payment_method):
    bot.answer_callback_query(call.id)
    user_states[call.message.chat.id] = {"step": "WAITING_AMOUNT", "payment_method": payment_method}
    bot.send_message(
        call.message.chat.id,
        "💰 ငွေဖြည့်မည့် ပမာဏကို ဂဏန်းသီးသန့် ရိုက်ထည့်ပေးပါ။\n\n"
        "⚠️ အနည်းဆုံး 1,000 ကျပ်\n(ဥပမာ - 1000, 2500, 5000)",
    )

@bot.callback_query_handler(func=lambda call: call.data == "pay_wave")
def ask_wave_amount(call):
    begin_amount_step(call, "wave")

@bot.callback_query_handler(func=lambda call: call.data == "pay_kpay")
def ask_kpay_amount(call):
    begin_amount_step(call, "kpay")

@bot.message_handler(func=lambda message: user_states.get(message.chat.id, {}).get("step") == "WAITING_AMOUNT")
def process_amount_input(message):
    raw_amount = str(message.text or "").strip().replace(",", "")
    if not raw_amount.isdigit():
        bot.send_message(message.chat.id, "ပမာဏကို ဂဏန်းသီးသန့် (ဥပမာ - 1000, 5000) ရိုက်ထည့်ပေးပါ။")
        return
    amount = int(raw_amount)
    if amount < 1000 or amount > 100000000:
        bot.send_message(message.chat.id, "ငွေဖြည့်ပမာဏသည် 1,000 မှ 100,000,000 ကျပ်အတွင်း ဖြစ်ရပါမည်။")
        return
    payment_method = user_states.get(message.chat.id, {}).get("payment_method", "wave")
    if payment_method == "kpay":
        user_states[message.chat.id] = {
            "step": "WAITING_SENDER_PHONE",
            "amount": amount,
            "payment_method": "kpay",
        }
        bot.send_message(message.chat.id, "KPay Sender ဖုန်းနံပါတ်ကို ရိုက်ထည့်ပေးပါ။ (ဥပမာ - 09xxxxxxxxx)")
        return
    send_slip_instructions(message.chat.id, amount, payment_method)

def send_slip_instructions(chat_id, amount, payment_method, sender_phone=None):
    user_states[chat_id] = {
        "step": "WAITING_SLIP",
        "amount": amount,
        "payment_method": payment_method,
        "sender_phone": sender_phone,
    }
    formatted_amount = f"{amount:,}"
    if payment_method == "kpay":
        payment_details = (
            "💛 KPay နံပါတ်: 09894828386\n"
            "👤 အမည်: Thar Htoo Aung\n"
            f"📱 သင့် Sender ဖုန်း: {sender_phone}\n\n"
            "ငွေလွှဲပြီးပါက KPay ပြေစာ Screenshot ကို ဒီနေရာသို့ ပို့ပေးပါခင်ဗျာ။"
        )
    else:
        payment_details = (
            "🌊 WavePay နံပါတ်: 09940391862\n"
            "👤 အမည်: Ohn Mar Lwin\n\n"
            "ငွေလွှဲပြီးပါက Wave ပြေစာ Screenshot ကို ဒီနေရာသို့ ပို့ပေးပါခင်ဗျာ။"
        )
    bot.send_message(
        chat_id,
        f"✅ ငွေလွှဲရန် အချက်အလက်များ\n\n💵 လွှဲရမည့် ပမာဏ: {formatted_amount} MMK\n\n"
        f"{payment_details}",
    )

@bot.message_handler(func=lambda message: user_states.get(message.chat.id, {}).get("step") == "WAITING_SENDER_PHONE")
def process_sender_phone(message):
    phone = re.sub(r"[\s-]", "", str(message.text or ""))
    if not re.fullmatch(r"(?:\+?95|0)9\d{7,9}", phone):
        bot.send_message(message.chat.id, "KPay Sender ဖုန်းနံပါတ်ကို မှန်ကန်စွာ ရိုက်ထည့်ပါ။ (ဥပမာ - 09xxxxxxxxx)")
        return
    state = user_states.get(message.chat.id, {})
    send_slip_instructions(message.chat.id, state.get("amount"), "kpay", phone)

@bot.message_handler(content_types=["photo"], func=lambda message: user_states.get(message.chat.id, {}).get("step") == "WAITING_SLIP")
def handle_slip_upload(message):
    chat_id = message.chat.id
    username = user_mappings.get(str(chat_id))
    state = user_states.get(chat_id, {})
    amount = state.get("amount")
    payment_method = state.get("payment_method", "wave")
    sender_phone = state.get("sender_phone")
    photo_id = message.photo[-1].file_id if message.photo else ""
    if not username or not amount or not photo_id:
        bot.send_message(chat_id, "ငွေလွှဲပြေစာအချက်အလက် မပြည့်စုံပါ။ /start မှ ပြန်စတင်ပေးပါ။")
        user_states.pop(chat_id, None)
        return
    try:
        topup = stargrow_api(
            "create-bot-topup",
            username=username,
            amount=amount,
            slip_id=photo_id,
            payment_method=payment_method,
            sender_phone=sender_phone,
        )
        topup_id = int(topup["topup_id"])
        markup = types.InlineKeyboardMarkup()
        markup.row(
            types.InlineKeyboardButton("✅ လက်ခံမည် (Approve)", callback_data=f"app_{topup_id}_{chat_id}"),
            types.InlineKeyboardButton("❌ ငြင်းပယ်မည် (Reject)", callback_data=f"rej_{topup_id}_{chat_id}"),
        )
        payment_label = (
            f"💛 Payment: KPay (09894828386, Thar Htoo Aung)\n📱 Sender Phone: {sender_phone}"
            if payment_method == "kpay"
            else "🌊 Payment: WavePay (09940391862)"
        )
        admin_caption = (
            "📩 ငွေဖြည့်သွင်းလွှာ အသစ်ရောက်ရှိပါသည်!\n\n"
            f"👤 Username: @{username}\n"
            f"{payment_label}\n"
            f"💰 ပမာဏ: {amount:,} Ks\n"
            f"🆔 Telegram ID: {chat_id}\n"
            f"🧾 Top-up ID: {topup_id}"
        )
        bot.send_photo(ADMIN_CHAT_ID, photo_id, caption=admin_caption, reply_markup=markup)
        bot.send_message(
            chat_id,
            "📩 ငွေလွှဲပြေစာကို လက်ခံရရှိပါပြီ။ Admin စစ်ဆေးပြီးနောက် Balance ထဲသို့ ထည့်ပေးပါမည်။",
        )
        user_states.pop(chat_id, None)
    except Exception:
        try:
            if "topup_id" in locals():
                stargrow_api("reject-bot-topup", topup_id=topup_id)
        except Exception:
            pass
        bot.send_message(chat_id, "❌ Top-up request မသိမ်းနိုင်ပါ။ ခဏစောင့်ပြီး ပြန်ကြိုးစားပါ၊ သို့မဟုတ် Admin ကိုဆက်သွယ်ပါ။")

@bot.callback_query_handler(func=lambda call: call.data.startswith("app_") or call.data.startswith("rej_"))
def handle_admin_decision(call):
    if not call.from_user or call.from_user.id != ADMIN_CHAT_ID:
        bot.answer_callback_query(call.id, "Admin သာ ဆောင်ရွက်နိုင်ပါသည်။", show_alert=True)
        return
    try:
        action, topup_id, user_chat_id = call.data.split("_")
        if action not in ("app", "rej") or not topup_id.isdigit() or not user_chat_id.isdigit():
            raise ValueError("Invalid callback")
        user_chat_id = int(user_chat_id)
        if action == "app":
            result = stargrow_api("approve-bot-topup", topup_id=topup_id)
            username = result["username"]
            amount = int(float(result["amount"]))
            suffix = (
                f"\n\n✅ အတည်ပြုပြီးပါပြီ\n💰 ထည့်သွင်းငွေ: +{amount:,} Ks"
            )
            bot.edit_message_caption(
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                caption=(call.message.caption or "") + suffix,
                reply_markup=None,
            )
            bot.answer_callback_query(call.id, "ငွေဖြည့်သွင်းမှု အောင်မြင်ပါသည်!")
            bot.send_message(
                user_chat_id,
                "🎉 ငွေဖြည့်သွင်းမှု အောင်မြင်ပါသည်!\n"
                f"👤 အကောင့်: @{username}\n"
                f"💵 ဖြည့်သွင်းငွေ: +{amount:,} MMK\n"
                "ကျေးဇူးတင်ရှိပါသည်။",
            )
        else:
            stargrow_api("reject-bot-topup", topup_id=topup_id)
            bot.edit_message_caption(
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                caption=(call.message.caption or "") + "\n\n❌ ငြင်းပယ်လိုက်ပါပြီ (Rejected)",
                reply_markup=None,
            )
            bot.answer_callback_query(call.id, "ငြင်းပယ်လိုက်ပါပြီ။")
            username = user_mappings.get(str(user_chat_id), "Customer")
            bot.send_message(
                user_chat_id,
                "⚠️ ငွေဖြည့်သွင်းမှုကို ပယ်ဖျက်လိုက်ပါသည်။\n"
                f"👤 အကောင့်: @{username}\n"
                "ပြေစာအချက်အလက်များကို စစ်ဆေးပြီး Admin ထံ ဆက်သွယ်ပေးပါ။",
            )
    except Exception:
        bot.answer_callback_query(call.id, "လုပ်ဆောင်ချက် မအောင်မြင်ပါ။ Top-up အခြေအနေကို စစ်ဆေးပါ။", show_alert=True)

@bot.message_handler(commands=["sendpost", "broadcast"])
def handle_send_post(message):
    if message.chat.id != ADMIN_CHAT_ID:
        return
    user_states[message.chat.id] = {"step": "WAITING_BROADCAST_CONTENT"}
    bot.send_message(
        message.chat.id,
        "📢 အသုံးပြုသူများထံ ကြေညာချက်ပို့ရန် စာသား (သို့မဟုတ်) ပုံနှင့် Caption ကို ပို့ပါ။\nမပို့လိုတော့ပါက /cancel ဟု ရိုက်ပါ။",
    )

@bot.message_handler(commands=["cancel"])
def handle_cancel(message):
    user_states.pop(message.chat.id, None)
    bot.send_message(message.chat.id, "ပယ်ဖျက်လိုက်ပါပြီ။")

@bot.message_handler(
    func=lambda message: user_states.get(message.chat.id, {}).get("step") == "WAITING_BROADCAST_CONTENT",
    content_types=["text", "photo"],
)
def execute_broadcast(message):
    if message.chat.id != ADMIN_CHAT_ID:
        return
    users = get_broadcast_users()
    success_count = 0
    fail_count = 0
    progress = bot.send_message(ADMIN_CHAT_ID, f"🚀 Post ပို့နေပါသည်... (စုစုပေါင်း: {len(users)} ဦး)")
    is_photo = message.content_type == "photo"
    photo_id = message.photo[-1].file_id if is_photo else None
    caption = message.caption if is_photo else message.text
    for user_id in users:
        try:
            if is_photo:
                bot.send_photo(int(user_id), photo_id, caption=caption)
            else:
                bot.send_message(int(user_id), caption)
            success_count += 1
        except Exception:
            fail_count += 1
    user_states.pop(message.chat.id, None)
    bot.edit_message_text(
        chat_id=ADMIN_CHAT_ID,
        message_id=progress.message_id,
        text=f"✅ ပို့ပြီးပါပြီ!\n\n📊 အောင်မြင်: {success_count} ဦး\n⚠️ မရောက်ရှိ: {fail_count} ဦး",
    )

if __name__ == "__main__":
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    try:
        bot.remove_webhook()
    except Exception:
        print("Webhook cleanup failed")
    sync_local_users()
    bot.infinity_polling(skip_pending=True)

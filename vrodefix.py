import json
import time
from datetime import datetime, timedelta
from urllib.request import urlopen, Request

TOKEN = "8977309583:AAEly9dnjifQftbndpm9Y8vY2hSxOzgRWrk"
BOT_USERNAME = "botfixfullbot"  # username бота без @
OWNER_ID = 6538007193
OWNER_USERNAME = "@oueshe"

# Глобальные переменные
dev_users = set()
admin_users = set()  # Пользователи с доступом к админ-панели
chats_list = set()
users_list = set()
message_count = {}
message_daily = {}
message_monthly = {}
message_yearly = {}
message_all_time = {}
chat_message_count = {}
user_join_time = {}
waiting_broadcast = False
waiting_broadcast_type = ""
waiting_dev_id = False
waiting_admin_id = False
chat_rules = {}
processed_updates = set()

def api_call(method, data=None):
    url = "https://api.telegram.org/bot" + TOKEN + "/" + method
    if data:
        jsondata = json.dumps(data).encode()
        req = Request(url, data=jsondata, headers={"Content-Type": "application/json"})
    else:
        req = Request(url)
    response = urlopen(req, timeout=30)
    return json.loads(response.read())

def send(chat_id, text, reply_markup=None, parse_mode=None):
    data = {"chat_id": chat_id, "text": text}
    if reply_markup:
        data["reply_markup"] = reply_markup
    if parse_mode:
        data["parse_mode"] = parse_mode
    return api_call("sendMessage", data)

def send_buttons(chat_id, text, buttons):
    keyboard = {"inline_keyboard": buttons}
    return send(chat_id, text, reply_markup=keyboard)

def mute(chat_id, user_id, minutes):
    until_date = int((datetime.now() + timedelta(minutes=minutes)).timestamp())
    data = {
        "chat_id": chat_id,
        "user_id": user_id,
        "permissions": {
            "can_send_messages": False,
            "can_send_media_messages": False,
            "can_send_other_messages": False,
            "can_add_web_page_previews": False
        },
        "until_date": until_date
    }
    return api_call("restrictChatMember", data)

def unmute(chat_id, user_id):
    data = {
        "chat_id": chat_id,
        "user_id": user_id,
        "permissions": {
            "can_send_messages": True,
            "can_send_media_messages": True,
            "can_send_other_messages": True,
            "can_add_web_page_previews": True
        }
    }
    return api_call("restrictChatMember", data)

def ban(chat_id, user_id):
    return api_call("banChatMember", {"chat_id": chat_id, "user_id": user_id})

def unban(chat_id, user_id):
    return api_call("unbanChatMember", {"chat_id": chat_id, "user_id": user_id})

def promote(chat_id, user_id):
    return api_call("promoteChatMember", {
        "chat_id": chat_id,
        "user_id": user_id,
        "can_restrict_members": True,
        "can_delete_messages": True,
        "can_pin_messages": True,
        "can_invite_users": True
    })

def get_chat_info(chat_id):
    try:
        return api_call("getChat", {"chat_id": chat_id})
    except:
        return None

def get_chat_member(chat_id, user_id):
    return api_call("getChatMember", {"chat_id": chat_id, "user_id": user_id})

def is_admin(chat_id, user_id):
    try:
        result = get_chat_member(chat_id, user_id)
        if result.get("ok"):
            status = result["result"]["status"]
            return status in ["creator", "administrator"]
    except:
        pass
    return False

def get_mod_level(chat_id, user_id):
    if user_id in dev_users:
        return 6
    if user_id == OWNER_ID:
        return 5
    try:
        result = get_chat_member(chat_id, user_id)
        if result.get("ok"):
            member = result["result"]
            status = member["status"]
            if status == "creator":
                return 5
            elif status == "administrator":
                if member.get("can_restrict_members"):
                    return 4
                elif member.get("can_delete_messages"):
                    return 3
                else:
                    return 2
            else:
                return 1
    except:
        pass
    return 1

def can_mute(chat_id, user_id):
    return get_mod_level(chat_id, user_id) >= 4

def can_ban(chat_id, user_id):
    return get_mod_level(chat_id, user_id) >= 4

def has_admin_access(user_id):
    return user_id == OWNER_ID or user_id in admin_users

def parse_time(time_str):
    time_str = time_str.lower()
    if time_str.endswith('m'):
        return int(time_str[:-1])
    elif time_str.endswith('h'):
        return int(time_str[:-1]) * 60
    elif time_str.endswith('d'):
        return int(time_str[:-1]) * 1440
    else:
        return int(time_str)

def format_time(minutes):
    if minutes >= 1440:
        days = minutes // 1440
        hours = (minutes % 1440) // 60
        mins = minutes % 60
        return f"{days}д {hours}ч {mins}м"
    elif minutes >= 60:
        hours = minutes // 60
        mins = minutes % 60
        return f"{hours}ч {mins}м"
    else:
        return f"{minutes}м"

def broadcast_to_chats(text):
    success = 0
    failed = 0
    for cid in chats_list:
        try:
            send(cid, f"📢 {text}")
            success += 1
        except:
            failed += 1
    return success, failed

def broadcast_to_users(text):
    success = 0
    failed = 0
    for uid in users_list:
        try:
            send(uid, f"📢 {text}")
            success += 1
        except:
            failed += 1
    return success, failed

def get_chat_users_top(chat_id):
    if chat_id not in message_count or not message_count[chat_id]:
        return None
    return sorted(message_count[chat_id].items(), key=lambda x: x[1], reverse=True)[:10]

def get_chats_top():
    if not chat_message_count:
        return None
    return sorted(chat_message_count.items(), key=lambda x: x[1], reverse=True)[:10]

def format_users_top(chat_id, top_data):
    if not top_data:
        return "📊 Нет данных! Начните общаться."
    
    text = "📊 Топ пользователей:\n\n"
    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
    
    for i, (uid, count) in enumerate(top_data):
        try:
            member = get_chat_member(chat_id, uid)
            user = member["result"]["user"]
            name = user.get("first_name", "Пользователь")
            username = f" (@{user['username']})" if user.get("username") else ""
        except:
            name = f"ID: {uid}"
            username = ""
        text += f"{medals[i]} {name}{username}: {count} сообщ.\n"
    
    return text

def format_chats_top(top_data):
    if not top_data:
        return "📊 Нет данных!"
    
    text = "🌍 Топ чатов:\n\n"
    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
    
    for i, (cid, count) in enumerate(top_data):
        try:
            chat_info = get_chat_info(cid)
            if chat_info and chat_info.get("ok"):
                chat = chat_info["result"]
                title = chat.get("title", "Чат")
                if chat.get("username"):
                    link = f"https://t.me/{chat['username']}"
                else:
                    link = f"https://t.me/c/{str(cid)[4:]}/1"
                text += f"{medals[i]} [{title}]({link}): {count} сообщ.\n"
            else:
                text += f"{medals[i]} Чат {cid}: {count} сообщ.\n"
        except:
            text += f"{medals[i]} Чат {cid}: {count} сообщ.\n"
    
    return text

def update_stats(chat_id, user_id):
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    month = now.strftime("%Y-%m")
    year = now.strftime("%Y")
    
    if chat_id not in message_count:
        message_count[chat_id] = {}
    message_count[chat_id][user_id] = message_count[chat_id].get(user_id, 0) + 1
    
    chat_message_count[chat_id] = chat_message_count.get(chat_id, 0) + 1
    
    if chat_id not in message_daily:
        message_daily[chat_id] = {}
    message_daily[chat_id][today] = message_daily[chat_id].get(today, 0) + 1
    
    if chat_id not in message_monthly:
        message_monthly[chat_id] = {}
    message_monthly[chat_id][month] = message_monthly[chat_id].get(month, 0) + 1
    
    if chat_id not in message_yearly:
        message_yearly[chat_id] = {}
    message_yearly[chat_id][year] = message_yearly[chat_id].get(year, 0) + 1
    
    message_all_time[chat_id] = message_all_time.get(chat_id, 0) + 1

def get_stats_text(chat_id):
    now = datetime.now()
    today = now.strftime("%Y-%m-%d")
    month = now.strftime("%Y-%m")
    year = now.strftime("%Y")
    
    return f"📊 Статистика:\n📅 Сегодня: {message_daily.get(chat_id, {}).get(today, 0)}\n📆 Месяц: {message_monthly.get(chat_id, {}).get(month, 0)}\n📅 Год: {message_yearly.get(chat_id, {}).get(year, 0)}\n♾ Всего: {message_all_time.get(chat_id, 0)}"

def get_history_count(chat_id):
    """Пытается получить историю чата для подсчёта старых сообщений"""
    # Telegram API не даёт прямого доступа к истории, 
    # но мы можем сохранять данные при запуске
    return 0

print("=" * 40)
print("🤖 Бот запущен!")
print("=" * 40)

# Инициализация: владелец всегда имеет доступ к админ-панели
admin_users.add(OWNER_ID)

last_id = 0

while True:
    try:
        url = "https://api.telegram.org/bot" + TOKEN + "/getUpdates"
        params = "?offset=" + str(last_id + 1) + "&timeout=30"
        req = Request(url + params)
        response = urlopen(req, timeout=35)
        updates = json.loads(response.read())
        
        if updates.get("result"):
            for u in updates["result"]:
                last_id = u["update_id"]
                
                if last_id in processed_updates:
                    continue
                processed_updates.add(last_id)
                
                # Callback queries
                if "callback_query" in u:
                    cb = u["callback_query"]
                    cb_chat_id = cb["message"]["chat"]["id"]
                    cb_data = cb["data"]
                    cb_user_id = cb["from"]["id"]
                    cb_chat_type = cb["message"]["chat"]["type"]
                    
                    if cb_data == "owner":
                        buttons = [[{"text": "👑 Владелец", "url": "https://t.me/oueshe"}]]
                        send_buttons(cb_chat_id, "Связь:", buttons)
                    
                    elif cb_data == "chat_top":
                        top = get_chat_users_top(cb_chat_id)
                        send(cb_chat_id, format_users_top(cb_chat_id, top))
                    
                    elif cb_data == "global_top":
                        top = get_chats_top()
                        if top:
                            send(cb_chat_id, format_chats_top(top), parse_mode="Markdown")
                        else:
                            send(cb_chat_id, "📊 Нет данных!")
                    
                    elif cb_data == "rules":
                        rules = chat_rules.get(cb_chat_id, "Не установлены")
                        send(cb_chat_id, f"📜 Правила:\n\n{rules}")
                    
                    elif cb_data == "stats_graph":
                        send(cb_chat_id, get_stats_text(cb_chat_id))
                    
                    elif cb_data == "commands_list":
                        send(cb_chat_id, """📋 Команды:
/mute [время] [причина]
/unmute
/ban [причина]
/unban [ID]
/promote
/top
/stats
/profile
/rules
/rulesnew [текст]""")
                    
                    elif cb_data == "admin_panel":
                        if has_admin_access(cb_user_id):
                            buttons = [
                                [{"text": "📨 В чаты", "callback_data": "bc_chats"}],
                                [{"text": "📩 В ЛС", "callback_data": "bc_users"}],
                                [{"text": "📢 Везде", "callback_data": "bc_all"}],
                                [{"text": "📊 Статистика", "callback_data": "stats"}],
                                [{"text": "💬 Чаты", "callback_data": "chat_list"}],
                                [{"text": "👥 Юзеры", "callback_data": "users_list"}]
                            ]
                            if cb_user_id == OWNER_ID:
                                buttons.append([{"text": "💻 Dev", "callback_data": "dev_panel"}])
                                buttons.append([{"text": "🔑 Выдать админку", "callback_data": "give_admin"}])
                            send_buttons(cb_chat_id, "🔧 Админ-панель:", buttons)
                    
                    elif cb_data in ["bc_chats", "bc_users", "bc_all"]:
                        if has_admin_access(cb_user_id):
                            waiting_broadcast = True
                            waiting_broadcast_type = cb_data.replace("bc_", "")
                            send(cb_chat_id, "📝 Текст рассылки:")
                    
                    elif cb_data == "dev_panel":
                        if cb_user_id == OWNER_ID:
                            buttons = [
                                [{"text": "💻 Выдать Dev", "callback_data": "give_dev"}],
                                [{"text": "🗑 Снять Dev", "callback_data": "remove_dev"}],
                                [{"text": "📋 Dev", "callback_data": "dev_list"}]
                            ]
                            send_buttons(cb_chat_id, "💻 Dev:", buttons)
                    
                    elif cb_data == "give_admin":
                        if cb_user_id == OWNER_ID:
                            waiting_admin_id = True
                            send(cb_chat_id, "📝 ID для админки:")
                    
                    elif cb_data == "stats":
                        if has_admin_access(cb_user_id):
                            send(cb_chat_id, f"📊 Чатов: {len(chats_list)}\n👥 Юзеров: {len(users_list)}\n📝 Сообщений: {sum(message_all_time.values())}\n💻 Dev: {len(dev_users)}\n🔑 Админов: {len(admin_users)}")
                    
                    elif cb_data == "chat_list":
                        if has_admin_access(cb_user_id):
                            if chats_list:
                                text = f"💬 Чаты ({len(chats_list)}):\n"
                                for cid in list(chats_list)[:15]:
                                    info = get_chat_info(cid)
                                    title = info["result"].get("title", cid) if info and info.get("ok") else cid
                                    text += f"• {title}\n"
                            else:
                                text = "Нет"
                            send(cb_chat_id, text)
                    
                    elif cb_data == "users_list":
                        if has_admin_access(cb_user_id):
                            text = f"👥 Юзеры ({len(users_list)}):\n" + "\n".join(f"• {u}" for u in list(users_list)[:15])
                            send(cb_chat_id, text or "Нет")
                    
                    elif cb_data == "give_dev":
                        if cb_user_id == OWNER_ID:
                            waiting_dev_id = True
                            send(cb_chat_id, "📝 ID для Dev:")
                    
                    elif cb_data == "remove_dev":
                        if cb_user_id == OWNER_ID:
                            text = "🗑 " + (", ".join(map(str, dev_users)) if dev_users else "Нет")
                            text += "\n/removedev ID"
                            send(cb_chat_id, text)
                    
                    elif cb_data == "dev_list":
                        send(cb_chat_id, "💻 Dev: " + (", ".join(map(str, dev_users)) if dev_users else "Нет"))
                    
                    continue
                
                # Сообщения
                msg = u.get("message")
                if not msg:
                    continue
                
                chat_id = msg["chat"]["id"]
                user_id = msg["from"]["id"]
                chat_type = msg["chat"]["type"]
                
                if chat_type == "private":
                    users_list.add(user_id)
                else:
                    chats_list.add(chat_id)
                    users_list.add(user_id)
                
                join_key = f"{chat_id}_{user_id}"
                if join_key not in user_join_time:
                    user_join_time[join_key] = datetime.now()
                
                update_stats(chat_id, user_id)
                
                text = msg.get("text", "")
                
                # Очистка текста от упоминания бота
                clean_text = text.replace(f"@{BOT_USERNAME}", "").strip()
                
                # Рассылка
                if waiting_broadcast and has_admin_access(user_id) and chat_type == "private":
                    waiting_broadcast = False
                    if waiting_broadcast_type == "chats":
                        s, f = broadcast_to_chats(text)
                        send(chat_id, f"✅ Чаты: {s}")
                    elif waiting_broadcast_type == "users":
                        s, f = broadcast_to_users(text)
                        send(chat_id, f"✅ ЛС: {s}")
                    else:
                        cs, cf = broadcast_to_chats(text)
                        us, uf = broadcast_to_users(text)
                        send(chat_id, f"✅ Чаты: {cs}, ЛС: {us}")
                    continue
                
                # Выдача Dev
                if waiting_dev_id and user_id == OWNER_ID and chat_type == "private":
                    waiting_dev_id = False
                    if text.isdigit():
                        dev_users.add(int(text))
                        send(chat_id, f"✅ Dev: {text}")
                    continue
                
                # Выдача админки
                if waiting_admin_id and user_id == OWNER_ID and chat_type == "private":
                    waiting_admin_id = False
                    if text.isdigit():
                        admin_users.add(int(text))
                        send(chat_id, f"✅ Админка: {text}")
                    continue
                
                # Команды (с @username и без)
                cmd = clean_text.split()[0] if clean_text else ""
                
                # /removedev
                if cmd == "/removedev" and user_id == OWNER_ID:
                    parts = clean_text.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        dev_users.discard(int(parts[1]))
                        send(chat_id, "✅ Снят")
                    continue
                
                # /removeadmin
                if cmd == "/removeadmin" and user_id == OWNER_ID:
                    parts = clean_text.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        admin_users.discard(int(parts[1]))
                        send(chat_id, "✅ Админка снята")
                    continue
                
                # /rulesnew
                if cmd == "/rulesnew" and is_admin(chat_id, user_id):
                    parts = clean_text.split(" ", 1)
                    if len(parts) >= 2:
                        chat_rules[chat_id] = parts[1]
                        send(chat_id, "✅ Правила сохранены!")
                    continue
                
                # /rules
                if cmd == "/rules":
                    rules = chat_rules.get(chat_id, "Не установлены")
                    send(chat_id, f"📜 Правила:\n\n{rules}")
                    continue
                
                # /promote
                if cmd == "/promote":
                    if not can_mute(chat_id, user_id):
                        send(chat_id, "❌ Уровень 4+")
                        continue
                    if "reply_to_message" in msg:
                        target_id = msg["reply_to_message"]["from"]["id"]
                        name = msg["reply_to_message"]["from"].get("first_name", "?")
                        promote(chat_id, target_id)
                        send(chat_id, f"✅ {name} повышен!")
                    else:
                        send(chat_id, "❌ Ответьте на сообщение")
                    continue
                
                # /admin
                if cmd == "/admin" and chat_type == "private":
                    if has_admin_access(user_id):
                        buttons = [
                            [{"text": "📨 В чаты", "callback_data": "bc_chats"}],
                            [{"text": "📩 В ЛС", "callback_data": "bc_users"}],
                            [{"text": "📢 Везде", "callback_data": "bc_all"}],
                            [{"text": "📊 Статистика", "callback_data": "stats"}],
                            [{"text": "💬 Чаты", "callback_data": "chat_list"}],
                            [{"text": "👥 Юзеры", "callback_data": "users_list"}]
                        ]
                        if user_id == OWNER_ID:
                            buttons.append([{"text": "💻 Dev", "callback_data": "dev_panel"}])
                            buttons.append([{"text": "🔑 Админка", "callback_data": "give_admin"}])
                        send_buttons(chat_id, "🔧 Админ-панель:", buttons)
                    continue
                
                # /help
                if cmd == "/help":
                    buttons = [
                        [{"text": "👑 Владелец", "callback_data": "owner"}],
                        [{"text": "🌍 Общий топ", "callback_data": "global_top"}],
                        [{"text": "📈 Статистика", "callback_data": "stats_graph"}],
                        [{"text": "📜 Правила", "callback_data": "rules"}],
                        [{"text": "📋 Команды", "callback_data": "commands_list"}]
                    ]
                    if chat_type != "private":
                        buttons.insert(2, [{"text": "📊 Топ чата", "callback_data": "chat_top"}])
                    if chat_type == "private" and has_admin_access(user_id):
                        buttons.append([{"text": "🔧 Админ-панель", "callback_data": "admin_panel"}])
                    send_buttons(chat_id, "🤖 Меню", buttons)
                    continue
                
                # /start
                if cmd == "/start":
                    if chat_type == "private":
                        users_list.add(user_id)
                        if user_id == OWNER_ID:
                            send(chat_id, "🤖 Привет, Владелец!\n/admin\n/help")
                        elif user_id in admin_users:
                            send(chat_id, "🤖 Привет, Админ!\n/admin\n/help")
                        else:
                            send(chat_id, "🤖 Привет!\n/help")
                    else:
                        send(chat_id, f"👋 {msg['from'].get('first_name', '?')}!\n/help")
                    continue
                
                # Приветствие
                if "new_chat_members" in msg:
                    for m in msg["new_chat_members"]:
                        send(chat_id, f"👋 {m.get('first_name', '?')}!\n/rules")
                    continue
                
                # /top
                if cmd == "/top":
                    if chat_type == "private":
                        top = get_chats_top()
                        if top:
                            send(chat_id, format_chats_top(top), parse_mode="Markdown")
                        else:
                            send(chat_id, "📊 Нет данных!")
                    else:
                        top = get_chat_users_top(chat_id)
                        send(chat_id, format_users_top(chat_id, top))
                    continue
                
                # /stats
                if cmd == "/stats":
                    send(chat_id, get_stats_text(chat_id))
                    continue
                
                # /profile
                if cmd == "/profile":
                    level = get_mod_level(chat_id, user_id)
                    levels = {1: "👤 Юзер", 2: "🛡 Админ", 3: "⚔ Модер", 4: "🔨 Ст.модер", 5: "👑 Владелец", 6: "💻 Dev"}
                    text = f"👤 Профиль\n🆔 {user_id}\n⭐ {levels.get(level, '?')}\n"
                    try:
                        m = get_chat_member(chat_id, user_id)
                        u = m["result"]["user"]
                        text += f"👤 {u.get('first_name', '?')}\n"
                        if u.get("username"):
                            text += f"📛 @{u['username']}\n"
                    except:
                        pass
                    text += f"💬 {message_count.get(chat_id, {}).get(user_id, 0)} сообщ.\n"
                    jt = user_join_time.get(join_key)
                    if jt:
                        d = datetime.now() - jt
                        text += f"⏰ {d.days}д {d.seconds // 3600}ч"
                    send(chat_id, text)
                    continue
                
                # /mute
                if cmd == "/mute":
                    if not can_mute(chat_id, user_id):
                        send(chat_id, "❌ Уровень 4+")
                        continue
                    if "reply_to_message" in msg:
                        tid = msg["reply_to_message"]["from"]["id"]
                        name = msg["reply_to_message"]["from"].get("first_name", "?")
                        if get_mod_level(chat_id, tid) >= get_mod_level(chat_id, user_id) and user_id != OWNER_ID:
                            send(chat_id, "❌ Нельзя!")
                            continue
                        parts = clean_text.split()
                        mins = 30
                        if len(parts) >= 2:
                            try:
                                mins = parse_time(parts[1])
                            except:
                                pass
                        reason = " ".join(parts[2:]) if len(parts) > 2 else "—"
                        mute(chat_id, tid, mins)
                        send(chat_id, f"🔇 {name}\n⏰ {format_time(mins)}\n📝 {reason}")
                    else:
                        send(chat_id, "❌ Ответьте на сообщение")
                    continue
                
                # /unmute
                if cmd == "/unmute":
                    if not can_mute(chat_id, user_id):
                        send(chat_id, "❌ Уровень 4+")
                        continue
                    if "reply_to_message" in msg:
                        tid = msg["reply_to_message"]["from"]["id"]
                        name = msg["reply_to_message"]["from"].get("first_name", "?")
                        unmute(chat_id, tid)
                        send(chat_id, f"🔊 {name}")
                    else:
                        send(chat_id, "❌ Ответьте на сообщение")
                    continue
                
                # /ban
                if cmd == "/ban":
                    if not can_ban(chat_id, user_id):
                        send(chat_id, "❌ Уровень 4+")
                        continue
                    if "reply_to_message" in msg:
                        tid = msg["reply_to_message"]["from"]["id"]
                        name = msg["reply_to_message"]["from"].get("first_name", "?")
                        if get_mod_level(chat_id, tid) >= get_mod_level(chat_id, user_id) and user_id != OWNER_ID:
                            send(chat_id, "❌ Нельзя!")
                            continue
                        parts = clean_text.split()
                        reason = " ".join(parts[1:]) if len(parts) > 1 else "—"
                        ban(chat_id, tid)
                        send(chat_id, f"🚫 {name}\n📝 {reason}")
                    else:
                        send(chat_id, "❌ Ответьте на сообщение")
                    continue
                
                # /unban
                if cmd == "/unban":
                    if not can_ban(chat_id, user_id):
                        send(chat_id, "❌ Уровень 4+")
                        continue
                    parts = clean_text.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        unban(chat_id, int(parts[1]))
                        send(chat_id, "✅ Разбанен")
                    else:
                        send(chat_id, "❌ /unban ID")
                    continue
        
        time.sleep(0.5)
        
    except Exception as e:
        print("Ошибка:", e)
        time.sleep(5)
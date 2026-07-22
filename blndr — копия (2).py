import sqlite3
import discord
from discord import app_commands
from mcipc.rcon.je import Client as RCONClient  # pip install mcipc

# ==================== НАСТРОЙКИ БОТА ====================
BOT_TOKEN = "MTUyOTUyODQ2OTMwMDQ0OTUxMQ.GmhXGQ.ow05epiwTFzkBydktSTAH9PBQlciuafqsqy3j4"
GUILD_ID = 1529529755756662904       
MOD_CHANNEL_ID = 1529544466220716305 

RCON_HOST = "127.0.0.1"  
RCON_PORT = 25575        
RCON_PASSWORD = "sadddest"
# ========================================================

db_conn = sqlite3.connect("bot_internal.db")
db_cursor = db_conn.cursor()
db_cursor.execute("""
    CREATE TABLE IF NOT EXISTS whitelist_apps (
        discord_id INTEGER PRIMARY KEY,
        mc_nickname TEXT,
        app_status TEXT
    )
""")
db_conn.commit()

class WhitelistApplicationModal(discord.ui.Modal, title="Анкета на Вайтлист"):
    nickname = discord.ui.TextInput(
        label="1. Игровой никнейм", max_length=16, required=True
    )
    age = discord.ui.TextInput(
        label="2. Ваш возраст", max_length=3, required=True
    )
    source = discord.ui.TextInput(
        label="3. Откуда узнали?", max_length=100, required=False
    )
    plans = discord.ui.TextInput(
        label="4. Чем займетесь?", 
        style=discord.TextStyle.paragraph, max_length=500, required=True
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        user_id = interaction.user.id
        mc_nick = str(self.nickname.value).strip()

        db_cursor.execute(
            "INSERT OR REPLACE INTO whitelist_apps VALUES (?, ?, 'pending')",
            (user_id, mc_nick)
        )
        db_conn.commit()

        mod_channel = interaction.client.get_channel(MOD_CHANNEL_ID)
        if not mod_channel:
            await interaction.followup.send(
                "❌ Ошибка: Канал не найден.", ephemeral=True
            )
            return

        # Высокоинформативный и эстетичный дизайн карточки заявки
        embed = discord.Embed(
            title="📥 Поступила новая заявка на сервер",
            description=(
                "Внимательно ознакомьтесь с анкетой кандидата "
                "перед принятием решения."
            ),
            color=discord.Color.blue()
        )
        
        # Аватар и имя заявителя в заголовке карточки
        embed.set_author(
            name=f"Кандидат: {interaction.user.name}",
            icon_url=interaction.user.display_avatar.url
        )
        
        # Основная информация в два столбца (Игровой ник и Возраст)
        embed.add_field(
            name="🎮 Никнейм", 
            value=f"```text\n{mc_nick}\n```", 
            inline=True
        )
        embed.add_field(
            name="🎂 Возраст", 
            value=f"```text\n{self.age.value} лет\n```", 
            inline=True
        )
        
        # Данные Discord-аккаунта для удобства модераторов
        embed.add_field(
            name="👤 Discord Профиль", 
            value=f"• Пользователь: {interaction.user.mention}\n"
                  f"• ID аккаунта: `{user_id}`", 
            inline=False
        )
        
        # Аналитика источника трафика
        embed.add_field(
            name="🌐 Источник", 
            value=f"🔎 {str(self.source.value) or 'Не указано'}", 
            inline=False
        )
        
        # Игровые планы в красивом текстовом блоке
        embed.add_field(
            name="📝 Планы и цели на сервере", 
            value=f"```md\n# Цели игрока:\n{self.plans.value}\n```", 
            inline=False
        )
        
        # Время подачи заявки и статус
        embed.add_field(
            name="⏰ Дата подачи", 
            value=f"<t:{int(interaction.created_at.timestamp())}:F>", 
            inline=False
        )
        
        embed.set_footer(text="📋 Статус: Ожидает проверки администрацией")

        view = AdminModerationView(applicant_id=user_id, mc_nickname=mc_nick)
        await mod_channel.send(embed=embed, view=view)
        await interaction.followup.send(
            "✨ Заявка успешно отправлена!", ephemeral=True
        )
# Скопируйте и вставьте этот код сразу после первой части в тот же файл main.py

class RejectReasonModal(discord.ui.Modal, title="Укажите причину отказа"):
    reason = discord.ui.TextInput(
        label="Причина отклонения заявки", style=discord.TextStyle.paragraph,
        placeholder="Например: Некорректный ник / Короткие ответы...",
        max_length=300, required=True
    )

    def __init__(self, applicant_id: int, mc_nickname: str, message: discord.Message):
        super().__init__()
        self.applicant_id = applicant_id
        self.mc_nickname = mc_nickname
        self.message = message

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer()
        
        db_cursor.execute(
            "DELETE FROM whitelist_apps WHERE discord_id = ?", 
            (self.applicant_id,)
        )
        db_conn.commit()

        # Трансформируем Embed в стильную карточку отказа
        embed = self.message.embeds[0]
        embed.color = discord.Color.red()
        embed.title = "❌ Заявка отклонена модератором"
        embed.description = "Данному кандидату было отказано в доступе на сервер."
        
        embed.add_field(
            name="🔨 Вердикт администрации",
            value=f"• Проверил: {interaction.user.mention}\n"
                  f"• Причина: **{self.reason.value}**\n"
                  f"• Время: <t:{int(interaction.created_at.timestamp())}:R>",
            inline=False
        )
        embed.set_footer(text="📋 Статус: Архив (Отклонено)")
        
        await interaction.followup.edit_message(
            message_id=self.message.id, embed=embed, view=None
        )

        try:
            u = await interaction.client.fetch_user(self.applicant_id)
            await u.send(
                f"❌ Ваша заявка в вайтлист с ником **{self.mc_nickname}** "
                f"была отклонена.\n**Причина:** {self.reason.value}"
            )
        except discord.Forbidden:
            pass

class PlayerPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Подать заявку", style=discord.ButtonStyle.primary, 
        custom_id="btn_apply_now", emoji="📝"
    )
    async def open_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        user_id = interaction.user.id
        db_cursor.execute(
            "SELECT app_status FROM whitelist_apps WHERE discord_id = ?", 
            (user_id,)
        )
        db_result = db_cursor.fetchone()

        if db_result:
            status = db_result[0]
            if status == "pending":
                await interaction.response.send_message(
                    "⏳ Ваша заявка уже находится на рассмотрении.", ephemeral=True
                )
            elif status == "accepted":
                await interaction.response.send_message(
                    "✅ Вы уже добавлены в вайтлист сервера!", ephemeral=True
                )
            return
        await interaction.response.send_modal(WhitelistApplicationModal())

class AdminModerationView(discord.ui.View):
    def __init__(self, applicant_id: int, mc_nickname: str):
        super().__init__(timeout=None)
        self.applicant_id = applicant_id
        self.mc_nickname = mc_nickname

    @discord.ui.button(
        label="Принять", style=discord.ButtonStyle.success, 
        custom_id="btn_mod_accept", emoji="✅"
    )
    async def accept_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        
        try:
            with RCONClient(RCON_HOST, RCON_PORT) as rcon:
                rcon.login(RCON_PASSWORD)
                res = rcon.run(f"whitelist add {self.mc_nickname}")
        except Exception as e:
            await interaction.followup.send(
                f"❌ Ошибка RCON подключения: {e}", ephemeral=True
            )
            return

        db_cursor.execute(
            "UPDATE whitelist_apps SET app_status = 'accepted' WHERE discord_id = ?", 
            (self.applicant_id,)
        )
        db_conn.commit()

        # Трансформируем Embed в стильную карточку одобрения
        embed = interaction.message.embeds[0]
        embed.color = discord.Color.green()
        embed.title = "✅ Заявка успешно одобрена"
        embed.description = "Игрок успешно прошел проверку и добавлен на сервер."
        
        embed.add_field(
            name="🛡️ Вердикт администрации", 
            value=f"• Одобрил: {interaction.user.mention}\n"
                  f"• Консоль: `{res}`\n"
                  f"• Время: <t:{int(interaction.created_at.timestamp())}:R>", 
            inline=False
        )
        embed.set_footer(text="📋 Статус: Архив (Принято)")
        
        await interaction.followup.edit_message(
            message_id=interaction.message.id, embed=embed, view=None
        )

        try:
            u = await interaction.client.fetch_user(self.applicant_id)
            await u.send(
                f"🎉 Отличные новости! Ваша заявка одобрена. "
                f"Никнейм **{self.mc_nickname}** добавлен в вайтлист сервера."
            )
        except discord.Forbidden:
            pass

    @discord.ui.button(
        label="Отклонить", style=discord.ButtonStyle.danger, 
        custom_id="btn_mod_reject", emoji="❌"
    )
    async def reject_application(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(
            RejectReasonModal(self.applicant_id, self.mc_nickname, interaction.message)
        )

class WhitelistBotClient(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        self.add_view(PlayerPanelView())
        g = discord.Object(id=GUILD_ID)
        self.tree.copy_global_to(guild=g)
        await self.tree.sync(guild=g)

    async def on_ready(self):
        print("==========================================")
        print(f"Бот успешно запущен! Режим: RCON. Имя: {self.user}")
        print("==========================================")

bot = WhitelistBotClient()

@bot.tree.command(name="setup_panel", description="Создать панель подачи заявок")
@app_commands.checks.has_permissions(administrator=True)
async def setup_panel_cmd(interaction: discord.Interaction):
    embed = discord.Embed(
        title="📋 Подача заявок в Вайтлист",
        description="Заполните анкету, чтобы начать играть.\n\n"
                    "• Разрешена одна заявка на аккаунт.\n"
                    "• Проверяйте никнейм перед отправкой.\n\n"
                    "Нажмите кнопку ниже, чтобы открыть форму.",
        color=discord.Color.gold()
    )
    await interaction.channel.send(embed=embed, view=PlayerPanelView())
    await interaction.response.send_message(
        "✅ Панель успешно создана!", ephemeral=True
    )

@bot.tree.command(name="cancel_app", description="Отозвать свою заявку")
async def cancel_app_cmd(interaction: discord.Interaction):
    user_id = interaction.user.id
    db_cursor.execute(
        "SELECT app_status FROM whitelist_apps WHERE discord_id = ?", (user_id,)
    )
    res = db_cursor.fetchone()

    if not res:
        await interaction.response.send_message(
            "❌ У вас нет активных заявок.", ephemeral=True
        )
        return

    status = res[0]
    if status == "pending":
        db_cursor.execute(
            "DELETE FROM whitelist_apps WHERE discord_id = ?", (user_id,)
        )
        db_conn.commit()
        await interaction.response.send_message(
            "🗑️ Заявка отозвана! Можно заполнить заново.", ephemeral=True
        )
    elif status == "accepted":
        await interaction.response.send_message(
            "✅ Заявка уже одобрена. Отозвать нельзя.", ephemeral=True
        )

@bot.tree.command(name="remove_player", description="Удалить игрока из вайтлиста")
@app_commands.checks.has_permissions(administrator=True)
async def remove_player_cmd(interaction: discord.Interaction, nickname: str):
    await interaction.response.defer(ephemeral=True)
    nick_clean = nickname.strip()
    
    try:
        with RCONClient(RCON_HOST, RCON_PORT) as rcon:
            rcon.login(RCON_PASSWORD)
            rcon_res = rcon.run(f"whitelist remove {nick_clean}")
    except Exception as e:
        await interaction.followup.send(
            f"❌ Ошибка RCON при удалении: {e}", ephemeral=True
        )
        return

    db_cursor.execute(
        "DELETE FROM whitelist_apps WHERE LOWER(mc_nickname) = LOWER(?)", 
        (nick_clean,)
    )
    db_conn.commit()
    await interaction.followup.send(
        f"🗑️ Игрок `{nick_clean}` удален из вайтлиста.\n"
        f"**Ответ сервера:** {rcon_res}", ephemeral=True
    )

if __name__ == "__main__":
    bot.run("MTUyOTUyODQ2OTMwMDQ0OTUxMQ.GmhXGQ.ow05epiwTFzkBydktSTAH9PBQlciuafqsqy3j4")


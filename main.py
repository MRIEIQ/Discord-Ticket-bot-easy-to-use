import discord
from discord.ext import commands
from discord.ui import View, Button, Modal, TextInput
import sqlite3
import asyncio

# ── Bot Setup ── #
intents = discord.Intents.default()
intents.guilds = True
intents.members = True
intents.messages = True
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

# ── IDs ── #
STAFF_ROLE_ID = #change this to role id
TICKET_CATEGORY_ID = #this for category id
TICKETS_ID = #this for channel id

# ── Anti-Spam ── #
open_tickets = {}

# ── Database ── #
conn = sqlite3.connect("tickets.db")
c = conn.cursor()
c.execute("CREATE TABLE IF NOT EXISTS ticket_counter (id INTEGER PRIMARY KEY, count INTEGER)")
c.execute("INSERT OR IGNORE INTO ticket_counter (id, count) VALUES (1, 0)")
conn.commit()
conn.close()

# ── Helpers ── #
def get_ticket_number():
    conn = sqlite3.connect("tickets.db")
    c = conn.cursor()
    c.execute("SELECT count FROM ticket_counter WHERE id = 1")
    count = c.fetchone()[0]
    conn.close()
    return count

def increment_ticket_number():
    conn = sqlite3.connect("tickets.db")
    c = conn.cursor()
    c.execute("UPDATE ticket_counter SET count = count + 1 WHERE id = 1")
    conn.commit()
    conn.close()

# ── Close Ticket ── #
class CloseTicket(View):
    def __init__(self):
        super().__init__(timeout=None)
        button = Button(label="🔒 Close Ticket", style=discord.ButtonStyle.danger, custom_id="ticket_close")
        button.callback = self.close_ticket
        self.add_item(button)

    async def close_ticket(self, interaction: discord.Interaction):
        user_id = interaction.user.id
        if not interaction.channel.name.startswith("ticket-"):
            await interaction.response.send_message("❌ This is not a ticket channel.", ephemeral=True)
            return

        guild_icon = interaction.guild.icon.url if interaction.guild.icon else None
        farewell_embed = discord.Embed(
            title="🎮 Ticket Closed!",
            description=(
                "Thank you for contacting us! 🌟\n"
                "We hope you had a fantastic experience. 🎉\n"
                "Feel free to come back anytime!"
            ),
            color=discord.Color.gold()
        )
        if guild_icon:
            farewell_embed.set_thumbnail(url=guild_icon)

        await interaction.channel.send(embed=farewell_embed)
        await interaction.response.send_message("🔒 Closing ticket...", ephemeral=True)
        await asyncio.sleep(3)

        if user_id in open_tickets:
            del open_tickets[user_id]

        await interaction.channel.delete(reason="Ticket closed")

# ── Ticket Modal ── #
class TicketReasonModal(Modal):
    def __init__(self):
        super().__init__(title="🚀 Open a Ticket")
        self.reason = TextInput(label="Reason", placeholder="What is your ticket about?", style=discord.TextStyle.short)
        self.description = TextInput(label="Description", placeholder="Provide more details", style=discord.TextStyle.paragraph, required=False)
        self.urgency = TextInput(label="Urgency", placeholder="Low / Medium / High", style=discord.TextStyle.short, required=False)
        self.add_item(self.reason)
        self.add_item(self.description)
        self.add_item(self.urgency)

    async def on_submit(self, interaction: discord.Interaction):
        user = interaction.user
        if user.id in open_tickets:
            await interaction.response.send_message("❌ You already have an open ticket!", ephemeral=True)
            return

        ticket_number = get_ticket_number() + 1
        increment_ticket_number()
        channel_name = f"ticket-{ticket_number:03d}"

        # Permissions
        overwrites = {
            interaction.guild.default_role: discord.PermissionOverwrite(view_channel=False),
            user: discord.PermissionOverwrite(view_channel=True, send_messages=True)
        }
        staff_role = interaction.guild.get_role(STAFF_ROLE_ID)
        if staff_role:
            overwrites[staff_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_messages=True)

        category = interaction.guild.get_channel(TICKET_CATEGORY_ID)
        ticket_channel = await interaction.guild.create_text_channel(
            name=channel_name,
            category=category,
            overwrites=overwrites,
            reason=f"Ticket opened by {user}"
        )
        open_tickets[user.id] = ticket_channel.id

        # Ephemeral welcome embed
        guild_icon = interaction.guild.icon.url if interaction.guild.icon else None
        welcome_embed = discord.Embed(
            title=f"🎉 Welcome {user.name}!",
            description="Your ticket has been created! Our staff will assist you shortly. 😄",
            color=discord.Color.green()
        )
        welcome_embed.add_field(name="Reason", value=self.reason.value, inline=False)
        welcome_embed.add_field(name="Description", value=self.description.value or "N/A", inline=False)
        welcome_embed.add_field(name="Urgency", value=self.urgency.value or "Normal", inline=False)
        if guild_icon:
            welcome_embed.set_thumbnail(url=guild_icon)
        welcome_embed.set_footer(text=interaction.guild.name)
        await interaction.response.send_message(embed=welcome_embed, ephemeral=True)

        # Ticket embed in channel
        ticket_embed = discord.Embed(
            title=f"🎫 Ticket #{ticket_number:03d}",
            description=f"{user.mention} has opened a ticket!",
            color=discord.Color.random()
        )
        ticket_embed.add_field(name="Reason", value=self.reason.value, inline=False)
        ticket_embed.add_field(name="Description", value=self.description.value or "N/A", inline=False)
        ticket_embed.add_field(name="Urgency", value=self.urgency.value or "Normal", inline=False)
        ticket_embed.set_footer(text=f"User ID: {user.id}")
        view = CloseTicket()
        await ticket_channel.send(content=staff_role.mention if staff_role else None, embed=ticket_embed, view=view)

# ── Dashboard View ── #
class DashboardView(View):
    def __init__(self):
        super().__init__(timeout=None)
        open_modal_button = Button(label="Open Ticket Form", style=discord.ButtonStyle.success, custom_id="open_ticket_form")
        open_modal_button.callback = self.open_modal
        self.add_item(open_modal_button)

    async def open_modal(self, interaction: discord.Interaction):
        await interaction.response.send_modal(TicketReasonModal())

class TicketButton(View):
    def __init__(self):
        super().__init__(timeout=None)
        button = Button(label="🎫 Create Ticket", style=discord.ButtonStyle.primary, custom_id="ticket_create")
        button.callback = self.show_dashboard
        self.add_item(button)

    async def show_dashboard(self, interaction: discord.Interaction):
        guild_icon = interaction.guild.icon.url if interaction.guild.icon else None
        embed = discord.Embed(
            title=f"📝 {interaction.guild.name} Support Ticket",
            description=(
                "Welcome! Press the button below to open your support ticket.\n"
                "Please provide details so our staff can assist you faster!\n\n"
                "Your support is our priority! 🌟"
            ),
            color=discord.Color.blue()
        )
        if guild_icon:
            embed.set_thumbnail(url=guild_icon)
        embed.set_footer(text=interaction.guild.name)
        view = DashboardView()
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

# ── Send Ticket Button ── #
async def send_ticket_button():
    channel = bot.get_channel(TICKETS_ID)
    if not channel:
        print("⚠️ Ticket button channel not found.")
        return

    messages = [msg async for msg in channel.history(limit=50)]
    if any(message.author == bot.user and message.embeds and "Create Ticket" in message.embeds[0].title for message in messages):
        print("🎟️ Ticket button already exists.")
        return

    embed = discord.Embed(
        title="🎫 Create Ticket",
        description="Press the button below to open a support ticket.",
        color=discord.Color.blue()
    )
    view = TicketButton()
    await channel.send(embed=embed, view=view)
    print("✅ Ticket button sent automatically.")

# ── On Ready ── #
@bot.event
async def on_ready():
    print(f"✅ Bot connected as {bot.user}")
    bot.add_view(TicketButton())  # persistent
    await send_ticket_button()

# ── Run Bot ── #
bot.run("Token")

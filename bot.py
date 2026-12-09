import io
import os
import sqlite3
import textwrap
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
DB_PATH = os.getenv("DATABASE_PATH", "kyvora_core.db")
intents = discord.Intents.default()

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS settings (
            guild_id INTEGER PRIMARY KEY,
            suggestions_channel_id INTEGER,
            creation_channel_id INTEGER,
            creation_role_id INTEGER
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS publications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            plot TEXT NOT NULL,
            genre TEXT NOT NULL,
            author TEXT NOT NULL,
            format TEXT NOT NULL,
            creator_id INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS suggestions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER NOT NULL,
            message_id INTEGER,
            title TEXT NOT NULL,
            idea TEXT NOT NULL,
            author_id INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )""")

def get_settings(guild_id):
    with db() as con:
        row = con.execute("SELECT * FROM settings WHERE guild_id=?", (guild_id,)).fetchone()
        return dict(row) if row else None

def make_cover(title, genre):
    image = Image.new("RGB", (900, 1200), (15, 18, 35))
    draw = ImageDraw.Draw(image)
    try:
        big = ImageFont.truetype("DejaVuSans-Bold.ttf", 76)
        small = ImageFont.truetype("DejaVuSans.ttf", 32)
        medium = ImageFont.truetype("DejaVuSans-Bold.ttf", 42)
    except OSError:
        big = small = medium = ImageFont.load_default()
    draw.rounded_rectangle((45, 45, 855, 1155), radius=28, outline=(120, 110, 255), width=7)
    draw.text((80, 95), "ORYVEX", font=medium, fill=(175, 165, 255))
    draw.line((80, 165, 820, 165), fill=(100, 95, 190), width=3)
    y = 410
    for line in textwrap.wrap(title, width=17)[:4]:
        draw.text((80, y), line, font=big, fill=(250, 250, 255), stroke_width=1)
        y += 100
    draw.text((82, 930), genre.upper()[:40], font=small, fill=(185, 190, 220))
    draw.text((82, 1050), "KYVORA • ORYVEX EDITIONS", font=small, fill=(130, 135, 170))
    output = io.BytesIO()
    image.save(output, format="PNG")
    output.seek(0)
    return output

class KyvoraCore(commands.Bot):
    async def setup_hook(self):
        init_db()
        await self.tree.sync()

bot = KyvoraCore(command_prefix="!", intents=intents)

def is_creator(interaction: discord.Interaction):
    settings = get_settings(interaction.guild_id) if interaction.guild_id else None
    if not settings:
        return interaction.user.id == interaction.guild.owner_id
    role_id = settings.get("creation_role_id")
    has_role = role_id and any(role.id == role_id for role in getattr(interaction.user, "roles", []))
    return interaction.user.id == interaction.guild.owner_id or bool(has_role)

@bot.event
async def on_ready():
    print(f"KYVORA CORE online come {bot.user} ({bot.user.id})")

@bot.tree.command(name="setup-oryvex", description="Crea i canali ORYVEX e configura il ruolo autorizzato.")
@app_commands.describe(ruolo_creazione="Ruolo che potrà usare le funzioni di creazione (facoltativo)")
@app_commands.checks.has_permissions(administrator=True)
async def setup_oryvex(interaction: discord.Interaction, ruolo_creazione: discord.Role | None = None):
    if not interaction.guild:
        return await interaction.response.send_message("Usa questo comando in un server.", ephemeral=True)
    guild = interaction.guild
    await interaction.response.defer(ephemeral=True)
    suggestions = discord.utils.get(guild.text_channels, name="oryvex-suggestions")
    if suggestions is None:
        suggestions = await guild.create_text_channel(
            "oryvex-suggestions",
            topic="Suggerimenti pubblici per manga, fumetti e libri ORYVEX."
        )
    owner = guild.get_member(guild.owner_id)
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
    }
    if owner:
        overwrites[owner] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
    if ruolo_creazione:
        overwrites[ruolo_creazione] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True)
    creation = discord.utils.get(guild.text_channels, name="oryvex-creation")
    if creation is None:
        creation = await guild.create_text_channel(
            "oryvex-creation",
            topic="Area privata per la creazione delle pubblicazioni ORYVEX.",
            overwrites=overwrites
        )
    else:
        await creation.edit(overwrites=overwrites)
    with db() as con:
        con.execute("""INSERT INTO settings (guild_id, suggestions_channel_id, creation_channel_id, creation_role_id)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET
            suggestions_channel_id=excluded.suggestions_channel_id,
            creation_channel_id=excluded.creation_channel_id,
            creation_role_id=excluded.creation_role_id""",
            (guild.id, suggestions.id, creation.id, ruolo_creazione.id if ruolo_creazione else None))
    await interaction.followup.send(
        f"Configurazione completata!\n• Canale pubblico: {suggestions.mention}\n"
        f"• Canale privato: {creation.mention}\n"
        f"• Ruolo autorizzato: {ruolo_creazione.mention if ruolo_creazione else 'solo proprietario del server'}",
        ephemeral=True
    )

@bot.tree.command(name="create-oryvex", description="Registra una nuova pubblicazione ORYVEX.")
@app_commands.describe(titolo="Titolo dell'opera", trama="Breve trama", genere="Genere", autore="Autore", formato="Formato (manga, fumetto, libro...)")
async def create_oryvex(interaction: discord.Interaction, titolo: str, trama: str, genere: str, autore: str, formato: str):
    if not interaction.guild:
        return await interaction.response.send_message("Comando disponibile solo nei server.", ephemeral=True)
    if not is_creator(interaction):
        return await interaction.response.send_message("Non hai i permessi per creare pubblicazioni ORYVEX.", ephemeral=True)
    settings = get_settings(interaction.guild_id)
    if not settings or not settings.get("creation_channel_id"):
        return await interaction.response.send_message("Prima un amministratore deve eseguire /setup-oryvex.", ephemeral=True)
    channel = interaction.guild.get_channel(settings["creation_channel_id"])
    if channel is None:
        return await interaction.response.send_message("Canale privato non trovato. Ripeti /setup-oryvex.", ephemeral=True)
    await interaction.response.defer(ephemeral=True)
    with db() as con:
        cur = con.execute("""INSERT INTO publications
            (guild_id, title, plot, genre, author, format, creator_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (interaction.guild_id, titolo, trama, genere, autore, formato, interaction.user.id,
             datetime.now(timezone.utc).isoformat()))
        publication_id = cur.lastrowid
    embed = discord.Embed(title=f"ORYVEX • {titolo}", description=trama[:4000], color=0x7770E8)
    embed.add_field(name="Genere", value=genere[:1024], inline=True)
    embed.add_field(name="Autore", value=autore[:1024], inline=True)
    embed.add_field(name="Formato", value=formato[:1024], inline=True)
    embed.add_field(name="ID catalogo", value=f"#{publication_id}", inline=True)
    embed.set_footer(text=f"Creato da {interaction.user.display_name} • KYVORA CORE")
    cover = discord.File(make_cover(titolo, genere), filename=f"oryvex-{publication_id}.png")
    embed.set_image(url=f"attachment://oryvex-{publication_id}.png")
    await channel.send(embed=embed, file=cover)
    await interaction.followup.send(f"Pubblicazione **{titolo}** aggiunta al catalogo e inviata in {channel.mention}.", ephemeral=True)

@bot.tree.command(name="suggerisci", description="Invia un'idea al canale pubblico ORYVEX.")
async def suggerisci(interaction: discord.Interaction, titolo: str, idea: str):
    if not interaction.guild:
        return await interaction.response.send_message("Usa questo comando in un server.", ephemeral=True)
    settings = get_settings(interaction.guild_id)
    channel = interaction.guild.get_channel(settings["suggestions_channel_id"]) if settings and settings.get("suggestions_channel_id") else None
    if channel is None:
        return await interaction.response.send_message("Canale suggerimenti non configurato. Chiedi a un amministratore di eseguire /setup-oryvex.", ephemeral=True)
    embed = discord.Embed(title=f"💡 {titolo}", description=idea[:4000], color=0x45A6A0)
    embed.add_field(name="Proposto da", value=interaction.user.mention)
    embed.set_footer(text="ORYVEX Suggestions • Vota con 👍 o 👎")
    message = await channel.send(embed=embed)
    await message.add_reaction("👍")
    await message.add_reaction("👎")
    with db() as con:
        con.execute("INSERT INTO suggestions (guild_id, message_id, title, idea, author_id, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (interaction.guild_id, message.id, titolo, idea, interaction.user.id, datetime.now(timezone.utc).isoformat()))
    await interaction.response.send_message(f"Il tuo suggerimento è stato pubblicato in {channel.mention}.", ephemeral=True)

@bot.tree.command(name="catalogo-oryvex", description="Mostra le pubblicazioni registrate.")
async def catalogo_oryvex(interaction: discord.Interaction):
    if not interaction.guild:
        return await interaction.response.send_message("Usa questo comando in un server.", ephemeral=True)
    with db() as con:
        rows = con.execute("SELECT id, title, genre, author, format FROM publications WHERE guild_id=? ORDER BY id DESC LIMIT 15",
                           (interaction.guild_id,)).fetchall()
    if not rows:
        return await interaction.response.send_message("Il catalogo è ancora vuoto.", ephemeral=True)
    embed = discord.Embed(title="📚 Catalogo ORYVEX", color=0x7770E8)
    for row in rows:
        embed.add_field(name=f"#{row['id']} • {row['title']}", value=f"{row['genre']} · {row['format']}\nAutore: {row['author']}", inline=False)
    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="statistiche-oryvex", description="Mostra le statistiche delle pubblicazioni e dei suggerimenti.")
async def statistiche_oryvex(interaction: discord.Interaction):
    if not interaction.guild:
        return await interaction.response.send_message("Usa questo comando in un server.", ephemeral=True)
    with db() as con:
        pubs = con.execute("SELECT COUNT(*) FROM publications WHERE guild_id=?", (interaction.guild_id,)).fetchone()[0]
        ideas = con.execute("SELECT COUNT(*) FROM suggestions WHERE guild_id=?", (interaction.guild_id,)).fetchone()[0]
    embed = discord.Embed(title="📊 KYVORA CORE • Statistiche ORYVEX", color=0x7770E8)
    embed.add_field(name="Pubblicazioni", value=str(pubs), inline=True)
    embed.add_field(name="Suggerimenti", value=str(ideas), inline=True)
    await interaction.response.send_message(embed=embed, ephemeral=True)

@setup_oryvex.error
async def setup_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        message = "Serve il permesso Amministratore per configurare i canali."
    else:
        message = "Si è verificato un errore durante la configurazione."
    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)

if not TOKEN:
    raise RuntimeError("Manca DISCORD_TOKEN: inseriscilo nelle variabili d'ambiente/Secrets, non nel codice.")
bot.run(TOKEN)

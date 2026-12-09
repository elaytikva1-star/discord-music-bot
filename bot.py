
import os
import asyncio
import re

import discord
from discord import app_commands
from discord.ext import commands

import spotipy
from spotipy.oauth2 import SpotifyClientCredentials
import yt_dlp


# Security: read secrets from GitHub environment
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")

if not DISCORD_TOKEN:
    raise RuntimeError("DISCORD_TOKEN is missing!")

spotify = None

if SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET:
    spotify = spotipy.Spotify(
        auth_manager=SpotifyClientCredentials(
            client_id=SPOTIFY_CLIENT_ID,
            client_secret=SPOTIFY_CLIENT_SECRET
        )
    )


# Discord bot setup
intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)


# YouTube audio setup
YDL_OPTIONS = {
    "format": "bestaudio/best",
    "quiet": True,
    "no_warnings": True,
    "noplaylist": True,
    "default_search": "ytsearch1"
}

FFMPEG_OPTIONS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn"
}


def get_song_info(query):
    # If the user sends a Spotify track link, get its details
    spotify_match = re.search(
        r"open\.spotify\.com/track/([A-Za-z0-9]+)",
        query
    )

    if spotify_match:
        if spotify is None:
            raise RuntimeError("Spotify credentials are missing!")

        track = spotify.track(spotify_match.group(1))
        artists = ", ".join(
            artist["name"] for artist in track["artists"]
        )
        query = f"{track['name']} {artists}"

    # Search YouTube for the song
    with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
        result = ydl.extract_info(
            f"ytsearch1:{query}",
            download=False
        )

        if not result or not result.get("entries"):
            raise RuntimeError("No song was found.")

        song = result["entries"][0]

        return song["url"], song["title"]


@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"Bot is online: {bot.user}")


# PLAY COMMAND
@bot.tree.command(name="play", description="Play a song")
@app_commands.describe(query="Song name or Spotify track link")
async def play(interaction: discord.Interaction, query: str):

    await interaction.response.defer()

    if not interaction.guild:
        await interaction.followup.send(
            "This command must be used in a server."
        )
        return

    if not interaction.user.voice:
        await interaction.followup.send(
            "You must join a voice channel first!"
        )
        return

    channel = interaction.user.voice.channel
    voice = interaction.guild.voice_client

    if voice is None:
        voice = await channel.connect()
    elif voice.channel != channel:
        await voice.move_to(channel)

    if voice.is_playing() or voice.is_paused():
        await interaction.followup.send(
            "A song is already playing. Use /skip first."
        )
        return

    try:
        url, title = await asyncio.to_thread(
            get_song_info, query
        )

        audio = discord.FFmpegPCMAudio(
            url,
            **FFMPEG_OPTIONS
        )

        voice.play(audio)

        await interaction.followup.send(
            f"🎵 Now playing: **{title}**"
        )

    except Exception as error:
        await interaction.followup.send(
            f"Could not play the song: {error}"
        )


# PAUSE COMMAND
@bot.tree.command(name="pause", description="Pause the music")
async def pause(interaction: discord.Interaction):

    voice = interaction.guild.voice_client

    if voice and voice.is_playing():
        voice.pause()
        await interaction.response.send_message("⏸️ Music paused!")
    else:
        await interaction.response.send_message("Nothing is playing.")


# RESUME COMMAND
@bot.tree.command(name="resume", description="Resume the music")
async def resume(interaction: discord.Interaction):

    voice = interaction.guild.voice_client

    if voice and voice.is_paused():
        voice.resume()
        await interaction.response.send_message("▶️ Music resumed!")
    else:
        await interaction.response.send_message("Music is not paused.")


# SKIP COMMAND
@bot.tree.command(name="skip", description="Skip the current song")
async def skip(interaction: discord.Interaction):

    voice = interaction.guild.voice_client

    if voice and (voice.is_playing() or voice.is_paused()):
        voice.stop()
        await interaction.response.send_message("⏭️ Song skipped!")
    else:
        await interaction.response.send_message("Nothing is playing.")


# STOP COMMAND
@bot.tree.command(name="stop", description="Stop the music")
async def stop(interaction: discord.Interaction):

    voice = interaction.guild.voice_client

    if voice:
        voice.stop()
        await interaction.response.send_message("⏹️ Music stopped!")
    else:
        await interaction.response.send_message("I'm not playing anything.")


# LEAVE COMMAND
@bot.tree.command(name="leave", description="Leave the voice channel")
async def leave(interaction: discord.Interaction):

    voice = interaction.guild.voice_client

    if voice:
        await voice.disconnect()
        await interaction.response.send_message("👋 Goodbye!")
    else:
        await interaction.response.send_message("I'm not in a voice channel.")


# START THE BOT
bot.run(DISCORD_TOKEN)

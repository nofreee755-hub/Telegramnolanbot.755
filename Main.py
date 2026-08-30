import os
import telebot
from telebot import types
from openai import OpenAI
from dotenv import load_dotenv
import threading

load_dotenv()

# --- CONFIGURATION ---
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
HF_TOKEN = os.getenv("HF_TOKEN")
bot = telebot.TeleBot(TOKEN)

# AI Client (HuggingFace Router)
client = OpenAI(baseURL="https://router.huggingface.co/v1", api_key=HF_TOKEN)

# Game State Storage (In-memory for MVP - use Redis for Production)
games = {} 

def get_word_list():
    # Load your dictionary file here
    with open("words.txt", "r") as f:
        return {line.strip().upper() for line in f}

VALID_WORDS = get_word_list()

class Game:
    def __init__(self):
        self.round = 0
        self.scores = {} # {user_id: {"name": name, "points": 0, "words": 0}}
        self.used_words = set()
        self.is_active = False

# --- COMMANDS ---

@bot.message_handler(commands=['start', 'game'])
def start_game(message):
    chat_id = message.chat.id
    games[chat_id] = Game()
    games[chat_id].is_active = True
    games[chat_id].round = 1
    bot.send_message(chat_id, "🎮 R8 — GAME STARTED!\n\nRound 1\n🔤 Find a 7-letter English word")

@bot.message_handler(commands=['ai', 'ask'])
def ai_ask(message):
    query = message.text.replace('/ai', '').replace('/ask', '').strip()
    if not query: return
    try:
        response = client.chat.completions.create(
            model="deepseek-ai/DeepSeek-V4-Flash-0731:novita",
            messages=[{"role": "user", "content": query}]
        )
        bot.reply_to(message, response.choices[0].message.content)
    except Exception as e:
        bot.reply_to(message, "AI is currently sleeping. 😴")

@bot.message_handler(func=lambda m: m.chat.id in games and games[m.chat.id].is_active)
def handle_game_input(message):
    game = games[message.chat.id]
    user_id = message.from_user.id
    name = message.from_user.first_name
    word = message.text.strip().upper()
    
    lengths = {1: 7, 2: 8, 3: 9}
    target_len = lengths.get(game.round, 0)
    
    if len(word) != target_len or word not in VALID_WORDS:
        return # Ignore invalid length or unknown words

    if word in game.used_words:
        bot.reply_to(message, "⚠️ WORD ALREADY USED!")
        return

    # Scoring
    points = (game.round + 6) * 10 + 5
    game.used_words.add(word)
    
    if user_id not in game.scores:
        game.scores[user_id] = {"name": name, "points": 0, "words": 0}
    
    game.scores[user_id]["points"] += points
    game.scores[user_id]["words"] += 1
    
    bot.reply_to(message, f"✅ VALID WORD!\n@{name} → {word}\n💯 +{points} points")

# Run bot
bot.infinity_polling()

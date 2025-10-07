import discord
from discord import app_commands
from discord.ext import commands
import random
import json
import os
from dotenv import load_dotenv

# --- CONFIG ---
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN_MISSKY")

intents = discord.Intents.default()
intents.message_content = True
intents.members = True  # Important pour get_member / fetch_member
bot = commands.Bot(command_prefix="/", intents=intents)
tree = bot.tree

# === GESTION DE L'ARGENT === #
DATA_FILE = "argent.json"

def load_data():
    if not os.path.exists(DATA_FILE):
        with open(DATA_FILE, "w") as f:
            json.dump({}, f)
    with open(DATA_FILE, "r") as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

def get_balance(user_id):
    data = load_data()
    return data.get(str(user_id), 1000)  # 1000$ par défaut

def set_balance(user_id, balance):
    data = load_data()
    data[str(user_id)] = balance
    save_data(data)

# ================== EVENTS ==================
@bot.event
async def on_ready():
    await tree.sync()
    print(f"✅ {bot.user} est prêt !")

    # Définit un statut "Abonne toi a Missky"
    activity = discord.Game(name="Abonne toi a Missky")
    await bot.change_presence(status=discord.Status.online, activity=activity)


# === BLACKJACK === #
class BlackjackView(discord.ui.View):
    def __init__(self, player, bet):
        super().__init__(timeout=60)
        self.player = player
        self.bet = bet
        self.deck = [2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10, 10, 11] * 4
        random.shuffle(self.deck)
        self.player_cards = [self.draw(), self.draw()]
        self.dealer_cards = [self.draw(), self.draw()]
        self.game_over = False

    def draw(self):
        return self.deck.pop()

    def value(self, cards):
        total = sum(cards)
        aces = cards.count(11)
        while total > 21 and aces:
            total -= 10
            aces -= 1
        return total

    async def update_message(self, interaction):
        player_value = self.value(self.player_cards)
        dealer_display = f"[{self.dealer_cards[0]}, ❓]" if not self.game_over else str(self.dealer_cards)
        dealer_value = self.value(self.dealer_cards) if self.game_over else "?"
        color = discord.Color.from_rgb(120, 0, 255)
        embed = discord.Embed(
            title="🎰 BLACKJACK – Casino Missky",
            description=f"**Mise :** {self.bet}$\n\n"
                        f"🧍‍♂️ **Tes cartes :** {self.player_cards} (Total : {player_value})\n"
                        f"🎩 **Croupier :** {dealer_display} (Total : {dealer_value})",
            color=color
        )
        embed.set_footer(text="Thème Fortnite • Missky Casino", icon_url="https://i.imgur.com/8l4cN2M.png")
        await interaction.response.edit_message(embed=embed, view=self)

    async def end_game(self, interaction):
        self.game_over = True
        player_value = self.value(self.player_cards)
        dealer_value = self.value(self.dealer_cards)

        while dealer_value < 17:
            self.dealer_cards.append(self.draw())
            dealer_value = self.value(self.dealer_cards)

        balance = get_balance(self.player.id)
        result = ""
        if player_value > 21:
            result = f"💀 Tu as dépassé 21 ! Tu perds {self.bet}$."
            balance -= self.bet
        elif dealer_value > 21 or player_value > dealer_value:
            result = f"🏆 Tu gagnes {self.bet * 2}$ !"
            balance += self.bet
        elif player_value == dealer_value:
            result = "🤝 Égalité, ta mise t'est rendue."
        else:
            result = f"💸 Le croupier gagne ! Tu perds {self.bet}$."
            balance -= self.bet

        set_balance(self.player.id, balance)
        color = discord.Color.from_rgb(180, 0, 255)
        embed = discord.Embed(
            title="🎰 Résultat du Blackjack",
            description=f"{result}\n\n🧍‍♂️ Tes cartes : {self.player_cards} ({player_value})\n"
                        f"🎩 Croupier : {self.dealer_cards} ({dealer_value})\n\n"
                        f"💰 Nouveau solde : {balance}$",
            color=color
        )
        embed.set_footer(text="Missky Casino • GG !", icon_url="https://i.imgur.com/8l4cN2M.png")
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="🃏 Tirer", style=discord.ButtonStyle.primary)
    async def hit(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.player:
            return await interaction.response.send_message("Ce n’est pas ta partie !", ephemeral=True)
        self.player_cards.append(self.draw())
        if self.value(self.player_cards) > 21:
            await self.end_game(interaction)
        else:
            await self.update_message(interaction)

    @discord.ui.button(label="✋ Rester", style=discord.ButtonStyle.secondary)
    async def stand(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.player:
            return await interaction.response.send_message("Ce n’est pas ta partie !", ephemeral=True)
        await self.end_game(interaction)

    @discord.ui.button(label="💰 Doubler", style=discord.ButtonStyle.success)
    async def double(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.player:
            return await interaction.response.send_message("Ce n’est pas ta partie !", ephemeral=True)
        self.bet *= 2
        self.player_cards.append(self.draw())
        await self.end_game(interaction)

    @discord.ui.button(label="❌ Quitter", style=discord.ButtonStyle.danger)
    async def quit(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user != self.player:
            return await interaction.response.send_message("Ce n’est pas ta partie !", ephemeral=True)
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(content="Partie annulée.", view=self)


# === COMMANDES === #
@tree.command(name="blackjack", description="🎰 Joue au Blackjack dans le casino Missky !")
@app_commands.describe(mise="Montant de ta mise")
async def blackjack(interaction: discord.Interaction, mise: int):
    balance = get_balance(interaction.user.id)
    if mise <= 0:
        return await interaction.response.send_message("La mise doit être positive !", ephemeral=True)
    if mise > balance:
        return await interaction.response.send_message("Tu n’as pas assez d’argent !", ephemeral=True)

    set_balance(interaction.user.id, balance - mise)
    view = BlackjackView(interaction.user, mise)
    color = discord.Color.from_rgb(100, 0, 255)
    embed = discord.Embed(
        title="🎮 Partie de Blackjack – Missky Casino",
        description=f"💵 **Mise :** {mise}$\nBonne chance, {interaction.user.mention} !",
        color=color
    )
    embed.set_footer(text="Missky & Fortnite Style", icon_url="https://i.imgur.com/8l4cN2M.png")
    await interaction.response.send_message(embed=embed, view=view)

@tree.command(name="argent", description="💰 Affiche ton solde d'argent au casino")
async def argent(interaction: discord.Interaction):
    balance = get_balance(interaction.user.id)
    embed = discord.Embed(
        title="💎 Solde Missky Casino",
        description=f"**{interaction.user.mention}** possède **{balance}$** 💸",
        color=discord.Color.from_rgb(0, 170, 255)
    )
    embed.set_footer(text="Fortnite x Missky", icon_url="https://i.imgur.com/8l4cN2M.png")
    await interaction.response.send_message(embed=embed)

# ================== LANCEMENT ==================
bot.run(TOKEN)

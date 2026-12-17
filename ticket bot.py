
import discord
from discord.ext import commands
from discord import app_commands
import re
import asyncio
import os

# ======================================
# CONFIGURATION
# ======================================

TOKEN = os.getenv("DISCORD_TOKEN")

GUILD_ID = 1563208003363020870
STAFF_ROLE_ID = 1563232146720686132

# ======================================
# INTENTS
# ======================================

intents = discord.Intents.default()

# ======================================
# CONFIGURATION DES TICKETS
# ======================================

TICKETS = {
    "buy": {
        "name": "Buy",
        "emoji": "🛒",
        "description": "Acheter un produit ou un service",
        "message": "Explique ce que tu souhaites acheter."
    },
    "support": {
        "name": "Support",
        "emoji": "🛠️",
        "description": "Obtenir de l'aide",
        "message": "Explique ton problème au staff."
    },
    "report": {
        "name": "Report",
        "emoji": "🚨",
        "description": "Signaler un membre",
        "message": "Explique ton signalement et joins tes preuves."
    }
}


# ======================================
# BOUTON FERMER UN TICKET
# ======================================

class TicketButtons(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Fermer le ticket",
        emoji="🔒",
        style=discord.ButtonStyle.danger,
        custom_id="ticket_close"
    )
    async def close(
        self,
        interaction: discord.Interaction,
        button: discord.ui.Button
    ):

        channel = interaction.channel

        if not isinstance(channel, discord.TextChannel):
            await interaction.response.send_message(
                "Salon invalide.",
                ephemeral=True
            )
            return

        match = re.fullmatch(
            r"ticket:(\d+):(buy|support|report)",
            channel.topic or ""
        )

        if not match:
            await interaction.response.send_message(
                "Ce salon n'est pas un ticket.",
                ephemeral=True
            )
            return

        owner_id = int(match.group(1))

        is_staff = (
            isinstance(interaction.user, discord.Member)
            and (
                interaction.user.guild_permissions.administrator
                or any(
                    role.id == STAFF_ROLE_ID
                    for role in interaction.user.roles
                )
            )
        )

        if interaction.user.id != owner_id and not is_staff:
            await interaction.response.send_message(
                "Tu ne peux pas fermer ce ticket.",
                ephemeral=True
            )
            return

        await interaction.response.send_message(
            "🔒 Ticket fermé dans 5 secondes."
        )

        await asyncio.sleep(5)

        try:
            await channel.delete(reason="Ticket fermé")
            print(f"Ticket {channel.name} fermé.")

        except discord.HTTPException as error:
            print("Erreur fermeture :", error)


# ======================================
# MENU BUY / SUPPORT / REPORT
# ======================================

class TicketSelect(discord.ui.Select):

    def __init__(self):

        options = [
            discord.SelectOption(
                label=data["name"],
                value=key,
                description=data["description"],
                emoji=data["emoji"]
            )
            for key, data in TICKETS.items()
        ]

        super().__init__(
            placeholder="Choisis ton ticket...",
            options=options,
            custom_id="ticket_select"
        )

    async def callback(self, interaction: discord.Interaction):

        guild = interaction.guild

        if guild is None:
            await interaction.response.send_message(
                "Utilise ce menu sur le serveur.",
                ephemeral=True
            )
            return

        ticket_type = self.values[0]
        data = TICKETS[ticket_type]

        staff_role = guild.get_role(STAFF_ROLE_ID)

        if staff_role is None:
            await interaction.response.send_message(
                "Rôle staff introuvable. Vérifie STAFF_ROLE_ID.",
                ephemeral=True
            )
            return

        # Vérifier les tickets déjà ouverts

        for channel in guild.text_channels:

            if channel.topic == (
                f"ticket:{interaction.user.id}:{ticket_type}"
            ):

                await interaction.response.send_message(
                    f"Tu as déjà un ticket : {channel.mention}",
                    ephemeral=True
                )
                return

        # Créer ou récupérer la catégorie

        category = discord.utils.get(
            guild.categories,
            name="Tickets"
        )

        if category is None:
            category = await guild.create_category("Tickets")

        # Nom du salon

        username = re.sub(
            r"[^a-z0-9-]",
            "-",
            interaction.user.name.lower()
        )[:35].strip("-") or "membre"

        # Permissions

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(
                view_channel=False
            ),

            interaction.user: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                attach_files=True,
                embed_links=True
            ),

            staff_role: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True
            )
        }

        bot_member = guild.me

        if bot_member:
            overwrites[bot_member] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                read_message_history=True,
                manage_channels=True
            )

        # Création du salon

        try:

            channel = await guild.create_text_channel(
                name=f"{ticket_type}-{username}",
                category=category,
                overwrites=overwrites,
                topic=f"ticket:{interaction.user.id}:{ticket_type}"
            )

        except discord.Forbidden:
            await interaction.response.send_message(
                "Le bot n'a pas les permissions nécessaires.",
                ephemeral=True
            )
            return

        except discord.HTTPException as error:
            print("Erreur création ticket :", error)

            await interaction.response.send_message(
                "Impossible de créer le ticket.",
                ephemeral=True
            )
            return

        # Embed du ticket

        embed = discord.Embed(
            title=f'{data["emoji"]} Ticket {data["name"]}',
            description=(
                f"Bienvenue {interaction.user.mention} !\n\n"
                f'{data["message"]}\n\n'
                "Le staff te répondra dès que possible."
            ),
            color=discord.Color.blurple()
        )

        embed.set_footer(
            text="Système de tickets"
        )

        await channel.send(
            content=f"{interaction.user.mention} | {staff_role.mention}",
            embed=embed,
            view=TicketButtons(),
            allowed_mentions=discord.AllowedMentions(
                users=True,
                roles=True
            )
        )

        await interaction.response.send_message(
            f"Ticket créé : {channel.mention}",
            ephemeral=True
        )


# ======================================
# PANNEAU DES TICKETS
# ======================================

class TicketPanel(discord.ui.View):

    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketSelect())


# ======================================
# BOT PRINCIPAL
# ======================================

class TicketBot(commands.Bot):

    async def setup_hook(self):

        # Enregistrer les boutons persistants

        self.add_view(TicketPanel())
        self.add_view(TicketButtons())

        # Synchroniser les commandes

        guild = discord.Object(id=GUILD_ID)

        self.tree.copy_global_to(guild=guild)

        await self.tree.sync(guild=guild)

        print("Commandes synchronisées !")


bot = TicketBot(
    command_prefix="!",
    intents=intents
)


# ======================================
# COMMANDE /TICKETS
# ======================================

@bot.tree.command(
    name="tickets",
    description="Afficher le panneau des tickets"
)
@app_commands.guild_only()
@app_commands.checks.has_permissions(administrator=True)
async def tickets(interaction: discord.Interaction):

    embed = discord.Embed(
        title="🎫 CENTRE DE TICKETS",
        description=(
            "Choisis une catégorie ci-dessous :\n\n"

            "🛒 **BUY**\n"
            "Acheter un produit ou un service.\n\n"

            "🛠️ **SUPPORT**\n"
            "Demander de l'aide au staff.\n\n"

            "🚨 **REPORT**\n"
            "Signaler un membre ou un joueur.\n\n"

            "Sélectionne une option dans le menu."
        ),
        color=discord.Color.blurple()
    )

    embed.set_footer(
        text="Système de tickets"
    )

    await interaction.response.send_message(
        embed=embed,
        view=TicketPanel()
    )


# ======================================
# GESTION DES ERREURS
# ======================================

@tickets.error
async def tickets_error(
    interaction: discord.Interaction,
    error: app_commands.AppCommandError
):

    if isinstance(error, app_commands.MissingPermissions):

        message = "Tu dois être administrateur."

    else:

        message = "Une erreur est survenue. Regarde la console."

        print("Erreur commande :", repr(error))

    if interaction.response.is_done():

        await interaction.followup.send(
            message,
            ephemeral=True
        )

    else:

        await interaction.response.send_message(
            message,
            ephemeral=True
        )


# ======================================
# DEMARRAGE DU BOT
# ======================================

@bot.event
async def on_ready():

    print("================================")
    print(f"Bot connecté : {bot.user}")
    print("Système BUY / SUPPORT / REPORT actif !")
    print("Bot opérationnel 24h/24 si hébergé.")
    print("================================")


# ======================================
# LANCEMENT
# ======================================

if __name__ == "__main__":

    if not TOKEN:
        raise ValueError(
            "DISCORD_TOKEN est manquant dans les variables d'environnement."
        )

    bot.run(TOKEN)

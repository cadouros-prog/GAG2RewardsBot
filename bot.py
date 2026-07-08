import discord
from discord.ext import commands
import json
import os
from datetime import datetime, timezone

TOKEN = os.environ["TOKEN"]

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

invite_cache = {}


def load_file(name):
    if os.path.exists(name):
        with open(name, "r") as f:
            return json.load(f)
    return {}


def save_file(name, data):
    with open(name, "w") as f:
        json.dump(data, f, indent=4)


user_invites = {int(k): v for k, v in load_file("invites.json").items()}
total_invites = {int(k): v for k, v in load_file("total_invites.json").items()}
invited_users = {int(k): int(v) for k, v in load_file("invited_users.json").items()}
user_history = {int(k): v for k, v in load_file("user_history.json").items()}


def save_data():
    save_file("invites.json", user_invites)
    save_file("total_invites.json", total_invites)
    save_file("invited_users.json", invited_users)
    save_file("user_history.json", user_history)


@bot.event
async def on_ready():
    print(f"{bot.user} is online!")

    for guild in bot.guilds:
        invite_cache[guild.id] = await guild.invites()


@bot.event
async def on_member_join(member):
    guild = member.guild

    old_invites = invite_cache.get(guild.id, [])
    new_invites = await guild.invites()

    used_invite = None

    for new in new_invites:
        for old in old_invites:
            if new.code == old.code and new.uses > old.uses:
                used_invite = new
                break

    invite_cache[guild.id] = new_invites

    if used_invite is None:
        return

    inviter = used_invite.inviter.id

    account_age = datetime.now(timezone.utc) - member.created_at
    possible_alt = account_age.days < 2

    already_seen = member.id in invited_users

    invited_users[member.id] = inviter

    if member.id not in user_history:
        user_history[member.id] = {
            "left": 0,
            "rejoins": 0,
            "possible_alt": possible_alt
        }
    else:
        user_history[member.id]["rejoins"] += 1

    # Only give a reward invite if this person was not already counted
    if not already_seen:
        user_invites[inviter] = user_invites.get(inviter, 0) + 1
        total_invites[inviter] = total_invites.get(inviter, 0) + 1

    save_data()

    print(f"{member} joined from {used_invite.inviter}")


@bot.event
async def on_member_remove(member):

    if member.id in invited_users:

        inviter = invited_users[member.id]

        if user_invites.get(inviter, 0) > 0:
            user_invites[inviter] -= 1

        if member.id in user_history:
            user_history[member.id]["left"] = (
                user_history[member.id].get("left", 0) + 1
            )

        save_data()

        print(f"{member} left")


@bot.command()
async def panel(ctx):

    view = discord.ui.View()

    button = discord.ui.Button(
        label="📩 Check Invites",
        style=discord.ButtonStyle.green
    )

    async def callback(interaction):

        count = user_invites.get(interaction.user.id, 0)

        await interaction.response.send_message(
            f"📩 You have **{count} valid invites**.",
            ephemeral=True
        )

    button.callback = callback
    view.add_item(button)

    embed = discord.Embed(
        title="✅ Check Your Invites",
        description="Click the button below to check your invites count.\n\n🍭 Only users who join with your invite link and stay in the server will count",
        color=0x57F287
    )

    await ctx.send(embed=embed, view=view)


@bot.command()
@commands.has_permissions(administrator=True)
async def invites(ctx, member: discord.Member):

    valid = user_invites.get(member.id, 0)
    total = total_invites.get(member.id, 0)

    left = 0
    rejoins = 0
    alts = 0

    for user_id, inviter in invited_users.items():

        if inviter == member.id:

            data = user_history.get(user_id, {})

            left += data.get("left", 0)
            rejoins += data.get("rejoins", 0)

            if data.get("possible_alt"):
                alts += 1

    await ctx.send(
        f"📊 **Invite Data for {member.mention}**\n\n"
        f"🎁 Claimable Invites: **{valid}**\n"
        f"👥 Total Invited: **{total}**\n"
        f"🚪 Left Server: **{left}**\n"
        f"🔄 Rejoins: **{rejoins}**\n"
        f"⚠️ Possible Alts: **{alts}**"
    )


@bot.command()
@commands.has_permissions(administrator=True)
async def resetinvites(ctx, member: discord.Member):

    user_invites[member.id] = 0

    # Reset stats but keep invited_users memory
    for user_id, inviter in invited_users.items():

        if inviter == member.id:

            if user_id in user_history:
                user_history[user_id]["left"] = 0
                user_history[user_id]["rejoins"] = 0
                user_history[user_id]["possible_alt"] = False

    save_data()

    await ctx.send(
        f"✅ Reset reward stats for {member.mention}.\n"
        f"⚠️ Invite history was kept to prevent farming."
    )


bot.run(TOKEN)
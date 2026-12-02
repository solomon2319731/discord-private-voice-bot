from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

import discord
from discord import app_commands
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("private_voice_bot")

DATA_FILE = Path(os.getenv("DATA_FILE", "data/settings.json"))
DEFAULT_DELAY = 2


def load_settings() -> dict[str, Any]:
    if not DATA_FILE.exists():
        return {"guilds": {}}
    try:
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        log.exception("설정 파일을 읽을 수 없습니다: %s", DATA_FILE)
        return {"guilds": {}}


def save_settings(data: dict[str, Any]) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = DATA_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(DATA_FILE)


settings = load_settings()
intents = discord.Intents.default()
intents.guilds = True
intents.members = True
intents.voice_states = True


class PrivateRoomClient(discord.Client):
    def __init__(self) -> None:
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)


bot = PrivateRoomClient()


def guild_config(guild_id: int) -> dict[str, Any]:
    return settings.setdefault("guilds", {}).setdefault(str(guild_id), {"trigger_channel_id": None, "delay": DEFAULT_DELAY, "rooms": {}})


def room_owner(channel: discord.VoiceChannel) -> int | None:
    owner_id = guild_config(channel.guild.id).get("rooms", {}).get(str(channel.id))
    return int(owner_id) if owner_id is not None else None


async def owner_check(interaction: discord.Interaction) -> discord.VoiceChannel | None:
    channel = interaction.channel
    if not isinstance(channel, discord.VoiceChannel):
        await interaction.response.send_message("개인 음성방의 채팅에서 사용해 주세요.", ephemeral=True)
        return None
    if room_owner(channel) != interaction.user.id:
        await interaction.response.send_message("이 패널은 방을 만든 사람만 사용할 수 있어요.", ephemeral=True)
        return None
    return channel


class LimitModal(discord.ui.Modal, title="방 인원 제한"):
    limit = discord.ui.TextInput(label="최대 인원 (0은 제한 없음)", placeholder="예: 5", min_length=1, max_length=2)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        channel = await owner_check(interaction)
        if channel is None:
            return
        try:
            value = int(self.limit.value)
            if value < 0 or value > 99:
                raise ValueError
        except ValueError:
            await interaction.response.send_message("0부터 99까지 숫자로 입력해 주세요.", ephemeral=True)
            return
        await channel.edit(user_limit=value, reason="개인방 패널: 인원 제한 변경")
        await interaction.response.send_message(f"인원 제한을 {'없음' if value == 0 else f'{value}명'}으로 설정했어요.", ephemeral=True)


class RenameModal(discord.ui.Modal, title="개인방 이름 변경"):
    name = discord.ui.TextInput(label="새 방 이름", min_length=1, max_length=100)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        channel = await owner_check(interaction)
        if channel is None:
            return
        await channel.edit(name=self.name.value.strip(), reason="개인방 패널: 이름 변경")
        await interaction.response.send_message("방 이름을 변경했어요.", ephemeral=True)


class TargetActionView(discord.ui.View):
    def __init__(self, action: str):
        super().__init__(timeout=60)
        self.action = action

    @discord.ui.select(cls=discord.ui.UserSelect, placeholder="대상 유저 선택", min_values=1, max_values=1)
    async def choose_user(self, interaction: discord.Interaction, select: discord.ui.UserSelect) -> None:
        channel = await owner_check(interaction)
        if channel is None:
            return
        target = select.values[0]
        if target.id == interaction.user.id:
            await interaction.response.send_message("본인에게는 이 조치를 적용할 수 없어요.", ephemeral=True)
            return
        member = interaction.guild.get_member(target.id) if interaction.guild else None
        if member is None:
            await interaction.response.send_message("이 서버에서 유저를 찾을 수 없어요.", ephemeral=True)
            return
        try:
            if self.action in ("mute", "unmute", "deafen", "undeafen"):
                if member.voice is None or member.voice.channel != channel:
                    await interaction.response.send_message("해당 유저가 이 방에 들어와 있지 않아요.", ephemeral=True)
                    return
                if self.action in ("mute", "unmute"):
                    await member.edit(mute=self.action == "mute", reason="개인방 소유자 패널 조치")
                    result = "서버 마이크 음소거" if self.action == "mute" else "서버 마이크 음소거 해제"
                else:
                    await member.edit(deafen=self.action == "deafen", reason="개인방 소유자 패널 조치")
                    result = "서버 헤드셋 음소거" if self.action == "deafen" else "서버 헤드셋 음소거 해제"
            else:
                overwrite = channel.overwrites_for(member)
                overwrite.connect = self.action == "unblock"
                await channel.set_permissions(member, overwrite=overwrite, reason="개인방 소유자 패널 조치")
                result = "입장 차단" if self.action == "block" else "입장 차단 해제"
            await interaction.response.send_message(f"{member.display_name}님: {result} 완료.", ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message("봇 권한이 부족해요. 봇 역할에 채널 관리와 멤버 음소거 권한을 확인해 주세요.", ephemeral=True)
        except discord.HTTPException:
            log.exception("유저 조치 실패")
            await interaction.response.send_message("Discord 요청에 실패했어요. 잠시 후 다시 시도해 주세요.", ephemeral=True)


ACTIONS = {
    "mute": "마이크 음소거", "unmute": "마이크 음소거 해제",
    "deafen": "헤드셋 음소거", "undeafen": "헤드셋 음소거 해제",
    "block": "입장 차단", "unblock": "입장 차단 해제",
}


class ActionSelect(discord.ui.Select):
    def __init__(self):
        super().__init__(placeholder="유저 관리 기능 선택", min_values=1, max_values=1,
                         custom_id="private_room:action_select",
                         options=[discord.SelectOption(label=label, value=value) for value, label in ACTIONS.items()])

    async def callback(self, interaction: discord.Interaction) -> None:
        channel = await owner_check(interaction)
        if channel is None:
            return
        await interaction.response.send_message("조치할 유저를 선택해 주세요.", view=TargetActionView(self.values[0]), ephemeral=True)


class ControlPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(ActionSelect())

    @discord.ui.button(label="인원 제한", style=discord.ButtonStyle.primary, custom_id="private_room:limit", row=0)
    async def limit(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        if await owner_check(interaction):
            await interaction.response.send_modal(LimitModal())

    @discord.ui.button(label="이름 변경", style=discord.ButtonStyle.secondary, custom_id="private_room:rename", row=0)
    async def rename(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        if await owner_check(interaction):
            await interaction.response.send_modal(RenameModal())

    @discord.ui.button(label="방 잠금", style=discord.ButtonStyle.danger, custom_id="private_room:lock", row=0)
    async def lock(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        channel = await owner_check(interaction)
        if channel is None:
            return
        overwrite = channel.overwrites_for(channel.guild.default_role)
        overwrite.connect = False
        await channel.set_permissions(channel.guild.default_role, overwrite=overwrite, reason="개인방 잠금")
        await interaction.response.send_message("방을 잠갔어요. 현재 입장자는 유지됩니다.", ephemeral=True)

    @discord.ui.button(label="방 잠금 해제", style=discord.ButtonStyle.success, custom_id="private_room:unlock", row=0)
    async def unlock(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        channel = await owner_check(interaction)
        if channel is None:
            return
        overwrite = channel.overwrites_for(channel.guild.default_role)
        overwrite.connect = None
        await channel.set_permissions(channel.guild.default_role, overwrite=overwrite, reason="개인방 잠금 해제")
        await interaction.response.send_message("서버 기본 입장 권한을 복구했어요.", ephemeral=True)


async def create_room(member: discord.Member, trigger: discord.VoiceChannel) -> discord.VoiceChannel:
    config = guild_config(member.guild.id)
    display = member.display_name.strip() or member.name
    room_name = f"{display}님의 개인 방"[:100]
    channel = await member.guild.create_voice_channel(
        name=room_name,
        category=trigger.category,
        bitrate=min(trigger.bitrate, member.guild.bitrate_limit),
        user_limit=0,
        overwrites=None,
        reason=f"{member}님의 자동 개인방 생성",
    )
    config["rooms"][str(channel.id)] = member.id
    save_settings(settings)
    embed = discord.Embed(title=f"{room_name} 관리 패널", description="아래 버튼과 메뉴로 개인방을 관리하세요. 이 패널은 방 소유자만 사용할 수 있습니다.", color=discord.Color.blurple())
    embed.add_field(name="가능한 기능", value="인원 제한 · 이름 변경 · 방 잠금/해제 · 유저 마이크/헤드셋 음소거 · 입장 차단/해제", inline=False)
    try:
        await channel.send(embed=embed, view=ControlPanel())
    except (discord.Forbidden, discord.HTTPException):
        log.warning("음성방 채팅에 패널을 게시하지 못했습니다: channel=%s", channel.id)
    return channel


async def delete_empty_room(channel: discord.VoiceChannel) -> None:
    if channel.members:
        return
    config = guild_config(channel.guild.id)
    try:
        await channel.delete(reason="입장 대기 중 유저가 떠나 빈 개인방 자동 정리")
    except discord.NotFound:
        pass
    except discord.Forbidden:
        log.exception("빈 개인방 삭제 권한이 없습니다: %s", channel.id)
        return
    config["rooms"].pop(str(channel.id), None)
    save_settings(settings)


@bot.event
async def on_ready() -> None:
    if not getattr(bot, "_private_room_view_registered", False):
        bot.add_view(ControlPanel())
        bot._private_room_view_registered = True
    try:
        synced = await bot.tree.sync()
        log.info("로그인 완료: %s (%s), 명령어 %d개 동기화", bot.user, bot.user.id if bot.user else "?", len(synced))
    except discord.HTTPException:
        log.exception("슬래시 명령어 동기화 실패")


@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState) -> None:
    config = guild_config(member.guild.id)
    if after.channel and after.channel.id == config.get("trigger_channel_id") and (before.channel is None or before.channel.id != after.channel.id):
        try:
            room = await create_room(member, after.channel)
            delay = max(0, min(60, int(config.get("delay", DEFAULT_DELAY))))
            if delay:
                import asyncio
                await asyncio.sleep(delay)
            if member.voice and member.voice.channel == after.channel:
                await member.move_to(room, reason="자동 개인 음성방 이동")
            else:
                await delete_empty_room(room)
        except discord.Forbidden:
            log.exception("개인방 생성/이동 권한이 없습니다. guild=%s", member.guild.id)
            if "room" in locals():
                await delete_empty_room(room)
        except discord.HTTPException:
            log.exception("개인방 생성/이동 실패. guild=%s", member.guild.id)
            if "room" in locals():
                await delete_empty_room(room)

    if before.channel and before.channel.id in config.get("rooms", {}) and len(before.channel.members) == 0:
        channel_id = str(before.channel.id)
        try:
            await before.channel.delete(reason="개인방에 남은 유저가 없어 자동 삭제")
        except discord.NotFound:
            pass
        except discord.Forbidden:
            log.exception("빈 개인방 삭제 권한이 없습니다: %s", channel_id)
        config["rooms"].pop(channel_id, None)
        save_settings(settings)


@bot.tree.command(name="방생성설정", description="개인방 생성용 입장 음성 채널과 이동 대기 시간을 설정합니다.")
@app_commands.describe(음성채널="유저가 입장하면 개인방을 만들 음성 채널", 이동대기초="개인방 생성 후 이동까지 기다릴 시간 (0~60초)")
@app_commands.checks.has_permissions(manage_guild=True)
async def set_room_settings(interaction: discord.Interaction, 음성채널: discord.VoiceChannel, 이동대기초: app_commands.Range[int, 0, 60] = DEFAULT_DELAY) -> None:
    if interaction.guild is None:
        await interaction.response.send_message("서버에서만 사용할 수 있어요.", ephemeral=True)
        return
    config = guild_config(interaction.guild.id)
    config["trigger_channel_id"] = 음성채널.id
    config["delay"] = 이동대기초
    save_settings(settings)
    await interaction.response.send_message(f"설정 완료! {음성채널.mention} 입장 시 개인방을 만들고 {이동대기초}초 후 이동합니다.", ephemeral=True)


@bot.tree.command(name="개인방패널", description="현재 개인방에 관리 패널을 다시 게시합니다.")
async def repost_panel(interaction: discord.Interaction) -> None:
    channel = await owner_check(interaction)
    if channel is None:
        return
    embed = discord.Embed(title=f"{channel.name} 관리 패널", description="아래 버튼과 메뉴로 개인방을 관리하세요.", color=discord.Color.blurple())
    await channel.send(embed=embed, view=ControlPanel())
    await interaction.response.send_message("패널을 다시 게시했어요.", ephemeral=True)


@set_room_settings.error
async def set_room_settings_error(interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
    if isinstance(error, app_commands.MissingPermissions):
        message = "이 명령어는 서버 관리 권한이 있어야 사용할 수 있어요."
    else:
        log.exception("설정 명령어 처리 오류", exc_info=error)
        message = "설정 중 오류가 발생했어요. 봇 권한과 입력값을 확인해 주세요."
    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


if __name__ == "__main__":
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise SystemExit("DISCORD_TOKEN 환경변수를 .env에 설정해 주세요.")
    bot.run(token, log_handler=None)

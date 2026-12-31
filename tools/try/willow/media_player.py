"""Invented speakers and screens for trying the real connection."""
from datetime import datetime, timezone

from homeassistant.components.media_player import MediaPlayerEntity, MediaPlayerEntityFeature as F, MediaPlayerState as State

from . import Thing, mine


class Player(Thing, MediaPlayerEntity):
    def begin(self, state, a):
        self._attr_supported_features = F.TURN_ON | F.TURN_OFF | F.PLAY | F.PAUSE | F.NEXT_TRACK | F.PREVIOUS_TRACK | F.VOLUME_SET | F.SEEK
        if ".demo_tv_" in self.entity_id:
            self._attr_supported_features |= F.SELECT_SOURCE
            self._attr_source_list = ["HDMI 1", "HDMI 2"]
            self._attr_source = "HDMI 1"
        else:
            self._attr_supported_features |= F.GROUPING
            self._attr_group_members = [self.entity_id]
        self._attr_volume_level = .3
        self._attr_state = State.PAUSED
        self._attr_media_duration = 240
        self._attr_media_position = 0
        self._attr_media_position_updated_at = datetime.now(timezone.utc)
        self._attr_media_title = "The orchard"

    def change(self, state):
        now = datetime.now(timezone.utc)
        if self._attr_state == State.PLAYING:
            elapsed = (now - self._attr_media_position_updated_at).total_seconds()
            self._attr_media_position = (self._attr_media_position + elapsed) % self._attr_media_duration
        self._attr_media_position_updated_at = now
        self._attr_state = state
        self.async_write_ha_state()

    async def async_turn_on(self): self.change(State.PAUSED)
    async def async_turn_off(self): self.change(State.OFF)
    async def async_media_play(self): self.change(State.PLAYING)
    async def async_media_pause(self): self.change(State.PAUSED)

    async def async_media_seek(self, position):
        self._attr_media_position = position
        self._attr_media_position_updated_at = datetime.now(timezone.utc)
        self.async_write_ha_state()

    async def async_media_next_track(self):
        self._attr_media_title = "In the hills" if self._attr_media_title == "The orchard" else "The orchard"
        await self.async_media_seek(0)

    async_media_previous_track = async_media_next_track

    async def async_set_volume_level(self, volume):
        self._attr_volume_level = volume
        self.async_write_ha_state()

    async def async_select_source(self, source):
        self._attr_source = source
        self.async_write_ha_state()

    def group(self, ids):
        for i in ids:
            p = self.players[i]
            p._attr_group_members = ids
            p.async_write_ha_state()

    async def async_join_players(self, group_members):
        self.group(list(dict.fromkeys(self._attr_group_members + group_members)))

    async def async_unjoin_player(self):
        self.group([i for i in self._attr_group_members if i != self.entity_id])
        self.group([self.entity_id])


async def async_setup_platform(hass, config, add, info=None):
    # The demo supplies no player states in devices.json.
    names = "tv_living tv_family music_living music_kitchen music_garden_room music_study music_bath music_bedroom music_nora music_theo music_ivy music_terrace music_pool"
    rows = mine(hass, "media_player") or [("media_player.demo_" + name, "paused", {}) for name in names.split()]
    players = {e: Player(e, state, a) for e, state, a in rows}
    for p in players.values():
        p.players = players
    add(list(players.values()))

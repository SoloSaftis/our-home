"""The invented cameras show the drawn pictures of Willow House from docs/pictures."""
from pathlib import Path

from homeassistant.components.camera import Camera, CameraEntityFeature

from . import Thing, mine

SHOWS = {"front": "front-dusk", "drive": "front-dusk", "bell_door": "front-dusk", "bell_gate": "front-dusk", "back": "terrace-night", "pool": "pool-evening"}


class Still(Thing, Camera):
    def __init__(self, *args):
        Camera.__init__(self)
        Thing.__init__(self, *args)
        self.content_type = "image/webp"
        self.file = Path(__file__).parent / "pictures" / (SHOWS.get(self.entity_id.split(".demo_")[1], "living-room") + ".webp")

        if self.entity_id == "camera.demo_pool":  # home-assistant.sh sends a moving picture there
            self._attr_supported_features = CameraEntityFeature.STREAM

    async def stream_source(self): return "http://127.0.0.1:8555/live.ts" if self.entity_id == "camera.demo_pool" else None

    async def async_camera_image(self, width=None, height=None): return await self.hass.async_add_executor_job(self.file.read_bytes)


async def async_setup_platform(hass, config, add, info=None):
    add([Still(*q) for q in mine(hass, "camera")])

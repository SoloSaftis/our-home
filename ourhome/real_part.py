"""What every part of a real home has. See real.py, which owns the parts and calls these."""


class Part:
    parts = set()  # the keys of the home file that this part understands

    def __init__(self, real): self.real, self.home, self.data = real, real.home, real.home.data

    def names(self):
        """Every entity this part uses, and where it stands in the home file, in words. Only these can be read or changed."""
        return {}

    def poll(self, t, now, was):
        """After every look, every 3 seconds, with the lock held: no questions to Home Assistant here. now and was: entity -> {state, attributes}."""

    def slow(self):
        """At the start and then each minute, in its own thread: questions through self.real.link are allowed here."""

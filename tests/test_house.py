"""The house must be one that could be built and lived in."""
import copy
import json
import unittest
from pathlib import Path

from ourhome.building import box, faults, front, on

FILE = json.loads((Path(__file__).resolve().parent.parent / "home.json").read_text(encoding="utf8"))
ROOMS = lambda d: {r["id"]: r for f in d["floors"] for r in f["rooms"]}


class House(unittest.TestCase):
    def test_the_house_could_be_built(self):
        self.assertEqual(faults(FILE), [])

    def found(self, change, words):
        d = copy.deepcopy(FILE)
        change(ROOMS(d), d)
        self.assertTrue(any(words in f for f in faults(d)), (words, faults(d)))

    def test_each_mistake_is_seen(self):
        put = lambda r, room, kind, at: next(q for q in r[room]["furniture"] if q["kind"] == kind).update(at=at)
        self.found(lambda r, d: r["conservatory"].pop("beams"), "bare glass")
        self.found(lambda r, d: r["balcony"].update(posts=[[13.25, 15.25], [19, 15.25], [21.85, 15.25]]), "post stands in the view")
        self.found(lambda r, d: r["balcony"].update(posts=[[13.25, 15.25]]), "has no post")
        self.found(lambda r, d: put(r, "living_room", "sofa", [21, 8]), "doorway")
        self.found(lambda r, d: put(r, "living_room", "sofa", [15.95, 9.0]), "too close in front")
        self.found(lambda r, d: put(r, "room_theo", "bed", [8, 6.5]), "a door hits")
        self.found(lambda r, d: next(q for q in r["front_hall"]["furniture"] if q["kind"] == "stairs").pop("rails"), "handrail")
        self.found(lambda r, d: next(q for q in r["pool"]["furniture"] if q["kind"] == "steps").update(rails=["left"]), "handrail")
        self.found(lambda r, d: r["terrace"].pop("poles"), "nothing to hang from")
        self.found(lambda r, d: r["terrace"]["furniture"][0].update(at=[14, 24]), "dining table")
        self.found(lambda r, d: d["rain"].pop(0), "no way to a drain")
        self.found(lambda r, d: d["rain"][0]["pipes"].append([8, 11.4]), "crosses a window or door")
        self.found(lambda r, d: r["room_ivy"].update(windows=[]), "without a window")
        self.found(lambda r, d: r["bath_nora"].update(doors=[]), "without its own bathroom")
        self.found(lambda r, d: r["laundry"].update(doors=[]), "no way in")
        self.found(lambda r, d: d["cameras"][0].update(at=[18.05, 11.5]), "inside the wall")
        self.found(lambda r, d: d["cameras"][0].update(at=[14, 8]), "fixed to nothing")
        self.found(lambda r, d: d["doorbells"][1].update(height=1.9), "within reach")
        self.found(lambda r, d: d["media"][3].update(at=[[12, 10.4, .9, 0]]), "stands on nothing")
        self.found(lambda r, d: d["media"][3].update(at=[[6.86, 11.36, .9, 0]]), "stands on nothing")
        self.found(lambda r, d: put(r, "kitchen", "stove", [6.585, 9.4]), "over the sink")
        self.found(lambda r, d: put(r, "kitchen", "plant", [12.55, 10.85]), "go through the wall")

    def test_four_bedrooms_of_a_fair_size(self):
        beds = [r for r in ROOMS(FILE).values() if r["kind"] == "bed"]
        self.assertGreaterEqual(len(beds), 4)
        for r in beds:
            xs, ys = [p[0] for p in r["shape"]], [p[1] for p in r["shape"]]
            self.assertGreater((max(xs) - min(xs) - .12) * (max(ys) - min(ys) - .12), 12, r["id"])
            self.assertTrue(r.get("heating"), r["id"])
            self.assertLessEqual({"bed"}, {q["kind"] for q in r["furniture"]})

    def test_front_and_box(self):
        q = {"kind": "sofa", "at": [0, 0], "size": [2, 1]}
        self.assertEqual(front(q, 1), [0, 1, 2, 2])
        self.assertEqual([round(v, 6) for v in box({**q, "turn": 90})], [.5, -.5, 1.5, 1.5])
        self.assertEqual([round(v, 6) for v in front({**q, "turn": 180}, 1)], [0, -1, 2, 0])
        self.assertAlmostEqual(on([1, 0], [0, 0], [4, 0]), 1)


if __name__ == "__main__":
    unittest.main()

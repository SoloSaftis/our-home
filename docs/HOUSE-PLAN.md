# The plan of Willow House

Willow House is invented. This page tells how the house was planned, what was chosen and how the plan was checked. Everything in the app is drawn from the same file, `home.json`.

![Both floors and the plot](pictures/house-plan.webp)

## What the family needs

Two parents and three children. Every bedroom has its own bathroom behind its own door. A place for coats and shoes, a kitchen and a living room towards the terrace and the pool, a utility room between the garage and the kitchen, an office, a guest toilet and a family room with the big screen.

## Three layouts

| | A. Stretch the old upper floor | B. Two rows with a landing between | C. A wing for the children over the garage |
|---|---|---|---|
| Bedrooms with own bathroom | 4, one bathroom without a window | 4, all bathrooms with a window | 4, all with a window |
| Outer walls above walls | No, one stands in the middle of the garage | Yes | Yes, but the garage needs heavier walls |
| Pipes | In four places | In three places: north, south, and the main bathroom | In four places |
| Way from the stairs to the farthest bed | Short | Short, about 12 m | Long, through a corridor |
| Light in the kitchen and living room | As before | As before, the kitchen has open sky | As before |
| From outside | Heavy on top | White house, lower office in front, garage beside | Long, hides the garden from the drive |

**B was chosen.** One wall runs straight through the house on both floors, 6.4 m from the front. Rooms lie on both sides of it, and it carries the floor above. The office is one storey, so the front is not a plain box. The upper floor covers the front door, so guests stand dry.

## The checks

| Check | Result |
|---|---|
| Children's rooms | Ivy 14.9 m², Theo 15.5 m², Nora 15.0 m², measured to the middle of the walls. About 13.5 to 14 m² of floor |
| Main bedroom | 29.5 m², with walk-in wardrobe and a bathroom with bath, shower and two basins |
| Window in every bedroom | Yes. Theo to the south, Ivy to the north, Nora to the balcony, the main bedroom to the east and the balcony |
| Doors | Each opens into its own room and hits nothing |
| Walking | Every room can be reached from the stairs. The landing is at least 1.2 m wide |
| Stairs | 17 rises of 18 cm, 25 cm deep, 1.1 m wide. The opening above is as long as the stairs, so nobody hits their head. 1.2 m free floor at both ends. Handrail on both sides |
| Walls above walls | All outer walls of the upper floor stand on walls below, or on the 2.8 m beam over the front door |
| Balcony | Two posts at the corners and a deep steel beam. No post stands in front of a seat, a door or the steps |
| Pipes | Ivy's bathroom is above the guest toilet. Theo's and Nora's bathrooms share one wall with pipes and stand beside the laundry, above the kitchen. The main bathroom has its own pipe in the east wall |
| Way out in a fire | Stairs straight to the front door. Second way: Nora and the parents over the balcony, Theo and Ivy through their windows, 3.1 m above the ground, where the fire service can reach them |
| Sun on the panels | The panels lie on the highest roof and lean south. Nothing is higher |
| Lamps under the glass roof | They hang from steel beams |
| Rain | Every roof falls to a gutter and a downpipe. None crosses a window or a door. The garage roof fills the rain barrel for the kitchen garden |

Most of these are tests too. `ourhome/building.py` looks for things that could not stand, hang, open or be walked past, and `tests/test_house.py` runs it. After a change in `home.json`, draw the plan again with `tools/draw_plan.py`.

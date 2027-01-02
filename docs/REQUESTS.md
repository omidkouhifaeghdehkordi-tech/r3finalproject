# Requests in words

Until now each problem had a fixed goal. With `--request` somebody tells Tiago what to do, and Tiago makes its own goal from that:

```bash
./scripts/run_bt_problem9.sh --visualize --delay 0.02 --playback fast --request "bring me something cold to drink"
```

The number of the problem only says which kitchen Tiago is in. **There is no language model in it.** Tiago knows a fixed list of words, and the ontology knows what they mean.

## From words to a run

"Put away everything fragile" in Problem 9:

| Step | Result | Who does it |
| --- | --- | --- |
| Action and things | `put away`, `everything fragile` | Tables `ACTIONS` and `THINGS` in `scripts/understand_request.py` |
| Things as a class | `MovableObject and FragileItem` | The same table |
| Which objects are that? | `glass_1`, because glass is a fragile material | Ontology, HermiT |
| Where do they belong? | `dishwasher_rack`, because the glass is used and dishwasher safe | Ontology, HermiT |
| Goal | `(sorted_at glass_1 dishwasher_rack)`, both doors closed and the hand empty at the end | `understand_request.py` |
| Plan | 10 steps, opens the dishwasher first | Fast Downward |
| Tree and run | Built from the plan | `build_tree.py`, the same SubTrees as always |

Nobody tells Tiago what is fragile. The file of the kitchen only says that the glass is made of ordinary glass.

Tiago first says what it understood: "I understand. I take the drinking glass to the dishwasher rack."

## What it understands

| | Words |
| --- | --- |
| Actions | put away, take away, sort, clear away, tidy; recycle, throw away; wash; bring me, give me, get me, serve; wipe, clean |
| Things | everything, can, bottle, glass, drink, dishes |
| Of which kind | fragile, heavy, light, blocked, used, unused, cold, full, broken, intact, single-use, reusable, recyclable |
| Made of | glass, plastic, metal, aluminium |
| Where | on the island, in the fridge, on the sink counter |
| Places, for wiping | the counter, the place of the can |
| Between them | and, then, except |
| Whole sentences | tidy up, do the dishes, load the dishwasher, I am thirsty |

"Put the glass away" and "Tiago, can you put away the glass please" are the same to Tiago.

To try a request without the robot:

```bash
python3 scripts/understand_request.py 9 "recycle everything made of aluminium"
python3 scripts/understand_request.py 6 "put away the glass and wipe the place of the can" --plan
```

The words of a description are connected with "and" of the ontology: "used things on the island" is `MovableObject and UsedItem and (located_at value island)`. This is what one could type into the DL Query tab of Protégé. So a new word is one more line in the table, if the ontology has a class for it.

## Who decides what

- **The person says what, and not where.** The place comes from the ontology. If somebody wants something else, Tiago refuses and gives the reason:

  > "recycle everything made of aluminium": I understand. I take the can to the recycling area. I do not recycle the drink. The drink belongs in the serving area, because it is a cold drink, and it is an unused item.

- **The planner adds what else is needed.** "Put away the glass" in Problem 6 also moves the bottle, because it stands in front of the glass. Tiago says so before it starts: "For that I also have to take the bottle to the recycling area." In the same kitchen "wipe the place of the can" also recycles the can.
- **Everything else stays as it is.** Nobody asked for the can, so it stays on the counter. Tiago only adds that the doors are closed and its hand is empty at the end.
- **In Problem 7 it still has to look.** "Clean the place of the glass" becomes `(place_seen glass_pickup_area)`. If Tiago finds it dirty, it cleans it. `--request` can be used together with `--memory`.

## If Tiago does not understand

It does not guess and does not move:

| Request | Answer |
| --- | --- |
| "Recycle the purple can" | I do not know the word 'purple'. And then the list of words |
| "Paint the wall" | I do not know what to do with 'paint the wall'. And then the list |
| "Bring me the glass" | I do not bring the drinking glass to you. The drinking glass belongs in the dishwasher rack, because … |
| "Throw away everything heavy" | I find nothing here that is 'everything heavy' |
| "Wipe the counter", in Problem 9 | I have no sponge in this kitchen |
| "Put away the glass", in Problem 3 | The drinking glass is already where it belongs |

## Why no language model

A language model would understand more sentences. But it can also invent an object or a place, and it gives no reason for it. Here every word leads to a class that one can read in Protégé, and the same request always leads to the same goal. It also works without internet. A language model could later translate free sentences into these words, and the rest would stay the same.

## Results

16 different requests in Problems 2, 4, 5, 6, 7 and 9, in the course environment with `--playback fast`:

| | Result |
| --- | --- |
| 13 requests that Tiago can do, 17 runs | All BT SUCCESS, one of them only after the correction below |
| A drink that slips out of the hand three times | BT SUCCESS: Tiago gives up, closes the fridge and asks for help, as intended |
| An unknown word, and a can that does not belong to the guest | Refused before the robot moves, as intended |

The list of all runs is in the [validation log](VALIDATION_LOG.md#requests-in-words--2027-01-02). One request failed at first: after "clean the place of the glass" Tiago had the glass in its hand and no goal to put it down. So every request now asks for an empty hand at the end. A test plays such requests through in all eight kitchens of Problem 7.

![Put away everything fragile: what Tiago understood, why the glass goes into the dishwasher, and how it puts it in](evidence/behavior_trees/problem_09/rviz_request.png)

## Limits

- Only the words in the tables, and only in English. Word order matters little: Tiago looks for known words.
- "The can" means every can that fits. In Problem 9 "recycle the can" is about the empty one only, because the full one is a `Drink` in the ontology.
- No place can be chosen ("put the can on the island"), no order ("first the can") and no questions.
- The checks for each request need HermiT, which takes about 3 seconds.

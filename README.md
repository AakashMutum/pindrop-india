# PinDrop India

**[Play a five-round match](https://aakashmutum.github.io/pindrop-india/)** · No download or sign-in needed

You and a computer get the same street photo. Can you put a pin closer to it than the computer can?

## Try a round

Look at the photo on the left. What clues would you use? A sign might give away the local language. Even without a sign, the road, buildings and vegetation can help narrow it down.

![A round of PinDrop with the street photo on the left and an interactive map of India on the right](docs/guess.png)

<details>
<summary><strong>Where was this taken? Reveal the answer</strong></summary>

**Visavadar, Gujarat.** The player's pin was 719 km away. The model missed by 722 km. Both guesses were way off, but the player still earned the point by just **3 km**.

![The result map connects the player's green pin and the model's red pin to the white dot in Gujarat](docs/reveal.png)

</details>

Street photo in both screenshots by [masuria on Mapillary](https://www.mapillary.com/app/?pKey=156434583094706), resized and recompressed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).

### How to play

1. Click or tap the map to place your pin. Drag to move the map and zoom in to fine-tune your guess.
2. Choose **Lock in guess**. Your first submission is final. The map shows your pin in green, the model's in red and the photo's GPS location in white.
3. The closer pin earns one point. Whoever has the most points after five rounds wins. Each round features a different photographer and region.

The model made all **8,212 guesses** before anyone played. It can't see your pin or learn from your matches.

**Controls** · Press **F** to expand the photo, **M** to expand the map and **Esc** to go back. Use **Fit** to see the whole photo or focus the map and use the arrow keys to adjust your pin.

## How good is the model?

Half its guesses landed within **201.2 km** of the camera. Is that good? Imagine ignoring every photo and dropping the same pin every time, using the middle latitude and longitude of the training photos. Using that fixed pin, half the photos were within **314.3 km**. That middle distance is called the **median error**.

There's a catch. Imagine taking 100 photos on one drive. If the computer practises on 99 and gets tested on the last one, it might recognise your dashboard or the same stretch of road. So I kept **every photographer in just one group**. All 202 photographers in the final test were left out of training and model selection.

## How a photo becomes a pin

The [training notebook](02-india-training.ipynb) starts with [CLIP ViT-L/14](https://huggingface.co/laion/CLIP-ViT-L-14-laion2B-s32B-b82K), a model that already knows how to turn images into numerical descriptions.

1. **Make a map of possible guesses.** K-means groups nearby training locations into 160 clusters. Their centres are the 160 places the model can put a pin. You can place yours anywhere on the map.
2. **Teach the model two tasks.** One output assigns probabilities to the 160 centres. Nearby centres get partial credit, with weights proportional to `exp(-distance_km / 75)`. A second output predicts the state or territory separately.
3. **Pick a pin.** Each centre gets support from nearby predictions, weighted by `exp(-distance_km / 150)`. A group of likely locations close together can beat one isolated favourite. The centre with the most support wins.

I fine-tuned the last eight vision transformer blocks and the projection layer for ten epochs. After each epoch, I calculated each validation photographer's median error, then took the median across photographers. I kept the model with the lowest score so a prolific photographer couldn't dominate the selection.

## Evaluation

The notebooks pool **57,129** Indian photos from [OpenStreetView-5M](https://huggingface.co/datasets/osv5m/osv5m) and shuffle photographer IDs with seed 0. Training used 40,503 photos, validation used 8,414 and the final test used 8,212.

| Test metric | Fine-tuned CLIP | No-photo baseline |
|---|---:|---:|
| Median location error | **201.2 km** | 314.3 km |
| Median of photographer-level median errors | **194.1 km** | 532.0 km |
| Within 200 km | **49.8%** | 33.2% |
| Correct state or territory | **43.6%** | 3.3% |
| Correct state or territory in top three | **73.9%** | 56.1% |

The state predictions have their own baseline. It always picks Kerala, the most common training label, or the three most common labels for the top-three test. [See the full results](benchmark.json).

**What the numbers leave out.** Karnataka and Tamil Nadu account for 4,337 test photos across a set covering 29 states and territories. A match deliberately mixes regions, so your five rounds can look very different from the overall results. Different photographers can visit the same roads, and overlap with CLIP's original training data is unknown.

On the same 690 photos used in the first version of the game, median error fell from 643.2 km with frozen CLIP ViT-B/32 and ridge regression to 338.7 km with the current model.

## How the live game works

GitHub Pages serves the [game](public/game.js). A [Supabase function](backend/play.ts) streams the current photo without its Mapillary ID. [PostgreSQL](backend/schema.sql) locks the first guess for each round and measures both distances along the Earth's surface using the haversine formula. It scores before rounding, so two distances that look equal on screen can still produce a winner.

The browser receives the answer and original photo link after you submit. Matches expire after two hours. The photos are public and an earlier static release included the answers, so there's no competitive leaderboard.

## Run it yourself

<details>
<summary>Train on Kaggle and play locally with Python</summary>

The source branch contains code, notebooks and aggregate metrics. The separate gh-pages branch contains the playable photos, credits and aggregate report. Model weights and account credentials stay private. To reproduce the game, use two private Kaggle notebooks with Internet enabled.

1. Run [India Photos](01-india-photos.ipynb) with no accelerator. Save the version and keep its output, **india_photos.zip**. This archive can be reused for later training runs.
2. Import [India Training](02-india-training.ipynb). Attach the saved India Photos notebook output using Add Input. Choose GPU T4 x2 and run all cells. Download **india_result.zip**. The separate model.pt checkpoint is optional for gameplay.
3. Download india_photos.zip from the first notebook. Keep both archives compressed. Place them in a dedicated directory beside the cloned repository. The importer writes two metadata CSVs in that directory and stores the held-out JPEGs in the ignored cache/test-photos folder.
4. From the repository root, use Python 3.11+ with NumPy installed.

~~~sh
python -m pip install numpy
python tools/import_test.py ../india_photos.zip ../india_result.zip
python server.py --open
~~~

Open [PinDrop locally](http://127.0.0.1:4179/). Once imported, the game runs offline using Python's standard library. Neither a GPU nor a map API key is needed to play.

### Checks

Run `python verify.py` while the server is running. It checks that photos exist, photographer IDs belong to the test partition, full-deck distances match the reported median within rounding tolerance, rounds use distinct regions and photographers, and repeat submissions cannot change a locked guess.

The original [single notebook](india-place-guesser-fixed.ipynb) and [resume script](resume-training.py) remain available for older sessions. The two-notebook workflow above preserves the photo archive independently of training.

</details>

<details>
<summary>Deploy a separate instance</summary>

For a separate deployment, apply the schema to an empty Supabase project and import the local rounds.json cards into pindrop.cards privately. Use zero-based row numbers, photo ID, author, state, city, actual coordinates and prediction in that order. Deploy the play function with JWT verification enabled. Update the allowed origin, photo base path and public client configuration for your project. Keep all privileged credentials off the client.

Run python tools/build_pages.py ../pages with Pillow installed to prepare the frontend in a separate folder. Never publish rounds.json or the old deck.json.

</details>

## Credits

[Full photo credits](https://aakashmutum.github.io/pindrop-india/credits.csv)

[Oxanium](https://fonts.google.com/specimen/Oxanium) is self-hosted under the [SIL Open Font License](public/oxanium-license.txt).

Street photos by the credited [Mapillary](https://www.mapillary.com/) contributors via [OpenStreetView-5M](https://huggingface.co/datasets/osv5m/osv5m), resized and recompressed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Open each photo credit for its author and original link. Simplified state boundaries from [DataMeet](https://github.com/datameet/maps/tree/master/States) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with public-domain [Natural Earth](https://www.naturalearthdata.com/) land outlines.

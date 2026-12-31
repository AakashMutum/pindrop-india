# PinDrop India

**[Play in your browser](https://aakashmutum.github.io/pindrop-india/)** · [Photo credits](https://aakashmutum.github.io/pindrop-india/credits.csv)

Can you place an Indian street photo on a map more accurately than a vision model? Five rounds, five photographers, five different regions. The closest pin wins each round.

The full game draws from **8,212 test photos**. The model made its guesses before the game started. Lock your pin to reveal both distances and the actual location. The public game scores guesses on the server. A match lasts two hours and the first submitted pin for each round is final.

## How close did the model get?

On photos from **202 photographers held out of training and validation**, the model's median error was **201.2 km**. A fixed guess at the training set's median latitude and longitude missed by 314.3 km. The model landed within 200 km on 4,092 photos.

| Test metric | Fine-tuned CLIP | No-photo baseline |
|---|---:|---:|
| Median location error | **201.2 km** | 314.3 km |
| Median of photographer-level median errors | **194.1 km** | 532.0 km |
| Within 200 km | **49.8%** | 33.2% |
| Correct state or territory | **43.6%** | 3.3% |
| Correct state or territory in top three | **73.9%** | 56.1% |

[Machine-readable results](benchmark.json) · [Training notebook](02-india-training.ipynb)

The state classifier is scored separately from the map pin. Its baseline always chooses Kerala, the most frequent training label, or the three most common training labels for the top-three metric.

**Coverage matters.** The test set contains 29 state and territory labels. Karnataka and Tamil Nadu together account for 4,337 of 8,212 photos. Results describe this sample, and individual states can vary substantially. Each game deliberately mixes regions and photographers, so a five-round score is a different measure.

## Training and evaluation

| Split | Photos |
|---|---:|
| Training | 40,503 |
| Validation | 8,414 |
| Test | 8,212 |
| Total | 57,129 |

Photos by the same person can share routes, cameras and visual habits. The notebooks pool the Indian images from OpenStreetView-5M and split by photographer ID with seed 0. Each ID belongs to one split. Nearby roads can still appear across splits, and overlap with CLIP pretraining is unknown.

The model starts from [LAION CLIP ViT-L/14](https://huggingface.co/laion/CLIP-ViT-L-14-laion2B-s32B-b82K). The last eight vision blocks and projection are fine-tuned with two prediction heads. One learns 160 geographic cells built from training locations, with partial credit for nearby cells. The other predicts the state or territory. Training ran for ten epochs. The checkpoint with the lowest median of per-photographer median validation errors was evaluated on the test set.

On the original 690-photo game subset, the new model cut median error from 643.2 km to 338.7 km compared with the earlier frozen CLIP ViT-B/32 ridge model. Both numbers use the same 690 photos.

## Build the full game

The source branch contains code, notebooks and aggregate metrics. The separate gh-pages branch contains the playable photos, credits and aggregate report. Model weights and account credentials stay private. To reproduce the game, use two private Kaggle notebooks with Internet enabled.

1. Run [India Photos](01-india-photos.ipynb) with no accelerator. Save the version and keep its output, **india_photos.zip**. This archive can be reused for later training runs.
2. Import [India Training](02-india-training.ipynb). Attach the saved India Photos notebook output using Add Input. Choose GPU T4 x2 and run all cells. Download **india_result.zip**. The separate model.pt checkpoint is optional for gameplay.
3. Download india_photos.zip from the first notebook. Keep both archives compressed. Place them in a dedicated directory beside the cloned repository. The importer writes two metadata CSVs in that directory and stores the held-out JPEGs in the ignored cache/test-photos folder.
4. From the repository root, use Python 3.11+ with NumPy installed.

    python -m pip install numpy
    python tools/import_test.py ../india_photos.zip ../india_result.zip
    python server.py --open

Open [PinDrop locally](http://127.0.0.1:4179/). Once imported, the game runs offline using Python's standard library. Neither a GPU nor a map API key is needed to play.

## Public deployment

GitHub Pages serves the interface and the credited images. The [Supabase Edge Function](backend/play.ts) streams the current photo without its Mapillary ID. The [database](backend/schema.sql) chooses five different photographers and regions, locks pins in sequence and calculates distances and points. The client gets the original photo link, location and prediction only after submission. The public anon key cannot query the private tables or call the scoring procedure directly.

For a separate deployment, apply the schema to an empty Supabase project and import the local rounds.json cards into pindrop.cards privately. Use zero-based row numbers, photo ID, author, state, city, actual coordinates and prediction in that order. Deploy the play function with JWT verification enabled. Update the allowed origin, photo base path and public client configuration for your project. Keep all privileged credentials off the client.

Run python tools/build_pages.py ../pages with Pillow installed to prepare the frontend in a separate folder. Never publish rounds.json or the old deck.json. The earlier static release had public answers and photos come from a public dataset. This is a casual game, not a tamper-proof competition. No public leaderboard is maintained.

## Controls

| Action | Control |
|---|---|
| Place or adjust your pin | Click, tap, or focus the map and use arrow keys |
| Pan and zoom | Drag, scroll, or use the plus and minus buttons |
| Expand the photo or map | F or M |
| Return to the split view | Escape |
| Show the whole photo | Fit |
| Compare distances | Lock in guess |

After each guess the map frames all three pins. Open **Model report** to see the evaluation and **Map credits** for boundary sources.

## Checks

Run `python verify.py` while the server is running. It checks that photos exist, photographer IDs belong to the test partition, full-deck distances match the reported median within rounding tolerance, rounds use distinct regions and photographers, and repeat submissions cannot change a locked guess.

The original [single notebook](india-place-guesser-fixed.ipynb) and [resume script](resume-training.py) remain available for older sessions. The two-notebook workflow above preserves the photo archive independently of training.

## Credits

[Oxanium](https://fonts.google.com/specimen/Oxanium) is self-hosted under the [SIL Open Font License](public/oxanium-license.txt).

Street photos by the credited [Mapillary](https://www.mapillary.com/) contributors via [OpenStreetView-5M](https://huggingface.co/datasets/osv5m/osv5m), resized and recompressed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Open each photo credit for its author and original link. Simplified state boundaries from [DataMeet](https://github.com/datameet/maps/tree/master/States) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with public-domain [Natural Earth](https://www.naturalearthdata.com/) land outlines.

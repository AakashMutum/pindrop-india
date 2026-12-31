# PinDrop India

Can you locate an Indian street photo more accurately than an image model? Place a pin, lock it in and compare your distance with the model's. Five rounds, five states and five photographers. Closest guess wins a point.

The browser uses a local map. Press F to expand the photo or Fit to see its whole frame. Tap the map or use arrow keys. After the reveal, zoom in to separate nearby pins. The server scores unrounded great-circle distances and locks the first answer.

## Resume a Kaggle run

If the original session still has its India photos and CSV files, paste [resume-training.py](resume-training.py) into one new cell and run it with GPU and Internet enabled. It reconstructs the split, checks for 57,129 photos and starts training. It does not download street photos. It can download the pretrained model. A separate run cannot reuse files that exist only in another session.

## Fresh setup

1. Import [the notebook](india-place-guesser-fixed.ipynb) into Kaggle with Internet and GPU enabled. Run all cells. Existing JPEGs in the working cache are reused.
2. Download india_result.zip and pindrop_data.zip from Output. Keep model.pt separately if you want to make new predictions.
3. Clone the repository into its own project directory with an empty parent folder. Extract pindrop_data.zip into that parent folder, alongside the checkout. This supplies india_train.csv, india_test.csv and photos336/. Leave india_result.zip compressed.
4. From the repository root with Python 3.11+ and NumPy installed, run these commands.

    python tools/train.py ../india_result.zip
    python server.py --open

Open http://127.0.0.1:4179/ to play. The server binds to loopback only. Restart it after changing the data. For a local checkout that already has the photo pool and metadata, only india_result.zip is necessary. The optional archive contains up to 1,000 held-out photos for play. Full-run metrics cover the entire test split.

## Initial local experiment

A smaller local experiment uses frozen OpenAI CLIP ViT-B/32 embeddings with ridge classifiers for geographic cells and state. Regularization and prior were selected by the median of per-photographer median validation errors. The full Kaggle notebook separately fine-tunes LAION CLIP ViT-L/14.

| Split | Local images | Local photographers | Full images |
|---|---:|---:|---:|
| Training | 2,041 | 134 | 40,503 |
| Validation | 381 | 27 | 8,414 |
| Test | 690 | 32 | 8,212 |

Photographer IDs are partitioned once using the full metadata and seed 0. No ID appears in two splits. This tests transfer to unseen photographers. Pretraining overlap is unknown.

| Local test metric | Image model | Fixed guess |
|---|---:|---:|
| Median distance | 643 km | 961 km |
| Median of photographer medians | 735 km | 803 km |
| Within 200 km | 20.4% | 10.9% |
| State accuracy | 13.5% | 0% |

The baseline uses training median latitude and longitude. The most frequent training state, Rajasthan, has no examples in this test subset. Coverage is uneven, and matches intentionally sample diverse states. Full GPU metrics are pending.

## Development

- Run python verify.py with the server running to check the split, deck, response locking, scoring and an in-memory import fixture.
- tools/embed.py and tools/train.py without arguments reproduce the local classifier given the original local subset and both metadata CSVs. Embedding needs PyTorch, Transformers, Pillow, NumPy and the pretrained checkpoint. The exact local image subset is not distributed here.
- public/map.json is ready to use. tools/map.py rebuilds it with shapely and pyshp from cached Admin2 shapefiles and countries.geojson.

## Credits

Street photos by the credited [Mapillary](https://www.mapillary.com/) contributors via [OpenStreetView-5M](https://huggingface.co/datasets/osv5m/osv5m), resized and recompressed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Open each photo credit for its source. Simplified state boundaries from [DataMeet](https://github.com/datameet/maps/tree/master/States) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with public-domain [Natural Earth](https://www.naturalearthdata.com/) land outlines.

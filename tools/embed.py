from pathlib import Path
import numpy as np,torch
from transformers import CLIPModel, CLIPImageProcessor
from PIL import Image
root=Path(__file__).resolve().parents[2]
cache=root/'game/cache'
cache.mkdir(exist_ok=True)
torch.set_num_threads(5)
mid="openai/clip-vit-base-patch32"
model=CLIPModel.from_pretrained(mid).eval()
processor=CLIPImageProcessor.from_pretrained(mid)
files={p.stem:p for sub in ['photos336','photos'] for p in (root/sub).glob('*.jpg')}
ids=sorted(files)
with torch.inference_mode():
    for i in range(0,len(ids),96):
        dest=cache/f'{i:05}.npz'
        batch=ids[i:i+96]
        if dest.exists() and np.array_equal(np.load(dest)['ids'],batch):continue
        features=[]
        for j in range(0,len(batch),16):
            ims=[Image.open(files[k]).convert('RGB') for k in batch[j:j+16]]
            x=processor(images=ims,return_tensors='pt')['pixel_values']
            v=model.visual_projection(model.vision_model(pixel_values=x).pooler_output)
            features.append(torch.nn.functional.normalize(v,dim=1).numpy())
        np.savez(dest,ids=batch,x=np.vstack(features))
        print(i+len(batch),len(ids),flush=True)

"""Relative depth of each costume view in its own crop."""
from pathlib import Path
import numpy as np
import torch
from PIL import Image
from transformers import AutoModelForDepthEstimation, AutoImageProcessor
from patrol_depth import ROOT

OUT = ROOT.parent/'Column'


@torch.inference_mode()
def run():
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    model = AutoModelForDepthEstimation.from_pretrained(ROOT/'depth',local_files_only=True).eval().to(device)
    processor = AutoImageProcessor.from_pretrained(ROOT/'depth',local_files_only=True,use_fast=False)
    for team in ('adc','edp'):
        src = Image.open(OUT/(team+'-shell.png')).convert('RGB')
        assert src.size==(1254,1254)
        groups = []
        for row in range(3):
            crops = [src.crop((i*418,row*418,(i+1)*418,(row+1)*418)) for i in range(3)]
            x = processor(images=crops,return_tensors='pt').pixel_values.to(device)
            z = model(pixel_values=torch.cat([x,x.flip(3)])).predicted_depth
            z = torch.nn.functional.interpolate(z[:,None],size=(418,418),mode='bicubic',align_corners=False)[:,0]
            d = z[:3]+z[3:].flip(2)
            groups.append((d/d.amax(dim=(1,2),keepdim=True)).cpu().numpy())
        np.save(OUT/(team+'-depth.npy'),np.array(groups))
        print(team,flush=True)


if __name__=='__main__':
    run()
